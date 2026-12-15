"""Portrait sound-prose gate (``qa.portrait_sound_prose_gate``).

The sound section of a generation prompt is written as
prose with physical anchors, not as a tag list. Every sound
hangs on a physical contact or a named source: cloth
against a chair, a cup set down, rain on a window. Sounds
that share the moment with speech declare how they move
against the voice, rising or falling as the mouth opens,
instead of sitting at a flat level. A pause is never empty
air; something holds it, a breath, a room tone, a distant
street, and the holder is named. This complements the
audio-first board: that gate fixes when shots fall against
measured speech, this one fixes how the sound itself is
described. The voice route is preset, supplied recording,
or model-native; a cloned voice route is rejected outright.

Clean-room restatement of the sound-prose method measured
in the upstream read-only checkout (see
``REALISTIC_PORTRAIT_ATTRIBUTION.md``). This gate judges
the description plan. It synthesizes no audio, calls no
model, and spends nothing.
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

CUE_SOURCES = ("contact", "voice", "ambience")
GAIN_RELATIONS = ("rises_with_voice", "falls_with_voice", "steady")
VOICE_ROUTES = ("preset", "supplied_recording", "model_native")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_portrait_sound_prose(plan: Any) -> dict[str, Any]:
    """Validate a sound-prose plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "sound-prose plan must be an object")
    route = plan.get("voice_route")
    if route == "cloned":
        return fail(
            "cloned_voice_rejected",
            "a cloned voice route is never accepted here",
        )
    if route not in VOICE_ROUTES:
        return fail(
            "voice_route_unknown",
            "voice route is preset, supplied_recording, or model_native",
        )
    cues = plan.get("cues")
    if not isinstance(cues, list) or not cues:
        return fail("cues_missing", "the sound cues are declared")
    seen_ids: set[str] = set()
    previous_at = 0.0
    moving_against_voice = 0
    for cue in cues:
        if not isinstance(cue, dict):
            return fail("cue_not_object", "every cue is an object")
        cue_id = cue.get("id")
        if not _non_empty(cue_id):
            return fail("cue_id_missing", "every cue carries an id")
        if cue_id in seen_ids:
            return fail("cue_id_duplicate", "cue ids are unique")
        seen_ids.add(str(cue_id))
        source = cue.get("source")
        if source not in CUE_SOURCES:
            return fail("cue_source_unknown", "cue source is contact, voice, or ambience")
        if not _non_empty(cue.get("physical_anchor")):
            return fail(
                "cue_unanchored",
                "every sound hangs on a physical contact or a named source",
            )
        relation = cue.get("gain_relation")
        if relation not in GAIN_RELATIONS:
            return fail(
                "gain_relation_unknown",
                "gain relation is rises_with_voice, falls_with_voice, or steady",
            )
        if source != "voice" and relation != "steady":
            moving_against_voice += 1
        at = cue.get("at_sec")
        span = cue.get("duration_sec")
        if not _is_number(at) or at < 0 or not _is_number(span) or span <= 0:
            return fail("cue_time_invalid", "cue times are non-negative with positive span")
        if float(at) < previous_at:
            return fail("cues_unordered", "cues are listed in time order")
        previous_at = float(at)
    if moving_against_voice == 0:
        return fail(
            "sound_flat_against_voice",
            "at least one non-voice sound rises or falls against the voice instead of sitting flat",
        )
    pauses = plan.get("pauses", [])
    if not isinstance(pauses, list):
        return fail("pauses_not_list", "pauses are a list when present")
    for pause in pauses:
        if not isinstance(pause, dict):
            return fail("pause_not_object", "every pause is an object")
        at = pause.get("at_sec")
        span = pause.get("duration_sec")
        if not _is_number(at) or at < 0 or not _is_number(span) or span <= 0:
            return fail("pause_time_invalid", "pause times are non-negative with positive span")
        if not _non_empty(pause.get("held_by")):
            return fail(
                "pause_unheld",
                "a pause is never empty air; name what holds it",
            )
    return {
        "verdict": "pass",
        "issues": issues,
        "voice_route": route,
        "cue_count": len(cues),
        "pause_count": len(pauses),
        "moving_against_voice": moving_against_voice,
        "audio_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_portrait_sound_prose(params.get("plan"))
    report_path = out_dir / "portrait_sound_prose_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_portrait_sound_prose_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.portrait_sound_prose_gate",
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
                "portrait sound-prose gate: every cue anchored to a "
                "physical contact or named source, non-voice sound "
                "rising or falling against the voice, pauses held "
                "by a named sound, preset or supplied or "
                "model-native voice only with cloned rejected."
            ),
        )
    )
    return ["qa.portrait_sound_prose_gate"]


__all__ = [
    "CUE_SOURCES",
    "GAIN_RELATIONS",
    "VOICE_ROUTES",
    "check_portrait_sound_prose",
    "register_portrait_sound_prose_gate_capabilities_once",
]
