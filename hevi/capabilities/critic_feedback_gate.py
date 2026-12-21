"""Critic feedback gate (``qa.critic_feedback_gate``).

A visual critic -- human or model -- returns structured
feedback against a declared anchor table: either the
scene is clean, or it lists improvements, each naming the
anchor element, the problem seen, and the fix proposed.
The discipline that makes the loop trustworthy:

- Critic silence is not a pass. An unavailable critic or
  an unparseable reply fails the record; it never reads
  as "no issues".
- A clean verdict carries no improvements, and an issues
  verdict carries at least one; the two never mix.
- Every improvement names an element from the declared
  anchor table, with both a problem and a solution; a
  complaint about an undeclared element, or a problem
  with no proposed fix, cannot drive a revision.
- The same element and problem reported twice in one
  round is a duplicate, not two findings.
- How the reply was parsed is declared; a fallback parse
  is allowed but must say so.

Clean-room restatement of the critic-feedback method in
showlab/Code2Video (MIT, Copyright (c) 2025 Anno Yanzhe
Chen; see ``CODE2VIDEO_ATTRIBUTION.md``). No upstream
code or prompt is copied. One upstream behaviour is
deliberately inverted: there, a failed critic call
returns "no issues"; here it fails closed.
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

FEEDBACK_STATUSES = frozenset({"clean", "issues", "unavailable"})
PARSE_MODES = frozenset({"structured", "fallback", "failed"})
MAX_IMPROVEMENTS = 24


def check_critic_feedback(record: Any) -> dict[str, Any]:
    """Validate one critic feedback record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the feedback record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it criticises nothing")
    if not isinstance(record.get("scene_id"), str) or not record["scene_id"]:
        return fail("scene_id_missing", "the feedback declares its scene")
    round_number = record.get("round")
    if not isinstance(round_number, int) or isinstance(round_number, bool) or round_number < 1:
        return fail("round_invalid", "feedback rounds count from one")
    anchors = record.get("anchor_elements")
    if (
        not isinstance(anchors, list)
        or not anchors
        or not all(isinstance(item, str) and item for item in anchors)
    ):
        return fail("anchor_elements_missing", "feedback is judged against a declared anchor table")
    if len(set(anchors)) != len(anchors):
        return fail("anchor_elements_duplicated", "anchor elements are declared once each")
    parse_mode = record.get("parse_mode")
    if parse_mode not in PARSE_MODES:
        return fail("parse_mode_undeclared", "how the critic reply was parsed is declared")
    if parse_mode == "failed":
        return fail("critic_reply_unparseable", "an unparseable critic reply is never a pass")
    status = record.get("status")
    if status not in FEEDBACK_STATUSES:
        return fail("status_unknown", "feedback status is clean, issues, or unavailable")
    if status == "unavailable":
        return fail("critic_unavailable", "critic silence is not a pass")
    improvements = record.get("improvements")
    if improvements is None:
        improvements = []
    if not isinstance(improvements, list):
        return fail("improvements_not_list", "improvements are a list")
    if len(improvements) > MAX_IMPROVEMENTS:
        return fail("improvements_unbounded", "one round reports a bounded number of findings")
    if status == "clean" and improvements:
        return fail("clean_with_improvements", "a clean verdict carries no improvements")
    if status == "issues" and not improvements:
        return fail("issues_without_improvements", "an issues verdict names at least one finding")
    anchor_set = set(anchors)
    seen: set[tuple[str, str]] = set()
    for improvement in improvements:
        if not isinstance(improvement, dict):
            return fail("improvement_not_object", "every improvement is an object")
        element = improvement.get("element")
        if element not in anchor_set:
            return fail(
                "element_not_anchored",
                f"improvement names undeclared element {element!r}",
            )
        problem = improvement.get("problem")
        if not isinstance(problem, str) or not problem.strip():
            return fail("problem_missing", "every improvement states the problem seen")
        solution = improvement.get("solution")
        if not isinstance(solution, str) or not solution.strip():
            return fail("solution_missing", "every improvement proposes a fix")
        key = (element, problem.strip())
        if key in seen:
            return fail("improvement_duplicated", "the same finding is reported once per round")
        seen.add(key)
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
        "status": status,
        "improvement_count": len(improvements),
        "parse_mode": parse_mode,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_critic_feedback(params.get("record"))
    report_path = out_dir / "critic_feedback_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_critic_feedback_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.critic_feedback_gate",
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
                "Critic feedback gate: structured findings against a declared "
                "anchor table, critic silence and unparseable replies fail "
                "closed, every finding names element, problem, and fix."
            ),
        )
    )
    return ["qa.critic_feedback_gate"]


__all__ = [
    "FEEDBACK_STATUSES",
    "MAX_IMPROVEMENTS",
    "PARSE_MODES",
    "check_critic_feedback",
    "register_critic_feedback_gate_capabilities_once",
]
