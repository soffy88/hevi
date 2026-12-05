"""LiveStudio clip scheduler gate (``qa.livestudio_clip_scheduler_gate``).

A runnable, deterministic clip-insertion state machine for a
live room: a standby (idle) rotation pool, per-rule clip
pools rotated in turn, per-type cooldowns, a live queue
capped at 3, a 20-second event expiry, like accumulation
against a threshold, gift-only pools, and two modes --
``observe`` (the default: events are only watched) and
``auto_insert`` (an armed session inserts clips). The gate
validates the declared configuration and then drives the
machine through a fixed behavioural probe, so the verdict
rests on executed outcomes, not on the shape of the text.

Clean-room restatement of the insertion rules measured in
the upstream read-only checkout (see
``LIVESTUDIO_LIVE_ATTRIBUTION.md``). The machine runs on an
injected millisecond clock; it reads no live feed, plays no
clip, and connects to no platform.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

# Measured constants from the upstream insertion rules.
MEASURED_QUEUE_CAP = 3
MEASURED_EXPIRY_MS = 20000
MEASURED_LIKE_THRESHOLD = 10
MEASURED_DEFAULT_COOLDOWN_SECONDS = 10

MODES: frozenset[str] = frozenset({"observe", "auto_insert"})
EVENT_TYPES: frozenset[str] = frozenset({"join", "follow", "like", "gift", "share", "chat"})

# Outcomes, as named upstream.
OUTCOMES: frozenset[str] = frozenset(
    {
        "queued",
        "observe",
        "observer",
        "no_match",
        "media_error",
        "paused",
        "expired",
        "rate_limited",
        "queue_full",
    }
)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class ClipScheduler:
    """Deterministic clip-insertion state machine.

    ``config`` carries ``idle_pool`` (non-empty list of clip
    names), ``library`` (clip names that exist), ``cooldowns``
    (per-type seconds, default join 10), ``like_threshold``
    (default 10), ``queue_cap`` (3), ``expiry_ms`` (20000),
    ``mode`` (``observe`` default, ``auto_insert``), and
    ``gift_pools`` (gift id -> list of clip names). ``now_ms``
    is supplied by the caller on every call, so runs are
    reproducible. ``owner`` must be True for any insertion;
    ``armed_session`` names the session allowed to insert.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self.idle_pool: list[str] = list(config.get("idle_pool") or [])
        self.library: set[str] = set(config.get("library") or [])
        self.cooldowns: dict[str, int] = dict(config.get("cooldowns") or {})
        self.like_threshold: int = config.get("like_threshold", MEASURED_LIKE_THRESHOLD)
        self.queue_cap: int = config.get("queue_cap", MEASURED_QUEUE_CAP)
        self.expiry_ms: int = config.get("expiry_ms", MEASURED_EXPIRY_MS)
        self.mode: str = config.get("mode", "observe")
        self.gift_pools: dict[str, list[str]] = {
            k: list(v) for k, v in (config.get("gift_pools") or {}).items()
        }
        self.owner: bool = config.get("owner", True)
        self.armed_session: str | None = config.get("armed_session")
        self.paused: bool = False
        self.queue: list[dict[str, Any]] = []
        self.failed: set[str] = set(config.get("failed_clips") or [])
        self._last_play: dict[str, int] = {}
        self._like_count: int = 0
        self._rotation: dict[str, int] = {}
        self._idle_index: int = 0

    def _pool_for(self, key: str, pool: list[str]) -> str:
        if not pool:
            return ""
        index = self._rotation.get(key, 0)
        clip = pool[index % len(pool)]
        self._rotation[key] = index + 1
        return clip

    def _cooling(self, event_type: str, now_ms: int) -> bool:
        cooldown = self.cooldowns.get(event_type, 0)
        return now_ms - self._last_play.get(event_type, -(10**12)) < cooldown * 1000

    def _purge_expired(self, now_ms: int) -> None:
        self.queue = [
            job for job in self.queue if job.get("expires_at") is None or job["expires_at"] > now_ms
        ]

    def _match(self, event: dict[str, Any]) -> str:
        event_type = event.get("type")
        if event_type == "gift":
            pool = self.gift_pools.get(event.get("gift_id") or "")
            return self._pool_for("gift:" + str(event.get("gift_id")), pool or [])
        clip = event.get("clip") or ""
        if event_type == "chat":
            return self._pool_for("chat:" + str(event.get("rule") or ""), [clip] if clip else [])
        return clip

    def enqueue(self, event: dict[str, Any], now_ms: int) -> str:
        """Insert one event; returns its outcome name."""
        clip = self._match(event)
        if not self.owner:
            return "observer"
        if not clip:
            return "no_match"
        if clip not in self.library or clip in self.failed:
            return "media_error"
        if self.mode == "observe" or event.get("session") != self.armed_session:
            return "observe"
        if self.paused:
            return "paused"
        received = event.get("received_ms")
        occurred = event.get("occurred_ms")
        clock = received if isinstance(received, int) else now_ms
        clock = min(clock, now_ms)
        if isinstance(occurred, int):
            clock = min(clock, occurred)
        expires_at = clock + self.expiry_ms
        if expires_at <= now_ms:
            return "expired"
        self._purge_expired(now_ms)
        event_type = str(event.get("type"))
        if self._cooling(event_type, now_ms):
            return "rate_limited"
        if event_type == "join" and any(job["type"] == "join" for job in self.queue):
            return "rate_limited"
        if len(self.queue) >= self.queue_cap:
            return "queue_full"
        self.queue.append(
            {
                "clip": clip,
                "type": event_type,
                "queued_at": now_ms,
                "expires_at": expires_at,
            }
        )
        self._last_play[event_type] = now_ms
        return "queued"

    def like(self, count: int, event: dict[str, Any], now_ms: int) -> str:
        """Accumulate likes; only every threshold-th like inserts."""
        self._like_count += max(count, 0)
        if self._like_count < self.like_threshold:
            return "observe"
        self._like_count %= self.like_threshold
        return self.enqueue(event, now_ms)

    def next_clip(self, now_ms: int) -> str:
        """Play the next queued clip, else rotate the idle pool."""
        self._purge_expired(now_ms)
        if self.queue:
            return str(self.queue.pop(0)["clip"])
        if not self.idle_pool:
            return ""
        clip = self.idle_pool[self._idle_index % len(self.idle_pool)]
        self._idle_index += 1
        return clip


