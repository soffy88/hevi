"""Voice provider matrix schema (``video.voice_provider_matrix_schema``).

Fake-level contract for one voice provider matrix
declaration: provider count and read date. The contract
certifies shape only; it calls no provider and executes
nothing. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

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


def compile_voice_provider_matrix(matrix: Any) -> dict[str, Any]:
    """Compile one voice provider matrix contract from a declaration."""
    if not isinstance(matrix, dict):
        raise CapabilityError("voice provider matrix must be an object")
    if matrix.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract calls nothing")
    providers = matrix.get("providers")
    if not isinstance(providers, list) or not providers:
        raise CapabilityError("providers must be a non-empty list")
    as_of = matrix.get("as_of")
    if not isinstance(as_of, str) or not as_of:
        raise CapabilityError("as_of must be a non-empty string")
    return {
        "contract": "voice-provider-matrix-v1",
        "providers_count": len(providers),
        "as_of": as_of,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_voice_provider_matrix(params.get("matrix"))
    contract_path = out_dir / "voice_provider_matrix_contract.json"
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


def register_voice_provider_matrix_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.voice_provider_matrix_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"matrix": {"type": "object"}},
                "required": ["matrix"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "Voice provider matrix schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.voice_provider_matrix_schema"]


__all__ = [
    "compile_voice_provider_matrix",
    "register_voice_provider_matrix_schema_capabilities_once",
]
