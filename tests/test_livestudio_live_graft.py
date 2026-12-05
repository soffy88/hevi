"""Tests for the LiveStudio-Live graft.

Every capability gets a positive case and at least one
negative case. The registration test asserts all six names
are present exactly once. The scheduler (A2) tests drive
the real state machine: queue cap 3, 20000 ms expiry,
cooldown, observe vs auto_insert, like accumulation, and
gift-only pools. The semantic (A3) tests assert fail-closed
behaviour: disabled means no match, enabled without a key
refuses, below-threshold means no match. The schema (B)
tests assert ``compile_*`` returns a contract declaring
``executed_here`` false and ``output_file`` None on a
well-formed input, and raises ``CapabilityError`` on any
shape violation. No test runs a model, loads a weight file,
reads a live danmaku feed, starts a stream, or carries a key.
"""

from __future__ import annotations

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.livestudio_clip_schedule_schema import (
    compile_livestudio_clip_schedule,
)
from hevi.capabilities.livestudio_clip_scheduler_gate import (
    ClipScheduler,
    check_livestudio_clip_scheduler,
)
from hevi.capabilities.livestudio_semantic_route_gate import (
    check_livestudio_semantic_route,
    decide_semantic,
)
from hevi.capabilities.livestudio_semantic_route_schema import (
    compile_livestudio_semantic_route,
)
from hevi.capabilities.livestudio_workbench_gate import check_livestudio_workbench
from hevi.capabilities.livestudio_workbench_schema import compile_livestudio_workbench

EXPECTED_LIVESTUDIO_NAMES = {
    "qa.livestudio_workbench_gate",
    "qa.livestudio_clip_scheduler_gate",
    "qa.livestudio_semantic_route_gate",
    "video.livestudio_workbench_schema",
    "video.livestudio_clip_schedule_schema",
    "video.livestudio_semantic_route_schema",
}


def test_all_livestudio_names_registered():
    found = [c.name for c in list_capabilities() if c.name in EXPECTED_LIVESTUDIO_NAMES]
    assert sorted(found) == sorted(EXPECTED_LIVESTUDIO_NAMES)


# ---- shared fixtures ----


def _good_workbench() -> dict:
    return {
        "panels": [
            "media_library",
            "rules_editor",
            "event_timeline",
            "simulator",
            "output_window",
        ],
        "media_library": [
            {"name": "standby_a", "duration_seconds": 15},
            {"name": "standby_b", "duration_seconds": 4},
            {"name": "welcome", "duration_seconds": 3},
            {"name": "thanks", "duration_seconds": 3},
            {"name": "gift_a", "duration_seconds": 5},
        ],
        "idle_pool": ["standby_a", "standby_b"],
        "rules": [
            {"trigger": "join", "clip": "welcome"},
            {"trigger": "follow", "clip": "thanks"},
        ],
        "output_window": {"width": 720, "height": 1280},
        "recording": {"width": 720, "height": 1280},
    }


def _good_scheduler() -> dict:
    return {
        "idle_pool": ["standby_a", "standby_b"],
        "library": ["standby_a", "standby_b", "welcome", "thanks", "gift_a"],
        "cooldowns": {"join": 10},
        "like_threshold": 10,
        "queue_cap": 3,
        "expiry_ms": 20000,
        "mode": "observe",
        "gift_pools": {"rose": ["gift_a"]},
    }


def _good_semantic() -> dict:
    return {
        "enabled": False,
        "threshold": 0.8,
        "timeout_ms": 2500,
        "max_concurrency": 4,
        "has_key": False,
        "misses_leaderboard": {"limit": 100, "order_by": "hits_desc"},
    }


def _auto_scheduler() -> ClipScheduler:
    return ClipScheduler({**_good_scheduler(), "mode": "auto_insert", "armed_session": "s1"})


def _live_event(event_type: str, clip: str, now_ms: int, **extra: object) -> dict:
    event: dict = {
        "type": event_type,
        "clip": clip,
        "session": "s1",
        "received_ms": now_ms,
        "occurred_ms": now_ms,
    }
    event.update(extra)
    return event


# ---- A1 workbench gate ----


def test_workbench_gate_passes_good_plan():
    assert check_livestudio_workbench(_good_workbench())["verdict"] == "pass"


def test_workbench_gate_rejects_missing_panel():
    plan = _good_workbench()
    plan["panels"] = [p for p in plan["panels"] if p != "simulator"]
    result = check_livestudio_workbench(plan)
    assert result["verdict"] == "fail"
    assert result["issues"][0]["code"] == "panel_missing"


