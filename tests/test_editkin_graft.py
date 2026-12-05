"""Tests for the Editkin graft.

Every capability gets a positive case and at least one
negative case. The registration test asserts all eight
names are present exactly once. The gates drive real
logic: the v4 audit chain (BLOCK/review_required never
bypassed, budget vs packet receipt, ten-minute
single-use apply receipt), the EditGraph history probe
(undo-all then redo-all restores the command list), the
closed-world roto router (only native enters product,
weights refused), and the podcast shot decision
(recomputed from activity and speech windows, low
confidence stays two-shot, diarization never claimed).
The schema (B) tests assert ``compile_*`` returns a
contract declaring ``executed_here`` false and
``output_file`` None on a well-formed input, and raises
``CapabilityError`` on any shape violation. No test runs
a model, loads a weight file, calls an LLM, or reads
any media.
"""

from __future__ import annotations

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.editkin_auto_roto_route_gate import (
    HEVI_NATIVE_CAPS,
    check_editkin_auto_roto_route,
    resolve_editkin_auto_roto_route,
)
from hevi.capabilities.editkin_auto_roto_route_schema import (
    compile_editkin_auto_roto_route,
)
from hevi.capabilities.editkin_editgraph_gate import (
    EditGraphHistory,
    check_editkin_editgraph,
    verify_history_roundtrip,
)
from hevi.capabilities.editkin_editgraph_schema import compile_editkin_editgraph
from hevi.capabilities.editkin_mcp_plan_gate import check_editkin_mcp_plan
from hevi.capabilities.editkin_mcp_plan_schema import compile_editkin_mcp_plan
from hevi.capabilities.editkin_podcast_director_gate import (
    check_editkin_podcast_director,
    decide_shot,
)
from hevi.capabilities.editkin_podcast_director_schema import (
    compile_editkin_podcast_director,
)
from hevi.capabilities.errors import CapabilityError

EXPECTED_EDITKIN_NAMES = {
    "qa.editkin_mcp_plan_gate",
    "qa.editkin_editgraph_gate",
    "qa.editkin_auto_roto_route_gate",
    "qa.editkin_podcast_director_gate",
    "video.editkin_mcp_plan_schema",
    "video.editkin_editgraph_schema",
    "video.editkin_auto_roto_route_schema",
    "video.editkin_podcast_director_schema",
}

_SHA256 = "a" * 64


def test_all_editkin_names_registered():
    found = [c.name for c in list_capabilities() if c.name in EXPECTED_EDITKIN_NAMES]
    assert sorted(found) == sorted(EXPECTED_EDITKIN_NAMES)


# ---- A1: MCP v4 plan gate ----


def _good_mcp_plan() -> dict:
    return {
        "plan_schema": "hao.video-autopilot.edit-plan/v4",
        "steps": [
            {"name": "prepare", "status": "done"},
            {"name": "audit", "status": "done"},
            {"name": "apply", "status": "pending"},
            {"name": "render", "status": "pending"},
        ],
        "material_evidence": {
            "receipts": [
                {
                    "material_id": "clip_a",
                    "sha256": _SHA256,
                    "recorded_via": "record_material_semantics",
                }
            ]
        },
        "inference_route": {
            "task_class": "edit_plan",
            "priority": "standard",
            "token_budget": 700,
            "packet_receipt": {"tokens": 700},
        },
        "audit": {"verdict": "ACCEPTED"},
    }


def test_mcp_plan_gate_passes_good_plan():
    assert check_editkin_mcp_plan(_good_mcp_plan())["verdict"] == "pass"


def test_mcp_plan_gate_rejects_legacy_schema():
    plan = _good_mcp_plan()
    plan["plan_schema"] = "hao.video-autopilot.edit-plan/v3"
    result = check_editkin_mcp_plan(plan)
    assert result["verdict"] == "fail"
    assert result["issues"][0]["code"] == "plan_schema_legacy_import_only"


def test_mcp_plan_gate_rejects_steps_out_of_order():
    plan = _good_mcp_plan()
    plan["steps"] = list(reversed(plan["steps"]))
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "plan_steps_out_of_order"


def test_mcp_plan_gate_rejects_empty_receipts():
    plan = _good_mcp_plan()
    plan["material_evidence"] = {"receipts": []}
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "material_receipts_empty"


