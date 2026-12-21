"""Quick action discipline gate (``qa.quick_action_discipline_gate``).

A realtime avatar exposes a catalog of quick actions the
host can trigger mid-session. The discipline: the action
vocabulary is hevi's own declared catalog (no upstream
action list is carried over), every action sits in a
declared category, dispatches respect a cooldown, an
action only fires while the session is live, and a
missing execution receipt is flagged as missing -- an
unconfirmed action is never claimed as performed.

Clean-room restatement; see ``XIAOYU_ATTRIBUTION.md``.
The gate judges action plans and dispatch records; it
dispatches nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

ACTION_CATEGORIES = frozenset(
    {"greeting", "gesture", "expression", "prop", "outfit", "food_drink"}
)
MIN_COOLDOWN_S = 1.0
RECEIPT_STATES = frozenset({"confirmed", "missing"})


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_quick_action_discipline(plan: Any) -> dict[str, Any]:
    """Validate one quick action catalog and dispatch record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "the action plan must be an object")
    if plan.get("executed_here") is True:
        return fail("plan_claims_execution", "this gate judges plans; it dispatches nothing")
    if plan.get("vocabulary_source") != "own_vocabulary":
        return fail(
            "vocabulary_not_own",
            "the action vocabulary is hevi's own declared catalog",
        )
    cooldown = plan.get("cooldown_s")
    if not _is_number(cooldown) or cooldown < MIN_COOLDOWN_S:
        return fail("cooldown_too_short", "the dispatch cooldown is at least one second")
    actions = plan.get("actions")
    if not isinstance(actions, list) or not actions:
        return fail("actions_missing", "the catalog declares at least one action")
    catalog: set[str] = set()
    for action in actions:
        if not isinstance(action, dict) or not isinstance(action.get("action_id"), str):
            return fail("action_id_missing", "every action declares an action_id")
        if action["action_id"] in catalog:
            return fail("action_duplicated", f"action {action['action_id']} declared twice")
        catalog.add(action["action_id"])
        if action.get("category") not in ACTION_CATEGORIES:
            return fail(
                "category_undeclared",
                f"action {action['action_id']} sits in a declared category",
            )
    dispatches = plan.get("dispatches", [])
    if not isinstance(dispatches, list):
        return fail("dispatches_not_list", "dispatches are a list of records")
    last_dispatch_at: float | None = None
    for dispatch in dispatches:
        if not isinstance(dispatch, dict):
            return fail("dispatch_not_object", "every dispatch is an object")
        if dispatch.get("action_id") not in catalog:
            return fail("dispatch_unknown_action", "only catalog actions are dispatched")
        if dispatch.get("session_state") != "live":
            return fail(
                "dispatch_not_live",
                "an action only fires while the session is live",
            )
        at = dispatch.get("at_s")
        if not _is_number(at):
            return fail("dispatch_time_missing", "every dispatch carries its time")
        if last_dispatch_at is not None and at - last_dispatch_at < cooldown:
            return fail("cooldown_violated", "dispatches respect the declared cooldown")
        last_dispatch_at = at
        receipt = dispatch.get("receipt")
        if receipt not in RECEIPT_STATES:
            return fail("receipt_undeclared", "every dispatch declares its receipt state")
        if receipt == "missing":
            if dispatch.get("receipt_missing_flagged") is not True:
                return fail(
                    "missing_receipt_unflagged",
                    "a missing execution receipt is flagged as missing",
                )
            if dispatch.get("success_claimed") is True:
                return fail(
                    "unconfirmed_claimed_done",
                    "an unconfirmed action is never claimed as performed",
                )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_quick_action_discipline(params.get("plan"))
    report_path = out_dir / "quick_action_discipline_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_quick_action_discipline_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.quick_action_discipline_gate",
            kind="line",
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
            layer="oskill",
            description=(
                "Quick action discipline gate: own declared "
                "vocabulary, declared categories, cooldown "
                "respected, live-session dispatch only, "
                "missing receipts flagged and never claimed "
                "as performed."
            ),
        )
    )
    return ["qa.quick_action_discipline_gate"]


__all__ = [
    "ACTION_CATEGORIES",
    "MIN_COOLDOWN_S",
    "RECEIPT_STATES",
    "check_quick_action_discipline",
    "register_quick_action_discipline_gate_capabilities_once",
]
