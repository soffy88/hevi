"""Xiaoyu realtime-session discipline graft tests.

Four clean-room method gates plus four fake schemas:
session billing reconciliation, quick action discipline,
voice provider matrix, avatar asset readiness. Companion
positioning, cloned voice, secrets, and upstream catalogs
never enter.
"""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.avatar_asset_readiness_gate import (
    check_avatar_asset_readiness,
)
from hevi.capabilities.avatar_asset_readiness_schema import (
    compile_avatar_asset_readiness,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.quick_action_discipline_gate import (
    check_quick_action_discipline,
)
from hevi.capabilities.quick_action_discipline_schema import (
    compile_quick_action_discipline,
)
from hevi.capabilities.realtime_session_billing_gate import (
    check_realtime_session_billing,
)
from hevi.capabilities.realtime_session_billing_schema import (
    compile_realtime_session_billing,
)
from hevi.capabilities.voice_provider_matrix_gate import (
    check_voice_provider_matrix,
)
from hevi.capabilities.voice_provider_matrix_schema import (
    compile_voice_provider_matrix,
)


def good_session():
    return {
        "session_kind": "host",
        "transitions": [
            {"to": "connecting", "at_s": 0.0},
            {"to": "live", "at_s": 1.2},
            {"to": "ending", "at_s": 60.0},
            {"to": "ended_confirmed", "at_s": 61.0},
        ],
        "final_state": "ended_confirmed",
        "conn_ack_at_s": 1.2,
        "billing_started_at_s": 1.2,
        "local_stop": True,
        "platform_end_confirmed": True,
        "ledger_closed": True,
    }


def pending_session():
    record = good_session()
    record["transitions"] = [
        {"to": "connecting", "at_s": 0.0},
        {"to": "live", "at_s": 1.0},
        {"to": "pending_reconciliation", "at_s": 30.0},
    ]
    record["final_state"] = "pending_reconciliation"
    record["platform_end_confirmed"] = False
    record["ledger_closed"] = False
    record["recheck_on_next_start"] = True
    return record


def test_session_confirmed_passes():
    assert check_realtime_session_billing(good_session())["ok"] is True


def test_session_pending_passes():
    assert check_realtime_session_billing(pending_session())["ok"] is True


def test_session_companion_refused():
    record = good_session()
    record["session_kind"] = "girlfriend"
    result = check_realtime_session_billing(record)
    assert result["ok"] is False
    assert result["issues"][0]["code"] == "companion_positioning_refused"


def test_session_secret_refused():
    record = good_session()
    record["api_key"] = "should-never-be-here"
    assert check_realtime_session_billing(record)["ok"] is False


def test_session_billing_before_ack_refused():
    record = good_session()
    record["billing_started_at_s"] = 0.5
    result = check_realtime_session_billing(record)
    assert result["issues"][0]["code"] == "billing_before_ack"


def test_session_illegal_transition_refused():
    record = good_session()
    record["transitions"] = [{"to": "live", "at_s": 0.0}]
    record["final_state"] = "live"
    assert check_realtime_session_billing(record)["ok"] is False


def test_session_unconfirmed_end_must_stay_pending():
    record = pending_session()
    record["transitions"][-1] = {"to": "ending", "at_s": 30.0}
    record["transitions"].append({"to": "ended_confirmed", "at_s": 31.0})
    record["final_state"] = "ended_confirmed"
    result = check_realtime_session_billing(record)
    assert result["issues"][0]["code"] == "unconfirmed_end_not_pending"


def test_session_ledger_open_while_pending():
    record = pending_session()
    record["ledger_closed"] = True
    result = check_realtime_session_billing(record)
    assert result["issues"][0]["code"] == "ledger_closed_while_pending"


def test_session_billing_stopped_unproven_refused():
    record = pending_session()
    record["billing_stopped_claimed"] = True
    result = check_realtime_session_billing(record)
    assert result["issues"][0]["code"] == "billing_stopped_unproven"


def test_session_retry_before_reconcile_refused():
    record = pending_session()
    record["outcome_unknown"] = True
    record["retried"] = True
    result = check_realtime_session_billing(record)
    assert result["issues"][0]["code"] == "retry_before_reconcile"


def test_session_minimize_claim_refused():
    record = good_session()
    record["billing_paused_on_minimize"] = True
    assert check_realtime_session_billing(record)["ok"] is False


def test_session_schema_compiles():
    contract = compile_realtime_session_billing(good_session())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    with pytest.raises(CapabilityError):
        compile_realtime_session_billing({"executed_here": True})


def good_actions():
    return {
        "vocabulary_source": "own_vocabulary",
        "cooldown_s": 2.0,
        "actions": [
            {"action_id": "wave_hello", "category": "greeting"},
            {"action_id": "nod_yes", "category": "gesture"},
            {"action_id": "smile", "category": "expression"},
        ],
        "dispatches": [
            {
                "action_id": "wave_hello",
                "session_state": "live",
                "at_s": 5.0,
                "receipt": "confirmed",
            },
            {
                "action_id": "nod_yes",
                "session_state": "live",
                "at_s": 8.0,
                "receipt": "missing",
                "receipt_missing_flagged": True,
                "success_claimed": False,
            },
        ],
    }


def test_actions_pass():
    assert check_quick_action_discipline(good_actions())["ok"] is True


def test_actions_upstream_vocabulary_refused():
    plan = good_actions()
    plan["vocabulary_source"] = "upstream_catalog"
    assert check_quick_action_discipline(plan)["ok"] is False


def test_actions_cooldown_violated():
    plan = good_actions()
    plan["dispatches"][1]["at_s"] = 6.0
    result = check_quick_action_discipline(plan)
    assert result["issues"][0]["code"] == "cooldown_violated"


def test_actions_dispatch_not_live_refused():
    plan = good_actions()
    plan["dispatches"][0]["session_state"] = "ending"
    assert check_quick_action_discipline(plan)["ok"] is False


def test_actions_missing_receipt_unflagged_refused():
    plan = good_actions()
    plan["dispatches"][1]["receipt_missing_flagged"] = False
    result = check_quick_action_discipline(plan)
    assert result["issues"][0]["code"] == "missing_receipt_unflagged"


def test_actions_unconfirmed_claimed_done_refused():
    plan = good_actions()
    plan["dispatches"][1]["success_claimed"] = True
    result = check_quick_action_discipline(plan)
    assert result["issues"][0]["code"] == "unconfirmed_claimed_done"


def test_actions_schema_compiles():
    contract = compile_quick_action_discipline(good_actions())
    assert contract["actions_count"] == 3
    assert contract["executed_here"] is False


def good_matrix():
    return {
        "as_of": "2026-12-21",
        "providers": [
            {
                "provider_id": "provider_a",
                "capabilities": {
                    "text_dialogue": True,
                    "preview": True,
                    "categories": True,
                    "switch_during_session": False,
                },
                "verified_on": "2026-12-15",
                "source": "provider docs checked by hand",
            },
            {
                "provider_id": "provider_b",
                "capabilities": {
                    "text_dialogue": False,
                    "preview": True,
                    "categories": True,
                    "switch_during_session": True,
                },
                "verified_on": "2026-12-10",
                "source": "provider docs checked by hand",
            },
        ],
        "selection": {
            "provider_id": "provider_a",
            "required_capabilities": ["text_dialogue", "preview"],
        },
    }


def test_matrix_passes():
    assert check_voice_provider_matrix(good_matrix())["ok"] is True


def test_matrix_incompatible_refused():
    matrix = good_matrix()
    matrix["selection"]["provider_id"] = "provider_b"
    result = check_voice_provider_matrix(matrix)
    assert result["issues"][0]["code"] == "incompatible_selection"


def test_matrix_stale_entry_refused():
    matrix = good_matrix()
    matrix["providers"][0]["verified_on"] = "2026-10-01"
    result = check_voice_provider_matrix(matrix)
    assert result["issues"][0]["code"] == "stale_entry_routed"


def test_matrix_unverified_entry_refused():
    matrix = good_matrix()
    del matrix["providers"][0]["source"]
    assert check_voice_provider_matrix(matrix)["ok"] is False


def test_matrix_clone_bit_refused():
    matrix = good_matrix()
    matrix["providers"][0]["capabilities"]["cloned_voice"] = True
    result = check_voice_provider_matrix(matrix)
    assert result["issues"][0]["code"] == "clone_route_refused"


def test_matrix_secret_refused():
    matrix = good_matrix()
    matrix["providers"][0]["api_key"] = "should-never-be-here"
    assert check_voice_provider_matrix(matrix)["ok"] is False


def test_matrix_schema_compiles():
    contract = compile_voice_provider_matrix(good_matrix())
    assert contract["providers_count"] == 2
    assert contract["executed_here"] is False


def good_asset():
    return {
        "asset_id": "asset-001",
        "account_id": "acct-1",
        "source_kind": "authorized_photo",
        "portrait_authorization": {"granted": True, "scope": "realtime host"},
        "transitions": [
            {"to": "created"},
            {"to": "processing"},
            {"to": "ready"},
        ],
        "final_state": "ready",
        "polling": {
            "interval_s": 3.0,
            "max_attempts": 40,
            "polls": [
                {"started_at_s": 0.0, "duration_s": 0.4},
                {"started_at_s": 3.0, "duration_s": 0.4},
                {"started_at_s": 6.0, "duration_s": 0.4},
            ],
        },
        "session_open_attempted": True,
        "state_synced": True,
        "session_account_id": "acct-1",
    }


def test_asset_passes():
    assert check_avatar_asset_readiness(good_asset())["ok"] is True


def test_asset_without_authorization_refused():
    record = good_asset()
    del record["portrait_authorization"]
    result = check_avatar_asset_readiness(record)
    assert result["issues"][0]["code"] == "portrait_authorization_missing"


def test_asset_session_on_processing_refused():
    record = good_asset()
    record["transitions"] = [{"to": "created"}, {"to": "processing"}]
    record["final_state"] = "processing"
    result = check_avatar_asset_readiness(record)
    assert result["issues"][0]["code"] == "session_on_unready_asset"


def test_asset_session_unsynced_refused():
    record = good_asset()
    record["state_synced"] = False
    result = check_avatar_asset_readiness(record)
    assert result["issues"][0]["code"] == "session_on_unsynced_state"


def test_asset_other_account_refused():
    record = good_asset()
    record["session_account_id"] = "acct-2"
    result = check_avatar_asset_readiness(record)
    assert result["issues"][0]["code"] == "account_binding_invalid_unflagged"
    record["binding_invalid_flagged"] = True
    result = check_avatar_asset_readiness(record)
    assert result["issues"][0]["code"] == "account_binding_invalid"


def test_asset_overlapping_polls_refused():
    record = good_asset()
    record["polling"]["polls"][1]["started_at_s"] = 0.2
    result = check_avatar_asset_readiness(record)
    assert result["issues"][0]["code"] == "polls_overlap"


def test_asset_poll_attempts_bounded():
    record = good_asset()
    record["polling"]["max_attempts"] = 500
    assert check_avatar_asset_readiness(record)["ok"] is False


def test_asset_expired_never_opens():
    record = good_asset()
    record["transitions"].append({"to": "expired"})
    record["final_state"] = "expired"
    assert check_avatar_asset_readiness(record)["ok"] is False


def test_asset_schema_compiles():
    contract = compile_avatar_asset_readiness(good_asset())
    assert contract["final_state"] == "ready"
    assert contract["executed_here"] is False


def test_gates_do_not_mutate_input():
    matrix = good_matrix()
    snapshot = copy.deepcopy(matrix)
    check_voice_provider_matrix(matrix)
    assert matrix == snapshot