def test_mcp_plan_gate_rejects_unrecorded_receipt():
    plan = _good_mcp_plan()
    plan["material_evidence"]["receipts"][0]["recorded_via"] = "guessed"
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "receipt_not_recorded"


def test_mcp_plan_gate_rejects_receipt_mismatch():
    plan = _good_mcp_plan()
    plan["inference_route"]["packet_receipt"] = {"tokens": 650}
    result = check_editkin_mcp_plan(plan)
    assert result["issues"][0]["code"] == "inference_receipt_mismatch"


def test_mcp_plan_gate_rejects_block_audit():
    plan = _good_mcp_plan()
    plan["audit"] = {"verdict": "BLOCK"}
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "audit_not_accepted"


def test_mcp_plan_gate_rejects_review_required_audit():
    plan = _good_mcp_plan()
    plan["audit"] = {"verdict": "review_required"}
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "audit_not_accepted"


def test_mcp_plan_gate_rejects_render_without_apply():
    plan = _good_mcp_plan()
    plan["steps"][3]["status"] = "done"
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "render_without_apply"


def test_mcp_plan_gate_accepts_fresh_apply_receipt():
    plan = _good_mcp_plan()
    plan["steps"][2]["status"] = "done"
    plan["apply_receipt"] = {"receipt_id": "r1", "issued_at": 1000, "used": False}
    assert check_editkin_mcp_plan(plan, now=1059)["verdict"] == "pass"


def test_mcp_plan_gate_rejects_expired_apply_receipt():
    plan = _good_mcp_plan()
    plan["steps"][2]["status"] = "done"
    plan["apply_receipt"] = {"receipt_id": "r1", "issued_at": 1000, "used": False}
    result = check_editkin_mcp_plan(plan, now=1601)
    assert result["issues"][0]["code"] == "apply_receipt_expired"


def test_mcp_plan_gate_rejects_reused_apply_receipt():
    plan = _good_mcp_plan()
    plan["steps"][2]["status"] = "done"
    plan["apply_receipt"] = {"receipt_id": "r1", "issued_at": 1000, "used": True}
    result = check_editkin_mcp_plan(plan, now=1050)
    assert result["issues"][0]["code"] == "apply_receipt_reused"


def test_mcp_plan_gate_rejects_step_after_blocked():
    plan = _good_mcp_plan()
    plan["steps"][1]["status"] = "blocked"
    plan["steps"][2]["status"] = "done"
    assert check_editkin_mcp_plan(plan)["issues"][0]["code"] == "step_after_blocked"


# ---- A2: EditGraph gate ----


def _audit(actor: str = "alice") -> dict:
    return {"actor": actor, "at": 100}


def _good_editgraph() -> dict:
    return {
        "schemaVersion": 8,
        "revision": 3,
        "id": "proj-1",
        "name": "demo",
        "width": 1920,
        "height": 1080,
        "fps": 30,
        "commands": [
            {"type": "add_clip", "clip": {"id": "c1"}, "audit": _audit()},
            {
                "type": "move_clip",
                "clipId": "c1",
                "timelineStart": 5,
                "audit": _audit(),
            },
        ],
    }


def test_editgraph_gate_passes_good_project():
    assert check_editkin_editgraph(_good_editgraph())["verdict"] == "pass"


def test_editgraph_gate_accepts_v5_with_migrations():
    project = _good_editgraph()
    project["schemaVersion"] = 5
    project["migrations"] = [
        {"from_version": 5, "to_version": 6},
        {"from_version": 6, "to_version": 7},
        {"from_version": 7, "to_version": 8},
    ]
    assert check_editkin_editgraph(project)["verdict"] == "pass"


def test_editgraph_gate_rejects_v5_without_migrations():
    project = _good_editgraph()
    project["schemaVersion"] = 5
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "migrations_incomplete"


def test_editgraph_gate_rejects_schema_v9():
    project = _good_editgraph()
    project["schemaVersion"] = 9
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "schema_unsupported"


def test_editgraph_gate_rejects_unknown_command():
    project = _good_editgraph()
    project["commands"] = [{"type": "explode_clip", "audit": _audit()}]
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "command_type_unknown"


def test_editgraph_gate_rejects_command_without_audit():
    project = _good_editgraph()
    project["commands"] = [{"type": "add_track", "track": {"id": "t1"}}]
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "command_without_audit"


def test_editgraph_gate_rejects_command_without_clip():
    project = _good_editgraph()
    project["commands"] = [{"type": "move_clip", "timelineStart": 0, "audit": _audit()}]
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "command_without_clip"


