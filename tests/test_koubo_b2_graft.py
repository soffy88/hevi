"""Koubo B2 voice-unify graft tests.

Thresholds mirror the 2026-12-20 evidence run on real
segmented audio: LUFS spread after <= 2 dB, same-voice
profile <= 3.5 dB, above 6 dB flagged, sibilance
<= -16 dB, band gains capped at 12 dB.
"""

from __future__ import annotations

import pytest

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.voice_unify_chain_gate import (
    band_gains_db,
    check_voice_unify_chain,
    saturated_bands,
)
from hevi.capabilities.voice_unify_chain_schema import compile_voice_unify_chain
from hevi.capabilities.voice_unify_measurement_gate import (
    check_voice_unify_measurement,
)
from hevi.capabilities.voice_unify_measurement_schema import (
    compile_voice_unify_measurement,
)
from hevi.capabilities.voice_unify_plan_gate import check_voice_unify_plan
from hevi.capabilities.voice_unify_plan_schema import compile_voice_unify_plan
from hevi.capabilities.voice_unify_recoverability_gate import (
    check_voice_unify_recoverability,
)
from hevi.capabilities.voice_unify_recoverability_schema import (
    compile_voice_unify_recoverability,
)


def good_chain():
    return {
        "steps": ["spectral_match", "de_ess", "shared_reverb", "loudness"],
        "match_strength": 0.85,
        "max_band_gain_db": 12.0,
        "de_ess": {"band_hz": [5000, 9000], "max_reduction_db": 8.0},
        "shared_reverb_wet_db": -20.0,
        "reverb_seed": 7,
        "target_rms_db": -20.0,
        "peak_ceiling_db": -1.0,
    }


def measure(lufs, dist, sib=-20.0):
    return {
        "lufs": lufs,
        "rms_dbfs": -20.0,
        "centroid_hz": 600,
        "sibilance_ratio_db": sib,
        "profile_dist_db": dist,
    }


def good_measurement():
    return {
        "segments": [
            {"segment_id": "s1", "same_voice": True,
             "before": measure(-17.0, 0.0), "after": measure(-20.0, 0.4)},
            {"segment_id": "s2", "same_voice": True,
             "before": measure(-30.0, 3.4), "after": measure(-20.8, 2.5)},
        ]
    }


def good_plan():
    return {
        "reference_segment_id": "s1",
        "segments": [
            {"segment_id": "s1", "source_kind": "own_tts",
             "rms_dbfs": -17.0, "duration_s": 2.0},
            {"segment_id": "s2", "source_kind": "own_tts",
             "artificial_degradation": "gain-9", "labeled_artificial": True},
        ],
    }


# --- chain gate ---

def test_chain_passes():
    assert check_voice_unify_chain(good_chain())["verdict"] == "pass"


@pytest.mark.parametrize("mutate", [
    lambda p: p.update(steps=["loudness", "de_ess", "shared_reverb", "spectral_match"]),
    lambda p: p.update(match_strength=1.0),
    lambda p: p.update(max_band_gain_db=18.0),
    lambda p: p.update(de_ess={"band_hz": [3000, 6000], "max_reduction_db": 8.0}),
    lambda p: p.update(de_ess={"band_hz": [5000, 9000], "max_reduction_db": 14.0}),
    lambda p: p.update(shared_reverb_wet_db=-6.0),
    lambda p: p.pop("reverb_seed"),
    lambda p: p.update(target_rms_db=-10.0),
    lambda p: p.update(peak_ceiling_db=0.0),
    lambda p: p.update(executed_here=True),
])
def test_chain_rejects(mutate):
    plan = good_chain()
    mutate(plan)
    assert check_voice_unify_chain(plan)["verdict"] == "fail"


def test_band_gains_capped_and_saturated():
    ref = [0.0] * 22
    prof = [0.0] * 22
    prof[-1] = -40.0
    gains = band_gains_db(prof, ref)
    assert max(gains) == 12.0
    assert saturated_bands(gains) >= 1
    same = band_gains_db(ref, ref)
    assert all(g == 0.0 for g in same)


# --- measurement gate ---

