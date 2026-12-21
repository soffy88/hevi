"""LocAvatar realtime-engine discipline graft tests.

Five clean-room method gates plus five fake schemas:
streaming window protocol, speculative reply, latency and
VRAM budget, VAE tier selection, model download ledger.
Cloned voice, character swap, try-on, upstream tier names,
author-reported thresholds, and secrets never enter.
"""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.latency_vram_budget_gate import check_latency_vram_budget
from hevi.capabilities.latency_vram_budget_schema import compile_latency_vram_budget
from hevi.capabilities.model_download_ledger_gate import check_model_download_ledger
from hevi.capabilities.model_download_ledger_schema import compile_model_download_ledger
from hevi.capabilities.speculative_reply_gate import check_speculative_reply
from hevi.capabilities.speculative_reply_schema import compile_speculative_reply
from hevi.capabilities.streaming_window_protocol_gate import (
    check_streaming_window_protocol,
)
from hevi.capabilities.streaming_window_protocol_schema import (
    compile_streaming_window_protocol,
)
from hevi.capabilities.vae_tier_selection_gate import check_vae_tier_selection
from hevi.capabilities.vae_tier_selection_schema import compile_vae_tier_selection


def good_session():
    return {
        "voice_source": "own",
        "portrait_source": "uploaded_real_person",
        "portrait_authorized": True,
        "channels": {"control": "ndjson-lines", "video": "rgb24-frames", "audio": "pcm-frames"},
        "frames": [
            {"kind": "control", "seq": 1, "at_ms": 0},
            {"kind": "video", "seq": 2, "at_ms": 40},
            {"kind": "audio", "seq": 3, "at_ms": 40},
            {"kind": "video", "seq": 4, "at_ms": 80},
        ],
        "windows": [
            {"window_id": "w1", "start_seq": 1, "end_seq": 3},
            {"window_id": "w2", "start_seq": 4, "end_seq": 6},
        ],
        "cancellations": [
            {"window_id": "w2", "at_boundary": True, "receipt": True, "claimed_stopped": True}
        ],
        "idle_crossfade": {"enabled": True, "duration_ms": 300},
        "worker": {"resident": True, "voice_switch_restarts_worker": False},
    }


def test_session_passes():
    assert check_streaming_window_protocol(good_session())["ok"] is True


def test_session_cloned_voice_refused():
    record = good_session()
    record["voice_source"] = "cloned"
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_unauthorized_portrait_refused():
    record = good_session()
    record["portrait_authorized"] = False
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_channels_must_be_separate():
    record = good_session()
    record["channels"]["audio"] = "rgb24-frames"
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_frame_seq_monotonic():
    record = good_session()
    record["frames"][3]["seq"] = 3
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_cancel_only_at_boundary():
    record = good_session()
    record["cancellations"][0]["at_boundary"] = False
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_stopped_needs_receipt():
    record = good_session()
    record["cancellations"][0]["receipt"] = False
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_worker_stays_resident():
    record = good_session()
    record["worker"]["voice_switch_restarts_worker"] = True
    assert check_streaming_window_protocol(record)["ok"] is False


def test_session_secret_refused():
    record = good_session()
    record["api_key"] = "x"
    assert check_streaming_window_protocol(record)["ok"] is False


def good_reply():
    return {
        "asr_partials": [{"at_ms": 200}, {"at_ms": 450}],
        "final_transcript_at_ms": 600,
        "speculative_started_at_ms": 450,
        "released_at_ms": 650,
        "released_matches_final": True,
        "prerendered": [
            {"kind": "greeting", "voice_source": "own", "invalidated_when": "voice changes"}
        ],
        "warmup_claimed": True,
        "warmup": {"performed": True, "duration_ms": 1200},
    }


def test_reply_passes():
    assert check_speculative_reply(good_reply())["ok"] is True


def test_reply_release_before_final_refused():
    record = good_reply()
    record["released_at_ms"] = 500
    assert check_speculative_reply(record)["ok"] is False


def test_reply_unconfirmed_release_refused():
    record = good_reply()
    record["unconfirmed_released"] = True
    assert check_speculative_reply(record)["ok"] is False


def test_reply_prerender_needs_invalidation():
    record = good_reply()
    record["prerendered"][0]["invalidated_when"] = ""
    assert check_speculative_reply(record)["ok"] is False


def test_reply_prerender_cloned_refused():
    record = good_reply()
    record["prerendered"][0]["voice_source"] = "cloned"
    assert check_speculative_reply(record)["ok"] is False


def test_reply_warmup_needs_evidence():
    record = good_reply()
    record["warmup"]["duration_ms"] = 0
    assert check_speculative_reply(record)["ok"] is False


def good_budget():
    stage = {"budget_ms": 300, "measured_ms": 250, "source": "measured_here"}
    return {
        "hardware": "rtx-4090-24gb",
        "measured_on": "2026-12-21",
        "stages": {name: dict(stage) for name in ("vad", "asr", "llm", "tts", "video", "upscale")},
        "total_budget_ms": 2000,
        "vram": {"budget_gib": 22.0, "peak_measured_gib": 18.5, "source": "measured_here"},
    }