def test_editgraph_gate_accepts_batch():
    project = _good_editgraph()
    project["commands"] = [
        {
            "type": "batch",
            "commands": [
                {"type": "add_clip", "clip": {"id": "c1"}, "audit": _audit()},
                {
                    "type": "move_clip",
                    "clipId": "c1",
                    "timelineStart": 0,
                    "audit": _audit(),
                },
            ],
            "audit": _audit(),
        }
    ]
    assert check_editkin_editgraph(project)["verdict"] == "pass"


def test_editgraph_gate_rejects_empty_batch():
    project = _good_editgraph()
    project["commands"] = [{"type": "batch", "commands": [], "audit": _audit()}]
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "batch_empty"


def test_editgraph_gate_rejects_negative_revision():
    project = _good_editgraph()
    project["revision"] = -1
    assert check_editkin_editgraph(project)["issues"][0]["code"] == "revision_negative"


def test_history_roundtrip_restores_commands():
    commands = [
        {"type": "add_clip", "clip": {"id": "c1"}},
        {"type": "move_clip", "clipId": "c1", "timelineStart": 5},
    ]
    assert verify_history_roundtrip(commands) is True


def test_history_undo_redo_units():
    history = EditGraphHistory()
    first = {"type": "add_clip", "clip": {"id": "c1"}}
    second = {"type": "add_track", "track": {"id": "t1"}}
    history.apply(first)
    history.apply(second)
    assert history.undo() == second
    assert history.visible() == [first]
    assert history.redo() == second
    assert history.visible() == [first, second]
    history.undo()
    history.apply({"type": "add_clip", "clip": {"id": "c2"}})
    assert history.redo() is None


# ---- A3: auto-roto route gate ----


def _roto_registry() -> list:
    return [
        {
            "engine": "native",
            "license_class": "editkin-owned",
            "product_eligibility": "eligible",
            "artifact_isolation": "compiled-product",
            "resource_ceiling": dict(HEVI_NATIVE_CAPS),
        },
        {
            "engine": "onnx_assist",
            "license_class": "unattested-external-model-and-runtime",
            "product_eligibility": "forbidden",
            "artifact_isolation": "debug-research-only",
            "resource_ceiling": {
                "max_duration_seconds": None,
                "max_frames": None,
                "max_rgb_bytes": None,
                "max_alpha_bytes": None,
            },
        },
        {
            "engine": "sam21_video_memory",
            "license_class": "permissive-model-partial-runtime-attestation",
            "product_eligibility": "forbidden",
            "artifact_isolation": "debug-research-only",
            "resource_ceiling": {
                "max_duration_seconds": None,
                "max_frames": None,
                "max_rgb_bytes": None,
                "max_alpha_bytes": None,
            },
        },
    ]


def _good_roto_request(mode: str = "product", engine: str = "native") -> dict:
    return {
        "mode": mode,
        "requested_engine": engine,
        "registry": _roto_registry(),
        "configured": {
            "native": True,
            "onnx_assist": True,
            "sam21_video_memory": True,
        },
        "usage": {
            "duration_seconds": 10,
            "frames": 300,
            "rgb_bytes": 1000000,
            "alpha_bytes": 500000,
        },
    }


def test_roto_gate_selects_native_in_product():
    receipt = resolve_editkin_auto_roto_route(_good_roto_request())
    assert receipt["status"] == "selected"
    assert receipt["selected_engine"] == "native"
    assert receipt["reason_code"] == "selected-self-authored-default"
    assert check_editkin_auto_roto_route(_good_roto_request())["verdict"] == "pass"


def test_roto_gate_rejects_sam21_in_product():
    receipt = resolve_editkin_auto_roto_route(_good_roto_request(engine="sam21_video_memory"))
    assert receipt["status"] == "rejected"
    assert receipt["reason_code"] == "product-policy-self-authored-engine-only"


def test_roto_gate_rejects_onnx_in_product():
    receipt = resolve_editkin_auto_roto_route(_good_roto_request(engine="onnx_assist"))
    assert receipt["reason_code"] == "product-policy-self-authored-engine-only"


def test_roto_gate_allows_sam21_in_research():
    receipt = resolve_editkin_auto_roto_route(
        _good_roto_request(mode="research", engine="sam21_video_memory")
    )
    assert receipt["status"] == "selected"
    assert receipt["reason_code"] == "selected-explicit-research-route"


