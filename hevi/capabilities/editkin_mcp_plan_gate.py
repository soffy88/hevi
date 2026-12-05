"""Editkin MCP agent-editing contract gate (``qa.editkin_mcp_plan_gate``).

A v4 edit plan is a four-step contract -- prepare, audit,
apply, render -- in that order. Material semantics must be
recorded as evidence (via ``record_material_semantics``)
before any plan is issued, inference routing is a policy
plus receipt layer (a token budget that does not match the
inference packet receipt is refused), and an audit verdict
of BLOCK or review_required can never be bypassed: apply
and render are only reachable from an ACCEPTED audit, and
the apply receipt is single-use and valid for ten minutes.

Clean-room restatement of the plan contract measured in
the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``). This gate judges the shape
and the audit chain of a plan declaration only; it calls
no model, spends nothing, and edits no project.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

# The only plan schema the product path accepts. Older
# versions are import-only and are refused here.
PLAN_SCHEMA_V4 = "hao.video-autopilot.edit-plan/v4"
LEGACY_PLAN_SCHEMAS = frozenset(
    {
        "hao.video-autopilot.edit-plan/v1",
        "hao.video-autopilot.edit-plan/v2",
        "hao.video-autopilot.edit-plan/v3",
    }
)

# The four v4 steps, in order.
PLAN_STEPS: tuple[str, ...] = ("prepare", "audit", "apply", "render")

STEP_STATUSES = frozenset({"pending", "done", "blocked"})

# An apply receipt is single-use and lives ten minutes.
APPLY_RECEIPT_TTL_SECONDS = 600

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_editkin_mcp_plan(plan: Any, *, now: int | None = None) -> dict[str, Any]:
    """Validate a v4 agent-editing plan declaration.

    Verdicts are ``pass`` / ``fail`` only. The plan fails
    when it is not an object, when its schema is not v4
    (v1-v3 are import-only), when the four steps are not
    present in prepare-audit-apply-render order, when a
    step after a blocked step is done, when no material
    evidence receipt was recorded with
    ``record_material_semantics``, when the inference token
    budget does not match the packet receipt, when the
    audit verdict is BLOCK or review_required, when apply
    or render is marked done without an ACCEPTED audit,
    when the apply receipt is reused, expired (older than
    ten minutes), or from the future, or when render is
    marked done without apply.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(plan, dict):
        return fail("plan_not_object", "plan must be a JSON object")
    schema = plan.get("plan_schema")
    if schema in LEGACY_PLAN_SCHEMAS:
        return fail(
            "plan_schema_legacy_import_only",
            f"plan schema {schema} is import-only; the product path accepts v4 only",
        )
    if schema != PLAN_SCHEMA_V4:
        return fail(
            "plan_schema_not_v4",
            "plan_schema must be hao.video-autopilot.edit-plan/v4",
        )
    steps = plan.get("steps")
    if not isinstance(steps, list) or [s.get("name") for s in steps if isinstance(s, dict)] != list(
        PLAN_STEPS
    ):
        return fail(
            "plan_steps_out_of_order",
            "steps must be prepare, audit, apply, render in order",
        )
    step_by_name = {s["name"]: s for s in steps}
    for step in steps:
        if step.get("status") not in STEP_STATUSES:
            return fail(
                "step_status_unknown",
                f"step {step.get('name')} status must be pending, done, or blocked",
            )
    seen_blocked = False
    for name in PLAN_STEPS:
        status = step_by_name[name].get("status")
        if seen_blocked and status == "done":
            return fail(
                "step_after_blocked",
                f"step {name} is done after a blocked step",
            )
        if status == "blocked":
            seen_blocked = True
    evidence = plan.get("material_evidence")
    if not isinstance(evidence, dict):
        return fail(
            "material_evidence_missing",
            "material_evidence must be an object",
        )
    receipts = evidence.get("receipts")
    if not isinstance(receipts, list) or not receipts:
        return fail(
            "material_receipts_empty",
            "at least one material evidence receipt is required before a plan is issued",
        )
    for receipt in receipts:
        if not isinstance(receipt, dict):
            return fail("receipt_not_object", "every receipt must be an object")
        if not receipt.get("material_id"):
            return fail(
                "receipt_without_material",
                "every receipt needs a material_id",
            )
        digest = receipt.get("sha256")
        if not isinstance(digest, str) or not _SHA256_RE.match(digest):
            return fail(
                "receipt_sha256_missing",
                "every receipt needs a 64-hex sha256 digest",
            )
        if receipt.get("recorded_via") != "record_material_semantics":
            return fail(
                "receipt_not_recorded",
                "material semantics must be recorded via record_material_semantics",
            )
    route = plan.get("inference_route")
    if not isinstance(route, dict):
        return fail(
            "inference_route_missing",
            "inference_route must be an object",
        )
    if not route.get("task_class") or not route.get("priority"):
        return fail(
            "inference_route_incomplete",
            "inference_route needs a task_class and a priority",
        )
    budget = route.get("token_budget")
    packet = route.get("packet_receipt")
    if not _is_int(budget) or budget <= 0:
        return fail(
            "token_budget_missing",
            "inference_route needs a positive token_budget",
        )
    if not isinstance(packet, dict) or not _is_int(packet.get("tokens")):
        return fail(
            "packet_receipt_missing",
            "inference_route needs a packet_receipt with tokens",
        )
    if packet["tokens"] != budget:
        return fail(
            "inference_receipt_mismatch",
            f"token budget {budget} does not match inference packet receipt {packet['tokens']}",
        )
    audit = plan.get("audit")
    if not isinstance(audit, dict):
        return fail("audit_missing", "audit must be an object")
    verdict = audit.get("verdict")
    if verdict not in {"ACCEPTED", "BLOCK", "review_required"}:
        return fail(
            "audit_verdict_unknown",
            "audit verdict must be ACCEPTED, BLOCK, or review_required",
        )
    if verdict in {"BLOCK", "review_required"}:
        return fail(
            "audit_not_accepted",
            f"audit verdict {verdict} cannot be bypassed; apply and render are unreachable",
        )
    apply_step = step_by_name["apply"]
    render_step = step_by_name["render"]
    if render_step.get("status") == "done" and apply_step.get("status") != "done":
        return fail(
            "render_without_apply",
            "render cannot be done before apply",
        )
    if apply_step.get("status") == "done":
        receipt = plan.get("apply_receipt")
        if not isinstance(receipt, dict):
            return fail(
                "apply_receipt_missing",
                "a done apply step needs its single-use receipt",
            )
        if not receipt.get("receipt_id"):
            return fail(
                "apply_receipt_without_id",
                "apply_receipt needs a receipt_id",
            )
        if receipt.get("used") is True:
            return fail(
                "apply_receipt_reused",
                "an apply receipt is single-use and was already used",
            )
        issued_at = receipt.get("issued_at")
        if not _is_int(issued_at):
            return fail(
                "apply_receipt_without_time",
                "apply_receipt needs an issued_at epoch second",
            )
        if now is not None:
            if issued_at > now:
                return fail(
                    "apply_receipt_from_future",
                    "apply_receipt issued_at is in the future",
                )
            if now - issued_at > APPLY_RECEIPT_TTL_SECONDS:
                return fail(
                    "apply_receipt_expired",
                    "apply receipt is older than ten minutes",
                )
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_editkin_mcp_plan(params.get("plan"))
    report_path = out_dir / "editkin_mcp_plan_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_editkin_mcp_plan_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.editkin_mcp_plan_gate",
            kind="line",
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
            layer="oskill",
            description=(
                "editkin v4 plan gate: prepare-audit-apply-render "
                "in order, material evidence receipts recorded "
                "first, token budget matching the inference packet "
                "receipt, BLOCK/review_required never bypassed, "
                "single-use ten-minute apply receipt."
            ),
        )
    )
    return ["qa.editkin_mcp_plan_gate"]


__all__ = [
    "APPLY_RECEIPT_TTL_SECONDS",
    "LEGACY_PLAN_SCHEMAS",
    "PLAN_SCHEMA_V4",
    "PLAN_STEPS",
    "check_editkin_mcp_plan",
    "register_editkin_mcp_plan_gate_capabilities_once",
]
