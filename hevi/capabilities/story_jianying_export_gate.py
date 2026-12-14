"""Story Jianying export gate (``qa.story_jianying_export_gate``).

Readiness discipline for handing a narrated stills piece to a
human editor as an editable Jianying Pro draft. hevi already
carries a plan-only draft plan, a contract adapter, and a
native studio export path; this gate judges whether a given
export plan is fit to run through any of them. The canvas is
vertical 1080x1920 at 30 fps unless a different canvas is
declared with a reason. Every still carries a slow push or
pull whose amplitude grows with clip length and caps at
twelve percent, so a long hold never drifts into a zoom the
viewer notices as a zoom. Cut points may carry a punch zoom:
the outgoing clip ends near 1.28x and the incoming clip opens
near 1.50x, which masks the editor transition flash; a punch
outside a sane band is refused rather than tuned by eye.
Assets must travel inside the draft package (self-contained),
subtitles and narration ride editable tracks, and the
semantic alignment check between picture and narration must
have passed before export, not after. Real-person imagery
needs a passed portrait authorization, and a cloned voice
route is refused outright: narration is a preset voice or a
supplied recording, never a cloned one. The optional draft
library, when named, must be pinned and isolated; this gate
installs nothing and writes no draft file.

Clean-room restatement of the export method measured in the
upstream read-only checkout (see
``STORY_STUDIO_ATTRIBUTION.md``). This gate judges the shape
and the discipline of an export plan. It renders no video,
calls no model, and spends nothing.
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

CANVAS = (1080, 1920)
FPS = 30
MAX_PUSH_AMPLITUDE = 0.12
PUNCH_OUT = 1.28
PUNCH_IN = 1.50
PUNCH_TOLERANCE = 0.10
MOVES = frozenset({"push", "pull", "hold"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_story_jianying_export(plan: Any) -> dict[str, Any]:
    """Validate a Jianying export plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "export plan must be an object")
    canvas = plan.get("canvas")
    if canvas != list(CANVAS) and not _non_empty(plan.get("canvas_reason")):
        return fail(
            "canvas_undeclared",
            "canvas must be 1080x1920 or carry a declared reason",
        )
    if plan.get("fps") != FPS and not _non_empty(plan.get("fps_reason")):
        return fail("fps_undeclared", "fps must be 30 or carry a declared reason")
    if plan.get("self_contained_assets") is not True:
        return fail(
            "assets_not_self_contained",
            "draft package must carry its own assets, no external paths",
        )
    if plan.get("editable_subtitle_track") is not True:
        return fail(
            "subtitles_not_editable",
            "subtitles must ride an editable track, not baked in",
        )
    if plan.get("editable_audio_track") is not True:
        return fail(
            "audio_not_editable",
            "narration must ride an editable track, not baked in",
        )
    if plan.get("semantic_alignment_passed") is not True:
        return fail(
            "alignment_not_passed",
            "picture-to-narration semantic alignment must pass before export",
        )
    voice = plan.get("voice_route")
    if voice not in ("preset", "supplied_recording"):
        return fail(
            "voice_route_refused",
            "narration must be a preset voice or a supplied recording; "
            "cloned voice routes are refused",
        )
    if plan.get("real_person_imagery") is True and (
        plan.get("portrait_authorization_passed") is not True
    ):
        return fail(
            "portrait_not_authorized",
            "real-person imagery needs a passed portrait authorization",
        )
    library = plan.get("draft_library")
    if library is not None:
        if not isinstance(library, dict):
            return fail("library_not_object", "draft_library must be an object")
        if not _non_empty(library.get("name")) or not _non_empty(library.get("pin")):
            return fail(
                "library_unpinned",
                "the optional draft library must be named and version-pinned",
            )
        if library.get("isolated") is not True:
            return fail(
                "library_not_isolated",
                "the optional draft library stays on an isolated path",
            )
    clips = plan.get("clips")
    if not isinstance(clips, list) or not clips:
        return fail("clips_missing", "at least one clip is required")
    seen: set[str] = set()
    prev_end: float | None = None
    for index, clip in enumerate(clips):
        if not isinstance(clip, dict):
            return fail("clip_not_object", "every clip must be an object")
        clip_id = clip.get("id")
        if not _non_empty(clip_id):
            return fail("clip_id_missing", "every clip needs an id")
        if clip_id in seen:
            return fail("clip_id_duplicate", "clip ids must be unique")
        seen.add(clip_id)
        start, end = clip.get("start_sec"), clip.get("end_sec")
        if not _num(start) or not _num(end) or end <= start:
            return fail("clip_span_invalid", "clip needs end_sec after start_sec")
        if index == 0 and abs(start) > 0.05:
            return fail("first_clip_not_at_zero", "the first clip starts at 0")
        if prev_end is not None and abs(start - prev_end) > 0.05:
            return fail(
                "clips_not_contiguous",
                "clips must be contiguous with no gap or overlap",
            )
        prev_end = float(end)
        move = clip.get("move")
        if move not in MOVES:
            return fail("move_unknown", "move must be push, pull, or hold")
        amplitude = clip.get("amplitude")
        if not _num(amplitude) or amplitude < 0:
            return fail("amplitude_invalid", "amplitude must be a non-negative number")
        if amplitude > MAX_PUSH_AMPLITUDE + 1e-9:
            return fail(
                "amplitude_too_large",
                "slow push/pull amplitude caps at twelve percent",
            )
        if move == "hold" and amplitude > 1e-9:
            return fail("hold_with_amplitude", "a hold carries no amplitude")
        punch_out = clip.get("punch_out_scale")
        if punch_out is not None:
            if index == len(clips) - 1:
                return fail(
                    "punch_out_on_last",
                    "the last clip has no cut out to punch",
                )
            if not _num(punch_out) or abs(punch_out - PUNCH_OUT) > PUNCH_TOLERANCE:
                return fail(
                    "punch_out_out_of_band",
                    "outgoing punch zoom sits near 1.28x",
                )
        punch_in = clip.get("punch_in_scale")
        if punch_in is not None:
            if index == 0:
                return fail(
                    "punch_in_on_first",
                    "the first clip opens the piece, it does not cut in",
                )
            if not _num(punch_in) or abs(punch_in - PUNCH_IN) > PUNCH_TOLERANCE:
                return fail(
                    "punch_in_out_of_band",
                    "incoming punch zoom sits near 1.50x",
                )
    return {
        "verdict": "pass",
        "issues": issues,
        "clip_count": len(clips),
        "duration_sec": prev_end,
        "draft_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_story_jianying_export(params.get("plan"))
    report_path = out_dir / "story_jianying_export_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_story_jianying_export_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.story_jianying_export_gate",
            kind="line",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"plan": {"type": "object"}},
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "story jianying export gate: vertical canvas and fps, "
                "slow push/pull amplitude cap, punch zoom band at cuts, "
                "self-contained assets, editable subtitle and audio "
                "tracks, semantic alignment passed, preset or supplied "
                "voice only, portrait authorization, pinned isolated "
                "draft library."
            ),
        )
    )
    return ["qa.story_jianying_export_gate"]


__all__ = [
    "CANVAS",
    "FPS",
    "MAX_PUSH_AMPLITUDE",
    "MOVES",
    "PUNCH_IN",
    "PUNCH_OUT",
    "check_story_jianying_export",
    "register_story_jianying_export_gate_capabilities_once",
]