def test_budget_passes():
    assert check_latency_vram_budget(good_budget())["ok"] is True


def test_budget_author_numbers_refused():
    record = good_budget()
    record["stages"]["video"]["source"] = "upstream_author_report"
    assert check_latency_vram_budget(record)["ok"] is False


def test_budget_stage_sum_fits_total():
    record = good_budget()
    record["total_budget_ms"] = 1000
    assert check_latency_vram_budget(record)["ok"] is False


def test_budget_over_budget_needs_action():
    record = good_budget()
    record["stages"]["llm"]["measured_ms"] = 900
    assert check_latency_vram_budget(record)["ok"] is False
    record["over_budget_action"] = "downgrade"
    assert check_latency_vram_budget(record)["ok"] is True


def test_budget_vram_over_needs_action():
    record = good_budget()
    record["vram"]["peak_measured_gib"] = 23.5
    assert check_latency_vram_budget(record)["ok"] is False


def good_selection():
    return {
        "tiers": [
            {"name": "hevi-fast", "speed_ms": 12, "sharpness_score": 0.81, "vram_gib": 2.1},
            {"name": "hevi-full", "speed_ms": 40, "sharpness_score": 0.94, "vram_gib": 5.6},
        ],
        "ab_runs": [
            {"tier": "hevi-fast", "input_id": "clip-01", "seed": 7, "hardware": "rtx-4090"},
            {"tier": "hevi-full", "input_id": "clip-01", "seed": 7, "hardware": "rtx-4090"},
        ],
        "selection": {
            "tier": "hevi-fast",
            "evidence": "ab-2026-12-21 run sheet",
            "decided_on": "2026-12-21",
        },
    }


def test_selection_passes():
    assert check_vae_tier_selection(good_selection())["ok"] is True


def test_selection_upstream_name_refused():
    record = good_selection()
    record["tiers"][0]["name"] = "FAST8"
    record["ab_runs"][0]["tier"] = "FAST8"
    record["selection"]["tier"] = "FAST8"
    assert check_vae_tier_selection(record)["ok"] is False


def test_selection_ab_must_be_controlled():
    record = good_selection()
    record["ab_runs"][1]["seed"] = 8
    assert check_vae_tier_selection(record)["ok"] is False


def test_selection_needs_evidence():
    record = good_selection()
    record["selection"]["evidence"] = ""
    assert check_vae_tier_selection(record)["ok"] is False


def good_ledger():
    return {
        "downloads": [
            {
                "model": "hevi-tts-small",
                "purpose": "tts",
                "source": "hf:example/hevi-tts-small",
                "size_bytes": 104857600,
                "sha256": "a" * 64,
                "license_declared": "Apache-2.0",
                "resume_supported": True,
                "verified": True,
                "enabled": True,
                "obligations": {
                    "attribution_required": False,
                    "regions_excluded": [],
                    "revenue_threshold_usd": None,
                },
            }
        ]
    }


def test_ledger_passes():
    assert check_model_download_ledger(good_ledger())["ok"] is True


def test_ledger_clone_purpose_refused():
    record = good_ledger()
    record["downloads"][0]["purpose"] = "voice_clone"
    assert check_model_download_ledger(record)["ok"] is False


def test_ledger_swap_purpose_refused():
    record = good_ledger()
    record["downloads"][0]["purpose"] = "character_swap"
    assert check_model_download_ledger(record)["ok"] is False


def test_ledger_unverified_never_enabled():
    record = good_ledger()
    record["downloads"][0]["verified"] = False
    assert check_model_download_ledger(record)["ok"] is False


def test_ledger_obligations_before_enable():
    record = good_ledger()
    del record["downloads"][0]["obligations"]
    assert check_model_download_ledger(record)["ok"] is False


def test_ledger_bad_sha256_refused():
    record = good_ledger()
    record["downloads"][0]["sha256"] = "xyz"
    assert check_model_download_ledger(record)["ok"] is False


def test_schemas_compile_fake():
    assert compile_streaming_window_protocol(good_session())["executed_here"] is False
    assert compile_speculative_reply(good_reply())["executed_here"] is False
    assert compile_latency_vram_budget(good_budget())["executed_here"] is False
    assert compile_vae_tier_selection(good_selection())["executed_here"] is False
    assert compile_model_download_ledger(good_ledger())["executed_here"] is False


def test_schemas_refuse_execution_claims():
    for compile_fn, record in (
        (compile_streaming_window_protocol, good_session()),
        (compile_speculative_reply, good_reply()),
        (compile_latency_vram_budget, good_budget()),
        (compile_vae_tier_selection, good_selection()),
        (compile_model_download_ledger, good_ledger()),
    ):
        bad = copy.deepcopy(record)
        bad["executed_here"] = True
        with pytest.raises(CapabilityError):
            compile_fn(bad)
