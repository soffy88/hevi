"""Critic revision loop gate (``qa.critic_revision_loop_gate``).

Feedback only helps inside a bounded revision loop: the
scene is criticised, revised against the findings, and
criticised again, for a declared number of rounds at
most. The discipline:

- The round budget is declared up front and bounded;
  rounds run in sequence from one and never past it.
- Every round backs up the scene it started from, named
  by hash, and a retry after findings restores that
  backup before revising -- revisions never stack on a
  half-fixed scene.
- No progress is a failure, not a loop: the identical
  finding set in two consecutive issue rounds means the
  revision did not move, and the record must say so by
  ending rejected rather than spinning.
- Acceptance requires a clean final round. Spending the
  whole budget with findings open ends either rejected,
  or waived by a named person with a stated reason --
  never silently accepted.

Clean-room restatement of the critic revision-loop
method in showlab/Code2Video (MIT, Copyright (c) 2025
Anno Yanzhe Chen; see ``CODE2VIDEO_ATTRIBUTION.md``).
No upstream code or prompt is copied.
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

MAX_ROUNDS_LIMIT = 4
ROUND_VERDICTS = frozenset({"clean", "issues"})
OUTCOMES = frozenset({"accepted", "exhausted_waived", "exhausted_rejected"})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def check_critic_revision_loop(record: Any) -> dict[str, Any]:
    """Validate one critic revision loop record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the loop record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it revises nothing")
    if not isinstance(record.get("scene_id"), str) or not record["scene_id"]:
        return fail("scene_id_missing", "the loop declares its scene")
    max_rounds = record.get("max_rounds")
    if (
        not isinstance(max_rounds, int)
        or isinstance(max_rounds, bool)
        or not 1 <= max_rounds <= MAX_ROUNDS_LIMIT
    ):
        return fail("round_budget_invalid", "the round budget is declared and bounded")
    rounds = record.get("rounds")
    if not isinstance(rounds, list) or not rounds:
        return fail("rounds_missing", "at least one critic round is recorded")
    if len(rounds) > max_rounds:
        return fail("round_budget_exceeded", "rounds never run past the declared budget")
    outcome = record.get("outcome")
    if outcome not in OUTCOMES:
        return fail("outcome_unknown", "the loop ends accepted, waived, or rejected")
    previous_keys: frozenset[str] | None = None
    previous_verdict: str | None = None
    for position, round_record in enumerate(rounds, start=1):
        if not isinstance(round_record, dict):
            return fail("round_not_object", "every round is an object")
        if round_record.get("round") != position:
            return fail("rounds_out_of_sequence", "rounds run in sequence from one")
        verdict = round_record.get("verdict")
        if verdict not in ROUND_VERDICTS:
            return fail("round_verdict_unknown", "a round ends clean or with issues")
        backup = round_record.get("backup_sha256")
        if not isinstance(backup, str) or not _SHA256_RE.match(backup):
            return fail("backup_missing", "every round backs up its starting scene by hash")
        if (
            position > 1
            and previous_verdict == "issues"
            and round_record.get("restored_from_backup") is not True
        ):
            return fail(
                "retry_without_restore",
                "a retry after findings restores the backup before revising",
            )
        keys = round_record.get("improvement_keys", [])
        if not isinstance(keys, list) or not all(
            isinstance(item, str) and item for item in keys
        ):
            return fail("improvement_keys_invalid", "finding keys are declared strings")
        if verdict == "clean" and keys:
            return fail("clean_round_with_findings", "a clean round carries no findings")
        if verdict == "issues" and not keys:
            return fail("issue_round_without_findings", "an issue round names its findings")
        if len(set(keys)) != len(keys):
            return fail("improvement_keys_duplicated", "finding keys are unique within a round")
        key_set = frozenset(keys)
        if (
            verdict == "issues"
            and previous_verdict == "issues"
            and key_set == previous_keys
            and outcome != "exhausted_rejected"
        ):
            return fail(
                "loop_made_no_progress",
                "the identical finding set twice running ends rejected, not spinning",
            )
        previous_keys = key_set
        previous_verdict = verdict
        if verdict == "clean" and position != len(rounds):
            return fail("rounds_after_clean", "the loop stops at the first clean round")
    if outcome == "accepted" and previous_verdict != "clean":
        return fail("accepted_without_clean_round", "acceptance requires a clean final round")
    if outcome in {"exhausted_waived", "exhausted_rejected"}:
        if previous_verdict == "clean":
            return fail("exhausted_after_clean", "a clean loop is accepted, not exhausted")
        if len(rounds) != max_rounds:
            return fail("exhausted_before_budget", "exhaustion means the whole budget was spent")
    if outcome == "exhausted_waived":
        waiver = record.get("waiver")
        if not isinstance(waiver, dict):
            return fail("waiver_missing", "a waived loop names who waived it and why")
        if not isinstance(waiver.get("by"), str) or not waiver["by"]:
            return fail("waiver_unattributed", "the waiver names a person")
        if not isinstance(waiver.get("reason"), str) or not waiver["reason"].strip():
            return fail("waiver_unreasoned", "the waiver states its reason")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
        "outcome": outcome,
        "rounds_used": len(rounds),
        "max_rounds": max_rounds,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_critic_revision_loop(params.get("record"))
    report_path = out_dir / "critic_revision_loop_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_critic_revision_loop_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.critic_revision_loop_gate",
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
                "Critic revision loop gate: bounded rounds, backup and "
                "restore before retry, identical findings end rejected, "
                "acceptance only on a clean round or a named waiver."
            ),
        )
    )
    return ["qa.critic_revision_loop_gate"]


__all__ = [
    "MAX_ROUNDS_LIMIT",
    "OUTCOMES",
    "ROUND_VERDICTS",
    "check_critic_revision_loop",
    "register_critic_revision_loop_gate_capabilities_once",
]
