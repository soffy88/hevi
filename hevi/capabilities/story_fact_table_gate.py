"""Story fact table gate (``qa.story_fact_table_gate``).

Writing starts from a fact table, not from a draft. Every
fact the piece relies on is listed first with a grade:
documented (a source stands behind it), contested (sources
disagree and the piece says so), or dramatized (shaped for
telling and never presented as record). Exact numbers and
quoted words need a named source at any grade below
documented they are refused outright: a precise figure or a
verbatim quote may not be invented to sound researched. The
timeline runs in order, the finished script lands within
five percent of its target length, and a duplicate check
compares the script against hevi own earlier drafts by
character shingles; a near-copy of an own draft fails, and
no outside corpus is consulted or carried for the check.

Clean-room restatement of the fact-first method measured in
the upstream read-only checkout (see
``STORY_STUDIO_ATTRIBUTION.md``). This gate judges the shape
and the discipline of a fact table and script. It writes no
script, calls no model, and spends nothing.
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

GRADES = ("documented", "contested", "dramatized")
LENGTH_TOLERANCE = 0.05
SHINGLE_SIZE = 8
DUPLICATE_THRESHOLD = 0.60


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _spoken_chars(text: str) -> int:
    return sum(1 for ch in text if not ch.isspace())


def _shingles(text: str) -> set[str]:
    compact = "".join(ch for ch in text if not ch.isspace())
    if len(compact) < SHINGLE_SIZE:
        return {compact} if compact else set()
    return {compact[i : i + SHINGLE_SIZE] for i in range(len(compact) - SHINGLE_SIZE + 1)}


def check_story_fact_table(payload: Any) -> dict[str, Any]:
    """Validate a fact table plus script. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(payload, dict):
        return fail("payload_not_object", "payload must be an object")
    facts = payload.get("facts")
    if not isinstance(facts, list) or not facts:
        return fail(
            "facts_missing",
            "the fact table comes first; at least one fact is required",
        )
    seen: set[str] = set()
    grade_counts = dict.fromkeys(GRADES, 0)
    for fact in facts:
        if not isinstance(fact, dict):
            return fail("fact_not_object", "every fact must be an object")
        fact_id = fact.get("id")
        if not _non_empty(fact_id):
            return fail("fact_id_missing", "every fact needs an id")
        if fact_id in seen:
            return fail("fact_id_duplicate", "fact ids must be unique")
        seen.add(fact_id)
        if not _non_empty(fact.get("statement")):
            return fail("statement_missing", "every fact states what it claims")
        grade = fact.get("grade")
        if grade not in GRADES:
            return fail(
                "grade_unknown",
                "grade must be documented, contested, or dramatized",
            )
        grade_counts[grade] += 1
        if grade == "documented" and not _non_empty(fact.get("source")):
            return fail(
                "documented_without_source",
                "a documented fact names the source standing behind it",
            )
        if grade == "contested" and not _non_empty(fact.get("disagreement")):
            return fail(
                "contested_without_disagreement",
                "a contested fact states where the sources disagree",
            )
        precision_claim = fact.get("exact_number") is True or fact.get("verbatim_quote") is True
        if precision_claim and (grade != "documented" or not _non_empty(fact.get("source"))):
            return fail(
                "precision_without_source",
                "exact numbers and verbatim quotes need a documented "
                "source; precision may not be invented",
            )
    timeline = payload.get("timeline")
    if timeline is not None:
        if not isinstance(timeline, list) or not timeline:
            return fail("timeline_invalid", "timeline must be a non-empty list")
        prev_year: float | None = None
        for entry in timeline:
            if not isinstance(entry, dict):
                return fail("timeline_entry_not_object", "timeline entries are objects")
            year = entry.get("year")
            if not _num(year):
                return fail("timeline_year_missing", "every timeline entry has a year")
            if entry.get("fact_id") not in seen:
                return fail(
                    "timeline_fact_unknown",
                    "timeline entries point at facts in the table",
                )
            if prev_year is not None and float(year) < prev_year:
                return fail("timeline_out_of_order", "the timeline runs in order")
            prev_year = float(year)
    script = payload.get("script")
    target = payload.get("target_chars")
    script_chars: int | None = None
    if script is not None or target is not None:
        if not _non_empty(script):
            return fail("script_missing", "a length check needs the script text")
        if not _num(target) or target <= 0:
            return fail("target_invalid", "target_chars must be a positive number")
        script_chars = _spoken_chars(str(script))
        deviation = abs(script_chars - float(target)) / float(target)
        if deviation > LENGTH_TOLERANCE:
            return fail(
                "length_out_of_tolerance",
                "the script lands within five percent of its target length",
            )
    worst_overlap = 0.0
    own_drafts = payload.get("own_drafts")
    if own_drafts is not None:
        if not _non_empty(script):
            return fail(
                "duplicate_check_without_script",
                "the duplicate check compares the script against own drafts",
            )
        if not isinstance(own_drafts, list):
            return fail("own_drafts_invalid", "own_drafts must be a list of texts")
        script_shingles = _shingles(str(script))
        for draft in own_drafts:
            if not isinstance(draft, str):
                return fail("own_draft_not_text", "own drafts are plain texts")
            draft_shingles = _shingles(draft)
            if not script_shingles or not draft_shingles:
                continue
            overlap = len(script_shingles & draft_shingles) / min(
                len(script_shingles), len(draft_shingles)
            )
            worst_overlap = max(worst_overlap, overlap)
        if worst_overlap >= DUPLICATE_THRESHOLD:
            return fail(
                "near_duplicate_of_own_draft",
                "the script is a near-copy of an earlier own draft",
            )
    return {
        "verdict": "pass",
        "issues": issues,
        "fact_count": len(facts),
        "grade_counts": grade_counts,
        "script_chars": script_chars,
        "worst_own_draft_overlap": round(worst_overlap, 4),
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_story_fact_table(params.get("payload"))
    report_path = out_dir / "story_fact_table_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_story_fact_table_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.story_fact_table_gate",
            kind="line",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"payload": {"type": "object"}},
                "required": ["payload"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "story fact table gate: fact table before writing, "
                "documented/contested/dramatized grading, exact numbers "
                "and verbatim quotes need a documented source, ordered "
                "timeline, script within five percent of target, "
                "shingle duplicate check against own drafts only."
            ),
        )
    )
    return ["qa.story_fact_table_gate"]


__all__ = [
    "DUPLICATE_THRESHOLD",
    "GRADES",
    "LENGTH_TOLERANCE",
    "check_story_fact_table",
    "register_story_fact_table_gate_capabilities_once",
]
