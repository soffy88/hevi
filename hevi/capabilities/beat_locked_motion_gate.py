"""Beat-locked motion gate (``qa.beat_locked_motion_gate``).

Music comes first and contact lands on the beat. A beat
time from the music analysis (``audio.music_analyze``)
becomes a frame number by rounding exactly once, so
rounding error never compounds across a film. Motion
between keyframes follows a monotone path that never
overshoots its endpoints and carries its speed through
a seam instead of stopping and restarting. A flight
that ends in a bounce makes contact before the segment
ends, at a fixed fraction of the flight, leaving the
rest for the bounce itself.

The three pure functions below are a clean-room
restatement of that motion mathematics in hevi's own
terms (see ``ASTRA_ANIMATION_ATTRIBUTION.md``); no
upstream source was copied. The gate judges a plan
declaration against the same mathematics: declared
contact frames must equal the single-rounded beat
frames, seam speeds must match, sampled paths must not
overshoot, and the bounce contact fraction must hold.
It renders nothing and spends nothing.
"""

from __future__ import annotations

import json
import math
from itertools import pairwise
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

EVENT_KINDS = frozenset({"contact", "accent"})
# A bounce flight touches down at four fifths of the
# flight; the remaining fifth is the bounce. A flight
# without a bounce lands at the very end.
BOUNCE_CONTACT_FRACTION = 0.8
LANDING_CONTACT_FRACTION = 1.0
CONTACT_FRACTION_TOLERANCE = 0.01
BEAT_TIME_TOLERANCE_S = 0.001
MIN_SEAM_SPEED_RATIO = 0.9
MAX_SEAM_SPEED_RATIO = 1.1


def beat_frame(beat_time_s: float, fps: float) -> int:
    """Frame number for a beat time, rounded exactly once.

    The beat time stays in seconds until this single
    conversion; callers never round an intermediate
    value, so drift cannot accumulate beat over beat.
    """
    return math.floor(beat_time_s * fps + 0.5)


def sample_path(keyframes: list[tuple[float, float]], at_s: float) -> tuple[float, float]:
    """Sample a monotone keyframed path and its speed.

    ``keyframes`` are (time_s, value) pairs in strictly
    increasing time. Between two keyframes the value
    follows a smoothstep blend, which is monotone
    inside the segment and never overshoots either
    endpoint. The returned speed is the analytic
    derivative, so a path can carry its speed through
    a seam where two segments join. Outside the
    keyframed span the value clamps to the nearest
    endpoint with zero speed.
    """
    if not keyframes:
        raise ValueError("at least one keyframe is required")
    if at_s <= keyframes[0][0]:
        return keyframes[0][1], 0.0
    if at_s >= keyframes[-1][0]:
        return keyframes[-1][1], 0.0
    for (t0, v0), (t1, v1) in pairwise(keyframes):
        if t0 <= at_s <= t1:
            span = t1 - t0
            u = (at_s - t0) / span
            blend = u * u * (3.0 - 2.0 * u)
            slope = 6.0 * u * (1.0 - u) / span
            return v0 + (v1 - v0) * blend, (v1 - v0) * slope
    raise ValueError("keyframes must be in strictly increasing time")


