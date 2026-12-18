"""Review graduation schema.

Capability ``video.ugc_review_graduation_schema``.
Fake-level contract for one review calibration
ledger: the declared steps with their statuses and
rule counts. The contract certifies the shape of the
ledger only: it does not judge whether a step earned
graduation or whether a rule is checkable. Every
compiled contract declares ``executed_here: false``
and ``output_file: None``.

Clean-room restatement of the calibration contract
found in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``).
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
from hevi.capabilities.ugc_review_graduation_gate import STEP_STATUSES

_Registered = False


def compile_ugc_review_graduation(plan: Any) -> dict[str, Any]:
    """Compile one review graduation contract.

    ``plan`` carries ``steps``: a non-empty list of
    step objects with a step id, a known status, and
    an optional rules list. Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("ugc review graduation plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        raise CapabilityError("at least one review step must be declared")
    seen: set[str] = set()
    graduated = 0
    rule_count = 0
    for step in steps:
        if not isinstance(step, dict) or not isinstance(step.get("step_id"), str):
            raise CapabilityError("every step needs a step_id")
        if step["step_id"] in seen:
            raise CapabilityError(f"step {step['step_id']} is declared more than once")
        seen.add(step["step_id"])
        if step.get("status") not in STEP_STATUSES:
            raise CapabilityError("step status must be confirming or graduated")
        if step["status"] == "graduated":
            graduated += 1
        rules = step.get("rules", [])
        if not isinstance(rules, list):
            raise CapabilityError("step rules must be a list")
        rule_count += len(rules)
    return {
        "contract": "ugc-review-graduation-v1",
        "step_count": len(steps),
        "graduated_step_count": graduated,
        "rule_count": rule_count,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_ugc_review_graduation(params.get("plan"))
    contract_path = out_dir / "ugc_review_graduation_contract.json"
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


def register_ugc_review_graduation_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.ugc_review_graduation_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "review graduation schema: contract-only shape of a "
                "per-step calibration ledger with statuses and rule "
                "counts; executed_here false."
            ),
        )
    )
    return ["video.ugc_review_graduation_schema"]


__all__ = [
    "compile_ugc_review_graduation",
    "register_ugc_review_graduation_schema_capabilities_once",
]
