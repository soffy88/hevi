"""Digital-human-real graft tests.

Four clean-room method gates plus four fake schemas:
second-level storyboard format, segment pose handoff,
gaze/small-detail coverage, and speech-rate budgeting by
model profile. Gates judge declared plans only; no video is
generated, no voice is cloned, and no paid model is called.
"""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.gaze_detail_coverage_gate import (
    check_gaze_detail_coverage,
)
from hevi.capabilities.gaze_detail_coverage_schema import (
    compile_gaze_detail_coverage,
)
from hevi.capabilities.second_level_storyboard_gate import (
    check_second_level_storyboard,
)
from hevi.capabilities.second_level_storyboard_schema import (
    compile_second_level_storyboard,
)
from hevi.capabilities.segment_pose_handoff_gate import (
    check_segment_pose_handoff,
)
from hevi.capabilities.segment_pose_handoff_schema import (
    compile_segment_pose_handoff,
)
from hevi.capabilities.speech_rate_budget_gate import (
    check_speech_rate_budget,
)
from hevi.capabilities.speech_rate_budget_schema import (
    compile_speech_rate_budget,
)


def _storyboard_plan() -> dict:
    segment = {
        "dialogue": "大家好我是小宋今天聊聊",
        "expression": "smile reaching the eyes",
        "gaze": "camera",
        "action": "small nod, hands resting on the table",
    }
    return {
        "total_duration_sec": 10.0,
        "segments": [
            {"start_sec": 0.0, "end_sec": 2.5, **segment},
            {"start_sec": 2.5, "end_sec": 5.0, **segment},
            {"start_sec": 5.0, "end_sec": 7.5, **segment},
            {"start_sec": 7.5, "end_sec": 10.0, **segment},
        ],
    }


def _pose(body: str = "front", left: str = "table", right: str = "table",
          gaze: str = "camera", props: list | None = None) -> dict:
    return {
        "body_facing": body,
        "left_hand": left,
        "right_hand": right,
        "gaze_target": gaze,
        "props": props or [],
    }


def _pose_plan() -> dict:
    return {
        "segments": [
            {
                "start_pose": _pose(),
                "end_pose": _pose(right="raised"),
                "return_to_rest": True,
            },
            {
                "start_pose": _pose(right="raised"),
                "end_pose": _pose(right="holding_cup", props=["cup"]),
                "return_to_rest": True,
            },
            {
                "start_pose": _pose(right="holding_cup", props=["cup"]),
                "end_pose": _pose(),
                "return_to_rest": True,
            },
        ]
    }


def _gaze_segment(gaze: str = "camera", away: float = 0.0) -> dict:
    return {
        "gaze_target": gaze,
        "gaze_away_sec": away,
        "eyes_lead_head": True,
        "reaction_delay_sec": 0.5,
        "mouth_relax_between_sentences": True,
        "hand_rest_position": "table edge",
        "small_details": ["lip_press"],
    }


def _gaze_plan() -> dict:
    return {
        "segments": [
            _gaze_segment(),
            _gaze_segment("danmaku", 1.0),
            _gaze_segment(),
            _gaze_segment(),
        ]
    }


def _speech_plan(profile: str = "wan_family", repeats: int = 12) -> dict:
    sentence = "这款杯子保温效果真的很好用。"
    return {
        "model_profile": profile,
        "total_duration_sec": 40.0,
        "dialogue": sentence * repeats,
        "lip_closure_checked": True,
        "pauses": (
            [{"tier": "sentence", "seconds": 0.65}] * 6
            + [{"tier": "comma", "seconds": 0.25}] * 4
        ),
    }


