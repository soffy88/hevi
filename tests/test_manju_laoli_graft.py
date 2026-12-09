"""Tests for the manju-laoli graft.

Every capability gets a positive case and at least one
negative case. The registration test asserts all eight
names are present exactly once. The gates drive real
logic: the combat director (tiers, five phases,
motive plus strength gap plus stakes plus environment
per beat, motion mandatory, kinetic chain for heavy
hits, intensity guardrails with named exemptions,
finisher in three acts, decelerator quotas, no
evasion wording, portrait authorization), the
precommit locks (seven locks plus a seam lock for
multi-segment jobs, user source with verbatim
evidence and timestamps, no shortcut pack, frozen
style lock, paid routes refused), the feed gates
(modes A/B/C, rhythm and dialogue-time and
word-count gates, handover residue, image caps,
asset library and isolation, numbering, form
M0/M1/M2 with no false verification claims), and the
scene grid (exactly five cells on a 16:9 board, pure
scene, one shared light, anchors restated in full
from segment two, stationing C/C+/C++ mutually
exclusive). The schema (B) tests assert ``compile_*``
returns a contract declaring ``executed_here`` false
and ``output_file`` None on a well-formed input, and
raises ``CapabilityError`` on any shape violation. No
test runs a model, calls an LLM, spends anything, or
reads any media.
"""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.manju_combat_director_gate import check_manju_combat_director
from hevi.capabilities.manju_combat_director_schema import compile_manju_combat_director
from hevi.capabilities.manju_feed_gates_gate import check_manju_feed_gates
from hevi.capabilities.manju_feed_gates_schema import compile_manju_feed_gates
from hevi.capabilities.manju_precommit_locks_gate import check_manju_precommit_locks
from hevi.capabilities.manju_precommit_locks_schema import compile_manju_precommit_locks
from hevi.capabilities.manju_scene_grid_gate import check_manju_scene_grid
from hevi.capabilities.manju_scene_grid_schema import compile_manju_scene_grid

EXPECTED_MANJU_NAMES = {
    "qa.manju_combat_director_gate",
    "qa.manju_precommit_locks_gate",
    "qa.manju_feed_gates_gate",
    "qa.manju_scene_grid_gate",
    "video.manju_combat_director_schema",
    "video.manju_precommit_locks_schema",
    "video.manju_feed_gates_schema",
    "video.manju_scene_grid_schema",
}


def test_registration_names_present_once() -> None:
    names = [c.name for c in list_capabilities() if c.name in EXPECTED_MANJU_NAMES]
    assert sorted(names) == sorted(EXPECTED_MANJU_NAMES)
    assert len(names) == len(set(names)) == 8


# ---------------------------------------------------------------------------
# 1. Combat director gate
# ---------------------------------------------------------------------------


