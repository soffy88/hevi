"""Cash-OneTake graft tests (method only, clean-room)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.alpha_matte_refine_gate import check_alpha_matte_refine
from hevi.capabilities.alpha_matte_refine_schema import (
    compile_alpha_matte_refine_schema as compile_alpha_matte_refine,
)
from hevi.capabilities.blender_headless_discipline_gate import (
    check_blender_headless_discipline,
)
from hevi.capabilities.blender_headless_discipline_schema import (
    compile_blender_headless_discipline_schema as compile_blender_headless_discipline,
)
from hevi.capabilities.camera_rig_layer_gate import check_camera_rig_layer
from hevi.capabilities.camera_rig_layer_schema import (
    compile_camera_rig_layer_schema as compile_camera_rig_layer,
)
from hevi.capabilities.cutpoint_score_qc_gate import check_cutpoint_score_qc
from hevi.capabilities.cutpoint_score_qc_schema import (
    compile_cutpoint_score_qc_schema as compile_cutpoint_score_qc,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.html_render_lint_gate import check_html_render_lint
from hevi.capabilities.html_render_lint_schema import (
    compile_html_render_lint_schema as compile_html_render_lint,
)
from hevi.capabilities.word_anchor_retime_gate import check_word_anchor_retime
from hevi.capabilities.word_anchor_retime_schema import (
    compile_word_anchor_retime_schema as compile_word_anchor_retime,
)

EXPECTED_NAMES = {
    "qa.word_anchor_retime_gate",
    "qa.alpha_matte_refine_gate",
    "qa.camera_rig_layer_gate",
    "qa.blender_headless_discipline_gate",
    "qa.html_render_lint_gate",
    "qa.cutpoint_score_qc_gate",
    "video.word_anchor_retime_schema",
    "video.alpha_matte_refine_schema",
    "video.camera_rig_layer_schema",
    "video.blender_headless_discipline_schema",
    "video.html_render_lint_schema",
    "video.cutpoint_score_qc_schema",
}


def _retime() -> dict:
    return {
        "voice_clone_route": False,
        "audio_untouched": True,
        "audio_offset_ms": 0,
        "anchor_source": "faster_whisper_word_timestamps",
        "alignment": "sequence_matcher",
        "target_fps": 30,
        "segments": [
            {"start_s": 0.0, "end_s": 2.0, "speed": 1.02},
            {"start_s": 2.0, "end_s": 4.5, "speed": 0.97},
        ],
        "max_anchor_drift_ms": 40,
    }


def _matte() -> dict:
    return {
        "method": "guided_filter_plus_distance",
        "guided_radius": 5,
        "guided_eps": 0.00015,
        "foreground_decontamination": True,
        "same_source_plate": True,
        "output_format": "transparent_webm",
        "hairline_closeup_checked": True,
        "max_fringe_px": 1,
    }


def _rig() -> dict:
    return {
        "layers": ["plate", "mid_type_3d", "transparent_foreground"],
        "shared_camera_rig": True,
        "same_source_plate": True,
        "foreground_transparent": True,
        "mid_layer_behind_shoulder": True,
        "camera_move": "push_in",
        "rig_sync_checked": True,
    }


def _blender() -> dict:
    return {
        "gpu_device_explicit": True,
        "compute_device_type": "OPTIX",
        "blender_version": "5.0.1",
        "api_major": "5",
        "render_mode": "background_sequence",
        "hero_frame_checked": True,
        "rotating_prop": True,
        "prop_two_sided": True,
        "frame_bounds_checked": True,
    }


def _lint() -> dict:
    return {
        "lint_run": True,
        "lint_errors": 0,
        "video_ids": ["host", "pip"],
        "animation_properties": ["transform", "opacity"],
        "blur_gradient_layers": 28,
        "pixel_distortion": True,
        "distortion_container_fixed_px": True,
    }


def _score() -> dict:
    return {
        "hard_cuts_s": [2.0, 5.5, 9.0],
        "transition_fx_s": [2.02, 9.0],
        "integrated_lufs": -14.2,
        "voice_band_headroom_db": 7.5,
        "ducking_pumping": False,
        "qc_report_kept": True,
        "score_original": True,
    }


CASES = [
    (check_word_anchor_retime, _retime),
    (check_alpha_matte_refine, _matte),
    (check_camera_rig_layer, _rig),
    (check_blender_headless_discipline, _blender),
    (check_html_render_lint, _lint),
    (check_cutpoint_score_qc, _score),
]

COMPILERS = [
    compile_word_anchor_retime,
    compile_alpha_matte_refine,
    compile_camera_rig_layer,
    compile_blender_headless_discipline,
    compile_html_render_lint,
    compile_cutpoint_score_qc,
]


def test_registry_names_present() -> None:
    names = {c.name for c in list_capabilities()}
    assert names >= EXPECTED_NAMES


@pytest.mark.parametrize("check,make", CASES)
def test_gate_passes_good_record(check, make) -> None:
    report = check(make())
    assert report["verdict"] == "pass", report
    assert report["executed_here"] is False
    assert report["thresholds_uncalibrated"] is True


@pytest.mark.parametrize("check,make", CASES)
def test_gate_rejects_secret(check, make) -> None:
    claim = make()
    claim["api_key"] = "nope"
    assert check(claim)["verdict"] == "fail"


def test_retime_rejects_clone_and_wild_speed() -> None:
    claim = _retime()
    claim["voice_clone_route"] = True
    assert check_word_anchor_retime(claim)["verdict"] == "fail"
    claim = _retime()
    claim["segments"][0]["speed"] = 1.6
    assert check_word_anchor_retime(claim)["verdict"] == "fail"
    claim = _retime()
    claim["audio_offset_ms"] = 120
    assert check_word_anchor_retime(claim)["verdict"] == "fail"


def test_matte_rejects_fringe_and_missing_closeup() -> None:
    claim = _matte()
    claim["max_fringe_px"] = 6
    assert check_alpha_matte_refine(claim)["verdict"] == "fail"
    claim = _matte()
    claim["hairline_closeup_checked"] = False
    assert check_alpha_matte_refine(claim)["verdict"] == "fail"


def test_rig_rejects_wrong_order() -> None:
    claim = _rig()
    claim["layers"] = list(reversed(claim["layers"]))
    assert check_camera_rig_layer(claim)["verdict"] == "fail"


def test_blender_rejects_cpu_fallback_and_api_mismatch() -> None:
    claim = _blender()
    claim["gpu_device_explicit"] = False
    assert check_blender_headless_discipline(claim)["verdict"] == "fail"
    claim = _blender()
    claim["api_major"] = "4"
    assert check_blender_headless_discipline(claim)["verdict"] == "fail"
    claim = _blender()
    claim["render_mode"] = "mcp_inline"
    assert check_blender_headless_discipline(claim)["verdict"] == "fail"


def test_lint_rejects_dup_ids_and_layout_animation() -> None:
    claim = _lint()
    claim["video_ids"] = ["host", "host"]
    assert check_html_render_lint(claim)["verdict"] == "fail"
    claim = _lint()
    claim["animation_properties"] = ["left"]
    assert check_html_render_lint(claim)["verdict"] == "fail"
    claim = _lint()
    claim["blur_gradient_layers"] = 41
    assert check_html_render_lint(claim)["verdict"] == "fail"
    claim["static_background_prerendered"] = True
    assert check_html_render_lint(claim)["verdict"] == "pass"


def test_score_rejects_off_cut_fx_and_loudness() -> None:
    claim = _score()
    claim["transition_fx_s"] = [3.3]
    assert check_cutpoint_score_qc(claim)["verdict"] == "fail"
    claim = _score()
    claim["integrated_lufs"] = -9.0
    assert check_cutpoint_score_qc(claim)["verdict"] == "fail"
    claim = _score()
    claim["voice_band_headroom_db"] = 2.0
    assert check_cutpoint_score_qc(claim)["verdict"] == "fail"


@pytest.mark.parametrize("compile_fn", COMPILERS)
def test_schema_fake_contract(compile_fn) -> None:
    contract = compile_fn({})
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    with pytest.raises(CapabilityError):
        compile_fn({"executed_here": True})
    with pytest.raises(CapabilityError):
        compile_fn({"voice_clone_route": True})
    with pytest.raises(CapabilityError):
        compile_fn({"paid_generation_route": True})


def test_good_records_are_not_mutated() -> None:
    for check, make in CASES:
        claim = make()
        snapshot = copy.deepcopy(claim)
        check(claim)
        assert claim == snapshot
