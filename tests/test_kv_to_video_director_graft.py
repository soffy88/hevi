"""Tests for the KV-to-video director graft.

Every capability gets a positive case and at least one
negative case. The registration test asserts all eight
names are present exactly once. The gates drive real
logic: budget routing by expected cost per accepted
video (unknown budget defaults to A, over-cap refused,
cheap-first justification, paid selections need a
free-route reason), the KV handoff (eight mandatory
decomposition fields, coverage with purpose, contiguous
3-7s causal beats, portrait authorization for real
people, UI in post, verified claims), minimal asset
discipline (needs-gated sheets, one person per sheet,
four-view is one person in four angles, neutral reset,
existing assets reused), and the director review loop
(cause plus alternative, revise with before/after and
retest, accepted shots kept, no invented timestamps,
stop when no hard failure remains). The schema (B)
tests assert ``compile_*`` returns a contract declaring
``executed_here`` false and ``output_file`` None on a
well-formed input, and raises ``CapabilityError`` on any
shape violation. No test runs a model, calls an LLM,
spends anything, or reads any media.
"""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.kv_budget_route_gate import check_kv_budget_route
from hevi.capabilities.kv_budget_route_schema import compile_kv_budget_route
from hevi.capabilities.kv_director_review_gate import check_kv_director_review
from hevi.capabilities.kv_director_review_schema import compile_kv_director_review
from hevi.capabilities.kv_handoff_gate import check_kv_handoff
from hevi.capabilities.kv_handoff_schema import compile_kv_handoff
from hevi.capabilities.kv_minimal_assets_gate import check_kv_minimal_assets
from hevi.capabilities.kv_minimal_assets_schema import compile_kv_minimal_assets

EXPECTED_KV_NAMES = {
    "qa.kv_budget_route_gate",
    "qa.kv_handoff_gate",
    "qa.kv_minimal_assets_gate",
    "qa.kv_director_review_gate",
    "video.kv_budget_route_schema",
    "video.kv_handoff_schema",
    "video.kv_minimal_assets_schema",
    "video.kv_director_review_schema",
}


def test_registration_names_present_once() -> None:
    names = [c.name for c in list_capabilities() if c.name in EXPECTED_KV_NAMES]
    assert sorted(names) == sorted(EXPECTED_KV_NAMES)
    assert len(names) == len(set(names)) == 8


# ---------------------------------------------------------------------------
# 1. Budget routing gate
# ---------------------------------------------------------------------------


def _route_plan(**overrides: object) -> dict:
    plan = {
        "routes": [
            {
                "route": "A",
                "estimated_cost_per_accepted_video": 3,
                "model_tier": "free",
                "evidence_label": "documented_capability",
            },
            {
                "route": "B",
                "estimated_cost_per_accepted_video": 12,
                "model_tier": "free",
                "evidence_label": "creator_observed",
            },
        ],
        "selected_route": "A",
        "fallback_route": "B",
        "cost_basis": "per_accepted_video",
        "budget_cap": 10,
    }
    plan.update(overrides)
    return plan


def test_budget_route_positive() -> None:
    assert check_kv_budget_route(_route_plan())["verdict"] == "pass"


def test_budget_route_not_object() -> None:
    assert check_kv_budget_route("nope")["verdict"] == "fail"


def test_budget_route_no_routes() -> None:
    assert check_kv_budget_route(_route_plan(routes=[]))["verdict"] == "fail"


def test_budget_route_unknown_letter() -> None:
    plan = _route_plan()
    plan["routes"][0]["route"] = "D"
    assert check_kv_budget_route(plan)["verdict"] == "fail"


def test_budget_route_duplicated_letter() -> None:
    plan = _route_plan()
    plan["routes"][1]["route"] = "A"
    assert check_kv_budget_route(plan)["verdict"] == "fail"


def test_budget_route_negative_cost() -> None:
    plan = _route_plan()
    plan["routes"][0]["estimated_cost_per_accepted_video"] = -1
    assert check_kv_budget_route(plan)["verdict"] == "fail"


def test_budget_route_unknown_tier_and_label() -> None:
    plan = _route_plan()
    plan["routes"][0]["model_tier"] = "mystery"
    assert check_kv_budget_route(plan)["verdict"] == "fail"
    plan = _route_plan()
    plan["routes"][0]["evidence_label"] = "benchmark"
    assert check_kv_budget_route(plan)["verdict"] == "fail"


def test_budget_route_tested_claim_without_reference() -> None:
    plan = _route_plan()
    plan["routes"][0]["evidence_label"] = "independently_tested"
    assert check_kv_budget_route(plan)["verdict"] == "fail"
    plan["routes"][0]["evidence_ref"] = "run-2026-12-01"
    assert check_kv_budget_route(plan)["verdict"] == "pass"


