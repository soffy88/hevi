"""Character sheet layout schema.

Fake-level contract only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
It certifies declaration shape, executes nothing, and always
declares ``executed_here: false`` with ``output_file: None``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.character_sheet_layout_gate import CORE_SECTIONS, SHEET_LAYOUTS
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_character_sheet_layout(record: Any) -> dict[str, Any]:
    """Compile one character sheet contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("character sheet record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract renders nothing")
    if record.get("layout") not in SHEET_LAYOUTS:
        raise CapabilityError("layout must be one of the four declared sheets")
    sections = record.get("sections")
    if not isinstance(sections, list) or not set(sections) >= CORE_SECTIONS:
        raise CapabilityError("core sections are required in the declaration")
    if record.get("identity_lock") is not True:
        raise CapabilityError("identity_lock must be declared true")
    return {
        "contract": "character-sheet-layout-v1",
        "layout": record["layout"],
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_character_sheet_layout(params.get("record"))
    contract_path = out_dir / "character_sheet_layout_contract.json"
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


def register_character_sheet_layout_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.character_sheet_layout_schema",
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
                "Character sheet layout schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.character_sheet_layout_schema"]


__all__ = [
    "compile_character_sheet_layout",
    "register_character_sheet_layout_schema_capabilities_once",
]
