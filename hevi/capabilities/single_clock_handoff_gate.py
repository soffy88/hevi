"""Single-clock handoff continuity gate
(``qa.single_clock_handoff_gate``).

A code-animated film is timed from one absolute clock:
picture, music, and narration are all sampled from the
same time base, so nothing drifts against anything else
by construction. The beat table comes first, every beat
carries one thing a viewer can follow, and every beat
must read with the sound off. Between beats the film
hands off rather than cuts: the subject leaves one beat
and enters the next at a matched screen position, size,
speed, and camera, inside declared tolerances, so the
eye never has to re-find it.

Clean-room restatement of the single-clock and handoff
method measured in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``). This gate judges
the shape and discipline of a plan declaration only; it
renders nothing, calls no model, and spends nothing.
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

TIMEBASES = frozenset({"absolute_seconds"})
REQUIRED_TRACKS = frozenset({"picture", "music"})
KNOWN_TRACKS = frozenset({"picture", "music", "narration", "effects"})
# Handoff tolerances, in hevi's own terms: screen
# position is normalized to the frame, so 0.05 is five
# percent of frame width or height; size and speed are
# ratios across the seam and must stay within ten
# percent or the join reads as a cut.
MAX_SCREEN_POS_DELTA = 0.05
MIN_SEAM_RATIO = 0.9
MAX_SEAM_RATIO = 1.1


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_single_clock_handoff(plan: Any) -> dict[str, Any]:
    """Validate one single-clock handoff plan.

    Verdicts are ``pass`` / ``fail`` only. The plan
    fails when it is not an object, when the clock is
    missing, not absolute, or not the single sampling
    source for picture and music, when a beat lacks its
    one followable thing or does not read muted, when
    beats overlap or run out of order, or when a join
    between beats is a cut instead of a handoff, skips
    a beat, or breaks the position, size, speed, or
    camera match tolerances.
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
    clock = plan.get("clock")
    if not isinstance(clock, dict):
        return fail("clock_missing", "one absolute clock must be declared")
    if clock.get("timebase") not in TIMEBASES:
        return fail(
            "clock_not_absolute",
            "the clock timebase must be absolute_seconds: one absolute "
            "clock, sampled by every track",
        )
    fps = clock.get("fps")
    if not _is_number(fps) or fps <= 0:
        return fail("clock_fps_missing", "the clock needs a positive fps")
    if clock.get("sampled_from_single_clock") is not True:
        return fail(
            "not_single_clock",
            "picture, music, and narration are sampled from the one clock; per-track clocks drift",
        )
    tracks = clock.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        return fail("clock_tracks_missing", "the clock tracks must be declared")
    for track in tracks:
        if track not in KNOWN_TRACKS:
            return fail("clock_track_unknown", f"unknown clock track {track!r}")
    if not REQUIRED_TRACKS.issubset(set(tracks)):
        return fail(
            "clock_tracks_incomplete",
            "picture and music at minimum share the one clock",
        )
    beats = plan.get("beats")
    if not isinstance(beats, list) or not beats:
        return fail(
            "beats_missing",
            "the beat table comes first: at least one beat must be declared",
        )
    beat_ids: list[str] = []
    previous_end: float | None = None
    for beat in beats:
        if not isinstance(beat, dict) or not _non_empty_str(beat.get("beat_id")):
            return fail("beat_not_object", "every beat needs a beat_id")
        if beat["beat_id"] in beat_ids:
            return fail(
                "beat_duplicated",
                f"beat {beat['beat_id']} is declared more than once",
            )
        beat_ids.append(beat["beat_id"])
        start = beat.get("start_s")
        end = beat.get("end_s")
        if not _is_number(start) or not _is_number(end) or end <= start:
            return fail(
                "beat_span_invalid",
                "every beat needs start_s before end_s on the one clock",
            )
        if previous_end is not None and start < previous_end:
            return fail(
                "beats_overlap",
                "beats run in order on the one clock and never overlap",
            )
        previous_end = end
        if not _non_empty_str(beat.get("one_thing")):
            return fail(
                "beat_one_thing_missing",
                "every beat carries one thing a viewer can follow",
            )
        if beat.get("readable_muted") is not True:
            return fail(
                "beat_not_readable_muted",
                "every beat reads with the sound off; narration is a bonus, never a crutch",
            )
    handoffs = plan.get("handoffs")
    if len(beats) > 1:
        if not isinstance(handoffs, list) or len(handoffs) != len(beats) - 1:
            return fail(
                "handoffs_incomplete",
                "every join between beats declares one handoff",
            )
    elif handoffs not in (None, []):
        return fail(
            "handoffs_unexpected",
            "a single-beat film has no joins to hand off",
        )
    for index, handoff in enumerate(handoffs or []):
        if not isinstance(handoff, dict):
            return fail("handoff_not_object", "every handoff must be an object")
        if (
            handoff.get("from_beat") != beat_ids[index]
            or handoff.get("to_beat") != beat_ids[index + 1]
        ):
            return fail(
                "handoff_not_adjacent",
                "a handoff joins neighbouring beats in table order",
            )
        if handoff.get("kind") != "handoff":
            return fail(
                "join_is_cut",
                "the film hands off rather than cuts: kind must be handoff",
            )
        delta = handoff.get("screen_pos_delta")
        if (
            not isinstance(delta, list)
            or len(delta) != 2
            or not all(_is_number(item) for item in delta)
        ):
            return fail(
                "handoff_pos_missing",
                "a handoff declares its normalized screen position delta",
            )
        if any(abs(item) > MAX_SCREEN_POS_DELTA for item in delta):
            return fail(
                "handoff_pos_mismatch",
                "screen position matches across the seam within five percent of the frame",
            )
        for field in ("size_ratio", "speed_ratio"):
            ratio = handoff.get(field)
            if not _is_number(ratio):
                return fail(
                    "handoff_ratio_missing",
                    f"a handoff declares its {field} across the seam",
                )
            if ratio < MIN_SEAM_RATIO or ratio > MAX_SEAM_RATIO:
                return fail(
                    "handoff_ratio_mismatch",
                    f"{field} stays within ten percent across the seam or the join reads as a cut",
                )
        if handoff.get("camera_match") is not True:
            return fail(
                "handoff_camera_mismatch",
                "the camera matches across the seam",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_single_clock_handoff(params.get("plan"))
    report_path = out_dir / "single_clock_handoff_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_single_clock_handoff_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.single_clock_handoff_gate",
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
                "Single-clock handoff gate: one absolute clock sampled "
                "by picture, music, and narration, beat table first "
                "with one followable thing per beat readable muted, "
                "and handoff-not-cut joins matched on screen position, "
                "size, speed, and camera inside tolerance."
            ),
        )
    )
    return ["qa.single_clock_handoff_gate"]


__all__ = [
    "KNOWN_TRACKS",
    "MAX_SCREEN_POS_DELTA",
    "MAX_SEAM_RATIO",
    "MIN_SEAM_RATIO",
    "REQUIRED_TRACKS",
    "TIMEBASES",
    "check_single_clock_handoff",
    "register_single_clock_handoff_gate_capabilities_once",
]