def _combat_plan(**overrides: object) -> dict:
    beats = []
    phases = ["rise", "carry", "crisis", "break", "close"]
    schools = ["sword", "blade", "spear", "fist", "chain"]
    for index, phase in enumerate(phases):
        beat: dict = {
            "phase": phase,
            "motive": f"beat {index} motive",
            "strength_gap": f"beat {index} strength gap",
            "stakes": f"beat {index} stakes",
            "environment": f"beat {index} environment",
            "move": f"beat {index} move",
            "move_school": schools[index],
            "motion": f"beat {index} motion",
            "contact_point": f"beat {index} contact point",
        }
        if index > 0:
            beat["continues_from"] = f"beat {index - 1} end state"
        if phase == "crisis":
            beat["heavy_hit"] = True
            beat["kinetic_chain"] = {
                "power_source": "rear foot drives, hip turns",
                "trajectory": "straight thrust along the center line",
                "contact_point": "fist peak on the jaw",
                "deformation": "head snaps sideways, torso bows back",
            }
        beats.append(beat)
    plan = {
        "tier": "R2",
        "duration_seconds": 15,
        "first_contact_seconds": 0.5,
        "max_same_camera_seconds": 2,
        "max_same_shot_seconds": 3,
        "turning_point_seconds": 10,
        "close_combat_seconds": 6,
        "fast_beat_seconds": 7,
        "displacement_and_contact_per_segment": True,
        "adjacent_composition_changes": True,
        "max_identical_adjacent": 1,
        "whole_fight_has_displacement_and_contact": True,
        "has_pose_verb": False,
        "effects_removed_still_fight": True,
        "beam_struggle_used": False,
        "layers_f1_f7": {
            "f1": "intent plus five-stage rhythm curve",
            "f2": "causal short chains, end state carries forward",
            "f3": "force source to contact point to direction",
            "f4": "three threat roles on one timeline",
            "f5": "action-first camera ratio",
            "f5_ratio": {
                "action_master": 60,
                "impact_insert": 20,
                "reaction_shift": 20,
            },
            "f6": {
                "no_one_move_kill": True,
                "seated_stands_early": True,
                "one_hand_one_weapon": True,
                "cross_segment_retreat": True,
            },
            "f7": "combat density floor, no frozen still chain",
        },
        "beats": beats,
        "finisher": {
            "break": "guard pried open",
            "burst": "full-power strike lands",
            "shock": "ground cracks, shockwave spreads",
            "camera_mode": "D",
            "vfx_growth": {
                "sprout": "spark at the fist",
                "grow": "energy swells along the arc",
                "bloom": "impact bursts open",
            },
        },
        "decelerators": {
            "black_flash": 1,
            "freeze_frame": 1,
            "slow_motion": 1,
        },
        "slow_motion_uses": [{"purpose": "heavy_hit"}],
        "density": {
            "combat_shot_ratio": 0.5,
            "static_shot_ratio": 0.2,
            "max_static_dialogue_lines": 1,
            "freeze_chain_shots": 2,
            "freeze_chain_seconds": 8,
        },
        "shots": [
            {
                "duration_seconds": 3,
                "iau_count": 2,
                "main_task": "prove_power",
                "in_shot_beats": ["windup", "burst", "freeze", "recover"],
                "full_body": True,
            },
            {
                "duration_seconds": 4,
                "iau_count": 3,
                "main_task": "prove_speed",
                "in_shot_beats": ["windup", "burst", "freeze", "recover"],
                "full_body": True,
            },
        ],
    }
    plan.update(overrides)
    return plan


def test_combat_positive() -> None:
    assert check_manju_combat_director(_combat_plan())["verdict"] == "pass"


def test_combat_not_object() -> None:
    assert check_manju_combat_director("nope")["verdict"] == "fail"


def test_combat_tier_unknown() -> None:
    assert check_manju_combat_director(_combat_plan(tier="R9"))["verdict"] == "fail"


def test_combat_evasion_terms_refused() -> None:
    plan = _combat_plan(evasion_terms=["softened gore wording"])
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_r1_real_face_refused() -> None:
    plan = _combat_plan(tier="R1", real_person_reference=True)
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_portrait_authorization_missing() -> None:
    plan = _combat_plan(real_person_reference=True)
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_portrait_authorized_passes() -> None:
    plan = _combat_plan(real_person_reference=True, portrait_authorization_passed=True)
    assert check_manju_combat_director(plan)["verdict"] == "pass"


def test_combat_layer_missing() -> None:
    plan = _combat_plan()
    del plan["layers_f1_f7"]["f3"]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_f6_rule_missing() -> None:
    plan = _combat_plan()
    plan["layers_f1_f7"]["f6"]["one_hand_one_weapon"] = False
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_camera_ratio_off() -> None:
    plan = _combat_plan()
    plan["layers_f1_f7"]["f5_ratio"] = {
        "action_master": 40,
        "impact_insert": 30,
        "reaction_shift": 30,
    }
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_first_contact_late() -> None:
    assert check_manju_combat_director(_combat_plan(first_contact_seconds=0.8))["verdict"] == "fail"


def test_combat_r1_first_contact_window() -> None:
    plan = _combat_plan(tier="R1", first_contact_seconds=1.2)
    plan.pop("turning_point_seconds", None)
    plan.pop("finisher", None)
    assert check_manju_combat_director(plan)["verdict"] == "pass"


def test_combat_r1_energy_effects_refused() -> None:
    plan = _combat_plan(tier="R1", energy_effects=["shockwave ring"])
    plan.pop("turning_point_seconds", None)
    plan.pop("finisher", None)
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_r3_spell_language_missing() -> None:
    plan = _combat_plan(tier="R3")
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_r3_spell_language_passes() -> None:
    plan = _combat_plan(
        tier="R3",
        spell_language={
            "relic_medium": "bronze mirror",
            "five_element_spells": "fire and water clash",
            "spell_offense_defense": "ward then counter",
            "energy_visualization": "glyphs converge",
            "army_clearing": "field cleared in one sweep",
        },
    )
    assert check_manju_combat_director(plan)["verdict"] == "pass"


