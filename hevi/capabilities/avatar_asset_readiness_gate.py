"""Avatar asset readiness gate (``qa.avatar_asset_readiness_gate``).

An avatar asset is built asynchronously: created, then
processing, then ready, failed, or expired. The
discipline: readiness is polled on a declared interval
with a bounded attempt count and never overlapping, a
session opens only on a ready asset whose state has been
synced, a draft or expired asset never opens a session,
the asset id is bound to the account that created it so
an account switch invalidates it loudly, and a real
person's photo passes hevi's portrait authorization gate
before any asset is built from it -- an upstream
self-declaration is never enough.

Clean-room restatement; see ``XIAOYU_ATTRIBUTION.md``.
The gate judges asset records; it builds no asset.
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

SOURCE_KINDS = frozenset({"own_photo", "authorized_photo", "synthetic_original"})
ASSET_STATES = frozenset({"draft", "created", "processing", "ready", "failed", "expired"})
ALLOWED_TRANSITIONS = {
    "draft": frozenset({"created"}),
    "created": frozenset({"processing", "failed", "expired"}),
    "processing": frozenset({"ready", "failed", "expired"}),
    "ready": frozenset({"expired"}),
    "failed": frozenset(),
    "expired": frozenset(),
}
MIN_POLL_INTERVAL_S = 1.0
MAX_POLL_ATTEMPTS = 60


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_avatar_asset_readiness(record: Any) -> dict[str, Any]:
    """Validate one avatar asset readiness record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the asset record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it builds nothing")
    if not isinstance(record.get("asset_id"), str) or not record["asset_id"]:
        return fail("asset_id_missing", "the asset declares its id")
    if not isinstance(record.get("account_id"), str) or not record["account_id"]:
        return fail("account_binding_missing", "the asset id is bound to an account")
    source_kind = record.get("source_kind")
    if source_kind not in SOURCE_KINDS:
        return fail(
            "source_kind_undeclared",
            "the asset source is own, authorized, or synthetic original only",
        )
    if source_kind in {"own_photo", "authorized_photo"}:
        authorization = record.get("portrait_authorization")
        if not isinstance(authorization, dict) or authorization.get("granted") is not True:
            return fail(
                "portrait_authorization_missing",
                "a real person's photo passes the portrait authorization gate first",
            )
    transitions = record.get("transitions")
    if not isinstance(transitions, list) or not transitions:
        return fail("transitions_missing", "the asset state transitions are declared")
    state = "draft"
    for step in transitions:
        if not isinstance(step, dict):
            return fail("transition_not_object", "every transition is an object")
        target = step.get("to")
        if target not in ASSET_STATES:
            return fail("state_unknown", f"unknown asset state {target!r}")
        if target not in ALLOWED_TRANSITIONS[state]:
            return fail("transition_illegal", f"asset cannot move from {state} to {target}")
        state = target
    if record.get("final_state") != state:
        return fail("final_state_mismatch", "the declared final state matches the transitions")
    polling = record.get("polling")
    if polling is not None:
        if not isinstance(polling, dict):
            return fail("polling_not_object", "the polling declaration is an object")
        interval = polling.get("interval_s")
        if not _is_number(interval) or interval < MIN_POLL_INTERVAL_S:
            return fail("poll_interval_too_short", "readiness polling waits at least a second")
        attempts = polling.get("max_attempts")
        if not isinstance(attempts, int) or isinstance(attempts, bool):
            return fail("poll_attempts_missing", "the poll attempt bound is declared")
        if attempts < 1 or attempts > MAX_POLL_ATTEMPTS:
            return fail("poll_attempts_unbounded", "poll attempts stay within the bound")
        polls = polling.get("polls", [])
        if not isinstance(polls, list):
            return fail("polls_not_list", "poll records are a list")
        if len(polls) > attempts:
            return fail("poll_attempts_exceeded", "recorded polls never exceed the bound")
        previous_end: float | None = None
        for poll in polls:
            if not isinstance(poll, dict) or not _is_number(poll.get("started_at_s")):
                return fail("poll_time_missing", "every poll carries its start time")
            if previous_end is not None and poll["started_at_s"] < previous_end:
                return fail("polls_overlap", "readiness polls never overlap")
            duration = poll.get("duration_s", 0)
            if not _is_number(duration) or duration < 0:
                return fail("poll_duration_invalid", "poll duration is a non-negative number")
            previous_end = poll["started_at_s"] + duration
    if record.get("session_open_attempted") is True:
        if state != "ready":
            return fail(
                "session_on_unready_asset",
                "a session opens only on a ready asset, never draft or expired",
            )
        if record.get("state_synced") is not True:
            return fail(
                "session_on_unsynced_state",
                "the asset state is synced before a session opens",
            )
        if record.get("session_account_id") != record["account_id"]:
            if record.get("binding_invalid_flagged") is not True:
                return fail(
                    "account_binding_invalid_unflagged",
                    "an asset bound to another account is flagged invalid",
                )
            return fail(
                "account_binding_invalid",
                "the asset belongs to another account and opens no session here",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_avatar_asset_readiness(params.get("record"))
    report_path = out_dir / "avatar_asset_readiness_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_avatar_asset_readiness_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.avatar_asset_readiness_gate",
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
                "Avatar asset readiness gate: bounded "
                "non-overlapping polling, session only on a "
                "ready synced asset, account binding "
                "enforced, portrait authorization before "
                "any real-person asset."
            ),
        )
    )
    return ["qa.avatar_asset_readiness_gate"]


__all__ = [
    "ALLOWED_TRANSITIONS",
    "ASSET_STATES",
    "MAX_POLL_ATTEMPTS",
    "MIN_POLL_INTERVAL_S",
    "SOURCE_KINDS",
    "check_avatar_asset_readiness",
    "register_avatar_asset_readiness_gate_capabilities_once",
]
