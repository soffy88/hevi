"""Head fitting schema (``video.head_fitting_schema``).

Fake-level contract for one head fitting record:
fit_id and identity_id. The contract certifies shape only;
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


def compile_head_fitting(record: Any) -> dict[str, Any]:
    """Compile one head fitting contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("head fitting record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    fit_id = record.get("fit_id")
    if not isinstance(fit_id, str) or not fit_id:
        raise CapabilityError("fit_id must be a non-empty string")
    identity_id = record.get("identity_id")
    if not isinstance(identity_id, str) or not identity_id:
        raise CapabilityError("identity_id must be a non-empty string")
    return {
        "contract": "head-fitting-v1",
        "fit_id": fit_id,
        "identity_id": identity_id,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_head_fitting(params.get("record"))
    contract_path = out_dir / "head_fitting_contract.json"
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


def register_head_fitting_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.head_fitting_schema",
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
                "Head fitting schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.head_fitting_schema"]


__all__ = [
    "compile_head_fitting",
    "register_head_fitting_schema_capabilities_once",
]
