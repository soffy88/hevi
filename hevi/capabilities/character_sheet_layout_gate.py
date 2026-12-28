"""Character sheet layout gate.

Clean-room method only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
A character sheet uses one of four declared layouts with core
sections present, one locked identity, outfit and palette held
across front/side/back views, and a prompt written as physical
instructions instead of empty praise. The gate judges a record;
it renders no sheet and calls no model.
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

SHEET_LAYOUTS: frozenset[str] = frozenset(
    {
        "tri_view_sheet",
        "costume_breakdown_sheet",
        "portrait_detail_sheet",
        "full_reference_sheet",
    }
)

CORE_SECTIONS: frozenset[str] = frozenset(
    {"front_view", "side_view", "back_view", "costume_breakdown", "color_palette"}
)

# Empty praise words carry no physical instruction and are refused in
# sheet prompts; framing, camera, and lighting terms are required.
VAGUE_WORDS: frozenset[str] = frozenset(
    {"beautiful", "stunning", "masterpiece", "gorgeous", "perfect", "amazing"}
)

PHYSICAL_TERMS: frozenset[str] = frozenset(
    {"full body", "eye level", "neutral background", "even lighting", "standing"}
)


_SECRET_KEYS = frozenset(
    {"api_key", "apikey", "secret", "token", "password", "cookie", "authorization"}
)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _contains_secret(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in _SECRET_KEYS or _contains_secret(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_secret(item) for item in value)
    return False


def _fail_factory(issues: list[dict[str, Any]]):
    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    return fail


def check_character_sheet_layout(claim: Any) -> dict[str, Any]:
    """Validate a character sheet layout declaration and its prompt."""
    issues: list[dict[str, Any]] = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "character sheet claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "secrets never enter the record")
    if claim.get("layout") not in SHEET_LAYOUTS:
        return fail("layout_unknown", "layout must be one of the four declared sheets")
    sections = claim.get("sections")
    if not isinstance(sections, list) or not sections:
        return fail("sections_missing", "sheet sections are required")
    if len(set(sections)) != len(sections):
        return fail("sections_duplicated", "sheet sections must not repeat")
    if not set(sections) >= CORE_SECTIONS:
        return fail(
            "sections_incomplete",
            "core sections front/side/back, costume breakdown, palette are required",
        )
    if claim.get("identity_lock") is not True:
        return fail("identity_not_locked", "one identity must be locked across the sheet")
    if claim.get("three_view_consistency") is not True:
        return fail("views_inconsistent", "front/side/back must show the same character")
    if claim.get("same_outfit_across_views") is not True:
        return fail("outfit_drift", "the outfit must not change across views")
    if claim.get("same_palette_across_views") is not True:
        return fail("palette_drift", "the color palette must not change across views")
    prompt = claim.get("prompt_text")
    if not isinstance(prompt, str) or not prompt.strip():
        return fail("prompt_missing", "sheet prompt text is required")
    lowered = prompt.lower()
    vague = sorted(word for word in VAGUE_WORDS if word in lowered)
    if vague:
        return fail(
            "prompt_vague_words",
            "empty praise words are not physical instructions: " + ", ".join(vague),
        )
    present = sorted(term for term in PHYSICAL_TERMS if term in lowered)
    if len(present) < 3:
        return fail(
            "prompt_not_physical",
            "prompt needs at least three physical terms (framing, camera, lighting)",
        )
    negatives = claim.get("negative_constraints")
    if not isinstance(negatives, list) or not negatives:
        return fail("negatives_missing", "negative constraints are required")
    if claim.get("minor_related") is not False:
        return fail("minor_related", "minor-related sheets are refused outright")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "layout": claim["layout"],
        "sections_checked": len(sections),
        "physical_terms_present": present,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_character_sheet_layout(params.get("claim"))
    report_path = out_dir / "character_sheet_layout_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_character_sheet_layout_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.character_sheet_layout_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"claim": {"type": "object"}},
                "required": ["claim"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Character sheet layout gate: four layouts, core sections, identity lock, physical prompt terms, no empty praise."
            ),
        )
    )
    return ["qa.character_sheet_layout_gate"]


__all__ = [
    "CORE_SECTIONS",
    "PHYSICAL_TERMS",
    "SHEET_LAYOUTS",
    "VAGUE_WORDS",
    "check_character_sheet_layout",
    "register_character_sheet_layout_gate_capabilities_once",
]
