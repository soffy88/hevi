"""Tests for the opendesign-tv graft (four gates, four schemas)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities.canvas_dag_gate import check_canvas_dag
from hevi.capabilities.canvas_dag_schema import compile_canvas_dag
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.model_price_table_gate import check_model_price_table
from hevi.capabilities.model_price_table_schema import compile_model_price_table
from hevi.capabilities.provider_queue_gate import check_provider_queue
from hevi.capabilities.provider_queue_schema import compile_provider_queue
from hevi.capabilities.remake_reference_gate import check_remake_reference
from hevi.capabilities.remake_reference_schema import compile_remake_reference


def _remake_plan() -> dict:
    return {
        "reference": {
            "source_kind": "licensed",
            "authorization_declared": True,
            "acquisition": "supplied_file",
        },
        "original_assets_only": True,
        "template_assets_used": False,
        "shots": [
            {"id": "s1", "start_sec": 0.0, "end_sec": 4.0},
            {"id": "s2", "start_sec": 4.0, "end_sec": 9.0},
        ],
        "characters": [
            {
                "id": "lead",
                "cluster_size": 12,
                "asset_origin": "original",
                "actor_photo": {
                    "real_person": True,
                    "portrait_consent_passed": True,
                },
            }
        ],
        "beats": [
            {
                "id": "b1",
                "cause": "the letter arrives",
                "effect": "she leaves the house",
                "shot_ids": ["s1", "s2"],
            }
        ],
    }


def test_remake_plan_passes() -> None:
    report = check_remake_reference(_remake_plan())
    assert report["verdict"] == "pass"
    assert report["shot_count"] == 2
    assert report["reference_reused"] is False


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p["reference"].update(source_kind="other"), "source_kind_unknown"),
        (
            lambda p: p["reference"].update(authorization_declared=False),
            "authorization_undeclared",
        ),
        (
            lambda p: p["reference"].update(acquisition="downloaded_third_party"),
            "acquisition_forbidden",
        ),
        (lambda p: p.update(original_assets_only=False), "original_assets_undeclared"),
        (lambda p: p.update(template_assets_used=True), "template_assets_used"),
        (lambda p: p["shots"][1].update(start_sec=3.0), "shots_overlap"),
        (lambda p: p["characters"][0].update(cluster_size=0), "cluster_size_invalid"),
        (
            lambda p: p["characters"][0].update(asset_origin="template"),
            "asset_not_original",
        ),
        (
            lambda p: p["characters"][0]["actor_photo"].update(portrait_consent_passed=False),
            "portrait_consent_missing",
        ),
        (lambda p: p["beats"][0].update(cause=""), "beat_causality_missing"),
        (lambda p: p["beats"][0].update(shot_ids=["nope"]), "beat_shot_unknown"),
    ],
)
def test_remake_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_remake_plan())
    mutate(plan)
    report = check_remake_reference(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_remake_schema_contract() -> None:
    contract = compile_remake_reference(_remake_plan())
    assert contract["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_remake_reference({"reference": {"source_kind": "other"}})


def _dag_plan() -> dict:
    return {
        "batch": {"atomic": True, "base_sha256": "a" * 64},
        "nodes": [
            {
                "id": "script",
                "inputs": [],
                "outputs": [{"name": "text", "type": "text"}],
            },
            {
                "id": "frames",
                "inputs": [{"name": "prompt", "type": "text"}],
                "outputs": [{"name": "still", "type": "image"}],
            },
            {
                "id": "clip",
                "inputs": [{"name": "first_frame", "type": "image"}],
                "outputs": [{"name": "movie", "type": "video"}],
            },
        ],
        "edges": [
            {
                "from_node": "script",
                "from_port": "text",
                "to_node": "frames",
                "to_port": "prompt",
            },
            {
                "from_node": "frames",
                "from_port": "still",
                "to_node": "clip",
                "to_port": "first_frame",
            },
        ],
        "takes": [
            {"id": "t1", "shot_id": "s1", "parent_take_id": None},
            {"id": "t2", "shot_id": "s1", "parent_take_id": "t1"},
        ],
    }


def test_dag_plan_passes() -> None:
    report = check_canvas_dag(_dag_plan())
    assert report["verdict"] == "pass"
    assert report["node_count"] == 3
    assert report["take_count"] == 2


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p["batch"].update(atomic=False), "batch_not_atomic"),
        (lambda p: p["batch"].update(base_sha256="short"), "optimistic_lock_missing"),
        (
            lambda p: p["nodes"][1]["inputs"][0].update(type="audio"),
            "port_type_mismatch",
        ),
        (
            lambda p: p["edges"].append(dict(p["edges"][0])),
            "input_port_double_fed",
        ),
        (
            lambda p: p["edges"][0].update(from_port="nope"),
            "edge_source_unknown",
        ),
        (
            lambda p: p["takes"][1].update(parent_take_id="ghost"),
            "take_parent_unknown",
        ),
    ],
)
def test_dag_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_dag_plan())
    mutate(plan)
    report = check_canvas_dag(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_dag_cycle_rejected() -> None:
    plan = _dag_plan()
    plan["nodes"][0]["inputs"] = [{"name": "loop", "type": "video"}]
    plan["edges"].append(
        {
            "from_node": "clip",
            "from_port": "movie",
            "to_node": "script",
            "to_port": "loop",
        }
    )
    report = check_canvas_dag(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == "graph_has_cycle"


def test_dag_schema_contract() -> None:
    contract = compile_canvas_dag(_dag_plan())
    assert contract["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_canvas_dag({"nodes": []})


def _queue_plan() -> dict:
    return {
        "providers": [
            {
                "id": "provider-a",
                "max_concurrency": 2,
                "jobs": [
                    {
                        "id": "j1",
                        "idempotency_key": "k1",
                        "state": "running",
                        "attempts": 1,
                    },
                    {
                        "id": "j2",
                        "idempotency_key": "k2",
                        "state": "queued",
                        "attempts": 1,
                    },
                    {
                        "id": "j3",
                        "idempotency_key": "k3",
                        "state": "unknown",
                        "attempts": 2,
                        "outcome_verified_before_retry": True,
                    },
                    {
                        "id": "j4",
                        "idempotency_key": "k4",
                        "state": "cancelled",
                        "attempts": 1,
                        "cancelled_from": "queued",
                    },
                ],
            }
        ]
    }


def test_queue_plan_passes() -> None:
    report = check_provider_queue(_queue_plan())
    assert report["verdict"] == "pass"
    assert report["job_count"] == 4
    assert report["submitted_here"] is False


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (
            lambda p: p["providers"][0].update(max_concurrency=0),
            "concurrency_ceiling_invalid",
        ),
        (
            lambda p: (
                p["providers"][0]["jobs"][1].update(state="running")
                or p["providers"][0].update(max_concurrency=1)
            ),
            "concurrency_exceeded",
        ),
        (
            lambda p: p["providers"][0]["jobs"][1].update(idempotency_key="k1"),
            "idempotency_key_duplicate",
        ),
        (
            lambda p: p["providers"][0]["jobs"][2].update(outcome_verified_before_retry=False),
            "blind_retry",
        ),
        (
            lambda p: p["providers"][0]["jobs"][3].update(cancelled_from="running"),
            "cancel_without_stop",
        ),
        (
            lambda p: p["providers"][0].update(api_key="x"),
            "credential_in_plan",
        ),
        (
            lambda p: p["providers"][0]["jobs"][0].update(state="pending"),
            "job_state_unknown",
        ),
    ],
)
def test_queue_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_queue_plan())
    mutate(plan)
    report = check_provider_queue(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_queue_schema_contract() -> None:
    contract = compile_provider_queue(_queue_plan())
    assert contract["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_provider_queue({"providers": []})


def _price_plan() -> dict:
    return {
        "as_of": "2026-12-17",
        "entries": [
            {
                "model_id": "model-a",
                "provider": "provider-a",
                "unit": "per_second",
                "unit_price": 0.02,
                "currency": "USD",
                "verified_on": "2026-12-10",
                "source": "provider pricing page",
                "stale_after_days": 30,
                "used_for_gating": True,
            },
            {
                "model_id": "model-b",
                "provider": "provider-b",
                "unit": "per_image",
                "unit_price": 0.05,
                "currency": "USD",
                "verified_on": "2026-09-01",
                "source": "provider pricing page",
                "stale_after_days": 30,
                "used_for_gating": False,
            },
        ],
    }


def test_price_plan_passes_and_marks_stale() -> None:
    report = check_model_price_table(_price_plan())
    assert report["verdict"] == "pass"
    assert report["gating_count"] == 1
    assert report["stale_models"] == ["model-b"]


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda p: p.update(as_of="not-a-date"), "as_of_missing"),
        (lambda p: p["entries"][0].update(unit="per_hour"), "unit_unknown"),
        (
            lambda p: p["entries"].append(dict(p["entries"][0])),
            "entry_duplicate",
        ),
        (lambda p: p["entries"][0].update(unit_price=0), "price_invalid"),
        (
            lambda p: p["entries"][0].update(source=""),
            "unverified_price_gates",
        ),
        (
            lambda p: p["entries"][1].update(used_for_gating=True),
            "stale_price_gates",
        ),
    ],
)
def test_price_plan_rejections(mutate, code) -> None:
    plan = copy.deepcopy(_price_plan())
    mutate(plan)
    report = check_model_price_table(plan)
    assert report["verdict"] == "fail"
    assert report["issues"][-1]["code"] == code


def test_price_schema_contract() -> None:
    contract = compile_model_price_table(_price_plan())
    assert contract["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_model_price_table({"as_of": "2026-12-17", "entries": []})