def test_combat_beat_field_missing() -> None:
    plan = _combat_plan()
    del plan["beats"][0]["motive"]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_beat_chain_broken() -> None:
    plan = _combat_plan()
    del plan["beats"][1]["continues_from"]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_heavy_hit_without_chain() -> None:
    plan = _combat_plan()
    del plan["beats"][2]["kinetic_chain"]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_phases_out_of_order() -> None:
    plan = _combat_plan()
    plan["beats"][0]["phase"], plan["beats"][1]["phase"] = (
        plan["beats"][1]["phase"],
        plan["beats"][0]["phase"],
    )
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_close_combat_below_floor() -> None:
    assert check_manju_combat_director(_combat_plan(close_combat_seconds=3))["verdict"] == "fail"


def test_combat_exempt_category_skips_floor() -> None:
    plan = _combat_plan(
        close_combat_seconds=0,
        exempt_category="r3_spell_duel",
    )
    assert check_manju_combat_director(plan)["verdict"] == "pass"


def test_combat_exempt_category_unknown() -> None:
    assert (
        check_manju_combat_director(_combat_plan(exempt_category="anything_goes"))["verdict"]
        == "fail"
    )


def test_combat_floor_never_exempt() -> None:
    plan = _combat_plan(
        whole_fight_has_displacement_and_contact=False,
        exempt_category="r3_grand_scale",
    )
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_finisher_missing() -> None:
    plan = _combat_plan()
    del plan["finisher"]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_finisher_camera_unknown() -> None:
    plan = _combat_plan()
    plan["finisher"]["camera_mode"] = "Z"
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_decelerator_over_quota() -> None:
    plan = _combat_plan()
    plan["decelerators"]["freeze_frame"] = 2
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_slow_motion_over_quota() -> None:
    plan = _combat_plan(
        slow_motion_uses=[
            {"purpose": "heavy_hit"},
            {"purpose": "finisher"},
            {"purpose": "key_block"},
        ]
    )
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_freeze_chain_refused() -> None:
    plan = _combat_plan()
    plan["density"]["freeze_chain_shots"] = 3
    plan["density"]["freeze_chain_seconds"] = 12
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_shot_iau_overload() -> None:
    plan = _combat_plan()
    plan["shots"][0]["iau_count"] = 5
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_shot_beats_out_of_order() -> None:
    plan = _combat_plan()
    plan["shots"][0]["in_shot_beats"] = ["burst", "windup", "freeze", "recover"]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


def test_combat_close_up_run_too_long() -> None:
    plan = _combat_plan()
    plan["shots"] = [
        {
            "duration_seconds": 3,
            "iau_count": 2,
            "main_task": "prove_power",
            "in_shot_beats": ["windup", "burst", "freeze", "recover"],
            "full_body": False,
        }
        for _ in range(3)
    ]
    assert check_manju_combat_director(plan)["verdict"] == "fail"


# ---------------------------------------------------------------------------
# 2. Precommit locks gate
# ---------------------------------------------------------------------------


def _locks_ledger(**overrides: object) -> dict:
    def row(name: str, value: str) -> dict:
        return {
            "name": name,
            "value": value,
            "src": "user",
            "evidence": f"user chose {value} on the card",
            "ts": "2026-12-10T00:30",
        }

    ledger = {
        "locks": [
            row("source", "original"),
            row("route", "free_route"),
            row("aspect", "16:9"),
            row("delivery", "offline board"),
            row("board_format", "four-cell board"),
            row("scene_plan", "C+ two-image plan"),
            row("style", "realistic film"),
        ],
        "style_frozen": True,
    }
    ledger.update(overrides)
    return ledger


def test_locks_positive() -> None:
    assert check_manju_precommit_locks(_locks_ledger())["verdict"] == "pass"