def test_budget_route_c_needs_verified_access() -> None:
    plan = _route_plan(
        routes=[
            {
                "route": "A",
                "estimated_cost_per_accepted_video": 3,
                "model_tier": "free",
                "evidence_label": "documented_capability",
            },
            {
                "route": "C",
                "estimated_cost_per_accepted_video": 9,
                "model_tier": "paid",
                "evidence_label": "creator_observed",
            },
        ],
        selected_route="A",
        fallback_route="C",
    )
    assert check_kv_budget_route(plan)["verdict"] == "fail"
    plan["routes"][1]["access_verified"] = True
    assert check_kv_budget_route(plan)["verdict"] == "pass"


def test_budget_route_wrong_cost_basis() -> None:
    assert check_kv_budget_route(_route_plan(cost_basis="per_generation"))["verdict"] == "fail"
    assert check_kv_budget_route(_route_plan(cost_basis="max_duration"))["verdict"] == "fail"


def test_budget_route_unknown_budget_must_default_to_a() -> None:
    plan = _route_plan(budget_cap=None, selected_route="B", fallback_route="A")
    assert check_kv_budget_route(plan)["verdict"] == "fail"
    plan["selected_route"] = "A"
    plan["fallback_route"] = "B"
    assert check_kv_budget_route(plan)["verdict"] == "pass"


def test_budget_route_over_cap_refused() -> None:
    assert check_kv_budget_route(_route_plan(budget_cap=2))["verdict"] == "fail"


def test_budget_route_cheap_first_justification() -> None:
    plan = _route_plan(selected_route="B", fallback_route="A", budget_cap=20)
    assert check_kv_budget_route(plan)["verdict"] == "fail"
    plan["cheap_first_justification"] = (
        "route B cuts three reshoots; expected cost per accepted video "
        "is lower once retries are counted"
    )
    assert check_kv_budget_route(plan)["verdict"] == "pass"


def test_budget_route_paid_needs_free_route_reason() -> None:
    plan = _route_plan(budget_cap=20)
    plan["routes"][1]["model_tier"] = "paid"
    plan["selected_route"] = "B"
    plan["fallback_route"] = "A"
    plan["cheap_first_justification"] = "reference conditioning halves retries"
    assert check_kv_budget_route(plan)["verdict"] == "fail"
    plan["free_route_unavailable"] = "free route cannot hold identity across six shots"
    assert check_kv_budget_route(plan)["verdict"] == "pass"


# ---------------------------------------------------------------------------
# 2. KV handoff gate
# ---------------------------------------------------------------------------


def _beat(start: int, end: int, **overrides: object) -> dict:
    beat = {
        "start_s": start,
        "end_s": end,
        "shot_size": "wide",
        "stimulus": "host spots the reward cube",
        "reaction": "host leans in, surprised",
        "next_action": "host reaches for the cube",
    }
    beat.update(overrides)
    return beat


def _handoff(**overrides: object) -> dict:
    handoff = {
        "kv": {"kv_id": "kv-metro-01", "approved": True, "contains_real_person": False},
        "decomposition": {
            "character_roster": ["host", "guest"],
            "identity_markers": ["blue jacket", "yellow watch"],
            "relationship_graph": "host invites guest to try the app",
            "scene_geography": "commute platform, foreground bench, background train",
            "hero_objects": ["phone", "reward cube", "CTA button"],
            "message_hierarchy": ["save time", "first ride free", "download now"],
            "action_opportunities": ["celebrate", "hand over", "point"],
            "coverage_strategy": [
                {"shot": "wide", "purpose": "scale"},
                {"shot": "two_shot", "purpose": "relationship"},
            ],
        },
        "duration_s": 15,
        "beats": [
            _beat(0, 5),
            _beat(5, 10, shot_size="two_shot"),
            _beat(10, 15, shot_size="close_up"),
        ],
        "post_notes": {
            "ui_in_post": True,
            "generated_text": [],
            "generated_text_whitelist": [],
        },
        "claims": [{"text": "first ride free", "verified": True}],
        "fabricated_testimonial": False,
        "final_frame": {"description": "app logo and CTA on clean background"},
    }
    handoff.update(overrides)
    return handoff


def test_handoff_positive() -> None:
    assert check_kv_handoff(_handoff())["verdict"] == "pass"


def test_handoff_not_object() -> None:
    assert check_kv_handoff("nope")["verdict"] == "fail"


