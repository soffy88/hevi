"""Model price table schema, fake layer.

Contract-only shape of a curated price table: entries naming
model, provider, billing unit, and unit price, judged as of
a named date. This module executes nothing:
``executed_here`` is always false and no price is fetched or
copied here. Clean-room contract restating the price-preset
structure measured in the upstream read-only checkout (see
``OPENDESIGN_TV_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.model_price_table_gate import BILLING_UNITS
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def compile_model_price_table(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("price table must be an object")
    if not _non_empty(plan.get("as_of")):
        raise CapabilityError("the table is judged as of a named date")
    entries = plan.get("entries")
    if not isinstance(entries, list) or not entries:
        raise CapabilityError("the table needs at least one entry")
    for entry in entries:
        if not isinstance(entry, dict) or not _non_empty(entry.get("model_id")):
            raise CapabilityError("every entry names its model")
        if entry.get("unit") not in BILLING_UNITS:
            raise CapabilityError("the billing unit must be a known unit")
    return {
        "contract": "model-price-table-v1",
        "entry_count": len(entries),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_model_price_table(params.get("plan"))
    contract_path = out_dir / "model_price_table_contract.json"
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


def register_model_price_table_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.model_price_table_schema",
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
                "model price table schema: contract-only shape of "
                "priced entries judged as of a named date; "
                "executed_here false."
            ),
        )
    )
    return ["video.model_price_table_schema"]


__all__ = [
    "compile_model_price_table",
    "register_model_price_table_schema_capabilities_once",
]
