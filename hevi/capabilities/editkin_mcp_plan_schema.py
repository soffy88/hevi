"""Editkin MCP v4 plan schema (``video.editkin_mcp_plan_schema``).

Fake-level contract for one v4 agent-editing plan: the
v4 schema marker, the four steps in prepare-audit-apply-
render order, non-empty material evidence receipts
recorded via ``record_material_semantics``, an inference
route with a token budget and a packet receipt, and an
audit verdict field. The contract certifies the shape of
the plan only: it does not judge the audit verdict, does
not compare budget against receipt, and does not apply
anything. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the plan contract found in
the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from hevi.capabilities.editkin_mcp_plan_gate import (
    LEGACY_PLAN_SCHEMAS,
    PLAN_SCHEMA_V4,
    PLAN_STEPS,
    STEP_STATUSES,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def compile_editkin_mcp_plan(plan: Any) -> dict[str, Any]:
    """Compile one v4 plan contract.

    ``plan`` carries ``plan_schema`` v4, ``steps``
    (prepare, audit, apply, render in order, each with
    a known status), ``material_evidence`` (at least one
    receipt with a material id, a 64-hex sha256, and
    ``recorded_via`` of ``record_material_semantics``),
    ``inference_route`` (a task class, a priority, a
    positive token budget, and a packet receipt), and an
    ``audit`` object with a verdict. Raises
    :class:`CapabilityError` on any shape violation. The
    returned contract records that nothing was executed
    here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("editkin v4 plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    schema = plan.get("plan_schema")
    if schema in LEGACY_PLAN_SCHEMAS:
        raise CapabilityError(
            f"plan schema {schema} is import-only; the product path accepts v4 only"
        )
    if schema != PLAN_SCHEMA_V4:
        raise CapabilityError("plan_schema must be hao.video-autopilot.edit-plan/v4")
    steps = plan.get("steps")
    if not isinstance(steps, list):
        raise CapabilityError("steps must be a list")
    names = [s.get("name") for s in steps if isinstance(s, dict)]
    if names != list(PLAN_STEPS):
        raise CapabilityError("steps must be prepare, audit, apply, render in order")
    for step in steps:
        if step.get("status") not in STEP_STATUSES:
            raise CapabilityError("every step status must be pending, done, or blocked")
    evidence = plan.get("material_evidence")
    if not isinstance(evidence, dict):
        raise CapabilityError("material_evidence must be an object")
    receipts = evidence.get("receipts")
    if not isinstance(receipts, list) or not receipts:
        raise CapabilityError("at least one material evidence receipt is required")
    for receipt in receipts:
        if not isinstance(receipt, dict) or not receipt.get("material_id"):
            raise CapabilityError("every receipt needs a material_id")
        digest = receipt.get("sha256")
        if not isinstance(digest, str) or not _SHA256_RE.match(digest):
            raise CapabilityError("every receipt needs a 64-hex sha256 digest")
        if receipt.get("recorded_via") != "record_material_semantics":
            raise CapabilityError(
                "material semantics must be recorded via record_material_semantics"
            )
    route = plan.get("inference_route")
    if not isinstance(route, dict):
        raise CapabilityError("inference_route must be an object")
    if not route.get("task_class") or not route.get("priority"):
        raise CapabilityError("inference_route needs a task_class and a priority")
    if not _is_int(route.get("token_budget")) or route["token_budget"] <= 0:
        raise CapabilityError("inference_route needs a positive token_budget")
    packet = route.get("packet_receipt")
    if not isinstance(packet, dict) or not _is_int(packet.get("tokens")):
        raise CapabilityError("inference_route needs a packet_receipt with tokens")
    audit = plan.get("audit")
    if not isinstance(audit, dict) or audit.get("verdict") not in {
        "ACCEPTED",
        "BLOCK",
        "review_required",
    }:
        raise CapabilityError("audit needs a verdict of ACCEPTED, BLOCK, or review_required")
    return {
        "contract": "editkin-mcp-plan-v4",
        "plan_schema": PLAN_SCHEMA_V4,
        "steps": list(PLAN_STEPS),
        "receipt_count": len(receipts),
        "token_budget": route["token_budget"],
        "audit_verdict": audit["verdict"],
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_editkin_mcp_plan(params.get("plan"))
    contract_path = out_dir / "editkin_mcp_plan_contract.json"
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


def register_editkin_mcp_plan_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.editkin_mcp_plan_schema",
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
                "editkin v4 plan schema: contract-only shape of "
                "a prepare-audit-apply-render plan with material "
                "evidence receipts, inference route, and audit "
                "verdict; executed_here false."
            ),
        )
    )
    return ["video.editkin_mcp_plan_schema"]


__all__ = [
    "compile_editkin_mcp_plan",
    "register_editkin_mcp_plan_schema_capabilities_once",
]