def test_handoff_kv_not_approved() -> None:
    handoff = _handoff()
    handoff["kv"]["approved"] = False
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_missing_decomposition_field() -> None:
    handoff = _handoff()
    del handoff["decomposition"]["relationship_graph"]
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_coverage_without_purpose() -> None:
    handoff = _handoff()
    handoff["decomposition"]["coverage_strategy"] = [{"shot": "wide"}]
    assert check_kv_handoff(handoff)["verdict"] == "fail"
    handoff["decomposition"]["coverage_strategy"] = [{"shot": "dutch_angle", "purpose": "scale"}]
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_beat_length_out_of_band() -> None:
    handoff = _handoff()
    handoff["beats"] = [_beat(0, 2), _beat(2, 10), _beat(10, 15)]
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_beats_not_contiguous() -> None:
    handoff = _handoff()
    handoff["beats"] = [_beat(0, 5), _beat(6, 11), _beat(11, 15)]
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_beats_do_not_sum_to_duration() -> None:
    handoff = _handoff()
    handoff["duration_s"] = 20
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_beat_causal_chain_incomplete() -> None:
    handoff = _handoff()
    handoff["beats"][1] = _beat(5, 10, reaction="")
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_impossible_geometry() -> None:
    handoff = _handoff()
    handoff["beats"][0] = _beat(0, 5, reaction_front_facing=True, phone_facing_subject=True)
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_dialogue_without_speaker() -> None:
    handoff = _handoff()
    handoff["beats"][0] = _beat(0, 5, dialogue="try it now")
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_kv_not_frame_one() -> None:
    handoff = _handoff(kv_is_frame_one=True)
    assert check_kv_handoff(handoff)["verdict"] == "fail"
    handoff["kv_is_first_frame_explicitly_requested"] = True
    assert check_kv_handoff(handoff)["verdict"] == "pass"


def test_handoff_real_person_needs_portrait_authorization() -> None:
    handoff = _handoff()
    handoff["kv"]["contains_real_person"] = True
    assert check_kv_handoff(handoff)["verdict"] == "fail"
    handoff["portrait_authorization"] = {
        "gate": "qa.portrait_consent_gate",
        "verdict": "refused",
    }
    assert check_kv_handoff(handoff)["verdict"] == "fail"
    handoff["portrait_authorization"]["verdict"] = "pass"
    assert check_kv_handoff(handoff)["verdict"] == "pass"


def test_handoff_ui_must_be_post_asset() -> None:
    handoff = _handoff()
    handoff["post_notes"]["ui_in_post"] = False
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_generated_text_not_whitelisted() -> None:
    handoff = _handoff()
    handoff["post_notes"]["generated_text"] = ["50% OFF"]
    assert check_kv_handoff(handoff)["verdict"] == "fail"
    handoff["post_notes"]["generated_text_whitelist"] = ["50% OFF"]
    assert check_kv_handoff(handoff)["verdict"] == "pass"


def test_handoff_unverified_claim_and_fabricated_testimonial() -> None:
    handoff = _handoff()
    handoff["claims"] = [{"text": "best app ever", "verified": False}]
    assert check_kv_handoff(handoff)["verdict"] == "fail"
    handoff = _handoff(fabricated_testimonial=True)
    assert check_kv_handoff(handoff)["verdict"] == "fail"


def test_handoff_final_frame_missing() -> None:
    handoff = _handoff()
    del handoff["final_frame"]
    assert check_kv_handoff(handoff)["verdict"] == "fail"


# ---------------------------------------------------------------------------
# 3. Minimal asset gate
# ---------------------------------------------------------------------------


def _asset_plan(**overrides: object) -> dict:
    plan = {
        "characters": [
            {
                "character_id": "host",
                "appearances": 6,
                "dialogue": True,
                "recurring": True,
                "role": "host",
                "depicts_minor_or_childlike": False,
                "context": "adult_advertising",
            },
            {
                "character_id": "guest",
                "appearances": 3,
                "dialogue": False,
                "recurring": True,
                "role": "guest",
                "depicts_minor_or_childlike": False,
                "context": "adult_advertising",
            },
            {
                "character_id": "crowd-1",
                "appearances": 2,
                "dialogue": False,
                "recurring": False,
                "role": "crowd_background",
                "depicts_minor_or_childlike": False,
                "context": "adult_advertising",
            },
            {
                "character_id": "one-off",
                "appearances": 1,
                "dialogue": False,
                "recurring": False,
                "role": "passerby",
                "depicts_minor_or_childlike": False,
                "context": "adult_advertising",
            },
        ],
        "assets": [
            {
                "asset_id": "sheet-host",
                "character_id": "host",
                "source_kv": "kv-metro-01",
                "target": "center host, blue jacket",
                "extraction": "strict",
                "needs": ["recurring_appearance", "dialogue"],
                "filename": "sheet-host.png",
                "expression_reset": True,
                "pose_reset": True,
                "views": ["front", "three_quarter", "side", "back"],
            }
        ],
    }
    plan.update(overrides)
    return plan