def test_workbench_gate_rejects_wrong_output_size():
    plan = _good_workbench()
    plan["output_window"] = {"width": 1280, "height": 720}
    assert check_livestudio_workbench(plan)["issues"][0]["code"] == ("output_window_not_9_16")


def test_workbench_gate_rejects_idle_pool_outside_library():
    plan = _good_workbench()
    plan["idle_pool"] = ["standby_a", "missing_clip"]
    assert check_livestudio_workbench(plan)["issues"][0]["code"] == ("idle_pool_unknown_clip")


def test_workbench_gate_rejects_unknown_rule_trigger():
    plan = _good_workbench()
    plan["rules"] = [{"trigger": "poke", "clip": "welcome"}]
    assert check_livestudio_workbench(plan)["issues"][0]["code"] == ("rule_unknown_trigger")


def test_workbench_gate_rejects_prebuilt_collector_exe():
    plan = _good_workbench()
    plan["collector"] = {"prebuilt_exe": True}
    assert check_livestudio_workbench(plan)["issues"][0]["code"] == (
        "collector_prebuilt_exe_refused"
    )


def test_workbench_gate_accepts_pinned_loopback_collector():
    plan = _good_workbench()
    plan["collector"] = {
        "source_pinned": "abc1234",
        "sha256": "a" * 64,
        "bind": "127.0.0.1",
    }
    assert check_livestudio_workbench(plan)["verdict"] == "pass"


def test_workbench_gate_rejects_collector_without_sha256():
    plan = _good_workbench()
    plan["collector"] = {"source_pinned": "abc1234", "bind": "127.0.0.1"}
    assert check_livestudio_workbench(plan)["issues"][0]["code"] == ("collector_sha256_missing")


def test_workbench_gate_rejects_non_object():
    assert check_livestudio_workbench("nope")["issues"][0]["code"] == ("plan_not_object")


# ---- A2 clip scheduler gate + state machine ----


def test_scheduler_gate_passes_good_plan():
    assert check_livestudio_clip_scheduler(_good_scheduler())["verdict"] == "pass"


def test_scheduler_gate_rejects_wrong_queue_cap():
    plan = _good_scheduler()
    plan["queue_cap"] = 5
    assert check_livestudio_clip_scheduler(plan)["issues"][0]["code"] == ("queue_cap_not_measured")


def test_scheduler_gate_rejects_wrong_expiry():
    plan = _good_scheduler()
    plan["expiry_ms"] = 60000
    assert check_livestudio_clip_scheduler(plan)["issues"][0]["code"] == ("expiry_not_measured")


def test_scheduler_gate_rejects_negative_cooldown():
    plan = _good_scheduler()
    plan["cooldowns"] = {"join": -1}
    assert check_livestudio_clip_scheduler(plan)["issues"][0]["code"] == ("cooldown_negative")


def test_scheduler_gate_rejects_unknown_mode():
    plan = _good_scheduler()
    plan["mode"] = "always"
    assert check_livestudio_clip_scheduler(plan)["issues"][0]["code"] == ("mode_unknown")


def test_scheduler_gate_rejects_gift_pool_outside_library():
    plan = _good_scheduler()
    plan["gift_pools"] = {"rose": ["no_such_clip"]}
    assert check_livestudio_clip_scheduler(plan)["issues"][0]["code"] == ("gift_pool_unknown_clip")


def test_scheduler_observe_mode_only_watches():
    scheduler = ClipScheduler(_good_scheduler())
    assert scheduler.enqueue(_live_event("join", "welcome", 1000), 1000) == "observe"


def test_scheduler_auto_insert_queues_and_caps_at_three():
    scheduler = _auto_scheduler()
    assert scheduler.enqueue(_live_event("join", "welcome", 1000), 1000) == "queued"
    assert scheduler.enqueue(_live_event("follow", "thanks", 12000), 12000) == "queued"
    assert (
        scheduler.enqueue(
            {
                "type": "gift",
                "gift_id": "rose",
                "session": "s1",
                "received_ms": 13000,
                "occurred_ms": 13000,
            },
            13000,
        )
        == "queued"
    )
    assert scheduler.enqueue(_live_event("share", "thanks", 14000), 14000) == ("queue_full")


