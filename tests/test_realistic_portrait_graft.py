"""Tests for the realistic-portrait graft (four gates, four schemas)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.portrait_first_frame_gate import check_portrait_first_frame
from hevi.capabilities.portrait_first_frame_schema import compile_portrait_first_frame
from hevi.capabilities.portrait_micro_performance_gate import (
    check_portrait_micro_performance,
)
from hevi.capabilities.portrait_micro_performance_schema import (
    compile_portrait_micro_performance,
)
from hevi.capabilities.portrait_multishot_asset_gate import (
    check_portrait_multishot_asset,
)
from hevi.capabilities.portrait_multishot_asset_schema import (
    compile_portrait_multishot_asset,
)
from hevi.capabilities.portrait_sound_prose_gate import check_portrait_sound_prose
from hevi.capabilities.portrait_sound_prose_schema import compile_portrait_sound_prose


def _micro_plan() -> dict:
    return {
        "subject": {
            "source": "authorized_portrait",
            "portrait_authorization_passed": True,
        },
        "prompt": {
            "face_shape_terms": [],
            "physical_facts": ["eyelids lower and rise", "shoulders settle on a breath"],
        },
        "timeline": {
            "fps": 30,
            "duration_sec": 8.0,
            "blinks": [
                {"at_sec": 0.5, "kind": "short"},
                {"at_sec": 2.1, "kind": "shallow"},
                {"at_sec": 4.4, "kind": "slow_close"},
                {"at_sec": 6.2, "kind": "short"},
            ],
            "chain_events": [
                {"part": "eyes", "at_sec": 1.0, "action": "gaze shifts left"},
                {"part": "head", "at_sec": 1.4, "action": "head follows the gaze"},
                {"part": "hair", "at_sec": 1.9, "action": "hair strand settles after"},
            ],
            "end_cut": "during_blink_recovery",
        },
        "head_turn": {"nose_direction": "left", "turn_direction": "left"},
        "negative_terms": {
            "categories": ["identity_drift", "frozen_stare", "background_warp"],
            "trimmed_to_image": True,
        },
    }


def test_micro_plan_passes() -> None:
    report = check_portrait_micro_performance(_micro_plan())
    assert report["verdict"] == "pass"
    assert report["blink_count"] == 4
    assert report["video_file"] is None


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (
            lambda p: p["subject"].update(portrait_authorization_passed=False),
            "portrait_authorization_missing",
        ),
        (
            lambda p: p["prompt"].update(face_shape_terms=["sharp jawline"]),
            "face_shape_terms_present",
        ),
        (lambda p: p["prompt"].update(physical_facts=[]), "physical_facts_missing"),
        (
            lambda p: p["timeline"]["blinks"][0].update(at_sec=0.51),
            "blink_off_frame_grid",
        ),
        (
            lambda p: p["timeline"].update(
                blinks=[
                    {"at_sec": 0.5, "kind": "short"},
                    {"at_sec": 1.0, "kind": "shallow"},
                    {"at_sec": 3.3, "kind": "short"},
                ]
            ),
            "blink_gap_out_of_band",
        ),
        (
            lambda p: p["timeline"].update(
                blinks=[
                    {"at_sec": 0.5, "kind": "short"},
                    {"at_sec": 2.5, "kind": "shallow"},
                    {"at_sec": 4.5, "kind": "short"},
                ]
            ),
            "blink_gaps_metronomic",
        ),
        (
            lambda p: p["timeline"].update(
                blinks=[
                    {"at_sec": 0.5, "kind": "short"},
                    {"at_sec": 2.1, "kind": "short"},
                    {"at_sec": 4.4, "kind": "short"},
                ]
            ),
            "blink_kinds_uniform",
        ),
        (
            lambda p: p["timeline"]["chain_events"][0].update(at_sec=2.0),
            "chain_order_wrong",
        ),
        (lambda p: p["timeline"].update(end_cut="frozen"), "end_cut_frozen"),
        (
            lambda p: p["head_turn"].update(turn_direction="right"),
            "turn_against_nose",
        ),
        (
            lambda p: p["negative_terms"].update(
                categories=["frozen_stare", "background_warp", "plastic_skin"]
            ),
            "identity_drift_uncovered",
        ),
        (
            lambda p: p["negative_terms"].update(trimmed_to_image=False),
            "negatives_not_trimmed",
        ),
    ],
)
def test_micro_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_micro_plan())
    mutate(plan)
    report = check_portrait_micro_performance(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_micro_schema_contract() -> None:
    contract = compile_portrait_micro_performance(_micro_plan())
    assert contract["contract"] == "portrait-micro-performance-v1"
    assert contract["executed_here"] is False
    bad = copy.deepcopy(_micro_plan())
    bad["prompt"]["face_shape_terms"] = ["high nose bridge"]
    with pytest.raises(CapabilityError):
        compile_portrait_micro_performance(bad)


def _frame_record() -> dict:
    return {
        "subject": {
            "source": "real_person",
            "portrait_authorization_passed": True,
        },
        "frame": {"width_px": 1080, "height_px": 1920},
        "faces": [{"id": "f1", "is_subject": True}],
        "ui_chrome_present": False,
        "watermark": {"kind": "none"},
        "nose_direction": "left",
        "elements": [
            {"name": "subject", "kind": "person", "keep": True},
            {"name": "window light", "kind": "lighting", "keep": True},
            {"name": "wall poster text", "kind": "text", "keep": False},
        ],
    }


def test_frame_record_passes() -> None:
    report = check_portrait_first_frame(_frame_record())
    assert report["verdict"] == "pass"
    assert report["face_count"] == 1
    assert report["kept_count"] == 2


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (
            lambda r: r["subject"].update(portrait_authorization_passed=False),
            "portrait_authorization_missing",
        ),
        (lambda r: r["frame"].update(width_px=480), "frame_too_small"),
        (
            lambda r: r.update(
                faces=[
                    {"id": "f1", "is_subject": True},
                    {"id": "f2", "is_subject": False},
                ]
            ),
            "second_face_present",
        ),
        (
            lambda r: r.update(faces=[{"id": "f1", "is_subject": False}]),
            "subject_face_count_wrong",
        ),
        (lambda r: r.update(ui_chrome_present=True), "ui_chrome_present"),
        (
            lambda r: r.update(watermark={"kind": "platform_logo", "plan": "hide_or_remove"}),
            "watermark_evasion_planned",
        ),
        (lambda r: r.pop("nose_direction"), "nose_direction_missing"),
        (
            lambda r: r["elements"][0].pop("keep"),
            "element_keep_undeclared",
        ),
    ],
)
def test_frame_record_rejections(mutate, code) -> None:
    record = copy.deepcopy(_frame_record())
    mutate(record)
    report = check_portrait_first_frame(record)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_frame_schema_contract() -> None:
    contract = compile_portrait_first_frame(_frame_record())
    assert contract["contract"] == "portrait-first-frame-v1"
    assert contract["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_portrait_first_frame({"subject": {"source": "unknown"}})


def _multishot_plan() -> dict:
    return {
        "generation_mode": "single_multishot",
        "prompt_style": "film_prose",
        "assets": [
            {
                "id": "a1",
                "kind": "character",
                "form": "i2i_plain_ground",
                "job": "lead character face and costume",
            },
            {
                "id": "a2",
                "kind": "scene",
                "form": "t2i",
                "job": "courtyard at dusk",
                "people_present": False,
            },
            {
                "id": "a3",
                "kind": "prop",
                "form": "plain_ground",
                "job": "brass oil lamp",
            },
        ],
        "segments": [
            {"id": "s1", "start_sec": 0.0, "end_sec": 6.0, "shot_size": "wide"},
            {
                "id": "s2",
                "start_sec": 6.0,
                "end_sec": 12.0,
                "shot_size": "medium_close",
                "dialogue": {
                    "text": "lamp is lit, come inside now",
                    "at_sec": 7.0,
                    "duration_sec": 7.0,
                    "mouth_visible": True,
                },
            },
        ],
    }


def test_multishot_plan_passes() -> None:
    report = check_portrait_multishot_asset(_multishot_plan())
    assert report["verdict"] == "pass"
    assert report["dialogue_count"] == 1


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (
            lambda p: p.update(generation_mode="separate_clips"),
            "continuity_plan_missing",
        ),
        (lambda p: p.update(prompt_style="checklist"), "prompt_not_film_prose"),
        (
            lambda p: p["assets"][1].update(job="lead character face and costume"),
            "asset_job_repeated",
        ),
        (
            lambda p: p["assets"][0].update(form="t2i"),
            "character_asset_unlocked",
        ),
        (
            lambda p: p["assets"][1].update(people_present=True),
            "scene_asset_has_people",
        ),
        (
            lambda p: p["assets"][2].update(form="t2i"),
            "prop_asset_not_isolated",
        ),
        (
            lambda p: p["segments"][1].update(shot_size="wide"),
            "dialogue_mouth_hidden",
        ),
        (
            lambda p: p["segments"][1]["dialogue"].update(duration_sec=2.0),
            "dialogue_rate_out_of_band",
        ),
        (
            lambda p: p["segments"][1]["dialogue"].update(at_sec=20.0),
            "dialogue_time_outside_segment",
        ),
    ],
)
def test_multishot_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_multishot_plan())
    mutate(plan)
    report = check_portrait_multishot_asset(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_multishot_schema_contract() -> None:
    contract = compile_portrait_multishot_asset(_multishot_plan())
    assert contract["contract"] == "portrait-multishot-asset-v1"
    assert contract["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_portrait_multishot_asset({"generation_mode": "unknown"})


def _sound_plan() -> dict:
    return {
        "voice_route": "model_native",
        "cues": [
            {
                "id": "c1",
                "source": "contact",
                "physical_anchor": "sleeve brushing the chair back",
                "gain_relation": "falls_with_voice",
                "at_sec": 0.0,
                "duration_sec": 3.0,
            },
            {
                "id": "c2",
                "source": "voice",
                "physical_anchor": "spoken line at conversational level",
                "gain_relation": "steady",
                "at_sec": 1.0,
                "duration_sec": 4.0,
            },
            {
                "id": "c3",
                "source": "ambience",
                "physical_anchor": "rain against the window glass",
                "gain_relation": "rises_with_voice",
                "at_sec": 5.0,
                "duration_sec": 3.0,
            },
        ],
        "pauses": [{"at_sec": 4.2, "duration_sec": 0.8, "held_by": "a held breath and room tone"}],
    }


def test_sound_plan_passes() -> None:
    report = check_portrait_sound_prose(_sound_plan())
    assert report["verdict"] == "pass"
    assert report["moving_against_voice"] == 2
    assert report["audio_file"] is None


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p.update(voice_route="cloned"), "cloned_voice_rejected"),
        (lambda p: p.update(voice_route="unknown"), "voice_route_unknown"),
        (
            lambda p: p["cues"][0].update(physical_anchor=""),
            "cue_unanchored",
        ),
        (
            lambda p: [c.update(gain_relation="steady") for c in p["cues"]],
            "sound_flat_against_voice",
        ),
        (
            lambda p: p["pauses"][0].update(held_by=""),
            "pause_unheld",
        ),
    ],
)
def test_sound_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_sound_plan())
    mutate(plan)
    report = check_portrait_sound_prose(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_sound_schema_contract() -> None:
    contract = compile_portrait_sound_prose(_sound_plan())
    assert contract["contract"] == "portrait-sound-prose-v1"
    assert contract["executed_here"] is False
    bad = copy.deepcopy(_sound_plan())
    bad["voice_route"] = "cloned"
    with pytest.raises(CapabilityError):
        compile_portrait_sound_prose(bad)


def test_registry_carries_eight_new_capabilities() -> None:
    import hevi.capabilities  # noqa: F401
    from hevi.capabilities.registry import list_capabilities

    names = [c.name for c in list_capabilities()]
    for name in (
        "qa.portrait_micro_performance_gate",
        "qa.portrait_first_frame_gate",
        "qa.portrait_multishot_asset_gate",
        "qa.portrait_sound_prose_gate",
        "video.portrait_micro_performance_schema",
        "video.portrait_first_frame_schema",
        "video.portrait_multishot_asset_schema",
        "video.portrait_sound_prose_schema",
    ):
        assert names.count(name) == 1
