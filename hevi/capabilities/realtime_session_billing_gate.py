"""Realtime session billing gate (``qa.realtime_session_billing_gate``).

A realtime avatar session is billed by the platform, not
by the local client. The discipline this gate enforces:
billing starts only after the platform acknowledges the
connection, a local stop never proves billing stopped,
and a session whose platform end is unconfirmed stays
marked pending reconciliation and is re-checked on the
next start. The ledger never closes while reconciliation
is unresolved, an unknown outcome is reconciled before
any retry so nothing is charged twice, and minimizing
or backgrounding the client does not pause billing.
Session kinds stay neutral hosting or presenting roles;
companion positioning never enters hevi, and no API key
ever enters a session record.

Clean-room restatement; see ``XIAOYU_ATTRIBUTION.md``.
The gate judges session records; it opens no session.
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

SESSION_KINDS = frozenset({"host", "presenter", "assistant", "character"})
COMPANION_MARKERS = frozenset(
    {"companion", "girlfriend", "boyfriend", "lover", "dating"}
)
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})
STATES = frozenset(
    {
        "declared",
        "connecting",
        "live",
        "ending",
        "ended_confirmed",
        "pending_reconciliation",
        "reconciled",
    }
)
ALLOWED_TRANSITIONS = {
    "declared": frozenset({"connecting"}),
    "connecting": frozenset({"live", "pending_reconciliation"}),
    "live": frozenset({"ending", "pending_reconciliation"}),
    "ending": frozenset({"ended_confirmed", "pending_reconciliation"}),
    "pending_reconciliation": frozenset({"reconciled", "ended_confirmed"}),
    "ended_confirmed": frozenset(),
    "reconciled": frozenset(),
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_realtime_session_billing(record: Any) -> dict[str, Any]:
    """Validate one realtime session billing record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the session record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it opens nothing")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "no key or secret ever enters a session record")
    kind = record.get("session_kind")
    if kind in COMPANION_MARKERS:
        return fail(
            "companion_positioning_refused",
            "companion positioning never enters hevi; session kinds stay neutral",
        )
    if kind not in SESSION_KINDS:
        return fail("session_kind_undeclared", "the session kind is a neutral declared role")
    transitions = record.get("transitions")
    if not isinstance(transitions, list) or not transitions:
        return fail("transitions_missing", "the state transitions are declared in order")
    state = "declared"
    last_at: float | None = None
    for step in transitions:
        if not isinstance(step, dict):
            return fail("transition_not_object", "every transition is an object")
        target = step.get("to")
        if target not in STATES:
            return fail("state_unknown", f"unknown session state {target!r}")
        if target not in ALLOWED_TRANSITIONS[state]:
            return fail(
                "transition_illegal",
                f"session cannot move from {state} to {target}",
            )
        at = step.get("at_s")
        if not _is_number(at):
            return fail("transition_time_missing", "every transition carries its time")
        if last_at is not None and at < last_at:
            return fail("transition_time_regresses", "transition times never go backwards")
        last_at = at
        state = target
    if record.get("final_state") != state:
        return fail("final_state_mismatch", "the declared final state matches the transitions")
    ack_at = record.get("conn_ack_at_s")
    billing_start = record.get("billing_started_at_s")
    if billing_start is not None:
        if not _is_number(ack_at):
            return fail(
                "billing_without_ack",
                "billing starts only after the platform acknowledges the connection",
            )
        if not _is_number(billing_start) or billing_start < ack_at:
            return fail(
                "billing_before_ack",
                "the billing start is at or after the connection acknowledgement",
            )
    if record.get("billing_paused_on_minimize") is True:
        return fail(
            "minimize_pauses_billing_claim",
            "minimizing or backgrounding the client does not pause billing",
        )
    platform_end_confirmed = record.get("platform_end_confirmed") is True
    if record.get("local_stop") is True and not platform_end_confirmed:
        if state != "pending_reconciliation":
            return fail(
                "unconfirmed_end_not_pending",
                "a local stop without platform confirmation stays pending reconciliation",
            )
        if record.get("billing_stopped_claimed") is True:
            return fail(
                "billing_stopped_unproven",
                "a local stop never proves billing stopped",
            )
    if state == "pending_reconciliation":
        if record.get("ledger_closed") is True:
            return fail(
                "ledger_closed_while_pending",
                "the ledger never closes while reconciliation is unresolved",
            )
        if record.get("recheck_on_next_start") is not True:
            return fail(
                "recheck_not_scheduled",
                "a pending session is re-checked on the next start",
            )
    if (
        record.get("outcome_unknown") is True
        and record.get("retried") is True
        and record.get("reconciled_before_retry") is not True
    ):
        return fail(
            "retry_before_reconcile",
            "an unknown outcome is reconciled before any retry",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_realtime_session_billing(params.get("record"))
    report_path = out_dir / "realtime_session_billing_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_realtime_session_billing_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.realtime_session_billing_gate",
            kind="line",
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
            layer="oskill",
            description=(
                "Realtime session billing gate: billing after "
                "platform acknowledgement only, local stop "
                "never proves billing stopped, unconfirmed "
                "ends stay pending reconciliation with the "
                "ledger open, unknown outcomes reconciled "
                "before retry, companion kinds and secrets "
                "refused."
            ),
        )
    )
    return ["qa.realtime_session_billing_gate"]


__all__ = [
    "ALLOWED_TRANSITIONS",
    "COMPANION_MARKERS",
    "SECRET_FIELDS",
    "SESSION_KINDS",
    "STATES",
    "check_realtime_session_billing",
    "register_realtime_session_billing_gate_capabilities_once",
]
