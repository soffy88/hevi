"""LiveStudio workbench gate (``qa.livestudio_workbench_gate``).

A local director workbench declaration has five panels --
media library, rules editor, event timeline, simulator, and
a 9:16 output window -- a non-empty standby (idle) rotation
pool, rules whose trigger is one of the six measured event
types and whose clip names a clip in the library, and an
output window of exactly 720x1280. An optional collector
block is validated against the startup-hardening method only:
a pinned source commit plus a sha256 digest and a loopback
bind; a prebuilt executable path is refused outright.

Clean-room restatement of the workbench layout measured in
the upstream read-only checkout (see
``LIVESTUDIO_LIVE_ATTRIBUTION.md``). This gate judges the
shape of a workbench declaration only; it builds no page,
reads no live feed, and connects to no platform.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

# The five workbench panels, as measured in the upstream layout.
PANELS: frozenset[str] = frozenset(
    {
        "media_library",
        "rules_editor",
        "event_timeline",
        "simulator",
        "output_window",
    }
)

# The six measured event types a rule may trigger on.
TRIGGERS: frozenset[str] = frozenset({"join", "follow", "like", "gift", "share", "chat"})

# The measured clean output window: 720x1280, 9:16.
OUTPUT_WIDTH = 720
OUTPUT_HEIGHT = 1280

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_livestudio_workbench(plan: Any) -> dict[str, Any]:
    """Validate a director workbench declaration.

    Verdicts are ``pass`` / ``fail`` only. The plan fails when
    it is not an object, when any of the five panels is
    missing, when the media library is empty or a clip lacks
    a name or a positive duration, when the idle pool is
    empty or names a clip outside the library, when a rule
    has an unknown trigger or names a clip outside the
    library, when the output window is not exactly 720x1280,
    when a declared recording size differs from the output
    window, or when a declared collector block is not
    source-pinned with a sha256 digest on loopback, or
    declares a prebuilt executable.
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
    panels = plan.get("panels")
    if not isinstance(panels, list) or not set(panels) >= PANELS:
        missing = sorted(PANELS - set(panels or []))
        return fail(
            "panel_missing",
            f"all five workbench panels are required; missing {missing}",
        )
    library = plan.get("media_library")
    if not isinstance(library, list) or not library:
        return fail(
            "media_library_empty",
            "the media library must list at least one clip",
        )
    clip_names: set[str] = set()
    for clip in library:
        if not isinstance(clip, dict) or not clip.get("name"):
            return fail(
                "clip_without_name",
                "every library clip needs a name",
            )
        duration = clip.get("duration_seconds")
        if not _is_number(duration) or duration <= 0:
            return fail(
                "clip_without_duration",
                "every library clip needs a positive duration_seconds",
            )
        clip_names.add(clip["name"])
    idle_pool = plan.get("idle_pool")
    if not isinstance(idle_pool, list) or not idle_pool:
        return fail(
            "idle_pool_empty",
            "the standby rotation pool must list at least one clip",
        )
    if not set(idle_pool) <= clip_names:
        unknown = sorted(set(idle_pool) - clip_names)
        return fail(
            "idle_pool_unknown_clip",
            f"idle pool names clips outside the library: {unknown}",
        )
    rules = plan.get("rules")
    if not isinstance(rules, list):
        return fail("rules_missing", "rules must be a list (possibly empty)")
    for rule in rules:
        if not isinstance(rule, dict):
            return fail("rule_not_object", "every rule must be an object")
        if rule.get("trigger") not in TRIGGERS:
            return fail(
                "rule_unknown_trigger",
                "rule trigger must be one of join, follow, like, gift, share, chat",
            )
        if rule.get("clip") not in clip_names:
            return fail(
                "rule_unknown_clip",
                "every rule clip must name a clip in the library",
            )
    output = plan.get("output_window")
    if not isinstance(output, dict):
        return fail(
            "output_window_missing",
            "the output window must declare width and height",
        )
    if output.get("width") != OUTPUT_WIDTH or output.get("height") != OUTPUT_HEIGHT:
        return fail(
            "output_window_not_9_16",
            "the output window must be exactly 720x1280 (9:16)",
        )
    recording = plan.get("recording")
    if recording is not None:
        if not isinstance(recording, dict):
            return fail(
                "recording_not_object",
                "recording must be an object when declared",
            )
        if recording.get("width") != OUTPUT_WIDTH or recording.get("height") != OUTPUT_HEIGHT:
            return fail(
                "recording_size_mismatch",
                "recording size must match the 720x1280 output window",
            )
    collector = plan.get("collector")
    if collector is not None:
        if not isinstance(collector, dict):
            return fail(
                "collector_not_object",
                "collector must be an object when declared",
            )
        if collector.get("prebuilt_exe") is True:
            return fail(
                "collector_prebuilt_exe_refused",
                "a prebuilt collector executable is refused; only "
                "the pinned-source build path is allowed",
            )
        if not collector.get("source_pinned"):
            return fail(
                "collector_source_not_pinned",
                "a declared collector must pin its source commit",
            )
        digest = collector.get("sha256")
        if not isinstance(digest, str) or not _SHA256_RE.match(digest):
            return fail(
                "collector_sha256_missing",
                "a declared collector must carry a 64-hex sha256 digest",
            )
        if collector.get("bind") != "127.0.0.1":
            return fail(
                "collector_not_loopback",
                "a declared collector must bind 127.0.0.1 only",
            )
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
    report = check_livestudio_workbench(params.get("plan"))
    report_path = out_dir / "livestudio_workbench_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_livestudio_workbench_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.livestudio_workbench_gate",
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
                "livestudio director workbench gate: five panels, "
                "non-empty media library and idle pool, rules on "
                "six triggers naming library clips, 720x1280 "
                "output window, loopback-only pinned collector."
            ),
        )
    )
    return ["qa.livestudio_workbench_gate"]


__all__ = [
    "OUTPUT_HEIGHT",
    "OUTPUT_WIDTH",
    "PANELS",
    "TRIGGERS",
    "check_livestudio_workbench",
    "register_livestudio_workbench_gate_capabilities_once",
]
