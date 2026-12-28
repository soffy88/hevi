"""Benchmark teardown graft tests.

One real measurement capability plus three record gates, clean-room
from the LiEvancool teardown method article: machine-measured hard
numbers, empty-word physicalization, shot-tier prompt length, and
the Muse Video preflight checklist. Measurement runs on a synthetic
clip built with ffmpeg in tmp; no reference footage, face, persona,
or template text is involved anywhere.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from hevi.capabilities.benchmark_teardown_measure import (
    measure_benchmark_teardown,
    validate_grid_readings,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.muse_video_preflight_gate import (
    check_muse_video_preflight,
)
from hevi.capabilities.prompt_physicalization_gate import (
    audit_prompt_physicalization,
)
from hevi.capabilities.shot_tier_prompt_gate import check_shot_tier_prompt

RIGHTS = {"source": "synthetic test clip", "basis": "generated in test"}


def _make_clip(path: Path) -> None:
    """6s 1080x1920-ish vertical clip: two scenes, 120 BPM clicks."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not available")
    cmd = [
        "ffmpeg", "-hide_banner", "-y",
        "-f", "lavfi", "-i", "color=c=red:s=270x480:r=24:d=3",
        "-f", "lavfi", "-i", "color=c=blue:s=270x480:r=24:d=3",
        "-f", "lavfi", "-i",
        "aevalsrc=if(eq(mod(t\\,0.5)\\,0)\\,0.9\\,0):s=16000:d=6",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-shortest", str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]


def test_measure_synthetic_clip(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    _make_clip(clip)
    report = measure_benchmark_teardown(clip, RIGHTS, tmp_path / "out")
    probe = report["probe"]
    assert probe["width"] == 270 and probe["height"] == 480
    assert probe["aspect"] == "9:16"
    assert probe["fps"] == pytest.approx(24, abs=0.1)
    assert probe["duration_s"] == pytest.approx(6.0, abs=0.3)
    assert probe["has_audio"] is True
    # red -> blue hard cut at 3s must be found
    assert any(abs(cut - 3.0) < 0.3 for cut in report["scene_cuts_s"])
    assert report["single_take"] is False
    sheet = report["contact_sheet"]
    assert sheet["path"] and Path(sheet["path"]).exists()
    assert len(sheet["frame_timestamps_s"]) == 12
    assert report["grid_keyframes"]
    assert all(
        entry["path"] and Path(entry["path"]).exists()
        for entry in report["grid_keyframes"]
    )
    assert report["grid_readings"]["status"] == "not_measured"
    rhythm = report["audio_rhythm"]
    assert rhythm["strong_beats"], "click track peaks must be measured"
    if rhythm["bpm_estimate"] is not None:
        assert rhythm["bpm_estimate"] == pytest.approx(120, abs=15)
    assert "face" in report["declaration"]


def test_measure_refuses_without_rights(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    _make_clip(clip)
    with pytest.raises(CapabilityError):
        measure_benchmark_teardown(clip, None, tmp_path / "out")
    with pytest.raises(CapabilityError):
        measure_benchmark_teardown(
            tmp_path / "missing.mp4", RIGHTS, tmp_path / "out"
        )


def test_grid_readings_validation() -> None:
    ok = validate_grid_readings(
        [{"timestamp_s": 0, "head_top_pct": 2, "eye_line_pct": 28,
          "constant_anchor": "left shoulder strap"}]
    )
    assert ok["status"] == "manual"
    assert ok["readings"][0]["eye_line_pct"] == 28
    with pytest.raises(CapabilityError):
        validate_grid_readings([{"timestamp_s": 0, "head_top_pct": 140}])


def test_physicalization_gate() -> None:
    bad = audit_prompt_physicalization("绝美女孩在餐厅甜笑，高级电影质感，氛围感十足")
    assert bad["verdict"] == "fail"
    words = {hit["word"] for hit in bad["hits"]}
    assert {"绝美", "氛围感"} <= words
    assert bad["auto_rewritten"] is False
    assert bad["blocks_generation"] is False
    good = audit_prompt_physicalization(
        "35mm 景深衰减，单侧柔窗光 3200K，头顶占画高 20%，"
        "全程固定机位禁数字变焦，观看者视角，实时1倍速，"
        "眼球先动眼皮慢半拍，鼻翼微毛孔，轻微手持漂移"
    )
    assert good["verdict"] == "pass", good["issues"]
    assert "占画高" in good["physical_anchors_present"]
    assert audit_prompt_physicalization("")["verdict"] == "fail"


def test_shot_tier_gate() -> None:
    closeup = check_shot_tier_prompt(
        {"shot_form": "closeup_single_take", "prompt_chars": 2000}
    )
    assert closeup["verdict"] == "pass"
    assert closeup["tier"] == "micro_physiology"
    # micro-physiology length pasted onto a dance piece: overlong
    dance = check_shot_tier_prompt(
        {"shot_form": "full_body_dance", "prompt_chars": 3000}
    )
    assert dance["verdict"] == "fail"
    assert dance["issues"][0]["code"] == "tier_overlong"
    # segmented long piece judged per segment
    segmented = check_shot_tier_prompt(
        {"shot_form": "segmented_long", "prompt_chars": 1600,
         "segment_count": 2}
    )
    assert segmented["verdict"] == "pass"
    under = check_shot_tier_prompt(
        {"shot_form": "selfie", "prompt_chars": 200}
    )
    assert under["verdict"] == "fail"
    assert under["issues"][0]["code"] == "tier_underfilled"
    assert check_shot_tier_prompt(
        {"shot_form": "nope", "prompt_chars": 900}
    )["verdict"] == "fail"


def _preflight_record() -> dict:
    return {
        "reference_images": ["v01_first_frame.png"],
        "upload_order": "image_then_text",
        "segment_seconds": [8.0, 7.5],
        "sound_layer": "room tone and breath, no music",
        "expected_height": 720,
        "expected_fps": 24,
        "motion_level": "violent",
        "scene_elements": ["plain_wall"],
        "first_frame_checked": {
            "watermark_free": True,
            "eyes_open": True,
            "motion_sharp": True,
        },
    }


def test_preflight_gate_pass_and_failures() -> None:
    assert check_muse_video_preflight(_preflight_record())["verdict"] == "pass"

    record = _preflight_record()
    record["reference_images"] = ["首帧.png"]
    record["segment_seconds"] = [15.0]
    record["sound_layer"] = ""
    record["expected_height"] = 2160
    record["scene_elements"] = ["small_handbag", "mirror_wall"]
    record["first_frame_checked"] = {"watermark_free": False}
    report = check_muse_video_preflight(record)
    assert report["verdict"] == "fail"
    codes = {issue["code"] for issue in report["issues"]}
    assert {
        "reference_filename_unsafe",
        "segment_over_cap",
        "sound_layer_missing",
        "expectation_over_native",
        "violent_motion_prop_risk",
        "first_frame_watermark_free_unconfirmed",
        "first_frame_eyes_open_unconfirmed",
    } <= codes
    assert report["blocks_generation"] is False
