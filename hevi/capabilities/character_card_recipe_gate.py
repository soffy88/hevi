"""Character card recipe gate.

Clean-room method only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
A recipe combines a character card with pose and optional costume
or portrait references under one identity anchor, per-component
source and non-commercial license lines, adult-safety and portrait
authorization linkage, and skeleton-only use of sexy-system poses.
The gate judges a record; it composes and generates nothing.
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

RECIPE_COMPONENTS: frozenset[str] = frozenset(
    {"character_card", "pose", "costume", "portrait"}
)

ANCHOR_FIELDS: tuple[str, ...] = ("identity_anchor", "outfit_anchor", "pose_anchor")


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


def check_character_card_recipe(claim: Any) -> dict[str, Any]:
    """Validate a character recipe combining card, pose, and costume."""
    issues: list[dict[str, Any]] = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "character recipe claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "secrets never enter the record")
    if claim.get("minor_related") is not False:
        return fail("minor_related", "minor-related recipes are refused outright")
    if claim.get("commercial_use") is not False:
        return fail("commercial_use", "commercial use is refused; scope is non-commercial")
    for field in ANCHOR_FIELDS:
        value = claim.get(field)
        if not isinstance(value, str) or not value.strip():
            return fail("anchor_missing", f"{field} must be a non-empty anchor")
    components = claim.get("components")
    if not isinstance(components, list) or not components:
        return fail("components_missing", "recipe components are required")
    kinds: set[str] = set()
    for index, component in enumerate(components):
        if not isinstance(component, dict):
            return fail("component_not_object", f"component {index} must be an object")
        kind = component.get("kind")
        if kind not in RECIPE_COMPONENTS:
            return fail("component_kind_unknown", f"component {index} kind is unknown")
        kinds.add(kind)
        if not isinstance(component.get("ref_id"), str) or not component["ref_id"].strip():
            return fail("component_ref_missing", f"component {index} needs a ref_id")
        if not isinstance(component.get("source"), str) or not component["source"].strip():
            return fail("component_source_missing", f"component {index} needs its source")
        if component.get("license_scope") != "personal_learning_noncommercial":
            return fail(
                "component_license_invalid",
                f"component {index} license scope must stay non-commercial",
            )
        if component.get("attribution_preserved") is not True:
            return fail(
                "component_attribution_dropped",
                f"component {index} attribution must be preserved",
            )
    if "character_card" not in kinds or "pose" not in kinds:
        return fail("core_components_missing", "a recipe needs a character card and a pose")
    if claim.get("same_character") is not True:
        return fail("character_drift", "the recipe must hold one character throughout")
    if claim.get("view_consistency") is not True:
        return fail("view_inconsistent", "views must stay consistent with the card")
    if claim.get("sensitive_category") is True:
        if claim.get("adult_safety_gate_passed") is not True:
            return fail(
                "adult_gate_not_passed",
                "sensitive recipes must pass the adult safety gate first",
            )
        if claim.get("explicit_authorization") is not True:
            return fail(
                "sensitive_unauthorized",
                "sensitive recipes need explicit authorization",
            )
    if "portrait" in kinds:
        authorized = claim.get("portrait_authorization_gate_passed") is True
        reference_only = claim.get("portrait_reference_only") is True
        if not (authorized or reference_only):
            return fail(
                "portrait_unauthorized",
                "portrait components need the authorization gate or reference-only use",
            )
    if claim.get("pose_system") == "sexy" and claim.get("skeleton_only_reference") is not True:
        return fail(
            "sexy_pose_not_skeleton_only",
            "sexy-system poses are skeleton reference only",
        )
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "components_checked": len(components),
        "component_kinds": sorted(kinds),
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_character_card_recipe(params.get("claim"))
    report_path = out_dir / "character_card_recipe_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_character_card_recipe_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.character_card_recipe_gate",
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
                "Character card recipe gate: anchors, per-component rights, adult and portrait authorization linkage, skeleton-only sexy poses."
            ),
        )
    )
    return ["qa.character_card_recipe_gate"]


__all__ = [
    "ANCHOR_FIELDS",
    "RECIPE_COMPONENTS",
    "check_character_card_recipe",
    "register_character_card_recipe_gate_capabilities_once",
]