def test_storyboard_plan_passes() -> None:
    report = check_second_level_storyboard(_storyboard_plan())
    assert report["verdict"] == "pass"
    assert report["segment_count"] == 4
    assert report["segments"][0]["dialogue_chars"] == 11


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p["segments"][0].update(start_sec=0.5),
         "first_segment_not_zero"),
        (lambda p: p["segments"][1].update(start_sec=2.6),
         "segments_not_continuous"),
        (lambda p: p["segments"][0].update(end_sec=6.0),
         "segment_duration_out_of_range"),
        (lambda p: p["segments"][0].update(expression=""),
         "segment_field_missing"),
        (lambda p: p["segments"][0].update(dialogue="好"),
         "segment_dialogue_density_implausible"),
        (lambda p: p.update(total_duration_sec=11.0),
         "duration_sum_mismatch"),
        (lambda p: p.update(api_key="x"), "secret_in_plan"),
    ],
)
def test_storyboard_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_storyboard_plan())
    mutate(plan)
    report = check_second_level_storyboard(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_pose_plan_passes() -> None:
    report = check_segment_pose_handoff(_pose_plan())
    assert report["verdict"] == "pass"
    assert report["handoff_count"] == 2
    assert report["teleport_risks"] == []


def test_pose_declared_cut_marks_teleport_risk() -> None:
    plan = _pose_plan()
    plan["segments"][1]["start_pose"] = _pose(body="side")
    plan["segments"][1]["cut_from_previous"] = True
    report = check_segment_pose_handoff(plan)
    assert report["verdict"] == "pass"
    assert len(report["teleport_risks"]) == 1
    assert "body_facing" in report["teleport_risks"][0]["fields"]


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p["segments"][1].update(start_pose=_pose()),
         "pose_handoff_mismatch"),
        (lambda p: p["segments"][0].update(return_to_rest=False),
         "action_not_returned"),
        (lambda p: p["segments"][0]["start_pose"].update(left_hand=""),
         "pose_incomplete"),
        (lambda p: p["segments"][2].update(
            start_pose=_pose(right="holding_cup", props=[])),
         "pose_handoff_mismatch"),
    ],
)
def test_pose_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_pose_plan())
    mutate(plan)
    report = check_segment_pose_handoff(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_gaze_plan_passes() -> None:
    report = check_gaze_detail_coverage(_gaze_plan())
    assert report["verdict"] == "pass"
    assert report["camera_share"] == 0.75
    assert report["detail_coverage"] == 1.0


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p["segments"][0].update(gaze_target="window"),
         "gaze_target_unknown"),
        (lambda p: p["segments"][1].update(gaze_away_sec=2.5),
         "gaze_away_out_of_range"),
        (lambda p: p["segments"][0].update(gaze_away_sec=1.0),
         "gaze_away_on_camera"),
        (lambda p: p["segments"][0].update(eyes_lead_head=False),
         "eyes_lead_head_undeclared"),
        (lambda p: p["segments"][0].update(reaction_delay_sec=0.0),
         "reaction_delay_out_of_range"),
        (lambda p: p["segments"][0].update(
            mouth_relax_between_sentences=False),
         "mouth_relax_undeclared"),
        (lambda p: p["segments"][0].update(hand_rest_position=""),
         "hand_rest_missing"),
        (lambda p: p["segments"][0].update(small_details=[]),
         "small_detail_missing"),
        (lambda p: p["segments"][0].update(small_details=["wink"]),
         "small_detail_unknown"),
        (lambda p: p.update(segments=[
            _gaze_segment("danmaku", 1.0),
            _gaze_segment("product", 1.0),
            _gaze_segment(),
        ]), "camera_share_too_low"),
    ],
)
def test_gaze_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_gaze_plan())
    mutate(plan)
    report = check_gaze_detail_coverage(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_speech_wan_profile_passes() -> None:
    report = check_speech_rate_budget(_speech_plan())
    assert report["verdict"] == "pass"
    assert report["dialogue_chars"] == 156
    assert 4.0 <= report["chars_per_sec"] <= 5.0
    assert report["calibration"].startswith("uncalibrated")


def test_speech_seedance_profile_passes() -> None:
    report = check_speech_rate_budget(_speech_plan("seedance", repeats=9))
    assert report["verdict"] == "pass"
    assert 3.0 <= report["chars_per_sec"] <= 3.5


def test_speech_same_script_fails_other_profile() -> None:
    # The wan-paced script is too fast for the seedance band:
    # rate thresholds are profile-bound, never universal.
    report = check_speech_rate_budget(_speech_plan("seedance", repeats=12))
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == "speech_rate_out_of_profile"


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p.update(model_profile="unknown"),
         "model_profile_unknown"),
        (lambda p: p.update(dialogue="这是一个明显超过十五个字还没有停顿的长句子啊。"),
         "sentence_too_long"),
        (lambda p: p.update(lip_closure_checked=False),
         "lip_closure_unchecked"),
        (lambda p: p.update(pauses=[{"tier": "comma", "seconds": 0.9}]),
         "pause_seconds_out_of_tier"),
        (lambda p: p.update(pauses=[{"tier": "comma", "seconds": 0.25}]),
         "breathing_room_out_of_range"),
        (lambda p: p.update(pauses=[]), "pauses_missing"),
    ],
)
def test_speech_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_speech_plan())
    mutate(plan)
    report = check_speech_rate_budget(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_schemas_are_contract_only() -> None:
    contracts = [
        compile_second_level_storyboard(_storyboard_plan()),
        compile_segment_pose_handoff(_pose_plan()),
        compile_gaze_detail_coverage(_gaze_plan()),
        compile_speech_rate_budget(_speech_plan()),
    ]
    for contract in contracts:
        assert contract["executed_here"] is False
        assert contract["output_file"] is None


def test_schemas_reject_bad_shapes() -> None:
    with pytest.raises(CapabilityError):
        compile_second_level_storyboard({"segments": []})
    with pytest.raises(CapabilityError):
        compile_segment_pose_handoff({"segments": [{"start_pose": {}}]})
    with pytest.raises(CapabilityError):
        compile_gaze_detail_coverage({"segments": [{"gaze_target": ""}]})
    with pytest.raises(CapabilityError):
        compile_speech_rate_budget({"model_profile": "unknown"})
