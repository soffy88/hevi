"""Semantic sampling vocabulary schema (``video.semantic_sampling_vocabulary_schema``).

Fake-level contract for one semantic sampling vocabulary record:
vocabulary_id and declared_by. The contract certifies shape only;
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


def compile_semantic_sampling_vocabulary(record: Any) -> dict[str, Any]:
    """Compile one semantic sampling vocabulary contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("semantic sampling vocabulary record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    vocabulary_id = record.get("vocabulary_id")
    if not isinstance(vocabulary_id, str) or not vocabulary_id:
        raise CapabilityError("vocabulary_id must be a non-empty string")
    declared_by = record.get("declared_by")
    if not isinstance(declared_by, str) or not declared_by:
        raise CapabilityError("declared_by must be a non-empty string")
    return {
        "contract": "semantic-sampling-vocabulary-v1",
        "vocabulary_id": vocabulary_id,
        "declared_by": declared_by,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_semantic_sampling_vocabulary(params.get("record"))
    contract_path = out_dir / "semantic_sampling_vocabulary_contract.json"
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


def register_semantic_sampling_vocabulary_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.semantic_sampling_vocabulary_schema",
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
                "Semantic sampling vocabulary schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.semantic_sampling_vocabulary_schema"]


__all__ = [
    "compile_semantic_sampling_vocabulary",
    "register_semantic_sampling_vocabulary_schema_capabilities_once",
]
