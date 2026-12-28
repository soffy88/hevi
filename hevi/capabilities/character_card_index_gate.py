"""Character card index gate.

Clean-room method only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
Character reference cards are indexed by category with sensitive
categories blocked by default, released only under explicit
authorization with adult confirmation, and minor-related material
never released. Cards stay personal-learning and non-commercial.
The gate judges a record; it fetches no card and no image.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

CARD_CATEGORIES: frozenset[str] = frozenset(
    {
        "pure_desire",
        "swimwear_vacation",
        "sweet_girl",
        "evening_party",
        "chinese_elegance",
        "urban_professional",
        "street_style",
        "sweet_gothic",
        "fantasy_illustration",
        "french_vintage",
        "daily_casual",
        "academy_uniform",
        "sport_leisure",
    }
)

# Sensitive categories are blocked by default and released only with
# explicit authorization plus adult confirmation. Minor-related
# material is never released.
SENSITIVE_CATEGORIES: frozenset[str] = frozenset(
    {"pure_desire", "swimwear_vacation", "sweet_girl", "academy_uniform"}
)

CARD_STYLES: frozenset[str] = frozenset({"realistic", "anime"})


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


def check_character_card_index(claim: Any) -> dict[str, Any]:
    """Validate character-card index discipline and category interception."""
    issues: list[dict[str, Any]] = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "character card index claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "secrets never enter the record")
    if claim.get("sensitive_default_blocked") is not True:
        return fail("sensitive_not_blocked", "sensitive categories must default to blocked")
    if claim.get("license_scope") != "personal_learning_noncommercial":
        return fail(
            "license_scope_invalid",
            "character cards stay personal-learning, non-commercial, no resale",
        )
    if claim.get("commercial_use") is not False:
        return fail("commercial_use", "commercial use of character cards is refused")
    counts = claim.get("category_counts")
    if not isinstance(counts, dict) or not counts:
        return fail("counts_missing", "per-category card counts are required")
    if not set(counts) <= CARD_CATEGORIES:
        return fail("category_unknown", "categories must be the declared thirteen")
    for name, value in counts.items():
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            return fail("count_invalid", f"category {name} count must be a non-negative int")
    total = claim.get("declared_total")
    if not isinstance(total, int) or isinstance(total, bool) or total <= 0:
        return fail("total_invalid", "declared_total must be a positive int")
    if sum(counts.values()) != total:
        return fail("total_mismatch", "category counts must sum to declared_total")
    entries = claim.get("entries")
    if not isinstance(entries, list) or not entries:
        return fail("entries_missing", "sample index entries are required")
    sampled: Counter[str] = Counter()
    blocked = 0
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            return fail("entry_not_object", f"entry {index} must be an object")
        category = entry.get("category")
        if category not in CARD_CATEGORIES:
            return fail("entry_category_unknown", f"entry {index} category is unknown")
        sampled[category] += 1
        if entry.get("style") not in CARD_STYLES:
            return fail("entry_style_invalid", f"entry {index} style must be declared")
        views = entry.get("views")
        if not isinstance(views, dict) or not all(
            views.get(view) is True for view in ("front", "side", "back")
        ):
            return fail("entry_views_incomplete", f"entry {index} needs front/side/back views")
        if entry.get("costume_breakdown") is not True:
            return fail("entry_breakdown_missing", f"entry {index} needs a costume breakdown")
        palette = entry.get("color_palette")
        if not isinstance(palette, list) or len(palette) < 3:
            return fail("entry_palette_missing", f"entry {index} needs a color palette")
        disposition = entry.get("disposition")
        if entry.get("minor_related") is True:
            if disposition != "blocked":
                return fail(
                    "minor_related_released",
                    f"entry {index} is minor-related and must stay blocked",
                )
            blocked += 1
        elif category in SENSITIVE_CATEGORIES:
            authorized = (
                entry.get("explicit_authorization") is True
                and entry.get("adult_confirmed") is True
            )
            if disposition == "released" and not authorized:
                return fail(
                    "sensitive_released_unauthorized",
                    f"entry {index} sensitive category needs explicit authorization "
                    "and adult confirmation",
                )
            if disposition not in {"blocked", "released"}:
                return fail("entry_disposition_invalid", f"entry {index} disposition invalid")
            if disposition == "blocked":
                blocked += 1
        elif disposition not in {"blocked", "released"}:
            return fail("entry_disposition_invalid", f"entry {index} disposition invalid")
    sample_counts = claim.get("sample_category_counts")
    expected = {name: sampled.get(name, 0) for name in sampled}
    if sample_counts != expected:
        return fail("sample_counts_mismatch", "sample counts must match sampled entries")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "declared_total": total,
        "entries_checked": len(entries),
        "entries_blocked": blocked,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_character_card_index(params.get("claim"))
    report_path = out_dir / "character_card_index_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_character_card_index_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.character_card_index_gate",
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
                "Character card index gate: thirteen categories, sensitive blocked by default, minor-related never released, non-commercial scope."
            ),
        )
    )
    return ["qa.character_card_index_gate"]


__all__ = [
    "CARD_CATEGORIES",
    "CARD_STYLES",
    "SENSITIVE_CATEGORIES",
    "check_character_card_index",
    "register_character_card_index_gate_capabilities_once",
]
