"""Quick action discipline schema (``video.quick_action_discipline_schema``).

Fake-level contract for one quick action catalog
declaration: action count and cooldown. The contract
certifies shape only; it dispatches nothing and executes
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


def compile_quick_action_discipline(plan: Any) -> dict[str, Any]:
    """Compile one quick action discipline contract from a declaration."""
    if not isinstance(plan, dict):
        raise CapabilityError("quick action discipline plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    actions = plan.get("actions")
    if not isinstance(actions, list) or not actions:
        raise CapabilityError("actions must be a non-empty list")
    cooldown = plan.get("cooldown_s")
    if not isinstance(cooldown, (int, float)) or isinstance(cooldown, bool):
        raise CapabilityError("cooldown_s must be a number")
    return {
        "contract": "quick-action-discipline-v1",
        "actions_count": len(actions),
        "cooldown_s": cooldown,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_quick_action_discipline(params.get("plan"))
    contract_path = out_dir / "quick_action_discipline_contract.json"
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


def register_quick_action_discipline_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.quick_action_discipline_schema",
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
                "Quick action discipline schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.quick_action_discipline_schema"]


__all__ = [
    "compile_quick_action_discipline",
    "register_quick_action_discipline_schema_capabilities_once",
]