def _host_asset(**overrides: object) -> dict:
    asset = copy.deepcopy(_asset_plan()["assets"][0])
    asset.update(overrides)
    return asset


def test_minimal_assets_positive() -> None:
    assert check_kv_minimal_assets(_asset_plan())["verdict"] == "pass"


def test_minimal_assets_not_object() -> None:
    assert check_kv_minimal_assets("nope")["verdict"] == "fail"


def test_minimal_assets_without_need() -> None:
    plan = _asset_plan(assets=[_host_asset(needs=[])])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"
    plan = _asset_plan(assets=[_host_asset(needs=["nice_to_have"])])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"


def test_minimal_assets_one_off_character() -> None:
    plan = _asset_plan(assets=[_host_asset(character_id="one-off")])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"


def test_minimal_assets_crowd_and_offscreen() -> None:
    plan = _asset_plan(assets=[_host_asset(character_id="crowd-1")])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"


def test_minimal_assets_mixed_cast_sheet() -> None:
    plan = _asset_plan(assets=[_host_asset(character_ids=["host", "guest"])])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"


def test_minimal_assets_four_view_mismatch() -> None:
    plan = _asset_plan(assets=[_host_asset(views=["front", "side"])])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"


def test_minimal_assets_minor_in_adult_ad() -> None:
    plan = _asset_plan()
    plan["characters"].append(
        {
            "character_id": "kid-like",
            "appearances": 4,
            "dialogue": True,
            "recurring": True,
            "role": "mascot",
            "depicts_minor_or_childlike": True,
            "context": "adult_advertising",
        }
    )
    plan["assets"] = [
        _host_asset(character_id="kid-like", extraction="strict"),
    ]
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"
    plan["assets"] = [
        _host_asset(
            character_id="kid-like",
            extraction="adaptation",
            adaptation_note="clearly_adult",
        ),
    ]
    assert check_kv_minimal_assets(plan)["verdict"] == "pass"


def test_minimal_assets_neutral_reset() -> None:
    plan = _asset_plan(assets=[_host_asset(expression_reset=False)])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"
    plan = _asset_plan(assets=[_host_asset(pose_reset=False)])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"


def test_minimal_assets_existing_asset_regenerated() -> None:
    plan = _asset_plan(assets=[_host_asset(existing_asset_id="sheet-host-v1", regenerate=True)])
    assert check_kv_minimal_assets(plan)["verdict"] == "fail"
    plan = _asset_plan(assets=[_host_asset(existing_asset_id="sheet-host-v1", regenerate=False)])
    assert check_kv_minimal_assets(plan)["verdict"] == "pass"


# ---------------------------------------------------------------------------
# 4. Director review gate
# ---------------------------------------------------------------------------


def _issue_record(**overrides: object) -> dict:
    issue = {
        "dimension": "camera_editing",
        "symptom": "static coverage, arbitrary zoom",
        "evidence_type": "observed_directly",
        "possible_causes": ["movement not motivated by action"],
        "alternative_cause": "cut points chosen without meaning",
        "decision": "revise",
        "priority": "hard_failure",
        "instruction_before": "slow push-in on the host",
        "instruction_after": "hold wide until the cube is revealed, then cut to insert",
        "retest_criterion": "camera moves only on action; reveal lands on the beat",
        "affected_shots": ["s3"],
        "changed_shots": ["s3"],
        "evidence_label": "directly_reviewed",
    }
    issue.update(overrides)
    return issue


def _review(**overrides: object) -> dict:
    review = {
        "clip_supplied": True,
        "accepted_shots": ["s1", "s2"],
        "explicitly_revised_accepted": [],
        "issues": [_issue_record()],
    }
    review.update(overrides)
    return review


def test_director_review_positive() -> None:
    assert check_kv_director_review(_review())["verdict"] == "pass"


def test_director_review_not_object() -> None:
    assert check_kv_director_review("nope")["verdict"] == "fail"


def test_director_review_no_issues() -> None:
    assert check_kv_director_review(_review(issues=[]))["verdict"] == "fail"


def test_director_review_unknown_dimension() -> None:
    review = _review(issues=[_issue_record(dimension="vibes")])
    assert check_kv_director_review(review)["verdict"] == "fail"


