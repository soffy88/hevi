"""Character card recipe schema.

Fake-level contract only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
It certifies declaration shape, executes nothing, and always
declares ``executed_here: false`` with ``output_file: None``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.character_card_recipe_gate import RECIPE_COMPONENTS
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_character_card_recipe(record: Any) -> dict[str, Any]:
    """Compile one character recipe contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("character recipe record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract composes nothing")
    kinds = record.get("component_kinds")
    if not isinstance(kinds, list) or not set(kinds) <= RECIPE_COMPONENTS:
        raise CapabilityError("component_kinds must stay inside the declared set")
    if "character_card" not in kinds or "pose" not in kinds:
        raise CapabilityError("a recipe contract needs a character card and a pose")
    if record.get("commercial_use") is not False:
        raise CapabilityError("commercial use must be declared false")
    if record.get("minor_related") is not False:
        raise CapabilityError("minor_related must be declared false")
    return {
        "contract": "character-card-recipe-v1",
        "component_kinds": sorted(kinds),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_character_card_recipe(params.get("record"))
    contract_path = out_dir / "character_card_recipe_contract.json"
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


def register_character_card_recipe_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.character_card_recipe_schema",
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
                "Character card recipe schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.character_card_recipe_schema"]


__all__ = [
    "compile_character_card_recipe",
    "register_character_card_recipe_schema_capabilities_once",
]
