"""Tests for the muse-ugc-skills graft.

Every capability gets a positive case and at least one
negative case. The registration test asserts all eight
names are present exactly once. The gates drive real
logic: the UGC line (user-sourced claims, segment
pacing, A-roll versus generation tables, product
fidelity, pitfall discipline, no auto-publish), the
review graduation ledger (checkable user-sourced
rules, two clean films to graduate, one veto to
return), the review contact sheet (both references,
frame timestamps, grid fit, separate verdicts), and
the photo reverse discipline (authorization first,
word and detail bands, no guessed attributes, text
only, de-identified). The schema (B) tests assert
``compile_*`` returns a contract declaring
``executed_here`` false and ``output_file`` None on a
well-formed input, and raises ``CapabilityError`` on
any shape violation. No test runs a model, calls an
LLM, spends anything, or reads any media.
"""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.ugc_line_gate import check_ugc_line
from hevi.capabilities.ugc_line_schema import compile_ugc_line
from hevi.capabilities.ugc_photo_reverse_gate import check_ugc_photo_reverse
from hevi.capabilities.ugc_photo_reverse_schema import compile_ugc_photo_reverse
from hevi.capabilities.ugc_review_contact_sheet_gate import (
    check_ugc_review_contact_sheet,
)
from hevi.capabilities.ugc_review_contact_sheet_schema import (
    compile_ugc_review_contact_sheet,
)
from hevi.capabilities.ugc_review_graduation_gate import (
    check_ugc_review_graduation,
)
from hevi.capabilities.ugc_review_graduation_schema import (
    compile_ugc_review_graduation,
)

EXPECTED_UGC_NAMES = {
    "qa.ugc_line_gate",
    "qa.ugc_review_graduation_gate",
    "qa.ugc_review_contact_sheet_gate",
    "qa.ugc_photo_reverse_gate",
    "video.ugc_line_schema",
    "video.ugc_review_graduation_schema",
    "video.ugc_review_contact_sheet_schema",
    "video.ugc_photo_reverse_schema",
}


def test_registration_names_present_once() -> None:
    names = [c.name for c in list_capabilities() if c.name in EXPECTED_UGC_NAMES]
    assert sorted(names) == sorted(EXPECTED_UGC_NAMES)
    assert len(names) == len(set(names)) == 8


def _line_plan() -> dict:
    return {
        "structure": "hook_story_offer",
        "product_claims": [
            {"text": "holds a full charge for two days", "source": "user_supplied"},
        ],
        "segments": [
            {"duration_s": 8.0, "script_chars": 150},
            {"duration_s": 10.0, "script_chars": 190},
        ],
        "a_roll_shots": [
            {"shot_id": "s1"},
            {"shot_id": "s2"},
            {"shot_id": "s3"},
        ],
        "generation_segments": [
            {"covers_shot_ids": ["s1", "s2"]},
            {"covers_shot_ids": ["s3"]},
        ],
        "product_fidelity": {
            "packaging_checked": True,
            "label_text_checked": True,
            "mirror_checked": True,
            "packaging_warped": False,
            "label_text_garbled": False,
            "mirrored_lettering": False,
        },
        "pitfalls": {
            "single_mother_image": True,
            "seeded_from_previous_segment_frame": False,
            "first_frame": {
                "eyes_open": True,
                "full_face_visible": True,
                "expression": "neutral",
            },
            "fine_finger_actions": [],
            "reveal_hold_s": 2.5,
            "prompt_language": "en",
        },
        "real_person": True,
        "portrait_consent_passed": True,
        "auto_publish": False,
    }


def test_ugc_line_passes() -> None:
    report = check_ugc_line(_line_plan())
    assert report["verdict"] == "pass"
    assert report["executed_here"] is False


def test_ugc_line_rejects_invented_claim() -> None:
    plan = _line_plan()
    plan["product_claims"][0]["source"] = "agent_inferred"
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_long_segment() -> None:
    plan = _line_plan()
    plan["segments"][0]["duration_s"] = 12.0
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_fast_pacing() -> None:
    plan = _line_plan()
    plan["segments"][0]["script_chars"] = 300
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_unmapped_generation() -> None:
    plan = _line_plan()
    plan["generation_segments"][0]["covers_shot_ids"] = ["nope"]
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_mirrored_lettering() -> None:
    plan = _line_plan()
    plan["product_fidelity"]["mirrored_lettering"] = True
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_previous_frame_seed() -> None:
    plan = _line_plan()
    plan["pitfalls"]["seeded_from_previous_segment_frame"] = True
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_fine_finger_actions() -> None:
    plan = _line_plan()
    plan["pitfalls"]["fine_finger_actions"] = ["threading a needle"]
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_auto_publish() -> None:
    plan = _line_plan()
    plan["auto_publish"] = True
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_rejects_missing_consent() -> None:
    plan = _line_plan()
    plan["portrait_consent_passed"] = False
    assert check_ugc_line(plan)["verdict"] == "fail"