def test_director_review_inferred_without_confidence() -> None:
    review = _review(issues=[_issue_record(evidence_type="inferred")])
    assert check_kv_director_review(review)["verdict"] == "fail"
    review = _review(issues=[_issue_record(evidence_type="inferred", confidence="medium")])
    assert check_kv_director_review(review)["verdict"] == "pass"


def test_director_review_missing_cause_or_alternative() -> None:
    review = _review(issues=[_issue_record(possible_causes=[])])
    assert check_kv_director_review(review)["verdict"] == "fail"
    review = _review(issues=[_issue_record(alternative_cause="")])
    assert check_kv_director_review(review)["verdict"] == "fail"


def test_director_review_revise_without_before_after_or_retest() -> None:
    review = _review(issues=[_issue_record(instruction_after="")])
    assert check_kv_director_review(review)["verdict"] == "fail"
    review = _review(issues=[_issue_record(retest_criterion="")])
    assert check_kv_director_review(review)["verdict"] == "fail"


def test_director_review_invented_timestamp() -> None:
    review = _review(clip_supplied=False)
    review["issues"][0]["shot_time"] = "00:07"
    assert check_kv_director_review(review)["verdict"] == "fail"


def test_director_review_changed_shot_outside_scope() -> None:
    review = _review(issues=[_issue_record(changed_shots=["s3", "s9"])])
    assert check_kv_director_review(review)["verdict"] == "fail"


def test_director_review_accepted_shot_changed_silently() -> None:
    review = _review(
        issues=[_issue_record(affected_shots=["s1", "s3"], changed_shots=["s1", "s3"])]
    )
    assert check_kv_director_review(review)["verdict"] == "fail"
    review["explicitly_revised_accepted"] = [
        {"shot": "s1", "reason": "logo is wrong in the accepted shot"}
    ]
    assert check_kv_director_review(review)["verdict"] == "pass"


def test_director_review_polish_without_stop_decision() -> None:
    review = _review(issues=[_issue_record(priority="optional_polish", decision="preserve")])
    assert check_kv_director_review(review)["verdict"] == "fail"
    review["stop_recommended"] = True
    assert check_kv_director_review(review)["verdict"] == "pass"
    review = _review(
        issues=[_issue_record(priority="optional_polish", decision="preserve")],
        continue_reason="director asked for one more polish pass",
    )
    assert check_kv_director_review(review)["verdict"] == "pass"


def test_director_review_comparison_without_ref() -> None:
    review = _review(issues=[_issue_record(evidence_label="controlled_comparison")])
    assert check_kv_director_review(review)["verdict"] == "fail"
    review["issues"][0]["comparison_ref"] = "ab-2026-12-01"
    assert check_kv_director_review(review)["verdict"] == "pass"


# ---------------------------------------------------------------------------
# 5. B schemas (contract-only)
# ---------------------------------------------------------------------------


def test_budget_route_schema_positive() -> None:
    contract = compile_kv_budget_route(_route_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["selected_route"] == "A"


def test_budget_route_schema_rejects() -> None:
    with pytest.raises(CapabilityError):
        compile_kv_budget_route("nope")
    with pytest.raises(CapabilityError):
        compile_kv_budget_route(_route_plan(cost_basis="per_generation"))
    with pytest.raises(CapabilityError):
        compile_kv_budget_route({**_route_plan(), "executed_here": True})


def test_handoff_schema_positive() -> None:
    contract = compile_kv_handoff(_handoff())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["beat_count"] == 3


def test_handoff_schema_rejects() -> None:
    with pytest.raises(CapabilityError):
        compile_kv_handoff("nope")
    handoff = _handoff()
    del handoff["decomposition"]["message_hierarchy"]
    with pytest.raises(CapabilityError):
        compile_kv_handoff(handoff)


def test_minimal_assets_schema_positive() -> None:
    contract = compile_kv_minimal_assets(_asset_plan())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["asset_count"] == 1


def test_minimal_assets_schema_rejects() -> None:
    with pytest.raises(CapabilityError):
        compile_kv_minimal_assets("nope")
    plan = _asset_plan()
    plan["assets"][0]["extraction"] = "trace"
    with pytest.raises(CapabilityError):
        compile_kv_minimal_assets(plan)


def test_director_review_schema_positive() -> None:
    contract = compile_kv_director_review(_review())
    assert contract["executed_here"] is False
    assert contract["output_file"] is None
    assert contract["issue_count"] == 1


def test_director_review_schema_rejects() -> None:
    with pytest.raises(CapabilityError):
        compile_kv_director_review("nope")
    with pytest.raises(CapabilityError):
        compile_kv_director_review(_review(issues=[]))
