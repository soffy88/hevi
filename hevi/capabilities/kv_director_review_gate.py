"""KV-to-video director review gate (``qa.kv_director_review_gate``).

A review record repairs a video one defect at a time and
keeps what is already accepted. Each issue names its
dimension (art direction and identity, acting and
emotion, motion grammar, environment, camera and
editing, sound, narrative, or product and brand), the
observed symptom, how the evidence was obtained
(observed directly, reported by the director, or
inferred), at least one possible cause plus a plausible
alternative, a decision (preserve, revise, accept, or
reject), and a priority (hard failure, commercially
meaningful improvement, or optional polish). A revision
states the exact before and after instruction and the
retest criterion. Only the affected shots change, and
an accepted shot is never changed silently: changing
one requires naming it explicitly with a reason. No
timestamps are invented for a clip that was never
supplied. When no hard failure remains, the record
either recommends stopping or states why work
continues: adequate output for the agreed quality tier
is a reason to stop, not to keep polishing. Evidence
is promoted on a ladder -- proposed, user-reported
tested, directly reviewed, controlled comparison --
and a controlled comparison needs its reference.

Clean-room restatement of the review method measured in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``). This gate
judges the shape and the review discipline of a record
declaration only; it calls no model, spends nothing,
and revises no video.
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

# The eight review dimensions.
DIMENSIONS = frozenset(
    {
        "art_direction_identity",
        "acting_emotion",
        "motion_grammar",
        "environment",
        "camera_editing",
        "sound",
        "narrative",
        "product_brand",
    }
)

# How the symptom was obtained.
EVIDENCE_TYPES = frozenset({"observed_directly", "reported_by_director", "inferred"})

# Confidence is mandatory for inferred symptoms.
CONFIDENCE_LEVELS = frozenset({"low", "medium", "high"})

# Decisions a review may take per issue.
DECISIONS = frozenset({"preserve", "revise", "accept", "reject"})

# Priorities, hardest first.
PRIORITIES = frozenset({"hard_failure", "commercial_improvement", "optional_polish"})

# The evidence promotion ladder.
EVIDENCE_LABELS = frozenset(
    {
        "proposed",
        "user_reported_tested",
        "directly_reviewed",
        "controlled_comparison",
    }
)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def check_kv_director_review(review: Any) -> dict[str, Any]:
    """Validate a director review and repair record.

    Verdicts are ``pass`` / ``fail`` only. The record
    fails when it is not an object, when no issues are
    recorded, when an issue names an unknown dimension,
    lacks a symptom, names an unknown evidence type,
    infers a symptom without a confidence level, names
    no possible cause or no alternative cause, takes an
    unknown decision or priority, revises without a
    before and after instruction or a retest criterion,
    invents a timestamp for a clip that was never
    supplied, changes a shot outside the affected set,
    changes an accepted shot without naming it
    explicitly, continues polishing with no hard failure
    and no stated reason, or claims a controlled
    comparison without a reference.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(review, dict):
        return fail("review_not_object", "review must be a JSON object")
    recorded = review.get("issues")
    if not isinstance(recorded, list) or not recorded:
        return fail("issues_missing", "at least one issue must be recorded")
    clip_supplied = review.get("clip_supplied") is True
    accepted_shots = review.get("accepted_shots", [])
    if not isinstance(accepted_shots, list):
        return fail("accepted_shots_shape", "accepted_shots must be a list")
    revised_accepted = review.get("explicitly_revised_accepted", [])
    if not isinstance(revised_accepted, list):
        return fail(
            "revised_accepted_shape",
            "explicitly_revised_accepted must be a list",
        )
    revised_accepted_shots: set[str] = set()
    for entry in revised_accepted:
        if not isinstance(entry, dict) or not _non_empty(entry.get("shot")):
            return fail(
                "revised_accepted_entry",
                "every explicitly revised accepted shot needs a shot id",
            )
        if not _non_empty(entry.get("reason")):
            return fail(
                "revised_accepted_without_reason",
                f"accepted shot {entry.get('shot')!r} is revised without a stated reason",
            )
        revised_accepted_shots.add(entry["shot"])
    has_hard_failure = False
    for index, issue in enumerate(recorded):
        if not isinstance(issue, dict):
            return fail("issue_not_object", f"issue {index} must be an object")
        if issue.get("dimension") not in DIMENSIONS:
            return fail(
                "issue_dimension_unknown",
                f"issue {index} dimension must be one of {sorted(DIMENSIONS)}",
            )
        if not _non_empty(issue.get("symptom")):
            return fail(
                "issue_symptom_missing",
                f"issue {index} needs an observed symptom",
            )
        evidence_type = issue.get("evidence_type")
        if evidence_type not in EVIDENCE_TYPES:
            return fail(
                "issue_evidence_type_unknown",
                f"issue {index} evidence_type must be observed_directly, "
                "reported_by_director, or inferred",
            )
        if evidence_type == "inferred" and issue.get("confidence") not in CONFIDENCE_LEVELS:
            return fail(
                "inferred_without_confidence",
                f"issue {index} is inferred and needs a confidence level of low, medium, or high",
            )
        causes = issue.get("possible_causes")
        if not isinstance(causes, list) or not causes:
            return fail(
                "issue_cause_missing",
                f"issue {index} needs at least one possible cause",
            )
        if not _non_empty(issue.get("alternative_cause")):
            return fail(
                "issue_alternative_missing",
                f"issue {index} needs a plausible alternative cause",
            )
        if issue.get("decision") not in DECISIONS:
            return fail(
                "issue_decision_unknown",
                f"issue {index} decision must be preserve, revise, accept, or reject",
            )
        priority = issue.get("priority")
        if priority not in PRIORITIES:
            return fail(
                "issue_priority_unknown",
                f"issue {index} priority must be hard_failure, "
                "commercial_improvement, or optional_polish",
            )
        if priority == "hard_failure":
            has_hard_failure = True
        if issue.get("decision") == "revise":
            if not _non_empty(issue.get("instruction_before")) or not _non_empty(
                issue.get("instruction_after")
            ):
                return fail(
                    "revise_without_before_after",
                    f"issue {index} revises without an exact before and after instruction",
                )
            if not _non_empty(issue.get("retest_criterion")):
                return fail(
                    "revise_without_retest",
                    f"issue {index} revises without a retest criterion",
                )
        if not clip_supplied and issue.get("shot_time") is not None:
            return fail(
                "invented_timestamp",
                f"issue {index} carries a shot_time but no clip was "
                "supplied; do not invent timestamps or observations",
            )
        affected = issue.get("affected_shots", [])
        changed = issue.get("changed_shots", [])
        if not isinstance(affected, list) or not isinstance(changed, list):
            return fail(
                "issue_shots_shape",
                f"issue {index} affected_shots and changed_shots must be lists",
            )
        for shot in changed:
            if shot not in affected:
                return fail(
                    "changed_shot_outside_scope",
                    f"issue {index} changes shot {shot!r}, which is not in the affected set",
                )
            if shot in accepted_shots and shot not in revised_accepted_shots:
                return fail(
                    "accepted_shot_changed",
                    f"issue {index} changes accepted shot {shot!r} without "
                    "naming it in explicitly_revised_accepted",
                )
        label = issue.get("evidence_label")
        if label not in EVIDENCE_LABELS:
            return fail(
                "issue_evidence_label_unknown",
                f"issue {index} evidence_label must be proposed, "
                "user_reported_tested, directly_reviewed, or "
                "controlled_comparison",
            )
        if label == "controlled_comparison" and not _non_empty(issue.get("comparison_ref")):
            return fail(
                "comparison_without_ref",
                f"issue {index} claims a controlled comparison without a comparison_ref",
            )
    if (
        not has_hard_failure
        and review.get("stop_recommended") is not True
        and not _non_empty(review.get("continue_reason"))
    ):
        return fail(
            "polish_without_stop_decision",
            "no hard failure remains: recommend stopping, or state why work continues",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_kv_director_review(params.get("review"))
    report_path = out_dir / "kv_director_review_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_kv_director_review_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.kv_director_review_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "review": {"type": "object"},
                },
                "required": ["review"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "kv-to-video director review gate: one defect at a time, "
                "cause plus alternative, revise with before/after and "
                "retest, accepted shots kept unless named explicitly, "
                "no invented timestamps, stop when no hard failure "
                "remains."
            ),
        )
    )
    return ["qa.kv_director_review_gate"]


__all__ = [
    "CONFIDENCE_LEVELS",
    "DECISIONS",
    "DIMENSIONS",
    "EVIDENCE_LABELS",
    "EVIDENCE_TYPES",
    "PRIORITIES",
    "check_kv_director_review",
    "register_kv_director_review_gate_capabilities_once",
]