def test_ugc_line_schema_contract() -> None:
    contract = compile_ugc_line(_line_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["a_roll_shot_count"] == 3
    assert contract["generation_segment_count"] == 2


def test_ugc_line_schema_rejects_bad_shape() -> None:
    plan = _line_plan()
    plan["structure"] = "freestyle"
    with pytest.raises(CapabilityError):
        compile_ugc_line(plan)


def _graduation_plan() -> dict:
    return {
        "steps": [
            {
                "step_id": "script",
                "status": "graduated",
                "consecutive_clean_films": 3,
                "last_event_veto": False,
                "rules": [
                    {
                        "rule_id": "r1",
                        "checkable": True,
                        "source": "user_feedback",
                    },
                ],
            },
            {
                "step_id": "first_frame",
                "status": "confirming",
                "consecutive_clean_films": 1,
                "last_event_veto": True,
                "rules": [],
            },
        ],
    }


def test_graduation_passes() -> None:
    assert check_ugc_review_graduation(_graduation_plan())["verdict"] == "pass"


def test_graduation_rejects_early_graduation() -> None:
    plan = _graduation_plan()
    plan["steps"][0]["consecutive_clean_films"] = 1
    assert check_ugc_review_graduation(plan)["verdict"] == "fail"


def test_graduation_rejects_vetoed_graduated() -> None:
    plan = _graduation_plan()
    plan["steps"][0]["last_event_veto"] = True
    assert check_ugc_review_graduation(plan)["verdict"] == "fail"


def test_graduation_rejects_uncheckable_rule() -> None:
    plan = _graduation_plan()
    plan["steps"][0]["rules"][0]["checkable"] = False
    assert check_ugc_review_graduation(plan)["verdict"] == "fail"


def test_graduation_rejects_invented_rule() -> None:
    plan = _graduation_plan()
    plan["steps"][0]["rules"][0]["source"] = "agent_inferred"
    assert check_ugc_review_graduation(plan)["verdict"] == "fail"


def test_graduation_schema_contract() -> None:
    contract = compile_ugc_review_graduation(_graduation_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["graduated_step_count"] == 1


def test_graduation_schema_rejects_bad_shape() -> None:
    with pytest.raises(CapabilityError):
        compile_ugc_review_graduation({"steps": []})


def _sheet_plan() -> dict:
    return {
        "mother_image_ref": "mother.png",
        "product_image_ref": "product.png",
        "segment_duration_s": 8.0,
        "frame_timestamps_s": [0.5, 2.0, 4.0, 6.0, 7.5],
        "grid": {"cols": 4, "rows": 2},
        "identity_verdict": "pass",
        "product_verdict": "pass",
        "overall_verdict": "pass",
        "reviewer": "soffy",
    }


def test_contact_sheet_passes() -> None:
    assert check_ugc_review_contact_sheet(_sheet_plan())["verdict"] == "pass"


def test_contact_sheet_rejects_missing_reference() -> None:
    plan = _sheet_plan()
    plan["product_image_ref"] = ""
    assert check_ugc_review_contact_sheet(plan)["verdict"] == "fail"


def test_contact_sheet_rejects_frame_outside() -> None:
    plan = _sheet_plan()
    plan["frame_timestamps_s"] = [0.5, 2.0, 9.0]
    assert check_ugc_review_contact_sheet(plan)["verdict"] == "fail"


def test_contact_sheet_rejects_small_grid() -> None:
    plan = _sheet_plan()
    plan["grid"] = {"cols": 2, "rows": 2}
    assert check_ugc_review_contact_sheet(plan)["verdict"] == "fail"


def test_contact_sheet_rejects_contradictory_pass() -> None:
    plan = _sheet_plan()
    plan["identity_verdict"] = "fail"
    assert check_ugc_review_contact_sheet(plan)["verdict"] == "fail"


def test_contact_sheet_schema_contract() -> None:
    contract = compile_ugc_review_contact_sheet(_sheet_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["frame_count"] == 5


def test_contact_sheet_schema_rejects_bad_shape() -> None:
    plan = copy.deepcopy(_sheet_plan())
    plan["overall_verdict"] = "maybe"
    with pytest.raises(CapabilityError):
        compile_ugc_review_contact_sheet(plan)


def _reverse_plan() -> dict:
    return {
        "portrait_consent_passed": True,
        "prompt_word_count": 400,
        "prompt_language": "en",
        "identity_details": [
            "shoulder-length straight hair",
            "small mole below left eye",
            "round glasses",
            "cream cardigan",
            "canvas tote",
            "silver rangefinder camera",
        ],
        "guessed_identity": False,
        "guessed_age": False,
        "guessed_ethnicity": False,
        "reference_image_attached": False,
        "resembles_reference_person": False,
        "deidentified": True,
    }


def test_photo_reverse_passes() -> None:
    assert check_ugc_photo_reverse(_reverse_plan())["verdict"] == "pass"


def test_photo_reverse_rejects_missing_consent() -> None:
    plan = _reverse_plan()
    plan["portrait_consent_passed"] = False
    assert check_ugc_photo_reverse(plan)["verdict"] == "fail"


def test_photo_reverse_rejects_word_count_band() -> None:
    plan = _reverse_plan()
    plan["prompt_word_count"] = 200
    assert check_ugc_photo_reverse(plan)["verdict"] == "fail"


def test_photo_reverse_rejects_few_details() -> None:
    plan = _reverse_plan()
    plan["identity_details"] = plan["identity_details"][:3]
    assert check_ugc_photo_reverse(plan)["verdict"] == "fail"


def test_photo_reverse_rejects_guessed_age() -> None:
    plan = _reverse_plan()
    plan["guessed_age"] = True
    assert check_ugc_photo_reverse(plan)["verdict"] == "fail"


def test_photo_reverse_rejects_attached_reference() -> None:
    plan = _reverse_plan()
    plan["reference_image_attached"] = True
    assert check_ugc_photo_reverse(plan)["verdict"] == "fail"


def test_photo_reverse_rejects_resemblance() -> None:
    plan = _reverse_plan()
    plan["resembles_reference_person"] = True
    assert check_ugc_photo_reverse(plan)["verdict"] == "fail"


def test_photo_reverse_schema_contract() -> None:
    contract = compile_ugc_photo_reverse(_reverse_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["identity_detail_count"] == 6


def test_photo_reverse_schema_rejects_bad_shape() -> None:
    plan = _reverse_plan()
    plan["deidentified"] = False
    with pytest.raises(CapabilityError):
        compile_ugc_photo_reverse(plan)
