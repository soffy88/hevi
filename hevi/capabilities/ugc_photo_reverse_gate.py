"""Photo reverse-prompt gate (``qa.ugc_photo_reverse_gate``).

A character description is reverse-engineered from a
photo into three to four hundred fifty English words,
starting from five to ten identity details actually
visible in the frame. The discipline is as much about
refusal as description: identity, age, and ethnicity
are never guessed, the portrait authorization gate
passes before any reverse work on a real person, and
the result is de-identified by construction -- text
only, no reference image attached downstream, and the
generated face must not resemble the person in the
reference photo. That last rule is the opposite of
face swapping: the description carries a type, never
a person.

Clean-room restatement of the reverse-prompt method
measured in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``). This gate judges the
declared record only; it reads no photo and calls no
model.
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

MIN_WORDS = 350
MAX_WORDS = 450
MIN_IDENTITY_DETAILS = 5
MAX_IDENTITY_DETAILS = 10


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_ugc_photo_reverse(plan: Any) -> dict[str, Any]:
    """Validate one photo reverse-prompt record.

    Verdicts are ``pass`` / ``fail`` only. The record
    fails when it is not an object, when the portrait
    authorization has not passed, when the prompt
    word count falls outside 350-450, when the prompt
    language is not English, when fewer than five or
    more than ten identity details are declared or a
    detail is empty, when identity, age, or ethnicity
    was guessed, when a reference image is attached
    downstream, when the result is declared to
    resemble the reference person, or when
    de-identification is not declared.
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
    if plan.get("portrait_consent_passed") is not True:
        return fail(
            "portrait_consent_missing",
            "a real person's photo passes qa.portrait_consent_gate before any reverse work",
        )
    words = plan.get("prompt_word_count")
    if not _is_number(words) or int(words) != words:
        return fail(
            "word_count_missing",
            "prompt_word_count must be an integer",
        )
    if words < MIN_WORDS or words > MAX_WORDS:
        return fail(
            "word_count_out_of_band",
            f"the reverse prompt runs {MIN_WORDS}-{MAX_WORDS} words; declared {words}",
        )
    if plan.get("prompt_language") != "en":
        return fail(
            "prompt_language_not_english",
            "the reverse prompt is written in English",
        )
    details = plan.get("identity_details")
    if not isinstance(details, list):
        return fail(
            "identity_details_missing",
            "the visible identity details must be listed first",
        )
    if len(details) < MIN_IDENTITY_DETAILS or len(details) > MAX_IDENTITY_DETAILS:
        return fail(
            "identity_details_out_of_band",
            f"start from {MIN_IDENTITY_DETAILS}-{MAX_IDENTITY_DETAILS} "
            f"visible identity details; declared {len(details)}",
        )
    for detail in details:
        if not _non_empty_str(detail):
            return fail(
                "identity_detail_empty",
                "every identity detail is a concrete visible trait",
            )
    for field in ("guessed_identity", "guessed_age", "guessed_ethnicity"):
        if plan.get(field) is True:
            return fail(
                "guessed_attribute",
                f"{field} is true; identity, age, and ethnicity are never guessed from a photo",
            )
    if plan.get("reference_image_attached") is True:
        return fail(
            "reference_image_attached",
            "text only downstream; the reference image is never attached to generation",
        )
    if plan.get("resembles_reference_person") is True:
        return fail(
            "resembles_reference_person",
            "the generated face must not resemble the person in the "
            "reference photo; the description carries a type, "
            "never a person",
        )
    if plan.get("deidentified") is not True:
        return fail(
            "deidentification_not_declared",
            "de-identification must be declared explicitly",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_ugc_photo_reverse(params.get("plan"))
    report_path = out_dir / "ugc_photo_reverse_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_ugc_photo_reverse_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.ugc_photo_reverse_gate",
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
                "photo reverse-prompt gate: portrait authorization "
                "first, 350-450 English words from 5-10 visible "
                "identity details, identity/age/ethnicity never "
                "guessed, text only downstream, de-identified result "
                "that must not resemble the reference person."
            ),
        )
    )
    return ["qa.ugc_photo_reverse_gate"]


__all__ = [
    "MAX_IDENTITY_DETAILS",
    "MAX_WORDS",
    "MIN_IDENTITY_DETAILS",
    "MIN_WORDS",
    "check_ugc_photo_reverse",
    "register_ugc_photo_reverse_gate_capabilities_once",
]
