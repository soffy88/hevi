"""Code2Video critic graft tests (clean-room, method only)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.critic_feedback_gate import check_critic_feedback
from hevi.capabilities.critic_feedback_schema import compile_critic_feedback
from hevi.capabilities.critic_revision_loop_gate import check_critic_revision_loop
from hevi.capabilities.critic_revision_loop_schema import compile_critic_revision_loop
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.teach_quiz_eval_gate import check_teach_quiz_eval
from hevi.capabilities.teach_quiz_eval_schema import compile_teach_quiz_eval
from hevi.capabilities.visual_anchor_table_gate import check_visual_anchor_table
from hevi.capabilities.visual_anchor_table_schema import compile_visual_anchor_table

SHA = "a" * 64
SHA2 = "b" * 64


def anchor_record() -> dict:
    return {
        "scene_id": "s1",
        "grid": {"cols": 6, "rows": 6},
        "anchors": [
            {"element": "title", "area": "A1-F1"},
            {"element": "diagram", "area": "A2-D5", "z_layer": 1},
            {"element": "label", "cell": "E3", "scale_factor": 1.2},
        ],
    }


def feedback_record() -> dict:
    return {
        "scene_id": "s1",
        "round": 1,
        "anchor_elements": ["title", "diagram", "label"],
        "parse_mode": "structured",
        "status": "issues",
        "improvements": [
            {
                "element": "label",
                "problem": "label overlaps the diagram edge",
                "solution": "move label to F3",
            }
        ],
    }


def loop_record() -> dict:
    return {
        "scene_id": "s1",
        "max_rounds": 2,
        "rounds": [
            {
                "round": 1,
                "verdict": "issues",
                "backup_sha256": SHA,
                "improvement_keys": ["label-overlap"],
            },
            {
                "round": 2,
                "verdict": "clean",
                "backup_sha256": SHA2,
                "restored_from_backup": True,
                "improvement_keys": [],
            },
        ],
        "outcome": "accepted",
    }


def quiz_record() -> dict:
    return {
        "concept": "refraction",
        "questions": [
            {"id": "q1", "options": ["toward", "away"], "correct_index": 0},
            {"id": "q2", "options": ["faster", "slower"], "correct_index": 1},
            {"id": "q3", "options": ["same", "changes"], "correct_index": 1},
        ],
        "baseline_score": 0.4,
        "post_score": 0.9,
        "claimed_gain": 0.5,
    }


def codes(report: dict) -> list[str]:
    return [issue["code"] for issue in report["issues"]]


# --- visual anchor table gate ---


def test_anchor_table_passes() -> None:
    report = check_visual_anchor_table(anchor_record())
    assert report["ok"] is True
    assert report["anchor_count"] == 3


def test_anchor_overlap_without_layers_fails() -> None:
    record = anchor_record()
    record["anchors"][2] = {"element": "label", "cell": "B3"}
    assert codes(check_visual_anchor_table(record)) == ["anchors_overlap"]


def test_anchor_overlap_with_distinct_layers_passes() -> None:
    record = anchor_record()
    record["anchors"][2] = {"element": "label", "cell": "B3", "z_layer": 2}
    assert check_visual_anchor_table(record)["ok"] is True


def test_anchor_cell_outside_grid_fails() -> None:
    record = anchor_record()
    record["anchors"][2] = {"element": "label", "cell": "G3"}
    assert codes(check_visual_anchor_table(record)) == ["cell_outside_grid"]


def test_anchor_duplicate_element_fails() -> None:
    record = anchor_record()
    record["anchors"].append({"element": "title", "cell": "F6"})
    assert codes(check_visual_anchor_table(record)) == ["element_duplicated"]


def test_anchor_unordered_area_fails() -> None:
    record = anchor_record()
    record["anchors"][0] = {"element": "title", "area": "F1-A1"}
    assert codes(check_visual_anchor_table(record)) == ["area_corners_unordered"]


def test_anchor_scale_out_of_band_fails() -> None:
    record = anchor_record()
    record["anchors"][2]["scale_factor"] = 9.0
    assert codes(check_visual_anchor_table(record)) == ["scale_out_of_band"]


def test_anchor_execution_claim_fails() -> None:
    record = anchor_record()
    record["executed_here"] = True
    assert codes(check_visual_anchor_table(record)) == ["record_claims_execution"]


# --- critic feedback gate ---


def test_feedback_issues_passes() -> None:
    report = check_critic_feedback(feedback_record())
    assert report["ok"] is True
    assert report["improvement_count"] == 1


def test_feedback_clean_passes() -> None:
    record = feedback_record()
    record["status"] = "clean"
    record["improvements"] = []
    assert check_critic_feedback(record)["ok"] is True


def test_feedback_unavailable_never_passes() -> None:
    record = feedback_record()
    record["status"] = "unavailable"
    record["improvements"] = []
    assert codes(check_critic_feedback(record)) == ["critic_unavailable"]


def test_feedback_unparseable_never_passes() -> None:
    record = feedback_record()
    record["parse_mode"] = "failed"
    record["status"] = "clean"
    record["improvements"] = []
    assert codes(check_critic_feedback(record)) == ["critic_reply_unparseable"]


def test_feedback_unanchored_element_fails() -> None:
    record = feedback_record()
    record["improvements"][0]["element"] = "subtitle"
    assert codes(check_critic_feedback(record)) == ["element_not_anchored"]


def test_feedback_missing_solution_fails() -> None:
    record = feedback_record()
    record["improvements"][0]["solution"] = "  "
    assert codes(check_critic_feedback(record)) == ["solution_missing"]


def test_feedback_clean_with_improvements_fails() -> None:
    record = feedback_record()
    record["status"] = "clean"
    assert codes(check_critic_feedback(record)) == ["clean_with_improvements"]


def test_feedback_duplicate_finding_fails() -> None:
    record = feedback_record()
    record["improvements"].append(copy.deepcopy(record["improvements"][0]))
    assert codes(check_critic_feedback(record)) == ["improvement_duplicated"]


# --- critic revision loop gate ---


def test_loop_accepted_passes() -> None:
    report = check_critic_revision_loop(loop_record())
    assert report["ok"] is True
    assert report["rounds_used"] == 2


def test_loop_retry_without_restore_fails() -> None:
    record = loop_record()
    record["rounds"][1]["restored_from_backup"] = False
    assert codes(check_critic_revision_loop(record)) == ["retry_without_restore"]


def test_loop_no_progress_fails_unless_rejected() -> None:
    record = loop_record()
    record["rounds"][1] = {
        "round": 2,
        "verdict": "issues",
        "backup_sha256": SHA2,
        "restored_from_backup": True,
        "improvement_keys": ["label-overlap"],
    }
    record["outcome"] = "exhausted_waived"
    record["waiver"] = {"by": "soffy", "reason": "ship it"}
    assert codes(check_critic_revision_loop(record)) == ["loop_made_no_progress"]
    record["outcome"] = "exhausted_rejected"
    del record["waiver"]
    assert check_critic_revision_loop(record)["ok"] is True


def test_loop_accepted_without_clean_fails() -> None:
    record = loop_record()
    record["rounds"] = record["rounds"][:1]
    assert codes(check_critic_revision_loop(record)) == ["accepted_without_clean_round"]


def test_loop_waiver_needs_name_and_reason() -> None:
    record = loop_record()
    record["rounds"][1] = {
        "round": 2,
        "verdict": "issues",
        "backup_sha256": SHA2,
        "restored_from_backup": True,
        "improvement_keys": ["title-crowded"],
    }
    record["outcome"] = "exhausted_waived"
    assert codes(check_critic_revision_loop(record)) == ["waiver_missing"]
    record["waiver"] = {"by": "soffy", "reason": "deadline"}
    assert check_critic_revision_loop(record)["ok"] is True


def test_loop_budget_exceeded_fails() -> None:
    record = loop_record()
    record["max_rounds"] = 1
    assert codes(check_critic_revision_loop(record)) == ["round_budget_exceeded"]


def test_loop_missing_backup_fails() -> None:
    record = loop_record()
    record["rounds"][0]["backup_sha256"] = "not-a-hash"
    assert codes(check_critic_revision_loop(record)) == ["backup_missing"]


# --- teach-quiz evaluation gate ---


def test_quiz_passes_and_recomputes_gain() -> None:
    report = check_teach_quiz_eval(quiz_record())
    assert report["ok"] is True
    assert report["learning_gain"] == pytest.approx(0.5)


def test_quiz_without_baseline_fails() -> None:
    record = quiz_record()
    del record["baseline_score"]
    assert codes(check_teach_quiz_eval(record)) == ["baseline_missing"]


def test_quiz_claimed_gain_mismatch_fails() -> None:
    record = quiz_record()
    record["claimed_gain"] = 0.9
    assert codes(check_teach_quiz_eval(record)) == ["claimed_gain_mismatch"]


def test_quiz_bad_correct_index_fails() -> None:
    record = quiz_record()
    record["questions"][0]["correct_index"] = 5
    assert codes(check_teach_quiz_eval(record)) == ["correct_index_invalid"]


def test_quiz_too_few_questions_fails() -> None:
    record = quiz_record()
    record["questions"] = record["questions"][:2]
    assert codes(check_teach_quiz_eval(record)) == ["questions_too_few"]


def test_quiz_score_out_of_range_fails() -> None:
    record = quiz_record()
    record["post_score"] = 1.4
    assert codes(check_teach_quiz_eval(record)) == ["post_out_of_range"]


# --- schemas ---


def test_schemas_compile_shape_only() -> None:
    assert compile_visual_anchor_table({"scene_id": "s1", "anchor_count": 3})[
        "executed_here"
    ] is False
    assert compile_critic_feedback({"scene_id": "s1", "status": "clean"})[
        "output_file"
    ] is None
    assert compile_critic_revision_loop({"scene_id": "s1", "outcome": "accepted"})[
        "contract"
    ] == "critic-revision-loop-v1"
    assert compile_teach_quiz_eval({"concept": "refraction", "question_count": 3})[
        "executed_here"
    ] is False


def test_schemas_refuse_execution_claims() -> None:
    with pytest.raises(CapabilityError):
        compile_visual_anchor_table(
            {"scene_id": "s1", "anchor_count": 3, "executed_here": True}
        )
    with pytest.raises(CapabilityError):
        compile_teach_quiz_eval({"concept": "x", "question_count": 3, "executed_here": True})


def test_registry_names_present() -> None:
    import hevi.capabilities as capabilities

    names = {cap.name for cap in capabilities.list_capabilities()}
    assert {
        "qa.visual_anchor_table_gate",
        "qa.critic_feedback_gate",
        "qa.critic_revision_loop_gate",
        "qa.teach_quiz_eval_gate",
        "video.visual_anchor_table_schema",
        "video.critic_feedback_schema",
        "video.critic_revision_loop_schema",
        "video.teach_quiz_eval_schema",
    } <= names