def test_scheduler_cooldown_blocks_repeat_join():
    scheduler = _auto_scheduler()
    assert scheduler.enqueue(_live_event("join", "welcome", 1000), 1000) == "queued"
    assert scheduler.next_clip(1500) == "welcome"
    assert scheduler.enqueue(_live_event("join", "welcome", 2000), 2000) == ("rate_limited")
    assert scheduler.enqueue(_live_event("join", "welcome", 11000), 11000) == "queued"


def test_scheduler_expired_event_refused():
    scheduler = _auto_scheduler()
    assert scheduler.enqueue(
        _live_event("chat", "thanks", 30000, received_ms=1000, occurred_ms=1000), 30000
    ) == ("expired")


def test_scheduler_like_accumulates_to_threshold():
    scheduler = _auto_scheduler()
    event = _live_event("like", "thanks", 15000)
    assert scheduler.like(9, event, 15000) == "observe"
    assert scheduler.like(1, event, 15000) == "queued"


def test_scheduler_gift_without_pool_is_no_match():
    scheduler = _auto_scheduler()
    event = {
        "type": "gift",
        "gift_id": "unknown_gift",
        "session": "s1",
        "received_ms": 1000,
        "occurred_ms": 1000,
    }
    assert scheduler.enqueue(event, 1000) == "no_match"


def test_scheduler_idle_pool_rotates_when_queue_empty():
    scheduler = ClipScheduler(_good_scheduler())
    assert scheduler.next_clip(1000) == "standby_a"
    assert scheduler.next_clip(2000) == "standby_b"
    assert scheduler.next_clip(3000) == "standby_a"


def test_scheduler_next_clip_drains_queue_first():
    scheduler = _auto_scheduler()
    scheduler.enqueue(_live_event("join", "welcome", 1000), 1000)
    assert scheduler.next_clip(2000) == "welcome"
    assert scheduler.next_clip(3000) == "standby_a"


def test_scheduler_unarmed_session_only_observes():
    scheduler = _auto_scheduler()
    event = _live_event("join", "welcome", 1000)
    event["session"] = "other"
    assert scheduler.enqueue(event, 1000) == "observe"


def test_scheduler_unknown_clip_is_media_error():
    scheduler = _auto_scheduler()
    assert scheduler.enqueue(_live_event("join", "no_such_clip", 1000), 1000) == ("media_error")


# ---- A3 semantic route gate ----


def test_semantic_gate_passes_good_plan_default_off():
    assert check_livestudio_semantic_route(_good_semantic())["verdict"] == "pass"


def test_semantic_gate_rejects_key_in_plan():
    plan = _good_semantic()
    plan["key"] = "sk-secret"
    result = check_livestudio_semantic_route(plan)
    assert result["verdict"] == "fail"
    assert result["issues"][0]["code"] == "key_in_plan_refused"


def test_semantic_gate_rejects_threshold_above_one():
    plan = _good_semantic()
    plan["threshold"] = 1.5
    assert check_livestudio_semantic_route(plan)["issues"][0]["code"] == ("threshold_invalid")


def test_semantic_gate_rejects_timeout_below_floor():
    plan = _good_semantic()
    plan["timeout_ms"] = 100
    assert check_livestudio_semantic_route(plan)["issues"][0]["code"] == ("timeout_invalid")


def test_semantic_gate_rejects_misses_limit_above_100():
    plan = _good_semantic()
    plan["misses_leaderboard"] = {"limit": 500, "order_by": "hits_desc"}
    assert check_livestudio_semantic_route(plan)["issues"][0]["code"] == ("misses_limit_invalid")


def test_semantic_gate_rejects_misses_wrong_order():
    plan = _good_semantic()
    plan["misses_leaderboard"] = {"limit": 100, "order_by": "last_desc"}
    assert check_livestudio_semantic_route(plan)["issues"][0]["code"] == ("misses_order_invalid")


def test_semantic_disabled_means_no_match():
    config = {"enabled": False, "threshold": 0.8, "has_key": True}
    result = decide_semantic(config, "hello", [{"id": "r1"}], {"choice": "r1", "confidence": 0.99})
    assert result["outcome"] == "no_match"
    assert result["miss"] is True


def test_semantic_enabled_without_key_refuses():
    config = {"enabled": True, "threshold": 0.8, "has_key": False}
    result = decide_semantic(config, "hello", [{"id": "r1"}], {"choice": "r1", "confidence": 0.99})
    assert result["outcome"] == "model_key"
    assert result["miss"] is False