def _probe_scheduler() -> list[dict[str, Any]]:
    """Drive the machine through the fixed behavioural probe.

    Returns a list of failed expectations (empty = all pass).
    The probe uses its own fixed configuration and covers:
    observe is the default, auto-insert queues, the live
    queue caps at 3, an expired event is refused, a cooldown
    blocks a repeat, a like below the threshold only
    observes, and the idle pool rotates when the queue is
    empty.
    """
    failures: list[dict[str, Any]] = []
    base: dict[str, Any] = {
        "idle_pool": ["standby_a", "standby_b"],
        "library": ["standby_a", "standby_b", "welcome", "thanks", "gift_a"],
        "cooldowns": {"join": 10},
        "like_threshold": 10,
        "queue_cap": 3,
        "expiry_ms": 20000,
        "gift_pools": {"rose": ["gift_a"]},
    }

    def expect(label: str, got: str, want: str) -> None:
        if got != want:
            failures.append(_issue(label, f"got {got!r}, want {want!r}"))

    auto = ClipScheduler({**base, "mode": "auto_insert", "armed_session": "s1"})
    expect(
        "observe_default",
        ClipScheduler(base).enqueue({"type": "join", "clip": "welcome", "session": "s1"}, 1000),
        "observe",
    )
    expect(
        "auto_insert_queues",
        auto.enqueue({"type": "join", "clip": "welcome", "session": "s1"}, 1000),
        "queued",
    )
    expect(
        "cooldown_blocks_repeat",
        auto.enqueue({"type": "join", "clip": "welcome", "session": "s1"}, 2000),
        "rate_limited",
    )
    expect(
        "queue_second",
        auto.enqueue({"type": "follow", "clip": "thanks", "session": "s1"}, 12000),
        "queued",
    )
    expect(
        "queue_third",
        auto.enqueue({"type": "gift", "gift_id": "rose", "session": "s1"}, 13000),
        "queued",
    )
    expect(
        "queue_cap_three",
        auto.enqueue({"type": "share", "clip": "thanks", "session": "s1"}, 14000),
        "queue_full",
    )
    expect(
        "expired_refused",
        auto.enqueue(
            {
                "type": "chat",
                "clip": "thanks",
                "session": "s1",
                "received_ms": 1000,
                "occurred_ms": 1000,
            },
            30000,
        ),
        "expired",
    )
    expect(
        "like_below_threshold_observes",
        auto.like(9, {"type": "like", "clip": "thanks", "session": "s1"}, 15000),
        "observe",
    )
    expect(
        "idle_pool_rotates",
        ClipScheduler(base).next_clip(1000),
        "standby_a",
    )
    return failures