def test_locks_multi_segment_positive() -> None:
    ledger = _locks_ledger(multi_segment=True)
    ledger["locks"].append(
        {
            "name": "seam",
            "value": "hard cut",
            "src": "user",
            "evidence": "user chose hard cut on the card",
            "ts": "2026-12-10T00:31",
        }
    )
    assert check_manju_precommit_locks(ledger)["verdict"] == "pass"


def test_locks_not_object() -> None:
    assert check_manju_precommit_locks("nope")["verdict"] == "fail"


def test_locks_shortcut_pack_refused() -> None:
    assert check_manju_precommit_locks(_locks_ledger(shortcut_pack="A"))["verdict"] == "fail"


def test_locks_missing_lock() -> None:
    ledger = _locks_ledger()
    ledger["locks"] = [r for r in ledger["locks"] if r["name"] != "style"]
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_multi_segment_seam_missing() -> None:
    assert check_manju_precommit_locks(_locks_ledger(multi_segment=True))["verdict"] == "fail"


def test_locks_duplicate() -> None:
    ledger = _locks_ledger()
    ledger["locks"].append(copy.deepcopy(ledger["locks"][0]))
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_src_default() -> None:
    ledger = _locks_ledger()
    ledger["locks"][1]["src"] = "default"
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_evidence_missing() -> None:
    ledger = _locks_ledger()
    ledger["locks"][0]["evidence"] = ""
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_evidence_unproven() -> None:
    ledger = _locks_ledger()
    ledger["locks"][0]["evidence"] = "looks fine to me"
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_evidence_forbidden() -> None:
    ledger = _locks_ledger()
    ledger["locks"][0]["evidence"] = "user chose it, decided by itself"
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_timestamp_missing() -> None:
    ledger = _locks_ledger()
    ledger["locks"][0]["ts"] = "soon"
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_paid_route_refused() -> None:
    ledger = _locks_ledger()
    ledger["locks"][1]["value"] = "seedance 2.5"
    ledger["locks"][1]["evidence"] = "user chose seedance 2.5 on the card"
    assert check_manju_precommit_locks(ledger)["verdict"] == "fail"


def test_locks_style_not_frozen() -> None:
    assert check_manju_precommit_locks(_locks_ledger(style_frozen=False))["verdict"] == "fail"


# ---------------------------------------------------------------------------
# 3. Feed gates gate
# ---------------------------------------------------------------------------


def _feed(**overrides: object) -> dict:
    feed = {
        "mode": "C",
        "word_tier": "free",
        "form": "M1",
        "handoff_sheet": "harness sheet with img1",
        "asset_library": ["img1", "img2"],
        "segments": [
            {
                "shot_count": 5,
                "duration_seconds": 15,
                "dialogue_chars": 70,
                "pause_seconds": 1.0,
                "speech_rate_chars_per_second": 7,
                "word_count": 2000,
                "has_handover_phrases": False,
                "parameter_lines_outside": True,
                "image_refs": ["img1"],
                "character_forms": [],
            }
        ],
        "shot_numbers": [1, 2, 3, 4, 5],
        "brackets_balanced": True,
    }
    feed.update(overrides)
    return feed


def test_feed_positive() -> None:
    assert check_manju_feed_gates(_feed())["verdict"] == "pass"


def test_feed_not_object() -> None:
    assert check_manju_feed_gates("nope")["verdict"] == "fail"


def test_feed_mode_unknown() -> None:
    assert check_manju_feed_gates(_feed(mode="D"))["verdict"] == "fail"


def test_feed_mode_a_shot_cap() -> None:
    feed = _feed(mode="A")
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_slow_segment_unjustified() -> None:
    feed = _feed()
    feed["segments"][0]["shot_count"] = 2
    feed["segments"][0]["duration_seconds"] = 12
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_slow_segment_justified_passes() -> None:
    feed = _feed()
    feed["segments"][0]["shot_count"] = 2
    feed["segments"][0]["duration_seconds"] = 12
    feed["segments"][0]["slow_pacing_justified"] = True
    feed["segments"][0]["slow_pacing_function"] = "long take holds the room"
    assert check_manju_feed_gates(feed)["verdict"] == "pass"