def test_roto_gate_allows_onnx_in_debug():
    receipt = resolve_editkin_auto_roto_route(
        _good_roto_request(mode="debug", engine="onnx_assist")
    )
    assert receipt["status"] == "selected"


def test_roto_gate_rejects_unknown_engine():
    receipt = resolve_editkin_auto_roto_route(_good_roto_request(engine="mystery"))
    assert receipt["reason_code"] == "unknown-engine"


def test_roto_gate_rejects_unconfigured_engine():
    request = _good_roto_request()
    request["configured"]["native"] = False
    receipt = resolve_editkin_auto_roto_route(request)
    assert receipt["reason_code"] == "requested-engine-not-configured"


def test_roto_gate_rejects_weights_path():
    request = _good_roto_request()
    request["registry"][0]["weights_path"] = "models/sam2.1.pt"
    receipt = resolve_editkin_auto_roto_route(request)
    assert receipt["reason_code"] == "weights-not-in-repo"


def test_roto_gate_rejects_usage_over_ceiling():
    request = _good_roto_request()
    request["usage"]["duration_seconds"] = 31
    receipt = resolve_editkin_auto_roto_route(request)
    assert receipt["reason_code"] == "resource_ceiling_exceeded"


def test_roto_gate_rejects_registry_pin_mismatch():
    request = _good_roto_request()
    request["registry"][1]["product_eligibility"] = "eligible"
    receipt = resolve_editkin_auto_roto_route(request)
    assert receipt["reason_code"] == "registry_pin_mismatch"


def test_roto_gate_rejects_incomplete_registry():
    request = _good_roto_request()
    request["registry"] = request["registry"][:2]
    receipt = resolve_editkin_auto_roto_route(request)
    assert receipt["reason_code"] == "registry_incomplete"


# ---- A4: podcast director gate ----


def _podcast_samples(active_from: float, active_to: float) -> list:
    return [
        {"time": float(t), "activity": 0.08 if active_from <= t < active_to else 0.004}
        for t in range(8)
    ]


def _good_podcast_plan() -> dict:
    return {
        "host_rect": {"x": 0.1, "y": 0.2, "width": 0.2, "height": 0.3},
        "guest_rect": {"x": 0.68, "y": 0.2, "width": 0.2, "height": 0.3},
        "heuristic": "visual-activity+speech-window+hysteresis",
        "diarization_claimed": False,
        "speech_intervals": [{"start": 0, "end": 4}, {"start": 4, "end": 8}],
        "activity": {
            "host": _podcast_samples(0, 4),
            "guest": _podcast_samples(4, 8),
        },
        "tracks": [
            {"role": "host", "lost_ratio": 0.05, "valid_percent": 95},
            {"role": "guest", "lost_ratio": 0.1, "valid_percent": 90},
        ],
        "shots": [
            {
                "start": 0,
                "end": 4,
                "mode": "host",
                "viewport": {"x": 0, "y": 0, "width": 1, "height": 0.5},
            },
            {
                "start": 4,
                "end": 8,
                "mode": "guest",
                "viewport": {"x": 0, "y": 0.5, "width": 1, "height": 0.5},
            },
        ],
    }


def test_podcast_gate_passes_good_plan():
    assert check_editkin_podcast_director(_good_podcast_plan())["verdict"] == "pass"


def test_podcast_decide_shot_picks_leader():
    plan = _good_podcast_plan()
    mode, confidence = decide_shot(
        plan["activity"]["host"],
        plan["activity"]["guest"],
        plan["speech_intervals"],
        0,
        4,
    )
    assert mode == "host"
    assert 0.5 <= confidence <= 0.98


def test_podcast_decide_shot_two_shot_without_speech():
    plan = _good_podcast_plan()
    mode, confidence = decide_shot(
        plan["activity"]["host"],
        plan["activity"]["guest"],
        plan["speech_intervals"],
        10,
        12,
    )
    assert mode == "two_shot"
    assert confidence == 0.5


def test_podcast_gate_rejects_wrong_shot_mode():
    plan = _good_podcast_plan()
    plan["shots"][0]["mode"] = "guest"
    result = check_editkin_podcast_director(plan)
    assert result["issues"][0]["code"] == "shot_mode_mismatch"


