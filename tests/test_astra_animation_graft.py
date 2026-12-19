"""Tests for the astra-animation graft.

Every capability gets a positive case and at least one
negative case. The registration test asserts all eight
names are present exactly once. The gates drive real
logic: the single clock and handoff tolerances, the
beat-locked motion mathematics (single rounding,
monotone sampler, bounce contact fraction), the master
read-only check record (picture identity, packet copy
proof, exit-code consistency), and the review symptom
taxonomy (frame location, verification method, evidence
that separates neighbouring faults). The schema (B)
tests assert ``compile_*`` returns a contract declaring
``executed_here`` false and ``output_file`` None on a
well-formed input, and raises ``CapabilityError`` on
any shape violation. No test runs a model, calls an
LLM, spends anything, or reads any media.
"""

from __future__ import annotations

import copy
from itertools import pairwise

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.beat_locked_motion_gate import (
    beat_frame,
    check_beat_locked_motion,
    contact_fraction,
    sample_path,
)
from hevi.capabilities.beat_locked_motion_schema import (
    compile_beat_locked_motion,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.master_readonly_check_gate import (
    check_master_readonly,
)
from hevi.capabilities.master_readonly_check_schema import (
    compile_master_readonly_check,
)
from hevi.capabilities.review_symptom_gate import check_review_symptoms
from hevi.capabilities.review_symptom_schema import compile_review_symptoms
from hevi.capabilities.single_clock_handoff_gate import (
    check_single_clock_handoff,
)
from hevi.capabilities.single_clock_handoff_schema import (
    compile_single_clock_handoff,
)

EXPECTED_ASTRA_NAMES = {
    "qa.single_clock_handoff_gate",
    "qa.beat_locked_motion_gate",
    "qa.master_readonly_check_gate",
    "qa.review_symptom_gate",
    "video.single_clock_handoff_schema",
    "video.beat_locked_motion_schema",
    "video.master_readonly_check_schema",
    "video.review_symptom_schema",
}


def test_registration_names_present_once() -> None:
    names = [cap.name for cap in list_capabilities()]
    for name in EXPECTED_ASTRA_NAMES:
        assert names.count(name) == 1, name


def _clock_plan() -> dict:
    return {
        "clock": {
            "timebase": "absolute_seconds",
            "fps": 30,
            "tracks": ["picture", "music", "narration"],
            "sampled_from_single_clock": True,
        },
        "beats": [
            {
                "beat_id": "b1",
                "start_s": 0.0,
                "end_s": 2.0,
                "one_thing": "the seed drops",
                "readable_muted": True,
            },
            {
                "beat_id": "b2",
                "start_s": 2.0,
                "end_s": 4.5,
                "one_thing": "the sprout opens",
                "readable_muted": True,
            },
        ],
        "handoffs": [
            {
                "from_beat": "b1",
                "to_beat": "b2",
                "kind": "handoff",
                "screen_pos_delta": [0.02, -0.01],
                "size_ratio": 1.04,
                "speed_ratio": 0.96,
                "camera_match": True,
            }
        ],
    }


def test_single_clock_handoff_passes() -> None:
    assert check_single_clock_handoff(_clock_plan())["verdict"] == "pass"


def test_single_clock_rejects_per_track_clocks() -> None:
    plan = _clock_plan()
    plan["clock"]["sampled_from_single_clock"] = False
    assert check_single_clock_handoff(plan)["verdict"] == "fail"


def test_single_clock_rejects_cut_join() -> None:
    plan = _clock_plan()
    plan["handoffs"][0]["kind"] = "cut"
    assert check_single_clock_handoff(plan)["verdict"] == "fail"


def test_single_clock_rejects_pos_mismatch() -> None:
    plan = _clock_plan()
    plan["handoffs"][0]["screen_pos_delta"] = [0.2, 0.0]
    assert check_single_clock_handoff(plan)["verdict"] == "fail"


def test_single_clock_rejects_speed_mismatch() -> None:
    plan = _clock_plan()
    plan["handoffs"][0]["speed_ratio"] = 1.5
    assert check_single_clock_handoff(plan)["verdict"] == "fail"


def test_single_clock_rejects_unmuted_beat() -> None:
    plan = _clock_plan()
    plan["beats"][1]["readable_muted"] = False
    assert check_single_clock_handoff(plan)["verdict"] == "fail"


def test_single_clock_rejects_overlapping_beats() -> None:
    plan = _clock_plan()
    plan["beats"][1]["start_s"] = 1.5
    assert check_single_clock_handoff(plan)["verdict"] == "fail"


def test_single_clock_schema_contract() -> None:
    contract = compile_single_clock_handoff(_clock_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["beat_count"] == 2
    assert contract["handoff_count"] == 1


def test_single_clock_schema_rejects_bad_shape() -> None:
    plan = _clock_plan()
    plan["handoffs"] = []
    with pytest.raises(CapabilityError):
        compile_single_clock_handoff(plan)


def _motion_plan() -> dict:
    return {
        "fps": 30,
        "music_beats_s": [0.0, 0.5, 1.0, 1.5],
        "events": [
            {
                "event_id": "e1",
                "kind": "contact",
                "beat_time_s": 1.0,
                "frame": beat_frame(1.0, 30),
            },
            {
                "event_id": "e2",
                "kind": "accent",
                "beat_time_s": 1.5,
                "frame": beat_frame(1.5, 30),
            },
        ],
        "seams": [{"seam_id": "s1", "speed_in": 2.0, "speed_out": 2.1}],
        "path": {
            "keyframes": [[0.0, 0.0], [1.0, 10.0], [2.0, 10.0]],
            "samples": [
                {"at_s": 0.5, "value": sample_path([(0.0, 0.0), (1.0, 10.0), (2.0, 10.0)], 0.5)[0]}
            ],
        },
        "flight": {"bounce": True, "contact_fraction": contact_fraction(True)},
    }


def test_beat_frame_rounds_once() -> None:
    assert beat_frame(1.0, 30) == 30
    assert beat_frame(0.5, 30) == 15
    assert beat_frame(1.016, 30) == 30
    assert beat_frame(1.017, 30) == 31


def test_sample_path_monotone_no_overshoot() -> None:
    keyframes = [(0.0, 0.0), (1.0, 10.0), (2.0, 4.0)]
    values = [sample_path(keyframes, t / 20)[0] for t in range(41)]
    assert all(0.0 <= value <= 10.0 for value in values)
    rising = [sample_path(keyframes, t / 20)[0] for t in range(21)]
    assert all(b >= a for a, b in pairwise(rising))
    _value, speed = sample_path(keyframes, 0.5)
    assert speed > 0


def test_contact_fraction_bounce_and_landing() -> None:
    assert contact_fraction(True) == 0.8
    assert contact_fraction(False) == 1.0


def test_beat_locked_motion_passes() -> None:
    assert check_beat_locked_motion(_motion_plan())["verdict"] == "pass"


def test_beat_locked_motion_rejects_off_beat_event() -> None:
    plan = _motion_plan()
    plan["events"][0]["beat_time_s"] = 1.2
    plan["events"][0]["frame"] = beat_frame(1.2, 30)
    assert check_beat_locked_motion(plan)["verdict"] == "fail"


def test_beat_locked_motion_rejects_drifted_frame() -> None:
    plan = _motion_plan()
    plan["events"][0]["frame"] += 1
    assert check_beat_locked_motion(plan)["verdict"] == "fail"


def test_beat_locked_motion_rejects_seam_speed_break() -> None:
    plan = _motion_plan()
    plan["seams"][0]["speed_out"] = 0.0
    assert check_beat_locked_motion(plan)["verdict"] == "fail"


def test_beat_locked_motion_rejects_overshoot_sample() -> None:
    plan = _motion_plan()
    plan["path"]["samples"][0]["value"] = 11.0
    assert check_beat_locked_motion(plan)["verdict"] == "fail"


def test_beat_locked_motion_rejects_wrong_contact_fraction() -> None:
    plan = _motion_plan()
    plan["flight"]["contact_fraction"] = 1.0
    assert check_beat_locked_motion(plan)["verdict"] == "fail"


def test_beat_locked_motion_schema_contract() -> None:
    contract = compile_beat_locked_motion(_motion_plan())
    assert contract["executed_here"] is False
    assert contract["music_beat_count"] == 4
    assert contract["event_count"] == 2


def test_beat_locked_motion_schema_rejects_bad_shape() -> None:
    plan = _motion_plan()
    plan["events"][0]["kind"] = "explosion"
    with pytest.raises(CapabilityError):
        compile_beat_locked_motion(plan)


def _master_record() -> dict:
    return {
        "read_only": True,
        "exit_code": 0,
        "frame_grid": {"fps": 30, "frame_count": 2925, "duplicate_timestamps": 0},
        "mixes": [
            {
                "mix_id": "m1",
                "picture_sha256": "abc123",
                "audio_packet_copy": True,
                "audio_reencoded": False,
            },
            {
                "mix_id": "m2",
                "picture_sha256": "abc123",
                "audio_packet_copy": True,
                "audio_reencoded": False,
            },
        ],
        "packet_copy_proof": {"method": "packet_hash", "verified": True},
        "frame_compare": {"freeze_runs": [], "one_frame_offsets": []},
        "reel_seams": [{"seam_id": "r1", "checked": True, "gap_frames": 0, "overlap_frames": 0}],
    }


def test_master_readonly_passes() -> None:
    assert check_master_readonly(_master_record())["verdict"] == "pass"


def test_master_readonly_rejects_writable_check() -> None:
    record = _master_record()
    record["read_only"] = False
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_rejects_differing_picture() -> None:
    record = _master_record()
    record["mixes"][1]["picture_sha256"] = "def456"
    record["exit_code"] = 1
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_rejects_reencoded_audio() -> None:
    record = _master_record()
    record["mixes"][0]["audio_reencoded"] = True
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_rejects_unproven_copy() -> None:
    record = _master_record()
    record["packet_copy_proof"]["verified"] = False
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_rejects_freeze_with_clean_exit() -> None:
    record = _master_record()
    record["frame_compare"]["freeze_runs"] = [{"frame": 100, "run_length_frames": 3}]
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_rejects_failed_check() -> None:
    record = _master_record()
    record["exit_code"] = 2
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_rejects_unchecked_seam() -> None:
    record = _master_record()
    record["reel_seams"][0]["checked"] = False
    assert check_master_readonly(record)["verdict"] == "fail"


def test_master_readonly_schema_contract() -> None:
    contract = compile_master_readonly_check(_master_record())
    assert contract["executed_here"] is False
    assert contract["mix_count"] == 2
    assert contract["exit_code"] == 0


def test_master_readonly_schema_rejects_bad_shape() -> None:
    record = _master_record()
    record["mixes"] = record["mixes"][:1]
    with pytest.raises(CapabilityError):
        compile_master_readonly_check(record)


def _review_record() -> dict:
    return {
        "fps": 30,
        "reviewed_frames": 2925,
        "findings": [
            {
                "finding_id": "f1",
                "frame": 412,
                "symptom": "freeze_frame",
                "verification": "neighbour_frame_compare",
                "evidence": {"run_length_frames": 4},
            },
            {
                "finding_id": "f2",
                "frame": 900,
                "symptom": "playback_overload",
                "verification": "decode_time_measure",
                "evidence": {"decode_ms": 51.0, "frame_budget_ms": 33.3},
            },
        ],
    }


def test_review_symptoms_passes() -> None:
    assert check_review_symptoms(_review_record())["verdict"] == "pass"


def test_review_symptoms_clean_review_passes() -> None:
    record = _review_record()
    record["findings"] = []
    assert check_review_symptoms(record)["verdict"] == "pass"


def test_review_symptoms_rejects_unknown_symptom() -> None:
    record = _review_record()
    record["findings"][0]["symptom"] = "looks_weird"
    assert check_review_symptoms(record)["verdict"] == "fail"


def test_review_symptoms_rejects_wrong_verification() -> None:
    record = _review_record()
    record["findings"][0]["verification"] = "decode_time_measure"
    assert check_review_symptoms(record)["verdict"] == "fail"


def test_review_symptoms_rejects_thin_evidence() -> None:
    record = _review_record()
    record["findings"][0]["evidence"] = {"run_length_frames": 1}
    assert check_review_symptoms(record)["verdict"] == "fail"


def test_review_symptoms_rejects_overload_inside_budget() -> None:
    record = _review_record()
    record["findings"][1]["evidence"] = {"decode_ms": 20.0, "frame_budget_ms": 33.3}
    assert check_review_symptoms(record)["verdict"] == "fail"


def test_review_symptoms_rejects_finding_outside_span() -> None:
    record = _review_record()
    record["findings"][0]["frame"] = 99999
    assert check_review_symptoms(record)["verdict"] == "fail"


def test_review_symptom_schema_contract() -> None:
    contract = compile_review_symptoms(_review_record())
    assert contract["executed_here"] is False
    assert contract["finding_count"] == 2
    assert contract["symptom_classes"] == ["freeze_frame", "playback_overload"]


def test_review_symptom_schema_rejects_bad_shape() -> None:
    record = copy.deepcopy(_review_record())
    record["reviewed_frames"] = 0
    with pytest.raises(CapabilityError):
        compile_review_symptoms(record)
