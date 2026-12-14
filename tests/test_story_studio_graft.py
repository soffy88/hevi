"""Tests for the story-studio graft (four gates, four schemas)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.story_audio_first_gate import check_story_audio_first
from hevi.capabilities.story_audio_first_schema import compile_story_audio_first
from hevi.capabilities.story_fact_table_gate import check_story_fact_table
from hevi.capabilities.story_fact_table_schema import compile_story_fact_table
from hevi.capabilities.story_hook_gate import check_story_hooks
from hevi.capabilities.story_hook_schema import compile_story_hooks
from hevi.capabilities.story_jianying_export_gate import check_story_jianying_export
from hevi.capabilities.story_jianying_export_schema import compile_story_jianying_export


def _export_plan() -> dict:
    return {
        "canvas": [1080, 1920],
        "fps": 30,
        "self_contained_assets": True,
        "editable_subtitle_track": True,
        "editable_audio_track": True,
        "semantic_alignment_passed": True,
        "voice_route": "preset",
        "draft_library": {"name": "pyJianYingDraft", "pin": "==0.3.1", "isolated": True},
        "clips": [
            {
                "id": "c1",
                "start_sec": 0.0,
                "end_sec": 8.0,
                "move": "push",
                "amplitude": 0.08,
                "punch_out_scale": 1.28,
            },
            {
                "id": "c2",
                "start_sec": 8.0,
                "end_sec": 16.0,
                "move": "pull",
                "amplitude": 0.12,
                "punch_in_scale": 1.50,
            },
        ],
    }


def test_export_plan_passes() -> None:
    report = check_story_jianying_export(_export_plan())
    assert report["verdict"] == "pass"
    assert report["clip_count"] == 2
    assert report["draft_file"] is None


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p.update(canvas=[720, 1280]), "canvas_undeclared"),
        (lambda p: p.update(fps=24), "fps_undeclared"),
        (lambda p: p.update(self_contained_assets=False), "assets_not_self_contained"),
        (lambda p: p.update(editable_subtitle_track=False), "subtitles_not_editable"),
        (lambda p: p.update(editable_audio_track=False), "audio_not_editable"),
        (lambda p: p.update(semantic_alignment_passed=False), "alignment_not_passed"),
        (lambda p: p.update(voice_route="cloned"), "voice_route_refused"),
        (lambda p: p.update(real_person_imagery=True), "portrait_not_authorized"),
        (
            lambda p: p.update(draft_library={"name": "x", "isolated": True}),
            "library_unpinned",
        ),
        (
            lambda p: p["draft_library"].update(isolated=False),
            "library_not_isolated",
        ),
        (lambda p: p.update(clips=[]), "clips_missing"),
        (lambda p: p["clips"][1].update(id="c1"), "clip_id_duplicate"),
        (lambda p: p["clips"][0].update(start_sec=0.5), "first_clip_not_at_zero"),
        (lambda p: p["clips"][1].update(start_sec=8.5), "clips_not_contiguous"),
        (lambda p: p["clips"][0].update(move="spin"), "move_unknown"),
        (lambda p: p["clips"][0].update(amplitude=0.20), "amplitude_too_large"),
        (
            lambda p: p["clips"][0].update(move="hold", amplitude=0.05),
            "hold_with_amplitude",
        ),
        (lambda p: p["clips"][1].update(punch_out_scale=1.28), "punch_out_on_last"),
        (lambda p: p["clips"][0].update(punch_out_scale=1.60), "punch_out_out_of_band"),
        (lambda p: p["clips"][0].update(punch_in_scale=1.50), "punch_in_on_first"),
        (lambda p: p["clips"][1].update(punch_in_scale=1.10), "punch_in_out_of_band"),
    ],
)
def test_export_plan_failures(mutate, code) -> None:  # type: ignore[no-untyped-def]
    plan = _export_plan()
    mutate(plan)
    report = check_story_jianying_export(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_export_canvas_with_reason_passes() -> None:
    plan = _export_plan()
    plan["canvas"] = [1920, 1080]
    plan["canvas_reason"] = "landscape long form"
    plan["fps"] = 25
    plan["fps_reason"] = "broadcast master"
    assert check_story_jianying_export(plan)["verdict"] == "pass"


def test_export_schema_contract() -> None:
    contract = compile_story_jianying_export(_export_plan())
    assert contract["executed_here"] is False
    assert contract["draft_file"] is None
    bad = _export_plan()
    bad["canvas"] = [720, 1280]
    with pytest.raises(CapabilityError):
        compile_story_jianying_export(bad)


def _board() -> dict:
    return {
        "timing_source": "measured_cues",
        "cues": [
            {"start_sec": 0.0, "end_sec": 4.0, "text": "商鞅走进秦宫大殿"},
            {"start_sec": 4.0, "end_sec": 8.0, "text": "他把变法竹简放在案上"},
            {"start_sec": 8.0, "end_sec": 12.0, "text": "秦孝公沉默了很久"},
            {"start_sec": 12.0, "end_sec": 16.0, "text": "然后问了第一个问题"},
        ],
        "shots": [
            {
                "id": "s1",
                "start_sec": 0.0,
                "end_sec": 8.0,
                "visual_anchor": "变法竹简",
                "subject": "商鞅",
            },
            {
                "id": "s2",
                "start_sec": 8.0,
                "end_sec": 16.0,
                "visual_anchor": "第一个问题",
                "subject": "秦孝公",
            },
        ],
    }


def test_board_passes() -> None:
    report = check_story_audio_first(_board())
    assert report["verdict"] == "pass"
    assert report["mean_shot_sec"] == 8.0


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda b: b.update(timing_source="char_estimate"), "timing_not_measured"),
        (lambda b: b.update(cues=[]), "cues_missing"),
        (lambda b: b["cues"][1].update(start_sec=3.0), "cues_overlap"),
        (lambda b: b.update(shots=[]), "shots_missing"),
        (lambda b: b["shots"][1].update(id="s1"), "shot_id_duplicate"),
        (lambda b: b["shots"][0].update(start_sec=0.5), "first_shot_not_at_zero"),
        (
            lambda b: (
                b["shots"][0].update(end_sec=4.0),
                b["shots"][1].update(start_sec=4.0),
            ),
            "anchor_not_in_span",
        ),
        (lambda b: b["shots"][0].update(visual_anchor=""), "anchor_missing"),
        (lambda b: b["shots"][0].update(visual_anchor="不存在的词"), "anchor_not_in_span"),
        (lambda b: b["shots"][0].update(subject=""), "subject_missing"),
        (lambda b: b["shots"][0].update(subject="秦孝公"), "subject_not_in_span"),
        (
            lambda b: b["shots"][1].update(end_sec=12.0, visual_anchor="沉默了很久"),
            "board_does_not_cover_narration",
        ),
    ],
)
def test_board_failures(mutate, code) -> None:  # type: ignore[no-untyped-def]
    board = _board()
    mutate(board)
    report = check_story_audio_first(board)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_board_cut_inside_speech_fails() -> None:
    board = _board()
    board["shots"][0]["end_sec"] = 6.0
    board["shots"][1]["start_sec"] = 6.0
    report = check_story_audio_first(board)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == "cut_inside_speech"


def test_board_schema_contract() -> None:
    contract = compile_story_audio_first(_board())
    assert contract["executed_here"] is False
    bad = _board()
    bad["timing_source"] = "char_estimate"
    with pytest.raises(CapabilityError):
        compile_story_audio_first(bad)


def _hook_plan() -> dict:
    return {
        "track": "history",
        "variants": [
            {
                "id": "v1",
                "mechanism": "paradox",
                "opening_line": "最弱的秦国先统一了天下",
                "open_question": "凭什么",
                "payoff": "变法如何改写国力排序",
            },
            {
                "id": "v2",
                "mechanism": "countdown",
                "opening_line": "离亡国只剩最后一年",
                "open_question": "谁来救",
                "payoff": "求贤令的来历",
            },
            {
                "id": "v3",
                "mechanism": "scene",
                "opening_line": "大殿上没人敢先开口",
                "open_question": "谁先开口",
                "payoff": "朝会辩论的转折",
            },
        ],
        "picked_id": "v1",
        "picked_reason": "反差最强且兑现点明确",
    }


def test_hook_plan_passes() -> None:
    report = check_story_hooks(_hook_plan())
    assert report["verdict"] == "pass"
    assert report["variant_count"] == 3
    assert report["longest_opening_sec"] <= 3.0


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p.update(track="sports"), "track_unknown"),
        (lambda p: p.update(variants=p["variants"][:2]), "variant_count_out_of_band"),
        (lambda p: p["variants"][1].update(id="v1"), "variant_id_duplicate"),
        (lambda p: p["variants"][0].update(mechanism="legacy"), "mechanism_unknown"),
        (lambda p: p["variants"][1].update(mechanism="paradox"), "mechanism_repeated"),
        (lambda p: p["variants"][0].update(opening_line=""), "opening_missing"),
        (
            lambda p: p["variants"][0].update(
                opening_line="这是一个非常非常长的开场白句子长到超过三秒钟还说不完"
            ),
            "opening_too_long",
        ),
        (lambda p: p["variants"][0].update(open_question=""), "open_question_missing"),
        (lambda p: p["variants"][0].update(payoff=""), "payoff_undeclared"),
        (lambda p: p.update(picked_id="v9"), "picked_unknown"),
        (lambda p: p.update(picked_reason=""), "picked_reason_missing"),
    ],
)
def test_hook_plan_failures(mutate, code) -> None:  # type: ignore[no-untyped-def]
    plan = _hook_plan()
    mutate(plan)
    report = check_story_hooks(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_character_track_mechanisms() -> None:
    plan = _hook_plan()
    plan["track"] = "character"
    for variant, mechanism in zip(
        plan["variants"], ["peak_number", "hardship_scene", "legacy"], strict=True
    ):
        variant["mechanism"] = mechanism
    assert check_story_hooks(plan)["verdict"] == "pass"


def test_hook_schema_contract() -> None:
    contract = compile_story_hooks(_hook_plan())
    assert contract["executed_here"] is False
    bad = _hook_plan()
    bad["variants"] = bad["variants"][:1]
    with pytest.raises(CapabilityError):
        compile_story_hooks(bad)


def _fact_payload() -> dict:
    script = "商鞅变法先立信于民再推新法于国" * 4
    return {
        "facts": [
            {
                "id": "f1",
                "statement": "秦孝公发布求贤令",
                "grade": "documented",
                "source": "史记秦本纪",
            },
            {
                "id": "f2",
                "statement": "徙木立信的具体年份",
                "grade": "contested",
                "disagreement": "两种系年说法并存",
            },
            {
                "id": "f3",
                "statement": "朝会上的沉默时长",
                "grade": "dramatized",
            },
        ],
        "timeline": [
            {"year": -361, "fact_id": "f1"},
            {"year": -356, "fact_id": "f2"},
        ],
        "script": script,
        "target_chars": len(script),
        "own_drafts": ["完全不同的一篇旧稿讲的是别的人物和别的朝代故事"],
    }


def test_fact_payload_passes() -> None:
    report = check_story_fact_table(_fact_payload())
    assert report["verdict"] == "pass"
    assert report["grade_counts"] == {
        "documented": 1,
        "contested": 1,
        "dramatized": 1,
    }


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p.update(facts=[]), "facts_missing"),
        (lambda p: p["facts"][1].update(id="f1"), "fact_id_duplicate"),
        (lambda p: p["facts"][0].update(statement=""), "statement_missing"),
        (lambda p: p["facts"][0].update(grade="certain"), "grade_unknown"),
        (lambda p: p["facts"][0].update(source=""), "documented_without_source"),
        (
            lambda p: p["facts"][1].update(disagreement=""),
            "contested_without_disagreement",
        ),
        (
            lambda p: p["facts"][2].update(exact_number=True),
            "precision_without_source",
        ),
        (
            lambda p: p["facts"][1].update(verbatim_quote=True),
            "precision_without_source",
        ),
        (
            lambda p: p.update(
                timeline=[{"year": -356, "fact_id": "f2"}, {"year": -361, "fact_id": "f1"}]
            ),
            "timeline_out_of_order",
        ),
        (
            lambda p: p.update(timeline=[{"year": -361, "fact_id": "f9"}]),
            "timeline_fact_unknown",
        ),
        (lambda p: p.update(target_chars=10), "length_out_of_tolerance"),
        (
            lambda p: p.update(own_drafts=[p["script"]]),
            "near_duplicate_of_own_draft",
        ),
    ],
)
def test_fact_payload_failures(mutate, code) -> None:  # type: ignore[no-untyped-def]
    payload = _fact_payload()
    mutate(payload)
    report = check_story_fact_table(payload)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_fact_schema_contract() -> None:
    contract = compile_story_fact_table(_fact_payload())
    assert contract["executed_here"] is False
    bad = copy.deepcopy(_fact_payload())
    bad["facts"][0]["grade"] = "certain"
    with pytest.raises(CapabilityError):
        compile_story_fact_table(bad)


def test_registry_contains_story_capabilities() -> None:
    import hevi.capabilities as capabilities

    names = {cap.name for cap in capabilities.list_capabilities()}
    expected = {
        "qa.story_jianying_export_gate",
        "qa.story_audio_first_gate",
        "qa.story_hook_gate",
        "qa.story_fact_table_gate",
        "video.story_jianying_export_schema",
        "video.story_audio_first_schema",
        "video.story_hook_schema",
        "video.story_fact_table_schema",
    }
    assert expected <= names
