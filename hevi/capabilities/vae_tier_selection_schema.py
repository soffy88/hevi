"""VAE tier selection schema (``video.vae_tier_selection_schema``).

Fake-level contract for one vae tier selection record. The
contract certifies shape only; it decodes nothing and executes
nothing. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement; see ``LOCAVATAR_ATTRIBUTION.md``.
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


def compile_vae_tier_selection(record: Any) -> dict[str, Any]:
    """Compile one vae tier selection contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("vae tier selection record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract decodes nothing")
    tiers = record.get("tiers")
    if not isinstance(tiers, (dict, list)) or not tiers:
        raise CapabilityError("tiers must be a non-empty declaration")
    return {
        "contract": "vae-tier-selection-v1",
        "tiers_declared": True,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_vae_tier_selection(params.get("record"))
    contract_path = out_dir / "vae_tier_selection_contract.json"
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


def register_vae_tier_selection_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.vae_tier_selection_schema",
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
                "VAE tier selection schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.vae_tier_selection_schema"]


__all__ = [
    "compile_vae_tier_selection",
    "register_vae_tier_selection_schema_capabilities_once",
]
