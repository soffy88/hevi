"""Voice unify measurement schema (``video.voice_unify_measurement_schema``).

Fake-level contract for one voice unify measurement declaration:
segment count and before/after measurement presence. The contract certifies shape only; it judges
no audio and executes nothing. Every compiled contract
declares ``executed_here: false`` and ``output_file: None``.

Clean-room restatement; see ``KOUBO_B2_ATTRIBUTION.md``.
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


def compile_voice_unify_measurement(plan: Any) -> dict[str, Any]:
    """Compile one voice unify measurement contract from a declaration."""
    if not isinstance(plan, dict):
        raise CapabilityError("voice unify measurement plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        raise CapabilityError("segments must be a non-empty list")
    return {
        "contract": "voice-unify-measurement-v1",
        "segments_count": len(segments),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_voice_unify_measurement(params.get("plan"))
    contract_path = out_dir / "voice_unify_measurement_contract.json"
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


def register_voice_unify_measurement_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.voice_unify_measurement_schema",
            kind="video",
            aspects=["16:9", "9:16"],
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
                "Voice unify measurement schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.voice_unify_measurement_schema"]


__all__ = [
    "compile_voice_unify_measurement",
    "register_voice_unify_measurement_schema_capabilities_once",
]
