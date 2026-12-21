"""Avatar asset readiness schema (``video.avatar_asset_readiness_schema``).

Fake-level contract for one avatar asset readiness
record: asset id and final state. The contract certifies
shape only; it builds no asset and executes nothing.
Every compiled contract declares ``executed_here: false``
and ``output_file: None``.

Clean-room restatement; see ``XIAOYU_ATTRIBUTION.md``.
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


def compile_avatar_asset_readiness(record: Any) -> dict[str, Any]:
    """Compile one avatar asset readiness contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("avatar asset readiness record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    asset_id = record.get("asset_id")
    if not isinstance(asset_id, str) or not asset_id:
        raise CapabilityError("asset_id must be a non-empty string")
    final_state = record.get("final_state")
    if not isinstance(final_state, str) or not final_state:
        raise CapabilityError("final_state must be a non-empty string")
    return {
        "contract": "avatar-asset-readiness-v1",
        "asset_id": asset_id,
        "final_state": final_state,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_avatar_asset_readiness(params.get("record"))
    contract_path = out_dir / "avatar_asset_readiness_contract.json"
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


def register_avatar_asset_readiness_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.avatar_asset_readiness_schema",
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
                "Avatar asset readiness schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.avatar_asset_readiness_schema"]


__all__ = [
    "compile_avatar_asset_readiness",
    "register_avatar_asset_readiness_schema_capabilities_once",
]
