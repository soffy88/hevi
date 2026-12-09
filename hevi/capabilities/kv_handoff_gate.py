"""KV-to-video handoff gate (``qa.kv_handoff_gate``).

A handoff turns one approved Key Visual into a producible
video plan. The KV is read as a world to interpret, never
as a poster to animate literally: the plan must carry the
eight mandatory decomposition fields (character roster,
identity markers, relationship graph, scene geography,
hero objects and information carriers, message hierarchy,
action opportunities, coverage strategy), and every
coverage choice must name its purpose (relationship,
clarity, emotion, scale, cause, or payoff). Beats are
3-7 second causal units, contiguous from zero, each one a
decision, a piece of information, or an emotion -- never
a camera move alone -- with stimulus, reaction, and next
action spelled out. The KV is not frame one unless the
user explicitly asked for that. Generated UI, CTA, and
brand text are post-production assets, never model output.
Claims must be verified, and no fabricated testimonial or
reward event may stand as evidence. When the KV shows a
real, identifiable person, character extraction and reuse
require a passed portrait authorization under hevi's own
``qa.portrait_consent_gate``: the upstream skill sets no
such gate, so this gate supplies it.

Clean-room restatement of the handoff method measured in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``). This gate judges
the shape and the handoff rules of a plan declaration
only; it calls no model, spends nothing, and generates no
video.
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

# The eight mandatory decomposition fields. Every KV plan
# carries all eight; none may be left blank.
DECOMPOSITION_FIELDS: tuple[str, ...] = (
    "character_roster",
    "identity_markers",
    "relationship_graph",
    "scene_geography",
    "hero_objects",
    "message_hierarchy",
    "action_opportunities",
    "coverage_strategy",
)

# Shot sizes the coverage strategy may choose from.
SHOT_TYPES = frozenset(
    {
        "wide",
        "two_shot",
        "over_shoulder",
        "medium_close_up",
        "close_up",
        "insert",
        "reveal",
    }
)

# Every coverage choice answers one of these purposes.
COVERAGE_PURPOSES = frozenset({"relationship", "clarity", "emotion", "scale", "cause", "payoff"})

# Beats are causal units of 3-7 seconds.
BEAT_MIN_S = 3
BEAT_MAX_S = 7

# The hevi portrait gate a real-person KV must pass.
PORTRAIT_GATE = "qa.portrait_consent_gate"


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def check_kv_handoff(handoff: Any) -> dict[str, Any]:
    """Validate a KV-to-video production handoff.

    Verdicts are ``pass`` / ``fail`` only. The handoff
    fails when it is not an object, when the KV is not an
    approved KV, when any of the eight decomposition
    fields is missing or empty, when a coverage choice
    names an unknown shot or no purpose, when beats are
    missing, out of the 3-7 second band, non-contiguous,
    or do not sum to the declared duration, when a beat
    lacks stimulus, reaction, or next action, when a beat
    shows a front-facing reaction and the phone it faces
    at once, when dialogue names no speaker, when the KV
    is treated as frame one without an explicit request,
    when a real-person KV lacks a passed portrait
    authorization, when UI/CTA text is left to the model,
    when generated text is not whitelisted, when a claim
    is unverified, when a fabricated testimonial stands,
    or when no final frame is described.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(handoff, dict):
        return fail("handoff_not_object", "handoff must be a JSON object")
    kv = handoff.get("kv")
    if not isinstance(kv, dict) or not _non_empty(kv.get("kv_id")):
        return fail("kv_missing", "kv must carry a non-empty kv_id")
    if kv.get("approved") is not True:
        return fail(
            "kv_not_approved",
            "the handoff starts from an approved Key Visual; "
            "an unapproved KV cannot enter production",
        )
    decomposition = handoff.get("decomposition")
    if not isinstance(decomposition, dict):
        return fail("decomposition_missing", "decomposition must be an object")
    for field in DECOMPOSITION_FIELDS:
        if not _non_empty(decomposition.get(field)):
            return fail(
                "decomposition_field_empty",
                f"decomposition field {field} is mandatory and must not be empty",
            )
    coverage = decomposition.get("coverage_strategy")
    if not isinstance(coverage, list) or not coverage:
        return fail(
            "coverage_missing",
            "coverage_strategy must be a non-empty list",
        )
    for choice in coverage:
        if not isinstance(choice, dict):
            return fail("coverage_choice_not_object", "every coverage choice must be an object")
        if choice.get("shot") not in SHOT_TYPES:
            return fail(
                "coverage_shot_unknown",
                f"coverage shot must be one of {sorted(SHOT_TYPES)}",
            )
        if choice.get("purpose") not in COVERAGE_PURPOSES:
            return fail(
                "coverage_without_purpose",
                "every coverage choice must name its purpose: relationship, "
                "clarity, emotion, scale, cause, or payoff",
            )
    duration = handoff.get("duration_s")
    if not _is_number(duration) or duration <= 0:
        return fail("duration_missing", "duration_s must be a positive number")
    beats = handoff.get("beats")
    if not isinstance(beats, list) or not beats:
        return fail("beats_missing", "beats must be a non-empty list")
    cursor = 0.0
    for index, beat in enumerate(beats):
        if not isinstance(beat, dict):
            return fail("beat_not_object", f"beat {index} must be an object")
        start = beat.get("start_s")
        end = beat.get("end_s")
        if not _is_number(start) or not _is_number(end) or end <= start:
            return fail(
                "beat_time_invalid",
                f"beat {index} needs start_s < end_s as numbers",
            )
        if start != cursor:
            return fail(
                "beats_not_contiguous",
                f"beat {index} starts at {start}, expected {cursor}: "
                "beats must be contiguous from zero",
            )
        length = end - start
        if length < BEAT_MIN_S or length > BEAT_MAX_S:
            return fail(
                "beat_length_out_of_band",
                f"beat {index} is {length}s; beats are causal units of 3-7 seconds",
            )
        cursor = end
        if beat.get("shot_size") not in SHOT_TYPES:
            return fail(
                "beat_shot_unknown",
                f"beat {index} shot_size must be one of {sorted(SHOT_TYPES)}",
            )
        for field in ("stimulus", "reaction", "next_action"):
            if not _non_empty(beat.get(field)):
                return fail(
                    "beat_causal_chain_incomplete",
                    f"beat {index} needs stimulus, reaction, and next_action",
                )
        if beat.get("reaction_front_facing") is True and beat.get("phone_facing_subject") is True:
            return fail(
                "impossible_geometry",
                f"beat {index} shows a front-facing reaction and the phone "
                "it faces at once; split into a clean single and a "
                "separate insert",
            )
        if _non_empty(beat.get("dialogue")) and not _non_empty(beat.get("speaker")):
            return fail(
                "dialogue_without_speaker",
                f"beat {index} dialogue names no speaker",
            )
    if cursor != duration:
        return fail(
            "beats_do_not_sum_to_duration",
            f"beats sum to {cursor}s but duration_s is {duration}s",
        )
    if (
        handoff.get("kv_is_frame_one") is True
        and handoff.get("kv_is_first_frame_explicitly_requested") is not True
    ):
        return fail(
            "kv_not_frame_one",
            "the KV is not frame one unless the user explicitly requested it",
        )
    if kv.get("contains_real_person") is True:
        auth = handoff.get("portrait_authorization")
        if not isinstance(auth, dict):
            return fail(
                "portrait_authorization_missing",
                "a KV showing a real, identifiable person requires a portrait authorization",
            )
        if auth.get("gate") != PORTRAIT_GATE:
            return fail(
                "portrait_authorization_wrong_gate",
                "portrait authorization must come from "
                f"{PORTRAIT_GATE}, not a self-declared checkbox",
            )
        if auth.get("verdict") != "pass":
            return fail(
                "portrait_authorization_not_passed",
                "portrait authorization must have verdict pass before "
                "the person is extracted or reused",
            )
    post_notes = handoff.get("post_notes")
    if not isinstance(post_notes, dict):
        return fail("post_notes_missing", "post_notes must be an object")
    if post_notes.get("ui_in_post") is not True:
        return fail(
            "ui_must_be_post_asset",
            "UI, CTA, and brand text are post-production assets; "
            "the model must not generate readable copy",
        )
    generated_text = post_notes.get("generated_text", [])
    whitelist = post_notes.get("generated_text_whitelist", [])
    if not isinstance(generated_text, list) or not isinstance(whitelist, list):
        return fail(
            "generated_text_shape",
            "generated_text and generated_text_whitelist must be lists",
        )
    for text in generated_text:
        if text not in whitelist:
            return fail(
                "generated_text_not_whitelisted",
                f"generated text {text!r} is not on the whitelist",
            )
    claims = handoff.get("claims", [])
    if not isinstance(claims, list):
        return fail("claims_shape", "claims must be a list")
    for claim in claims:
        if not isinstance(claim, dict) or claim.get("verified") is not True:
            return fail(
                "unverified_claim",
                "every commercial claim must be verified before release",
            )
    if handoff.get("fabricated_testimonial") is True:
        return fail(
            "fabricated_testimonial",
            "a model-invented testimonial or reward event must never stand as real evidence",
        )
    final_frame = handoff.get("final_frame")
    if not isinstance(final_frame, dict) or not _non_empty(final_frame.get("description")):
        return fail(
            "final_frame_missing",
            "final_frame must be described",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_kv_handoff(params.get("handoff"))
    report_path = out_dir / "kv_handoff_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_kv_handoff_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.kv_handoff_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "handoff": {"type": "object"},
                },
                "required": ["handoff"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "kv-to-video handoff gate: eight mandatory decomposition "
                "fields, coverage choices with purposes, contiguous 3-7s "
                "causal beats, KV not frame one by default, real-person "
                "KV needs a passed portrait authorization, UI/CTA in "
                "post, verified claims only."
            ),
        )
    )
    return ["qa.kv_handoff_gate"]


__all__ = [
    "BEAT_MAX_S",
    "BEAT_MIN_S",
    "COVERAGE_PURPOSES",
    "DECOMPOSITION_FIELDS",
    "PORTRAIT_GATE",
    "SHOT_TYPES",
    "check_kv_handoff",
    "register_kv_handoff_gate_capabilities_once",
]
