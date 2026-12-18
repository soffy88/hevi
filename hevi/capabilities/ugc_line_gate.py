"""UGC talking-head line gate (``qa.ugc_line_gate``).

One real-person-feel UGC product video is planned as a
line, not as loose clips. What is said belongs to the
user: the agent guides and checks, it never invents
product facts, so every product claim in the plan must
be sourced from the user. How it is shot belongs to the
discipline: a named script structure, segments of at
most ten seconds paced near twenty characters per
second, an A-roll shot table kept separate from the
generation list (shot count is not generation count),
and a product-fidelity check where warped packaging,
garbled label text, or mirrored lettering counts as a
visible fake. The pitfall list is part of the plan:
one mother image is the only face source, no segment
is seeded from the previous segment's frame grab, the
first frame starts eyes open, full face, neutral
expression, fine finger actions are blacklisted, a
reveal holds at least two and a half seconds, and
generation prompts are written in English. A real
person's photo passes the portrait authorization gate
first, and the line stops at the finished film: no
auto-publish, no bulk posting.

Clean-room restatement of the UGC line method measured
in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``). This gate judges the
shape and discipline of a plan declaration only; it
calls no model, spends nothing, and generates no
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

# Script structures, named by shape only. The wording of
# any structure is the user's own; no upstream template
# text is carried.
STRUCTURES = frozenset(
    {
        "pas",
        "bab",
        "hook_story_offer",
        "problem_demo_proof",
        "objection_flip",
        "day_in_life",
    }
)

MAX_SEGMENT_SECONDS = 10.0
# Pacing ceiling: roughly twenty characters per second
# is speakable on camera; the gate allows a small band
# above it and refuses anything faster.
MAX_CHARS_PER_SECOND = 22.0
REVEAL_HOLD_SECONDS = 2.5

CLAIM_SOURCES = frozenset({"user_supplied"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_ugc_line(plan: Any) -> dict[str, Any]:
    """Validate one UGC talking-head line plan.

    Verdicts are ``pass`` / ``fail`` only. The plan
    fails when it is not an object, when the script
    structure is unknown, when a product claim is not
    user-sourced, when a segment runs over ten seconds
    or faster than the pacing ceiling, when the A-roll
    shot table and the generation list are merged or a
    generation segment maps to no declared shot, when
    the product-fidelity check is missing or reports
    warped packaging, garbled text, or mirrored
    lettering, when any pitfall discipline is violated,
    when a real person lacks a passed portrait
    authorization, or when the plan auto-publishes.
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
    if plan.get("structure") not in STRUCTURES:
        return fail(
            "structure_unknown",
            "structure must name one of the six script structures",
        )
    claims = plan.get("product_claims")
    if not isinstance(claims, list) or not claims:
        return fail(
            "product_claims_missing",
            "at least one user-sourced product claim must be declared",
        )
    for claim in claims:
        if not isinstance(claim, dict) or not _non_empty_str(claim.get("text")):
            return fail(
                "product_claim_not_object",
                "every product claim needs its text",
            )
        if claim.get("source") not in CLAIM_SOURCES:
            return fail(
                "product_claim_not_user_sourced",
                "what is said belongs to the user: every product claim "
                "must be user_supplied, the agent invents no product facts",
            )
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        return fail("segments_missing", "at least one segment must be declared")
    for segment in segments:
        if not isinstance(segment, dict):
            return fail("segment_not_object", "every segment must be an object")
        duration = segment.get("duration_s")
        if not _is_number(duration) or duration <= 0:
            return fail(
                "segment_duration_missing",
                "every segment needs a positive duration_s",
            )
        if duration > MAX_SEGMENT_SECONDS:
            return fail(
                "segment_too_long",
                f"segment runs {duration}s; one segment is at most {MAX_SEGMENT_SECONDS}s",
            )
        chars = segment.get("script_chars")
        if not _is_number(chars) or chars < 0:
            return fail(
                "segment_chars_missing",
                "every segment needs a non-negative script_chars count",
            )
        if chars / duration > MAX_CHARS_PER_SECOND:
            return fail(
                "segment_pacing_too_fast",
                "script pacing exceeds the speakable ceiling of about twenty characters per second",
            )
    shots = plan.get("a_roll_shots")
    if not isinstance(shots, list) or not shots:
        return fail(
            "a_roll_table_missing",
            "the A-roll shot table must be declared separately",
        )
    shot_ids: set[str] = set()
    for shot in shots:
        if not isinstance(shot, dict) or not _non_empty_str(shot.get("shot_id")):
            return fail(
                "a_roll_shot_not_object",
                "every A-roll shot needs a shot_id",
            )
        if shot["shot_id"] in shot_ids:
            return fail(
                "a_roll_shot_duplicated",
                f"shot {shot['shot_id']} is declared more than once",
            )
        shot_ids.add(shot["shot_id"])
    generation = plan.get("generation_segments")
    if not isinstance(generation, list) or not generation:
        return fail(
            "generation_list_missing",
            "the generation list must be declared separately from the A-roll shot table",
        )
    for item in generation:
        if not isinstance(item, dict):
            return fail(
                "generation_segment_not_object",
                "every generation segment must be an object",
            )
        covers = item.get("covers_shot_ids")
        if not isinstance(covers, list) or not covers:
            return fail(
                "generation_segment_unmapped",
                "every generation segment must map to declared A-roll "
                "shots; shot count is not generation count",
            )
        for shot_id in covers:
            if shot_id not in shot_ids:
                return fail(
                    "generation_segment_unknown_shot",
                    f"generation segment covers undeclared shot {shot_id!r}",
                )
    fidelity = plan.get("product_fidelity")
    if not isinstance(fidelity, dict):
        return fail(
            "product_fidelity_missing",
            "a product-fidelity check record is required",
        )
    for field in ("packaging_checked", "label_text_checked", "mirror_checked"):
        if fidelity.get(field) is not True:
            return fail(
                "product_fidelity_incomplete",
                f"product_fidelity.{field} must be true: warped packaging, "
                "garbled label text, or mirrored lettering is a visible fake",
            )
    for field in ("packaging_warped", "label_text_garbled", "mirrored_lettering"):
        if fidelity.get(field) is True:
            return fail(
                "product_fidelity_failed",
                f"product_fidelity.{field} is true; the take reads as fake "
                "and must be regenerated, not shipped",
            )
    pitfalls = plan.get("pitfalls")
    if not isinstance(pitfalls, dict):
        return fail("pitfalls_missing", "the pitfall discipline record is required")
    if pitfalls.get("single_mother_image") is not True:
        return fail(
            "face_source_not_single",
            "the face comes from one mother image only",
        )
    if pitfalls.get("seeded_from_previous_segment_frame") is True:
        return fail(
            "seeded_from_previous_frame",
            "no segment is seeded from the previous segment's frame grab; identity drift compounds",
        )
    first_frame = pitfalls.get("first_frame")
    if not isinstance(first_frame, dict):
        return fail(
            "first_frame_missing",
            "the first-frame starting state must be declared",
        )
    if (
        first_frame.get("eyes_open") is not True
        or first_frame.get("full_face_visible") is not True
        or first_frame.get("expression") != "neutral"
    ):
        return fail(
            "first_frame_not_neutral_start",
            "the first frame starts eyes open, full face visible, neutral expression",
        )
    finger_actions = pitfalls.get("fine_finger_actions")
    if not isinstance(finger_actions, list) or finger_actions:
        return fail(
            "fine_finger_actions_present",
            "fine finger actions are blacklisted; declare an empty list",
        )
    reveal_hold = pitfalls.get("reveal_hold_s")
    if reveal_hold is not None and (
        not _is_number(reveal_hold) or reveal_hold < REVEAL_HOLD_SECONDS
    ):
        return fail(
            "reveal_hold_too_short",
            f"a reveal holds at least {REVEAL_HOLD_SECONDS}s",
        )
    if pitfalls.get("prompt_language") != "en":
        return fail(
            "prompt_language_not_english",
            "generation prompts are written in English",
        )
    if plan.get("real_person") is True and (plan.get("portrait_consent_passed") is not True):
        return fail(
            "portrait_consent_missing",
            "a real person's photo passes qa.portrait_consent_gate first",
        )
    if plan.get("auto_publish") is True:
        return fail(
            "auto_publish_refused",
            "the line stops at the finished film; publishing is the "
            "user's own step, never automatic",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_ugc_line(params.get("plan"))
    report_path = out_dir / "ugc_line_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_ugc_line_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.ugc_line_gate",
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
                "UGC talking-head line gate: named script structure, "
                "user-sourced product claims only, segments at most 10s "
                "near 20 chars/s, A-roll table separate from the "
                "generation list, product-fidelity check, pitfall "
                "discipline, portrait authorization, no auto-publish."
            ),
        )
    )
    return ["qa.ugc_line_gate"]


__all__ = [
    "CLAIM_SOURCES",
    "MAX_CHARS_PER_SECOND",
    "MAX_SEGMENT_SECONDS",
    "REVEAL_HOLD_SECONDS",
    "STRUCTURES",
    "check_ugc_line",
    "register_ugc_line_gate_capabilities_once",
]
