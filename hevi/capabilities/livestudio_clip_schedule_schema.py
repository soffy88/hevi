"""LiveStudio clip schedule schema (``video.livestudio_clip_schedule_schema``).

Fake-level contract for one clip-insertion schedule: the
standby rotation pool, per-rule clip pools, per-type
cooldowns, the live queue cap of 3, the 20000 ms event
expiry, the like threshold, the gift-only pools, and the
insertion mode (``observe`` default, ``auto_insert``). The
contract certifies the shape of the plan only. It runs no
scheduler, plays no clip, and connects to no platform:
every compiled contract declares ``executed_here: false``
and ``output_file: None``.

Clean-room restatement of the insertion rules found in
the upstream read-only checkout (see
``LIVESTUDIO_LIVE_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.livestudio_clip_scheduler_gate import (
    EVENT_TYPES,
    MEASURED_EXPIRY_MS,
    MEASURED_LIKE_THRESHOLD,
    MEASURED_QUEUE_CAP,
    MODES,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_livestudio_clip_schedule(plan: Any) -> dict[str, Any]:
    """Compile one clip-schedule contract.

    ``plan`` carries ``idle_pool`` (a non-empty subset of
    ``library``), ``cooldowns`` (non-negative integer seconds
    per known event type), ``like_threshold`` (at least 1),
    ``queue_cap`` (the measured 3), ``expiry_ms`` (the
    measured 20000), ``mode`` (observe or auto_insert), and
    ``gift_pools`` (gift id -> non-empty clip lists drawn
    from the library). Raises :class:`CapabilityError` on any
    shape violation. The returned contract records that
    nothing was executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("livestudio clip schedule plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("schedule claims are refused here; this contract runs nothing")
    idle_pool = plan.get("idle_pool")
    if not isinstance(idle_pool, list) or not idle_pool:
        raise CapabilityError("the standby rotation pool must list at least one clip")
    library = plan.get("library")
    if not isinstance(library, list) or not library:
        raise CapabilityError("the clip library must not be empty")
    if not set(idle_pool) <= set(library):
        unknown = sorted(set(idle_pool) - set(library))
        raise CapabilityError(f"idle pool names clips outside the library: {unknown}")
    cooldowns = plan.get("cooldowns") or {}
    if not isinstance(cooldowns, dict):
        raise CapabilityError("cooldowns must be an object")
    for event_type, seconds in cooldowns.items():
        if event_type not in EVENT_TYPES:
            raise CapabilityError(f"cooldown for unknown event type {event_type!r}")
        if not isinstance(seconds, int) or isinstance(seconds, bool) or seconds < 0:
            raise CapabilityError("every cooldown must be a non-negative integer of seconds")
    like_threshold = plan.get("like_threshold", MEASURED_LIKE_THRESHOLD)
    if (
        not isinstance(like_threshold, int)
        or isinstance(like_threshold, bool)
        or like_threshold < 1
    ):
        raise CapabilityError("like_threshold must be an integer of at least 1")
    if plan.get("queue_cap", MEASURED_QUEUE_CAP) != MEASURED_QUEUE_CAP:
        raise CapabilityError("the live queue cap is the measured 3")
    if plan.get("expiry_ms", MEASURED_EXPIRY_MS) != MEASURED_EXPIRY_MS:
        raise CapabilityError("event expiry is the measured 20000 ms")
    mode = plan.get("mode", "observe")
    if mode not in MODES:
        raise CapabilityError("mode must be observe or auto_insert")
    gift_pools = plan.get("gift_pools") or {}
    if not isinstance(gift_pools, dict):
        raise CapabilityError("gift_pools must be an object")
    for gift_id, pool in gift_pools.items():
        if not isinstance(pool, list) or not pool:
            raise CapabilityError(f"gift pool {gift_id!r} must list at least one clip")
        if not set(pool) <= set(library):
            unknown = sorted(set(pool) - set(library))
            raise CapabilityError(
                f"gift pool {gift_id!r} names clips outside the library: {unknown}"
            )
    return {
        "contract": "livestudio-clip-schedule",
        "idle_pool": list(idle_pool),
        "cooldowns": dict(cooldowns),
        "like_threshold": like_threshold,
        "queue_cap": MEASURED_QUEUE_CAP,
        "expiry_ms": MEASURED_EXPIRY_MS,
        "mode": mode,
        "gift_pools": {k: list(v) for k, v in gift_pools.items()},
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_livestudio_clip_schedule(params.get("plan"))
    contract_path = out_dir / "livestudio_clip_schedule_contract.json"
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(contract_path),
        qa={
            "report_json": str(contract_path),
            "contract": contract["contract"],
            "executed_here": False,
        },
    )


def register_livestudio_clip_schedule_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.livestudio_clip_schedule_schema",
            kind="video",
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
            layer="obase",
            description=(
                "livestudio clip schedule schema: contract-only "
                "insertion schedule, idle pool, cooldowns, queue "
                "cap 3, 20000 ms expiry, like threshold, gift "
                "pools, observe/auto_insert; executed_here false."
            ),
        )
    )
    return ["video.livestudio_clip_schedule_schema"]


__all__ = [
    "compile_livestudio_clip_schedule",
    "register_livestudio_clip_schedule_schema_capabilities_once",
]
