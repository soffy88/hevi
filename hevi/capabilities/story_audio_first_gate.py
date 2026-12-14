"""Story audio-first gate (``qa.story_audio_first_gate``).

For narrated pieces the recording leads and the picture
follows. The board is cut from the real narration timeline:
subtitle cues carry measured start and end times (never
times guessed from character counts), shots land near eight
seconds each, the first shot covers frame zero so the piece
never opens on a blank, and every shot names a visual anchor
that is a verbatim phrase from the narration spoken inside
that shot. Before export, a semantic alignment pass ties
each shot to the person or event the narration is talking
about in that span; a shot whose anchor does not appear in
its own span, or whose declared subject is absent from the
span, fails here instead of in front of a viewer. Cut points
must fall on cue boundaries, not inside a spoken word.

Clean-room restatement of the audio-first method measured
in the upstream read-only checkout (see
``STORY_STUDIO_ATTRIBUTION.md``). This gate judges the shape
and the discipline of a board. It transcribes nothing, calls
no model, and spends nothing.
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

TARGET_SHOT_SEC = 8.0
MIN_SHOT_SEC = 3.0
MAX_SHOT_SEC = 16.0
BOUNDARY_TOLERANCE_SEC = 0.05


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_story_audio_first(board: Any) -> dict[str, Any]:
    """Validate an audio-first board. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(board, dict):
        return fail("board_not_object", "board must be an object")
    if board.get("timing_source") != "measured_cues":
        return fail(
            "timing_not_measured",
            "cue times must be measured from the recording, never guessed from character counts",
        )
    cues = board.get("cues")
    if not isinstance(cues, list) or not cues:
        return fail("cues_missing", "at least one narration cue is required")
    cue_bounds: list[float] = []
    prev_cue_end: float | None = None
    for cue in cues:
        if not isinstance(cue, dict):
            return fail("cue_not_object", "every cue must be an object")
        start, end = cue.get("start_sec"), cue.get("end_sec")
        if not _num(start) or not _num(end) or end <= start:
            return fail("cue_span_invalid", "cue needs end_sec after start_sec")
        if not _non_empty(cue.get("text")):
            return fail("cue_text_missing", "every cue carries its spoken text")
        if prev_cue_end is not None and start < prev_cue_end - BOUNDARY_TOLERANCE_SEC:
            return fail("cues_overlap", "cues must not overlap")
        prev_cue_end = float(end)
        cue_bounds.extend([float(start), float(end)])
    narration_end = prev_cue_end or 0.0
    shots = board.get("shots")
    if not isinstance(shots, list) or not shots:
        return fail("shots_missing", "at least one shot is required")
    seen: set[str] = set()
    prev_end: float | None = None
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            return fail("shot_not_object", "every shot must be an object")
        shot_id = shot.get("id")
        if not _non_empty(shot_id):
            return fail("shot_id_missing", "every shot needs an id")
        if shot_id in seen:
            return fail("shot_id_duplicate", "shot ids must be unique")
        seen.add(shot_id)
        start, end = shot.get("start_sec"), shot.get("end_sec")
        if not _num(start) or not _num(end) or end <= start:
            return fail("shot_span_invalid", "shot needs end_sec after start_sec")
        if index == 0 and abs(start) > BOUNDARY_TOLERANCE_SEC:
            return fail(
                "first_shot_not_at_zero",
                "the first shot covers frame zero; the piece never opens blank",
            )
        if prev_end is not None and abs(start - prev_end) > BOUNDARY_TOLERANCE_SEC:
            return fail(
                "shots_not_contiguous",
                "shots must be contiguous with no gap or overlap",
            )
        prev_end = float(end)
        span = float(end) - float(start)
        if span < MIN_SHOT_SEC or span > MAX_SHOT_SEC:
            return fail(
                "shot_length_out_of_band",
                "shots land near eight seconds; three to sixteen is the band",
            )
        for boundary in (float(start), float(end)):
            if boundary <= BOUNDARY_TOLERANCE_SEC:
                continue
            if abs(boundary - narration_end) <= BOUNDARY_TOLERANCE_SEC:
                continue
            if not any(abs(boundary - b) <= BOUNDARY_TOLERANCE_SEC for b in cue_bounds):
                return fail(
                    "cut_inside_speech",
                    "cut points fall on cue boundaries, not inside a spoken word",
                )
        anchor = shot.get("visual_anchor")
        if not _non_empty(anchor):
            return fail(
                "anchor_missing",
                "every shot names a visual anchor from its own narration",
            )
        span_text = "".join(
            str(cue.get("text", ""))
            for cue in cues
            if _num(cue.get("start_sec"))
            and _num(cue.get("end_sec"))
            and float(cue["end_sec"]) > float(start)
            and float(cue["start_sec"]) < float(end)
        )
        if str(anchor).strip() not in span_text:
            return fail(
                "anchor_not_in_span",
                "the visual anchor must appear verbatim in the narration spoken inside this shot",
            )
        subject = shot.get("subject")
        if not _non_empty(subject):
            return fail(
                "subject_missing",
                "every shot declares the person or event it shows",
            )
        if str(subject).strip() not in span_text:
            return fail(
                "subject_not_in_span",
                "semantic alignment: the declared subject must be what "
                "the narration talks about in this span",
            )
    if prev_end is None or abs(prev_end - narration_end) > BOUNDARY_TOLERANCE_SEC:
        return fail(
            "board_does_not_cover_narration",
            "the board covers the narration end to end",
        )
    return {
        "verdict": "pass",
        "issues": issues,
        "shot_count": len(shots),
        "cue_count": len(cues),
        "duration_sec": narration_end,
        "mean_shot_sec": round(narration_end / len(shots), 3),
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_story_audio_first(params.get("board"))
    report_path = out_dir / "story_audio_first_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_story_audio_first_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.story_audio_first_gate",
            kind="line",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"board": {"type": "object"}},
                "required": ["board"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "story audio-first gate: measured cue timing only, "
                "shots near eight seconds cut on cue boundaries, first "
                "shot at frame zero, verbatim visual anchor per shot, "
                "declared subject present in its narration span, board "
                "covers the narration end to end."
            ),
        )
    )
    return ["qa.story_audio_first_gate"]


__all__ = [
    "MAX_SHOT_SEC",
    "MIN_SHOT_SEC",
    "TARGET_SHOT_SEC",
    "check_story_audio_first",
    "register_story_audio_first_gate_capabilities_once",
]
