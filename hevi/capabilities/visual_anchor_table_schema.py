"""Visual anchor table schema (``video.visual_anchor_table_schema``).

Fake-level contract for one visual anchor table record: scene_id and
anchor_count. The contract certifies shape only; it
criticises, revises, and quizzes nothing. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement; see ``CODE2VIDEO_ATTRIBUTION.md``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_visual_anchor_table(record: Any) -> dict[str, Any]:
    """Compile one visual anchor table contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("visual anchor table record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    scene_id = record.get("scene_id")
    if not isinstance(scene_id, str) or not scene_id:
        raise CapabilityError("scene_id must be a non-empty string")
    anchor_count = record.get("anchor_count")
    if anchor_count is None:
        raise CapabilityError("anchor_count must be declared")
    return {
        "contract": "visual-anchor-table-v1",
        "scene_id": scene_id,
        "anchor_count": anchor_count,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_visual_anchor_table(params.get("record"))
    contract_path = out_dir / "visual_anchor_table_contract.json"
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


def register_visual_anchor_table_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.visual_anchor_table_schema",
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
                "Visual anchor table schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.visual_anchor_table_schema"]


__all__ = [
    "compile_visual_anchor_table",
    "register_visual_anchor_table_schema_capabilities_once",
]