def test_podcast_gate_requires_two_shot_when_uncertain():
    plan = _good_podcast_plan()
    flat = [{"time": float(t), "activity": 0.05} for t in range(8)]
    plan["activity"] = {"host": flat, "guest": flat}
    plan["shots"] = [
        {
            "start": 0,
            "end": 8,
            "mode": "two_shot",
            "viewport": {"x": 0, "y": 0, "width": 1, "height": 0.5},
        }
    ]
    assert check_editkin_podcast_director(plan)["verdict"] == "pass"
    plan["shots"][0]["mode"] = "host"
    result = check_editkin_podcast_director(plan)
    assert result["issues"][0]["code"] == "shot_mode_mismatch"


def test_podcast_gate_rejects_rect_out_of_frame():
    plan = _good_podcast_plan()
    plan["host_rect"]["x"] = 0.9
    assert check_editkin_podcast_director(plan)["issues"][0]["code"] == "face_rect_invalid"


def test_podcast_gate_rejects_rect_too_small():
    plan = _good_podcast_plan()
    plan["guest_rect"]["width"] = 0.01
    assert check_editkin_podcast_director(plan)["issues"][0]["code"] == "face_rect_invalid"


def test_podcast_gate_rejects_diarization_claim():
    plan = _good_podcast_plan()
    plan["diarization_claimed"] = True
    assert check_editkin_podcast_director(plan)["issues"][0]["code"] == "diarization_claimed"


def test_podcast_gate_rejects_overlapping_intervals():
    plan = _good_podcast_plan()
    plan["speech_intervals"] = [{"start": 0, "end": 5}, {"start": 4, "end": 8}]
    assert check_editkin_podcast_director(plan)["issues"][0]["code"] == "intervals_overlap"


def test_podcast_gate_rejects_shot_gap():
    plan = _good_podcast_plan()
    plan["shots"][1]["start"] = 5
    assert check_editkin_podcast_director(plan)["issues"][0]["code"] == "shots_not_contiguous"


def test_podcast_gate_rejects_valid_percent_mismatch():
    plan = _good_podcast_plan()
    plan["tracks"][0]["valid_percent"] = 94
    assert (
        check_editkin_podcast_director(plan)["issues"][0]["code"] == "track_valid_percent_mismatch"
    )


def test_podcast_gate_rejects_wrong_viewport():
    plan = _good_podcast_plan()
    plan["shots"][0]["viewport"]["height"] = 1
    assert check_editkin_podcast_director(plan)["issues"][0]["code"] == "shot_viewport_not_two_up"


# ---- B: schemas ----


def test_mcp_plan_schema_compiles_good_plan():
    contract = compile_editkin_mcp_plan(_good_mcp_plan())
    assert contract["contract"] == "editkin-mcp-plan-v4"
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_mcp_plan_schema_rejects_legacy():
    plan = _good_mcp_plan()
    plan["plan_schema"] = "hao.video-autopilot.edit-plan/v2"
    with pytest.raises(CapabilityError, match="import-only"):
        compile_editkin_mcp_plan(plan)


def test_editgraph_schema_compiles_good_project():
    contract = compile_editkin_editgraph(_good_editgraph())
    assert contract["contract"] == "editkin-editgraph"
    assert contract["schema_version"] == 8
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_editgraph_schema_rejects_bad_command():
    project = _good_editgraph()
    project["commands"] = [{"type": "nope", "audit": _audit()}]
    with pytest.raises(CapabilityError, match="unknown command type"):
        compile_editkin_editgraph(project)


def test_roto_route_schema_compiles_good_request():
    contract = compile_editkin_auto_roto_route(_good_roto_request())
    assert contract["contract"] == "editkin-auto-roto-route"
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_roto_route_schema_rejects_weights_path():
    request = _good_roto_request()
    request["registry"][2]["weights_path"] = "weights/sam21.pt"
    with pytest.raises(CapabilityError, match="weights are not in the repo"):
        compile_editkin_auto_roto_route(request)


def test_podcast_schema_compiles_good_plan():
    contract = compile_editkin_podcast_director(_good_podcast_plan())
    assert contract["contract"] == "editkin-podcast-director"
    assert contract["shot_count"] == 2
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_podcast_schema_rejects_diarization_claim():
    plan = _good_podcast_plan()
    plan["diarization_claimed"] = True
    with pytest.raises(CapabilityError, match="diarization"):
        compile_editkin_podcast_director(plan)
