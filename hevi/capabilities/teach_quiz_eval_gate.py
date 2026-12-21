"""Teach-quiz evaluation gate (``qa.teach_quiz_eval_gate``).

A teaching scene can be judged by whether a viewer can
answer questions about its concept afterwards -- but a
post-viewing score alone proves nothing, because the
viewer may have known the answers already. The
discipline:

- The questions are declared with the record: unique ids,
  at least two options each, and a correct option that
  exists. An evaluation over undeclared questions is
  unauditable.
- A baseline score, measured without the scene's
  teaching, is mandatory. Learning gain is post minus
  baseline, recomputed by the gate; a claimed gain that
  disagrees, or any gain claimed from the post score
  alone, fails.
- Scores are fractions in range; a gain is never
  reported larger than the headroom the baseline left.

Clean-room restatement of the TeachQuiz evaluation
method in showlab/Code2Video (MIT, Copyright (c) 2025
Anno Yanzhe Chen; see ``CODE2VIDEO_ATTRIBUTION.md``).
No upstream code, question, or benchmark content is
copied; benchmark material derived from third-party
videos is not carried in any form.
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

MIN_QUESTIONS = 3
GAIN_TOLERANCE = 1e-6


def _is_score(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0.0 <= float(value) <= 1.0
    )


def check_teach_quiz_eval(record: Any) -> dict[str, Any]:
    """Validate one teach-quiz evaluation record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the evaluation record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it quizzes nobody")
    if not isinstance(record.get("concept"), str) or not record["concept"]:
        return fail("concept_missing", "the evaluation declares its concept")
    questions = record.get("questions")
    if not isinstance(questions, list) or len(questions) < MIN_QUESTIONS:
        return fail("questions_too_few", "the declared question set meets the minimum")
    seen_ids: set[str] = set()
    for question in questions:
        if not isinstance(question, dict):
            return fail("question_not_object", "every question is an object")
        question_id = question.get("id")
        if not isinstance(question_id, str) or not question_id:
            return fail("question_id_missing", "every question declares its id")
        if question_id in seen_ids:
            return fail("question_id_duplicated", "question ids are unique")
        seen_ids.add(question_id)
        options = question.get("options")
        if (
            not isinstance(options, list)
            or len(options) < 2
            or not all(isinstance(item, str) and item for item in options)
        ):
            return fail("options_invalid", "every question offers at least two named options")
        correct = question.get("correct_index")
        if (
            not isinstance(correct, int)
            or isinstance(correct, bool)
            or not 0 <= correct < len(options)
        ):
            return fail("correct_index_invalid", "the correct option exists")
    baseline = record.get("baseline_score")
    if baseline is None:
        return fail(
            "baseline_missing",
            "no learning gain is claimed without a baseline measured "
            "without the scene's teaching",
        )
    if not _is_score(baseline):
        return fail("baseline_out_of_range", "the baseline score is a fraction in range")
    post = record.get("post_score")
    if not _is_score(post):
        return fail("post_out_of_range", "the post-viewing score is a fraction in range")
    pre = record.get("pre_score")
    if pre is not None and not _is_score(pre):
        return fail("pre_out_of_range", "the pre-viewing score is a fraction in range")
    gain = float(post) - float(baseline)
    claimed = record.get("claimed_gain")
    if claimed is not None:
        if not isinstance(claimed, (int, float)) or isinstance(claimed, bool):
            return fail("claimed_gain_invalid", "a claimed gain is a number")
        if abs(float(claimed) - gain) > GAIN_TOLERANCE:
            return fail("claimed_gain_mismatch", "the claimed gain equals post minus baseline")
        if float(claimed) > 1.0 - float(baseline) + GAIN_TOLERANCE:
            return fail("gain_exceeds_headroom", "gain never exceeds the baseline headroom")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
        "question_count": len(questions),
        "baseline_score": float(baseline),
        "post_score": float(post),
        "learning_gain": gain,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_teach_quiz_eval(params.get("record"))
    report_path = out_dir / "teach_quiz_eval_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_teach_quiz_eval_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.teach_quiz_eval_gate",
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
                "Teach-quiz evaluation gate: declared questions, mandatory "
                "baseline, learning gain recomputed as post minus baseline, "
                "no gain claimed from the post score alone."
            ),
        )
    )
    return ["qa.teach_quiz_eval_gate"]


__all__ = [
    "GAIN_TOLERANCE",
    "MIN_QUESTIONS",
    "check_teach_quiz_eval",
    "register_teach_quiz_eval_gate_capabilities_once",
]
