"""OpenXR blendshape export schema (``video.openxr_blendshape_export_schema``).

Fake-level contract for one openxr blendshape export record:
export_id and source_asset_id. The contract certifies shape only;
it builds nothing and executes nothing. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement; see ``GNM_ATTRIBUTION.md``.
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


def compile_openxr_blendshape_export(record: Any) -> dict[str, Any]:
    """Compile one openxr blendshape export contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("openxr blendshape export record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    export_id = record.get("export_id")
    if not isinstance(export_id, str) or not export_id:
        raise CapabilityError("export_id must be a non-empty string")
    source_asset_id = record.get("source_asset_id")
    if not isinstance(source_asset_id, str) or not source_asset_id:
        raise CapabilityError("source_asset_id must be a non-empty string")
    return {
        "contract": "openxr-blendshape-export-v1",
        "export_id": export_id,
        "source_asset_id": source_asset_id,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_openxr_blendshape_export(params.get("record"))
    contract_path = out_dir / "openxr_blendshape_export_contract.json"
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


def register_openxr_blendshape_export_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.openxr_blendshape_export_schema",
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
                "OpenXR blendshape export schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.openxr_blendshape_export_schema"]


__all__ = [
    "compile_openxr_blendshape_export",
    "register_openxr_blendshape_export_schema_capabilities_once",
]