def test_feed_dialogue_overruns_shot() -> None:
    feed = _feed()
    feed["segments"][0]["dialogue_chars"] = 140
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_speech_rate_not_fastest() -> None:
    feed = _feed()
    feed["segments"][0]["speech_rate_chars_per_second"] = 4
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_word_over_soft_line() -> None:
    feed = _feed()
    feed["segments"][0]["word_count"] = 2950
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_word_over_hard_cap() -> None:
    feed = _feed()
    feed["segments"][0]["word_count"] = 3100
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_paid_tier_word_budget() -> None:
    feed = _feed(word_tier="paid")
    feed["segments"][0]["word_count"] = 3500
    assert check_manju_feed_gates(feed)["verdict"] == "pass"


def test_feed_handover_leaked() -> None:
    feed = _feed()
    feed["segments"][0]["has_handover_phrases"] = True
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_parameter_lines_inside() -> None:
    feed = _feed()
    feed["segments"][0]["parameter_lines_outside"] = False
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_image_over_cap() -> None:
    feed = _feed()
    feed["segments"][0]["image_refs"] = [f"img{i}" for i in range(10)]
    feed["asset_library"] = [f"img{i}" for i in range(10)]
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_image_outside_library() -> None:
    feed = _feed()
    feed["segments"][0]["image_refs"] = ["img9"]
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_m0_with_refs() -> None:
    feed = _feed(form="M0")
    feed["handoff_sheet"] = ""
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_m0_clean_passes() -> None:
    feed = _feed(form="M0")
    feed["segments"][0]["image_refs"] = []
    feed["handoff_sheet"] = ""
    assert check_manju_feed_gates(feed)["verdict"] == "pass"


def test_feed_character_form_pollution() -> None:
    feed = _feed()
    feed["segments"][0]["character_forms"] = [
        {"character": "Zhi Xia", "form": "age 4"},
        {"character": "Zhi Xia", "form": "adult"},
    ]
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_m1_handoff_sheet_missing() -> None:
    feed = _feed(handoff_sheet="")
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_false_verification_claim() -> None:
    feed = _feed(claims_verified=True)
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_shot_numbers_not_consecutive() -> None:
    feed = _feed(shot_numbers=[1, 2, 4, 5, 6])
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


def test_feed_brackets_unbalanced() -> None:
    feed = _feed(brackets_balanced=False)
    assert check_manju_feed_gates(feed)["verdict"] == "fail"


# ---------------------------------------------------------------------------
# 4. Scene grid gate
# ---------------------------------------------------------------------------


def _grid(**overrides: object) -> dict:
    cells = []
    for view in ("aerial", "front", "back", "left", "right"):
        cells.append({"view": view, "description": f"{view} view of the hall"})
    grid = {
        "aspect": "16:9",
        "mode": "A",
        "cells": cells,
        "has_people": False,
        "has_animals": False,
        "cross_locatable": True,
        "shared_light": {
            "direction": "north window side light",
            "color_temp_k": 5400,
            "ratio": "1:4",
            "consistent_across_cells": True,
        },
        "anchors": [
            {"name": "walnut desk", "position": "center, 1.5m north"},
            {"name": "south door", "position": "south wall center"},
        ],
        "segment_index": 1,
        "stationing": "C+",
        "template_image": "scene master five-view",
        "white_model_image": "isometric clay model",
        "form": "M1",
    }
    grid.update(overrides)
    return grid


def test_grid_positive() -> None:
    assert check_manju_scene_grid(_grid())["verdict"] == "pass"


def test_grid_not_object() -> None:
    assert check_manju_scene_grid("nope")["verdict"] == "fail"


def test_grid_aspect_wrong() -> None:
    assert check_manju_scene_grid(_grid(aspect="9:16"))["verdict"] == "fail"


def test_grid_cell_count_wrong() -> None:
    grid = _grid()
    grid["cells"] = grid["cells"][:4]
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_cell_order_wrong() -> None:
    grid = _grid()
    grid["cells"][1], grid["cells"][2] = grid["cells"][2], grid["cells"][1]
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_has_people() -> None:
    assert check_manju_scene_grid(_grid(has_people=True))["verdict"] == "fail"


def test_grid_cells_not_locatable() -> None:
    assert check_manju_scene_grid(_grid(cross_locatable=False))["verdict"] == "fail"