def test_semantic_below_threshold_is_no_match():
    config = {"enabled": True, "threshold": 0.8, "has_key": True}
    result = decide_semantic(config, "hello", [{"id": "r1"}], {"choice": "r1", "confidence": 0.5})
    assert result["outcome"] == "no_match"
    assert result["miss"] is True


def test_semantic_at_threshold_matches():
    config = {"enabled": True, "threshold": 0.8, "has_key": True}
    result = decide_semantic(config, "hello", [{"id": "r1"}], {"choice": "r1", "confidence": 0.8})
    assert result["outcome"] == "matched"
    assert result["id"] == "r1"


def test_semantic_busy_refuses():
    config = {"enabled": True, "threshold": 0.8, "has_key": True}
    result = decide_semantic(
        config,
        "hello",
        [{"id": "r1"}],
        {"choice": "r1", "confidence": 0.99},
        pending=4,
    )
    assert result["outcome"] == "model_busy"


def test_semantic_invalid_answer_is_model_error():
    config = {"enabled": True, "threshold": 0.8, "has_key": True}
    result = decide_semantic(config, "hello", [{"id": "r1"}], {"choice": "r9", "confidence": 0.99})
    assert result["outcome"] == "model_error"


# ---- B schemas ----


def test_workbench_schema_compiles_good_plan():
    contract = compile_livestudio_workbench(_good_workbench())
    assert contract["contract"] == "livestudio-workbench"
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["clip_count"] == 5


def test_workbench_schema_rejects_wrong_output_size():
    plan = _good_workbench()
    plan["output_window"] = {"width": 1080, "height": 1920}
    with pytest.raises(CapabilityError, match="720x1280"):
        compile_livestudio_workbench(plan)


def test_workbench_schema_refuses_executed_claim():
    plan = _good_workbench()
    plan["executed_here"] = True
    with pytest.raises(CapabilityError, match="refused here"):
        compile_livestudio_workbench(plan)


def test_clip_schedule_schema_compiles_good_plan():
    contract = compile_livestudio_clip_schedule(_good_scheduler())
    assert contract["contract"] == "livestudio-clip-schedule"
    assert contract["queue_cap"] == 3
    assert contract["expiry_ms"] == 20000
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_clip_schedule_schema_rejects_wrong_queue_cap():
    plan = _good_scheduler()
    plan["queue_cap"] = 10
    with pytest.raises(CapabilityError, match="measured 3"):
        compile_livestudio_clip_schedule(plan)


def test_clip_schedule_schema_rejects_unknown_mode():
    plan = _good_scheduler()
    plan["mode"] = "always"
    with pytest.raises(CapabilityError, match="observe or auto_insert"):
        compile_livestudio_clip_schedule(plan)


def test_semantic_route_schema_compiles_good_plan():
    contract = compile_livestudio_semantic_route(
        {
            "text": "hello",
            "rules": [{"id": "r1", "description": "welcome reply"}],
            "threshold": 0.8,
            "timeout_ms": 2500,
            "max_concurrency": 4,
            "has_key": False,
        }
    )
    assert contract["contract"] == "livestudio-semantic-route"
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_semantic_route_schema_rejects_duplicate_rule_ids():
    with pytest.raises(CapabilityError, match="duplicate rule id"):
        compile_livestudio_semantic_route(
            {
                "text": "hello",
                "rules": [
                    {"id": "r1", "description": "a"},
                    {"id": "r1", "description": "b"},
                ],
            }
        )


def test_semantic_route_schema_rejects_bad_rule_id():
    with pytest.raises(CapabilityError, match="r\\[0-9\\]\\+"):
        compile_livestudio_semantic_route(
            {
                "text": "hello",
                "rules": [{"id": "rule-1", "description": "a"}],
            }
        )


def test_semantic_route_schema_rejects_too_many_rules():
    with pytest.raises(CapabilityError, match="254"):
        compile_livestudio_semantic_route(
            {
                "text": "hello",
                "rules": [{"id": f"r{i}", "description": "a"} for i in range(255)],
            }
        )


def test_semantic_route_schema_rejects_key_in_plan():
    with pytest.raises(CapabilityError, match="never carry a key"):
        compile_livestudio_semantic_route(
            {
                "text": "hello",
                "rules": [{"id": "r1", "description": "a"}],
                "key": "sk-secret",
            }
        )


def test_semantic_route_schema_rejects_long_text():
    with pytest.raises(CapabilityError, match="500"):
        compile_livestudio_semantic_route(
            {
                "text": "x" * 501,
                "rules": [{"id": "r1", "description": "a"}],
            }
        )