def test_measurement_passes():
    result = check_voice_unify_measurement(good_measurement())
    assert result["verdict"] == "pass"
    assert result["lufs_spread_after_db"] == 0.8


@pytest.mark.parametrize("mutate", [
    lambda r: r["segments"][1]["after"].update(lufs=-24.0),
    lambda r: r["segments"][1]["after"].update(profile_dist_db=8.9),
    lambda r: r["segments"][1]["after"].update(profile_dist_db=5.0),
    lambda r: r["segments"][1]["after"].update(sibilance_ratio_db=-12.0),
    lambda r: r["segments"][1].pop("before"),
    lambda r: r.update(segments=r["segments"][:1]),
])
def test_measurement_rejects(mutate):
    record = good_measurement()
    mutate(record)
    assert check_voice_unify_measurement(record)["verdict"] == "fail"


def test_measurement_flagged_unrecoverable_passes():
    record = good_measurement()
    record["segments"][1]["same_voice"] = False
    record["segments"][1]["after"]["profile_dist_db"] = 8.9
    record["segments"][1]["flagged_unrecoverable"] = True
    assert check_voice_unify_measurement(record)["verdict"] == "pass"


# --- recoverability gate ---

def test_recoverability_passes():
    record = {"segments": [
        {"segment_id": "s1", "same_voice": True,
         "band_gains_db": [1.0, -2.0], "profile_dist_after_db": 2.1},
        {"segment_id": "s2", "same_voice": True,
         "band_gains_db": [12.0, 12.0, 12.0, 12.0],
         "profile_dist_after_db": 8.9,
         "flagged_unrecoverable": True, "remedy": "re_generate"},
    ]}
    assert check_voice_unify_recoverability(record)["verdict"] == "pass"


@pytest.mark.parametrize("seg", [
    {"segment_id": "s", "same_voice": True,
     "band_gains_db": [12.0] * 4, "profile_dist_after_db": 8.9},
    {"segment_id": "s", "same_voice": True,
     "band_gains_db": [12.0] * 4, "profile_dist_after_db": 8.9,
     "flagged_unrecoverable": True},
    {"segment_id": "s", "same_voice": False,
     "band_gains_db": [1.0], "profile_dist_after_db": 5.4},
    {"segment_id": "s", "same_voice": True, "profile_dist_after_db": 2.0},
])
def test_recoverability_rejects(seg):
    assert check_voice_unify_recoverability({"segments": [seg]})["verdict"] == "fail"


# --- plan gate ---

def test_plan_passes():
    assert check_voice_unify_plan(good_plan())["verdict"] == "pass"


@pytest.mark.parametrize("mutate", [
    lambda p: p["segments"][1].update(source_kind="voice_clone"),
    lambda p: p["segments"][1].update(cloned=True),
    lambda p: p["segments"][1].update(source_kind="downloaded"),
    lambda p: p["segments"][1].pop("labeled_artificial"),
    lambda p: p.update(reference_segment_id="nope"),
    lambda p: p["segments"][0].update(rms_dbfs=-90.0),
    lambda p: p["segments"][0].update(duration_s=0.1),
    lambda p: p["segments"].append(dict(p["segments"][0])),
])
def test_plan_rejects(mutate):
    plan = good_plan()
    mutate(plan)
    assert check_voice_unify_plan(plan)["verdict"] == "fail"


# --- schemas ---

def test_schemas_compile_and_refuse_execution():
    chain = compile_voice_unify_chain(good_chain())
    assert chain["executed_here"] is False and chain["steps_count"] == 4
    meas = compile_voice_unify_measurement(good_measurement())
    assert meas["segments_count"] == 2
    rec = compile_voice_unify_recoverability({"segments": [{"segment_id": "s"}]})
    assert rec["segments_count"] == 1
    plan = compile_voice_unify_plan(good_plan())
    assert plan["reference_segment_id"] == "s1"
    for compile_fn, bad in [
        (compile_voice_unify_chain, {"executed_here": True}),
        (compile_voice_unify_measurement, {"segments": []}),
        (compile_voice_unify_recoverability, {}),
        (compile_voice_unify_plan, {"segments": [1]}),
    ]:
        with pytest.raises(CapabilityError):
            compile_fn(bad)
