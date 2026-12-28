"""Character card index schema.

Fake-level contract only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
It certifies declaration shape, executes nothing, and always
declares ``executed_here: false`` with ``output_file: None``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.character_card_index_gate import (
    CARD_CATEGORIES,
    SENSITIVE_CATEGORIES,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_character_card_index(record: Any) -> dict[str, Any]:
    """Compile one character card index contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("character card index record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract indexes nothing")
    categories = record.get("declared_categories")
    if not isinstance(categories, list) or set(categories) != CARD_CATEGORIES:
        raise CapabilityError("declared_categories must cover all thirteen categories")
    if record.get("sensitive_default_blocked") is not True:
        raise CapabilityError("sensitive categories must default to blocked")
    if record.get("license_scope") != "personal_learning_noncommercial":
        raise CapabilityError("license scope must stay personal-learning non-commercial")
    return {
        "contract": "character-card-index-v1",
        "categories_declared": sorted(CARD_CATEGORIES),
        "sensitive_categories": sorted(SENSITIVE_CATEGORIES),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_character_card_index(params.get("record"))
    contract_path = out_dir / "character_card_index_contract.json"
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


def register_character_card_index_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.character_card_index_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"record": {"type": "object"}},
                "required": ["record"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "Character card index schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.character_card_index_schema"]


__all__ = [
    "compile_character_card_index",
    "register_character_card_index_schema_capabilities_once",
]