def contact_fraction(bounce: bool) -> float:
    """Fraction of a flight at which contact happens."""
    return BOUNCE_CONTACT_FRACTION if bounce else LANDING_CONTACT_FRACTION


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_beat_locked_motion(plan: Any) -> dict[str, Any]:
    """Validate one beat-locked motion plan.

    Verdicts are ``pass`` / ``fail`` only. The plan
    fails when it is not an object, when fps or the
    music beat times are missing, when an event names
    a time that is not a music beat, when a declared
    contact frame differs from the single-rounded beat
    frame, when a seam changes speed beyond tolerance,
    when a declared path sample overshoots its segment
    endpoints or disagrees with the monotone sampler,
    or when a flight declares the wrong contact
    fraction for its bounce.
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
    fps = plan.get("fps")
    if not _is_number(fps) or fps <= 0:
        return fail("fps_missing", "the plan needs a positive fps")
    beats = plan.get("music_beats_s")
    if (
        not isinstance(beats, list)
        or not beats
        or not all(_is_number(item) and item >= 0 for item in beats)
    ):
        return fail(
            "music_beats_missing",
            "music beat times from the music analysis must be declared; music comes first",
        )
    if any(later <= earlier for earlier, later in pairwise(beats)):
        return fail("music_beats_unordered", "music beat times strictly increase")
    events = plan.get("events")
    if not isinstance(events, list) or not events:
        return fail("events_missing", "at least one beat-locked event is declared")
    event_ids: set[str] = set()
    for event in events:
        if not isinstance(event, dict) or not _non_empty_str(event.get("event_id")):
            return fail("event_not_object", "every event needs an event_id")
        if event["event_id"] in event_ids:
            return fail(
                "event_duplicated",
                f"event {event['event_id']} is declared more than once",
            )
        event_ids.add(event["event_id"])
        if event.get("kind") not in EVENT_KINDS:
            return fail("event_kind_unknown", "event kind is contact or accent")
        beat_time = event.get("beat_time_s")
        if not _is_number(beat_time):
            return fail("event_beat_time_missing", "every event names its beat time")
        if not any(abs(beat_time - beat) <= BEAT_TIME_TOLERANCE_S for beat in beats):
            return fail(
                "event_off_beat",
                "contact lands on the beat: the event time must be a declared music beat",
            )
        frame = event.get("frame")
        if not isinstance(frame, int) or isinstance(frame, bool):
            return fail("event_frame_missing", "every event declares its frame")
        expected = beat_frame(beat_time, fps)
        if frame != expected:
            return fail(
                "event_frame_drifted",
                f"frame {frame} is not the single-rounded beat frame "
                f"{expected}; rounding happens exactly once",
            )
    seams = plan.get("seams") or []
    if not isinstance(seams, list):
        return fail("seams_not_list", "seams must be a list")
    for seam in seams:
        if not isinstance(seam, dict) or not _non_empty_str(seam.get("seam_id")):
            return fail("seam_not_object", "every seam needs a seam_id")
        speed_in = seam.get("speed_in")
        speed_out = seam.get("speed_out")
        if not _is_number(speed_in) or not _is_number(speed_out):
            return fail(
                "seam_speed_missing",
                "a seam declares the speed it carries in and out",
            )
        if speed_in == 0 and speed_out == 0:
            continue
        if speed_in == 0 or speed_out == 0:
            return fail(
                "seam_speed_breaks",
                "speed carries through the seam; it does not stop and restart",
            )
        ratio = speed_out / speed_in
        if ratio < MIN_SEAM_SPEED_RATIO or ratio > MAX_SEAM_SPEED_RATIO:
            return fail(
                "seam_speed_mismatch",
                "seam speed stays within ten percent across the join",
            )
    path = plan.get("path")
    if path is not None:
        if not isinstance(path, dict):
            return fail("path_not_object", "the motion path must be an object")
        keyframes_raw = path.get("keyframes")
        if (
            not isinstance(keyframes_raw, list)
            or len(keyframes_raw) < 2
            or not all(
                isinstance(item, list) and len(item) == 2 and all(_is_number(part) for part in item)
                for item in keyframes_raw
            )
        ):
            return fail(
                "path_keyframes_invalid",
                "a path declares at least two [time_s, value] keyframes",
            )
        keyframes = [(float(item[0]), float(item[1])) for item in keyframes_raw]
        if any(later[0] <= earlier[0] for earlier, later in pairwise(keyframes)):
            return fail(
                "path_keyframes_unordered",
                "path keyframe times strictly increase",
            )
        samples = path.get("samples") or []
        if not isinstance(samples, list):
            return fail("path_samples_not_list", "path samples must be a list")
        for sample in samples:
            if not isinstance(sample, dict):
                return fail("path_sample_not_object", "every sample is an object")
            at_s = sample.get("at_s")
            value = sample.get("value")
            if not _is_number(at_s) or not _is_number(value):
                return fail(
                    "path_sample_invalid",
                    "every sample declares at_s and value",
                )
            expected_value, _speed = sample_path(keyframes, float(at_s))
            low = min(item[1] for item in keyframes)
            high = max(item[1] for item in keyframes)
            if value < low - 1e-9 or value > high + 1e-9:
                return fail(
                    "path_sample_overshoots",
                    "the monotone path never overshoots its endpoints",
                )
            if abs(value - expected_value) > 1e-6:
                return fail(
                    "path_sample_disagrees",
                    "declared samples agree with the monotone sampler",
                )
    flight = plan.get("flight")
    if flight is not None:
        if not isinstance(flight, dict):
            return fail("flight_not_object", "the flight record must be an object")
        bounce = flight.get("bounce")
        if not isinstance(bounce, bool):
            return fail("flight_bounce_missing", "a flight declares its bounce")
        fraction = flight.get("contact_fraction")
        if not _is_number(fraction):
            return fail(
                "flight_contact_fraction_missing",
                "a flight declares where contact happens",
            )
        if abs(fraction - contact_fraction(bounce)) > CONTACT_FRACTION_TOLERANCE:
            return fail(
                "flight_contact_fraction_wrong",
                "a bounce flight makes contact at four fifths of the "
                "flight; a plain landing at the end",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_beat_locked_motion(params.get("plan"))
    report_path = out_dir / "beat_locked_motion_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_beat_locked_motion_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.beat_locked_motion_gate",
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
                "Beat-locked motion gate: music beat times first, "
                "contact frames rounded exactly once from the beat, "
                "seam speed carried through within ten percent, "
                "monotone path samples that never overshoot, and "
                "bounce contact at four fifths of the flight."
            ),
        )
    )
    return ["qa.beat_locked_motion_gate"]


__all__ = [
    "BEAT_TIME_TOLERANCE_S",
    "BOUNCE_CONTACT_FRACTION",
    "CONTACT_FRACTION_TOLERANCE",
    "EVENT_KINDS",
    "LANDING_CONTACT_FRACTION",
    "MAX_SEAM_SPEED_RATIO",
    "MIN_SEAM_SPEED_RATIO",
    "beat_frame",
    "check_beat_locked_motion",
    "contact_fraction",
    "register_beat_locked_motion_gate_capabilities_once",
    "sample_path",
]
