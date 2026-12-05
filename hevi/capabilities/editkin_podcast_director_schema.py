"""Editkin podcast director schema (``video.editkin_podcast_director_schema``).

Fake-level contract for one podcast director plan: the
user-drawn host and guest face rectangles (normalized,
inside the frame), the local Whisper speech intervals,
per-speaker speaking-activity samples, host/guest
tracks with valid percents, and the active-speaker
two-up shot timeline (0.5-high halves, host upper,
guest lower). The plan must not claim diarization. The
contract certifies the shape of the plan only: it does
not decide any shot and it tracks no face. Every
compiled contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement of the director method found in
the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.editkin_podcast_director_gate import (
    HEURISTIC,
    MODES,
    VIEWPORT_HEIGHT,
    check_face_rect,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def compile_editkin_podcast_director(plan: Any) -> dict[str, Any]:
    """Compile one podcast director plan contract.

    ``plan`` carries ``host_rect`` and ``guest_rect``
    (normalized, inside the frame), ``heuristic`` of
    visual-activity+speech-window+hysteresis,
    ``diarization_claimed`` false, non-empty sorted
    ``speech_intervals``, per-speaker ``activity``
    samples in [0, 1], two ``tracks`` with matching
    valid percents, and ``shots`` tiling the speech span
    with 0.5-high viewports. Raises
    :class:`CapabilityError` on any shape violation. The
    returned contract records that nothing was executed
    here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("editkin podcast director plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    for name in ("host_rect", "guest_rect"):
        problem = check_face_rect(plan.get(name), name)
        if problem is not None:
            raise CapabilityError(problem)
    if plan.get("diarization_claimed") is True:
        raise CapabilityError("visual activity must never be presented as voiceprint diarization")
    if plan.get("heuristic") != HEURISTIC:
        raise CapabilityError(f"heuristic must be {HEURISTIC}")
    intervals = plan.get("speech_intervals")
    if not isinstance(intervals, list) or not intervals:
        raise CapabilityError("at least one speech interval is required")
    previous_end = None
    for interval in intervals:
        if not isinstance(interval, dict):
            raise CapabilityError("every interval must be an object")
        start = interval.get("start")
        end = interval.get("end")
        if not _is_number(start) or not _is_number(end):
            raise CapabilityError("every interval needs start and end")
        if start < 0 or end <= start:
            raise CapabilityError("intervals need 0 <= start < end")
        if previous_end is not None and start < previous_end:
            raise CapabilityError("speech intervals must be sorted and non-overlapping")
        previous_end = end
    activity = plan.get("activity")
    if not isinstance(activity, dict):
        raise CapabilityError("activity must be an object")
    for role in ("host", "guest"):
        role_samples = activity.get(role)
        if not isinstance(role_samples, list) or not role_samples:
            raise CapabilityError(f"activity samples for {role} must be a non-empty list")
        for sample in role_samples:
            if not isinstance(sample, dict):
                raise CapabilityError("every activity sample must be an object")
            if not _is_number(sample.get("time")) or sample["time"] < 0:
                raise CapabilityError("every sample needs a time >= 0")
            value = sample.get("activity")
            if not _is_number(value) or value < 0 or value > 1:
                raise CapabilityError("activity must be in [0, 1]")
    tracks = plan.get("tracks")
    if not isinstance(tracks, list) or len(tracks) != 2:
        raise CapabilityError("tracks must list host and guest")
    for track in tracks:
        if not isinstance(track, dict) or track.get("role") not in {"host", "guest"}:
            raise CapabilityError("every track needs role host or guest")
        lost = track.get("lost_ratio")
        valid = track.get("valid_percent")
        if not _is_number(lost) or lost < 0 or lost > 1:
            raise CapabilityError("lost_ratio must be in [0, 1]")
        if not isinstance(valid, int) or isinstance(valid, bool):
            raise CapabilityError("valid_percent must be an integer")
        if valid != round((1 - lost) * 100):
            raise CapabilityError("valid_percent must equal round((1 - lost_ratio) * 100)")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        raise CapabilityError("at least one shot is required")
    cursor = intervals[0]["start"]
    for shot in shots:
        if not isinstance(shot, dict):
            raise CapabilityError("every shot must be an object")
        start = shot.get("start")
        end = shot.get("end")
        if not _is_number(start) or not _is_number(end) or end <= start:
            raise CapabilityError("every shot needs start < end")
        if start != cursor:
            raise CapabilityError("shots must tile the speech span contiguously")
        cursor = end
        if shot.get("mode") not in MODES:
            raise CapabilityError("shot mode must be host, guest, or two_shot")
        viewport = shot.get("viewport")
        if not isinstance(viewport, dict):
            raise CapabilityError("every shot needs a viewport")
        if (
            viewport.get("x") != 0
            or viewport.get("width") != 1
            or viewport.get("height") != VIEWPORT_HEIGHT
            or viewport.get("y") not in (0, VIEWPORT_HEIGHT)
        ):
            raise CapabilityError("two-up shots split the frame into 0.5-high halves")
    if cursor != intervals[-1]["end"]:
        raise CapabilityError("shots must cover the whole speech span")
    return {
        "contract": "editkin-podcast-director",
        "shot_count": len(shots),
        "interval_count": len(intervals),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_editkin_podcast_director(params.get("plan"))
    contract_path = out_dir / "editkin_podcast_director_contract.json"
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


def register_editkin_podcast_director_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.editkin_podcast_director_schema",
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
                "editkin podcast director schema: contract-only "
                "shape of a two-speaker director plan with face "
                "rectangles, speech intervals, activity samples, "
                "and a two-up shot timeline; executed_here false."
            ),
        )
    )
    return ["video.editkin_podcast_director_schema"]


__all__ = [
    "compile_editkin_podcast_director",
    "register_editkin_podcast_director_schema_capabilities_once",
]
