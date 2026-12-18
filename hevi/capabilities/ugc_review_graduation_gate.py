"""Review calibration graduation gate.

Capability ``qa.ugc_review_graduation_gate``. Review
trust is earned per step, not granted to the whole
line. Every user comment during review becomes a
checkable rule in the rule book; a step whose last two
films produced no new rule graduates to self-review,
and a single veto sends it back to per-item user
confirmation. The gate judges the declared ledger:
a graduated step without two consecutive clean films
is refused, a step vetoed last but still marked
graduated is refused, and a rule that is not checkable
or not sourced from user feedback is refused, because
an uncheckable rule cannot calibrate anything. This
complements the director review loop: that loop fixes
one defect at a time, this ledger decides how much
review a step still needs.

Clean-room restatement of the calibration method
measured in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``). This gate judges the
ledger declaration only; it reviews no film and calls
no model.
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

STEP_STATUSES = frozenset({"confirming", "graduated"})
RULE_SOURCES = frozenset({"user_feedback"})
GRADUATION_CLEAN_FILMS = 2


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_ugc_review_graduation(plan: Any) -> dict[str, Any]:
    """Validate one review calibration ledger.

    Verdicts are ``pass`` / ``fail`` only. The ledger
    fails when it is not an object, when no steps are
    declared, when a step id is missing or repeated,
    when a status is unknown, when a graduated step
    lacks two consecutive clean films, when a step
    whose last event was a veto is still graduated,
    when the clean-film count is negative or not an
    integer, or when a rule is not checkable or not
    sourced from user feedback.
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
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        return fail("steps_missing", "at least one review step must be declared")
    seen: set[str] = set()
    for step in steps:
        if not isinstance(step, dict) or not _non_empty_str(step.get("step_id")):
            return fail("step_not_object", "every step needs a step_id")
        step_id = step["step_id"]
        if step_id in seen:
            return fail(
                "step_duplicated",
                f"step {step_id} is declared more than once",
            )
        seen.add(step_id)
        status = step.get("status")
        if status not in STEP_STATUSES:
            return fail(
                "step_status_unknown",
                f"step {step_id} status must be confirming or graduated",
            )
        clean = step.get("consecutive_clean_films")
        if not _is_number(clean) or int(clean) != clean or clean < 0:
            return fail(
                "clean_films_invalid",
                f"step {step_id} consecutive_clean_films must be a non-negative integer",
            )
        if status == "graduated" and clean < GRADUATION_CLEAN_FILMS:
            return fail(
                "graduated_without_clean_films",
                f"step {step_id} graduated with {clean} consecutive clean "
                f"films; graduation needs {GRADUATION_CLEAN_FILMS} films "
                "with no new rule",
            )
        if step.get("last_event_veto") is True and status == "graduated":
            return fail(
                "vetoed_step_still_graduated",
                f"step {step_id} was vetoed last; one veto returns the "
                "step to per-item confirmation",
            )
        rules = step.get("rules", [])
        if not isinstance(rules, list):
            return fail(
                "rules_not_list",
                f"step {step_id} rules must be a list",
            )
        for rule in rules:
            if not isinstance(rule, dict) or not _non_empty_str(rule.get("rule_id")):
                return fail(
                    "rule_not_object",
                    f"step {step_id} every rule needs a rule_id",
                )
            if rule.get("checkable") is not True:
                return fail(
                    "rule_not_checkable",
                    f"rule {rule['rule_id']} is not checkable; a user "
                    "comment becomes a rule only when it can be checked",
                )
            if rule.get("source") not in RULE_SOURCES:
                return fail(
                    "rule_not_user_sourced",
                    f"rule {rule['rule_id']} must be sourced from user "
                    "feedback, not invented by the agent",
                )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_ugc_review_graduation(params.get("plan"))
    report_path = out_dir / "ugc_review_graduation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_ugc_review_graduation_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.ugc_review_graduation_gate",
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
                "review calibration graduation gate: per-step trust "
                "ledger, user feedback becomes checkable rules, two "
                "consecutive clean films graduate a step to "
                "self-review, one veto returns it to confirmation."
            ),
        )
    )
    return ["qa.ugc_review_graduation_gate"]


__all__ = [
    "GRADUATION_CLEAN_FILMS",
    "RULE_SOURCES",
    "STEP_STATUSES",
    "check_ugc_review_graduation",
    "register_ugc_review_graduation_gate_capabilities_once",
]
