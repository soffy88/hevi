"""Editkin podcast director gate (``qa.editkin_podcast_director_gate``).

The user draws a host face rectangle and a guest face
rectangle; tracking plus local speaking-activity
estimation plus local Whisper speech intervals decide
the active speaker, and the timeline is an active-
speaker two-up layout (host upper half, guest lower
half). Confidence is floored at 0.5 and capped at 0.98;
below the uncertainty threshold the shot stays a
two-shot. Visual activity is never presented as
voiceprint diarization: a plan that claims diarization
is refused.

Clean-room restatement of the director method measured
in the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``). This gate recomputes the
shot decision from declared activity samples and
speech intervals and cross-checks the declared
timeline; it tracks no face, runs no speech model, and
reads no media.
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

# The heuristic label, as named upstream: visual activity
# plus speech windows plus hysteresis. Diarization is
# never claimed.
HEURISTIC = "visual-activity+speech-window+hysteresis"

# Confidence floor and cap, as measured upstream; the
# hevi-chosen uncertainty threshold below which a shot
# must stay a two-shot.
CONFIDENCE_FLOOR = 0.5
CONFIDENCE_CAP = 0.98
UNCERTAIN_BELOW = 0.6

# Face rectangles are normalized; the smallest drawable
# side is 0.02 of the frame.
RECT_MIN_SIDE = 0.02

# A two-up shot splits the frame into halves.
VIEWPORT_HEIGHT = 0.5

MODES = frozenset({"host", "guest", "two_shot"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_face_rect(rect: Any, name: str) -> str | None:
    if not isinstance(rect, dict):
        return f"{name} must be an object"
    for key in ("x", "y", "width", "height"):
        value = rect.get(key)
        if not _is_number(value) or value < 0 or value > 1:
            return f"{name}.{key} must be in [0, 1]"
    if rect["width"] < RECT_MIN_SIDE or rect["height"] < RECT_MIN_SIDE:
        return f"{name} side must be at least {RECT_MIN_SIDE}"
    if rect["x"] + rect["width"] > 1 or rect["y"] + rect["height"] > 1:
        return f"{name} must stay inside the frame"
    return None


def _activity_in_window(samples: list[dict[str, Any]], start: float, end: float) -> float:
    total = 0.0
    for sample in samples:
        time = sample.get("time")
        activity = sample.get("activity")
        if _is_number(time) and _is_number(activity) and start <= time < end:
            total += float(activity)
    return total


def decide_shot(
    host_samples: list[dict[str, Any]],
    guest_samples: list[dict[str, Any]],
    intervals: list[dict[str, Any]],
    start: float,
    end: float,
) -> tuple[str, float]:
    """Decide one shot from activity and speech windows.

    Returns ``(mode, confidence)``. With no speech
    interval overlapping the window the shot stays a
    two-shot at the confidence floor. Otherwise the
    leader is the speaker with the higher summed
    activity inside the window; confidence is the
    activity difference over the total, floored at 0.5
    and capped at 0.98; below 0.6 the shot stays a
    two-shot.
    """
    overlaps = any(iv["start"] < end and start < iv["end"] for iv in intervals)
    if not overlaps:
        return "two_shot", CONFIDENCE_FLOOR
    host_total = _activity_in_window(host_samples, start, end)
    guest_total = _activity_in_window(guest_samples, start, end)
    total = host_total + guest_total
    if total <= 0:
        return "two_shot", CONFIDENCE_FLOOR
    leader = "host" if host_total >= guest_total else "guest"
    difference = abs(host_total - guest_total)
    confidence = max(CONFIDENCE_FLOOR, min(CONFIDENCE_CAP, difference / total))
    if confidence < UNCERTAIN_BELOW:
        return "two_shot", confidence
    return leader, confidence


def check_editkin_podcast_director(plan: Any) -> dict[str, Any]:
    """Validate a podcast director plan.

    Verdicts are ``pass`` / ``fail`` only. The plan fails
    when it is not an object, when either face rectangle
    is out of frame or too small, when the speech
    intervals are empty, unsorted, or overlapping, when
    an activity sample is out of range, when a track's
    valid percent disagrees with its lost ratio, when
    the plan claims diarization, when the shots do not
    tile the speech span contiguously, when a shot's
    viewport is not a 0.5-high half, or when any shot's
    mode disagrees with the recomputed decision.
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
    for name in ("host_rect", "guest_rect"):
        problem = check_face_rect(plan.get(name), name)
        if problem is not None:
            return fail("face_rect_invalid", problem)
    if plan.get("diarization_claimed") is True:
        return fail(
            "diarization_claimed",
            "visual activity must never be presented as voiceprint diarization",
        )
    if plan.get("heuristic") != HEURISTIC:
        return fail(
            "heuristic_mismatch",
            f"heuristic must be {HEURISTIC}",
        )
    intervals = plan.get("speech_intervals")
    if not isinstance(intervals, list) or not intervals:
        return fail(
            "speech_intervals_empty",
            "at least one local Whisper speech interval is required",
        )
    previous_end = None
    for interval in intervals:
        if not isinstance(interval, dict):
            return fail("interval_not_object", "every interval must be an object")
        start = interval.get("start")
        end = interval.get("end")
        if not _is_number(start) or not _is_number(end):
            return fail("interval_without_time", "every interval needs start and end")
        if start < 0 or end <= start:
            return fail("interval_invalid", "intervals need 0 <= start < end")
        if previous_end is not None and start < previous_end:
            return fail(
                "intervals_overlap",
                "speech intervals must be sorted and non-overlapping",
            )
        previous_end = end
    activity = plan.get("activity")
    if not isinstance(activity, dict):
        return fail("activity_missing", "activity must be an object")
    samples: dict[str, list[dict[str, Any]]] = {}
    for role in ("host", "guest"):
        role_samples = activity.get(role)
        if not isinstance(role_samples, list) or not role_samples:
            return fail(
                "activity_empty",
                f"activity samples for {role} must be a non-empty list",
            )
        previous_time = None
        for sample in role_samples:
            if not isinstance(sample, dict):
                return fail("sample_not_object", "every activity sample must be an object")
            time = sample.get("time")
            value = sample.get("activity")
            if not _is_number(time) or time < 0:
                return fail("sample_without_time", "every sample needs a time >= 0")
            if not _is_number(value) or value < 0 or value > 1:
                return fail(
                    "sample_activity_range",
                    "activity must be in [0, 1]",
                )
            if previous_time is not None and time < previous_time:
                return fail("samples_unsorted", "activity samples must be sorted by time")
            previous_time = time
        samples[role] = role_samples
    tracks = plan.get("tracks")
    if not isinstance(tracks, list) or len(tracks) != 2:
        return fail("tracks_missing", "tracks must list host and guest")
    for track in tracks:
        if not isinstance(track, dict) or track.get("role") not in {"host", "guest"}:
            return fail("track_role_unknown", "every track needs role host or guest")
        lost = track.get("lost_ratio")
        valid = track.get("valid_percent")
        if not _is_number(lost) or lost < 0 or lost > 1:
            return fail("track_lost_ratio_range", "lost_ratio must be in [0, 1]")
        if not isinstance(valid, int) or isinstance(valid, bool):
            return fail("track_valid_percent_missing", "valid_percent must be an integer")
        if valid != round((1 - lost) * 100):
            return fail(
                "track_valid_percent_mismatch",
                "valid_percent must equal round((1 - lost_ratio) * 100)",
            )
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        return fail("shots_empty", "at least one shot is required")
    span_start = intervals[0]["start"]
    span_end = intervals[-1]["end"]
    cursor = span_start
    for shot in shots:
        if not isinstance(shot, dict):
            return fail("shot_not_object", "every shot must be an object")
        start = shot.get("start")
        end = shot.get("end")
        mode = shot.get("mode")
        if not _is_number(start) or not _is_number(end) or end <= start:
            return fail("shot_without_time", "every shot needs start < end")
        if start != cursor:
            return fail(
                "shots_not_contiguous",
                "shots must tile the speech span contiguously",
            )
        cursor = end
        if mode not in MODES:
            return fail("shot_mode_unknown", "shot mode must be host, guest, or two_shot")
        viewport = shot.get("viewport")
        if not isinstance(viewport, dict):
            return fail("shot_viewport_missing", "every shot needs a viewport")
        if (
            viewport.get("x") != 0
            or viewport.get("width") != 1
            or viewport.get("height") != VIEWPORT_HEIGHT
            or viewport.get("y") not in (0, VIEWPORT_HEIGHT)
        ):
            return fail(
                "shot_viewport_not_two_up",
                "two-up shots split the frame into 0.5-high halves",
            )
        expected_mode, _confidence = decide_shot(
            samples["host"], samples["guest"], intervals, start, end
        )
        if mode != expected_mode:
            return fail(
                "shot_mode_mismatch",
                f"shot {start}-{end} must be {expected_mode}, not {mode}",
            )
        if mode in {"host", "guest"} and viewport.get("y") != (
            0 if mode == "host" else VIEWPORT_HEIGHT
        ):
            return fail(
                "shot_viewport_side_mismatch",
                "host takes the upper half, guest the lower half",
            )
    if cursor != span_end:
        return fail(
            "shots_do_not_cover_span",
            "shots must cover the whole speech span",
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
    report = check_editkin_podcast_director(params.get("plan"))
    report_path = out_dir / "editkin_podcast_director_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_editkin_podcast_director_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.editkin_podcast_director_gate",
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
                "editkin podcast director gate: user-drawn host "
                "and guest face rectangles, local speaking "
                "activity plus local Whisper intervals decide "
                "the active speaker, two-up timeline with "
                "0.5-high halves, low confidence stays two-shot, "
                "diarization is never claimed."
            ),
        )
    )
    return ["qa.editkin_podcast_director_gate"]


__all__ = [
    "CONFIDENCE_CAP",
    "CONFIDENCE_FLOOR",
    "HEURISTIC",
    "RECT_MIN_SIDE",
    "UNCERTAIN_BELOW",
    "VIEWPORT_HEIGHT",
    "check_editkin_podcast_director",
    "check_face_rect",
    "decide_shot",
    "register_editkin_podcast_director_gate_capabilities_once",
]