def check_livestudio_clip_scheduler(plan: Any) -> dict[str, Any]:
    """Validate a clip-scheduler declaration and probe it.

    Verdicts are ``pass`` / ``fail`` only. The plan fails when
    it is not an object, when the idle pool or library is
    empty, when a cooldown is negative, when the like
    threshold is below 1, when the queue cap is not the
    measured 3, when the expiry is not the measured 20000 ms,
    when the mode is outside observe / auto_insert, when a
    gift pool names a clip outside the library, or when any
    step of the behavioural probe fails.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(plan, dict):
        return fail("plan_not_object", "plan must be a JSON object")
    idle_pool = plan.get("idle_pool")
    if not isinstance(idle_pool, list) or not idle_pool:
        return fail(
            "idle_pool_empty",
            "the standby rotation pool must list at least one clip",
        )
    library = plan.get("library")
    if not isinstance(library, list) or not library:
        return fail("library_empty", "the clip library must not be empty")
    if not set(idle_pool) <= set(library):
        unknown = sorted(set(idle_pool) - set(library))
        return fail(
            "idle_pool_unknown_clip",
            f"idle pool names clips outside the library: {unknown}",
        )
    cooldowns = plan.get("cooldowns")
    if cooldowns is not None:
        if not isinstance(cooldowns, dict):
            return fail("cooldowns_not_object", "cooldowns must be an object")
        for event_type, seconds in cooldowns.items():
            if event_type not in EVENT_TYPES:
                return fail(
                    "cooldown_unknown_type",
                    f"cooldown for unknown event type {event_type!r}",
                )
            if not _is_int(seconds) or seconds < 0:
                return fail(
                    "cooldown_negative",
                    "every cooldown must be a non-negative integer of seconds",
                )
    like_threshold = plan.get("like_threshold", MEASURED_LIKE_THRESHOLD)
    if not _is_int(like_threshold) or like_threshold < 1:
        return fail(
            "like_threshold_invalid",
            "like_threshold must be an integer of at least 1",
        )
    if plan.get("queue_cap", MEASURED_QUEUE_CAP) != MEASURED_QUEUE_CAP:
        return fail(
            "queue_cap_not_measured",
            "the live queue cap is the measured 3",
        )
    if plan.get("expiry_ms", MEASURED_EXPIRY_MS) != MEASURED_EXPIRY_MS:
        return fail(
            "expiry_not_measured",
            "event expiry is the measured 20000 ms",
        )
    if plan.get("mode", "observe") not in MODES:
        return fail(
            "mode_unknown",
            "mode must be observe or auto_insert",
        )
    gift_pools = plan.get("gift_pools")
    if gift_pools is not None:
        if not isinstance(gift_pools, dict):
            return fail("gift_pools_not_object", "gift_pools must be an object")
        for gift_id, pool in gift_pools.items():
            if not isinstance(pool, list) or not pool:
                return fail(
                    "gift_pool_empty",
                    f"gift pool {gift_id!r} must list at least one clip",
                )
            if not set(pool) <= set(library):
                unknown = sorted(set(pool) - set(library))
                return fail(
                    "gift_pool_unknown_clip",
                    f"gift pool {gift_id!r} names clips outside the library: {unknown}",
                )
    probe_failures = _probe_scheduler()
    if probe_failures:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, *probe_failures],
            "executed_here": False,
        }
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_livestudio_clip_scheduler(params.get("plan"))
    report_path = out_dir / "livestudio_clip_scheduler_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_livestudio_clip_scheduler_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.livestudio_clip_scheduler_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "livestudio clip scheduler gate: idle rotation pool, "
                "per-rule rotation, cooldowns, live queue cap 3, "
                "20000 ms expiry, like threshold, gift-only pools, "
                "observe default with auto_insert arming."
            ),
        )
    )
    return ["qa.livestudio_clip_scheduler_gate"]


__all__ = [
    "EVENT_TYPES",
    "MEASURED_DEFAULT_COOLDOWN_SECONDS",
    "MEASURED_EXPIRY_MS",
    "MEASURED_LIKE_THRESHOLD",
    "MEASURED_QUEUE_CAP",
    "MODES",
    "OUTCOMES",
    "ClipScheduler",
    "check_livestudio_clip_scheduler",
    "register_livestudio_clip_scheduler_gate_capabilities_once",
]
