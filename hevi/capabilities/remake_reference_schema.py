"""Reference remake schema, fake layer.

Contract-only shape of a remake plan: a declared reference
source, detected shots, character clusters, and a causal beat
chain, with every rebuilt asset original. This module
executes nothing: ``executed_here`` is always false, nothing
is downloaded, and no face is detected here. Clean-room
contract restating the remake method measured in the upstream
read-only checkout (see ``OPENDESIGN_TV_ATTRIBUTION.md``).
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
from hevi.capabilities.remake_reference_gate import SOURCE_KINDS

_Registered = False


def compile_remake_reference(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("remake plan must be an object")
    reference = plan.get("reference")
    if not isinstance(reference, dict):
        raise CapabilityError("the reference source must be declared")
    if reference.get("source_kind") not in SOURCE_KINDS:
        raise CapabilityError("reference source kind is not accepted")
    for field in ("shots", "characters", "beats"):
        value = plan.get(field)
        if not isinstance(value, list) or not value:
            raise CapabilityError(f"{field} must be a non-empty list")
    return {
        "contract": "remake-reference-v1",
        "shot_count": len(plan["shots"]),
        "character_count": len(plan["characters"]),
        "beat_count": len(plan["beats"]),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_remake_reference(params.get("plan"))
    contract_path = out_dir / "remake_reference_contract.json"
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


def register_remake_reference_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.remake_reference_schema",
            kind="video",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"plan": {"type": "object"}},
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "reference remake schema: contract-only shape of a "
                "declared reference, detected shots, character "
                "clusters, and causal beats; executed_here false."
            ),
        )
    )
    return ["video.remake_reference_schema"]


__all__ = [
    "compile_remake_reference",
    "register_remake_reference_schema_capabilities_once",
]