def test_grid_light_color_temp_out_of_range() -> None:
    grid = _grid()
    grid["shared_light"]["color_temp_k"] = 15000
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_light_inconsistent() -> None:
    grid = _grid()
    grid["shared_light"]["consistent_across_cells"] = False
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_anchors_not_restated() -> None:
    grid = _grid(segment_index=2)
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_anchors_restated_passes() -> None:
    grid = _grid(segment_index=2, anchors_fully_restated=True)
    assert check_manju_scene_grid(grid)["verdict"] == "pass"


def test_grid_anchor_shorthand_refused() -> None:
    grid = _grid(anchor_reference_shorthand=True)
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_stationing_not_exclusive() -> None:
    grid = _grid(stationing_options=["C+", "C++"])
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_c_plus_model_missing() -> None:
    grid = _grid(white_model_image="")
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_c_plus_plus_roof_locks() -> None:
    grid = _grid(
        stationing="C++",
        merged_image="merged real-scene isometric",
        roof_locks=["enclosed room", "roof anchor in up-shots"],
    )
    grid.pop("template_image", None)
    grid.pop("white_model_image", None)
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


def test_grid_c_plus_plus_passes() -> None:
    grid = _grid(
        stationing="C++",
        merged_image="merged real-scene isometric",
        roof_locks=[
            "fully enclosed room with complete roof",
            "roof anchor carried in up-shots",
            "no open-top leakage",
        ],
    )
    grid.pop("template_image", None)
    grid.pop("white_model_image", None)
    assert check_manju_scene_grid(grid)["verdict"] == "pass"


def test_grid_false_verification_claim() -> None:
    grid = _grid(claims_verified=True)
    assert check_manju_scene_grid(grid)["verdict"] == "fail"


# ---------------------------------------------------------------------------
# 5. Schema contracts (B class)
# ---------------------------------------------------------------------------


def test_schema_combat_positive() -> None:
    contract = compile_manju_combat_director(_combat_plan())
    assert contract["contract"] == "manju-combat-director-v1"
    assert contract["beat_count"] == 5
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_schema_combat_bad_tier() -> None:
    with pytest.raises(CapabilityError):
        compile_manju_combat_director(_combat_plan(tier="R9"))


def test_schema_combat_executed_claim_refused() -> None:
    plan = _combat_plan(executed_here=True)
    with pytest.raises(CapabilityError):
        compile_manju_combat_director(plan)


def test_schema_locks_positive() -> None:
    contract = compile_manju_precommit_locks(_locks_ledger())
    assert contract["contract"] == "manju-precommit-locks-v1"
    assert contract["lock_count"] == 7
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_schema_locks_shortcut_refused() -> None:
    with pytest.raises(CapabilityError):
        compile_manju_precommit_locks(_locks_ledger(shortcut_pack="A"))


def test_schema_locks_style_not_frozen() -> None:
    with pytest.raises(CapabilityError):
        compile_manju_precommit_locks(_locks_ledger(style_frozen=False))


def test_schema_feed_positive() -> None:
    contract = compile_manju_feed_gates(_feed())
    assert contract["contract"] == "manju-feed-gates-v1"
    assert contract["segment_count"] == 1
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_schema_feed_word_over_hard_cap() -> None:
    feed = _feed()
    feed["segments"][0]["word_count"] = 3100
    with pytest.raises(CapabilityError):
        compile_manju_feed_gates(feed)


def test_schema_feed_shot_numbers_not_consecutive() -> None:
    with pytest.raises(CapabilityError):
        compile_manju_feed_gates(_feed(shot_numbers=[1, 2, 4, 5, 6]))


def test_schema_grid_positive() -> None:
    contract = compile_manju_scene_grid(_grid())
    assert contract["contract"] == "manju-scene-grid-v1"
    assert contract["cell_count"] == 5
    assert contract["executed_here"] is False
    assert contract["output_file"] is None


def test_schema_grid_four_cells() -> None:
    grid = _grid()
    grid["cells"] = grid["cells"][:4]
    with pytest.raises(CapabilityError):
        compile_manju_scene_grid(grid)


def test_schema_grid_c_plus_plus_roof_locks() -> None:
    grid = _grid(
        stationing="C++",
        merged_image="merged real-scene isometric",
        roof_locks=["one", "two"],
    )
    grid.pop("template_image", None)
    grid.pop("white_model_image", None)
    with pytest.raises(CapabilityError):
        compile_manju_scene_grid(grid)
