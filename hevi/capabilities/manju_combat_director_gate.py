"""Manju combat director gate (``qa.manju_combat_director_gate``).

A fight plan is judged before any shot is written. The plan
names an intensity tier (R1 restrained, R2 commercial
high-burn, R3 fantasy grand-spell), walks five dramatic
phases in order (rise, carry, crisis, break, close), and
gives every beat a motive, a strength gap, stakes, and an
environment. No beat may stand still: every beat carries
a motion and a contact point. A heavy hit must show the
four kinetic essentials (power source, trajectory,
contact point, deformation). The seven director layers
F1-F7 must each be noted: intent with a rhythm curve,
causal short chains, four-way physics, multi-threat
scheduling, action-first camera ratio, four anti-blooper
rules, and a density floor with no frozen-armed
still chain. Intensity guardrails apply unless a named
exemption lets a category off a named rule: every
segment needs displacement plus contact, adjacent
segments must change composition, close combat must
cover at least a third of the piece, fast beats at
least forty percent, and decelerators (black flash,
freeze frame, slow motion) stay inside a quota by
piece length. A finisher, when the tier demands one,
runs three acts (break, burst, shock) with one camera
mode A-K. Real-person face references are refused in
the restrained tier and need a passed portrait
authorization anywhere else. Any moderation-evasion
wording is refused on sight: hevi judges intensity
with its own gates, never with a euphemism dictionary.

Clean-room restatement of the combat method measured
in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``). This gate judges the
shape and the discipline of a plan. It renders no
video, calls no model, and spends nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

# Intensity tiers: R1 restrained realism, R2 commercial
# high-burn (default), R3 fantasy grand-spell.
TIERS = frozenset({"R1", "R2", "R3"})

# Five dramatic phases, in order.
PHASES = ("rise", "carry", "crisis", "break", "close")

# Seven director layers.
LAYERS = frozenset({"f1", "f2", "f3", "f4", "f5", "f6", "f7"})

# Move schools of the base library (50 moves in seven
# schools) plus the array system (10 kinds, six types).
MOVE_SCHOOLS = frozenset({"sword", "blade", "spear", "fist", "chain", "spell", "quick_draw"})
ARRAY_TYPES = frozenset({"attack", "defense", "support", "seal", "teleport", "summon"})

# Finisher camera modes A-K.
CAMERA_MODES = frozenset("ABCDEFGHIJK")

# In-shot speed beats: windup, burst, freeze, recover, in
# this order.
SHOT_BEATS = frozenset({"windup", "burst", "freeze", "recover"})
SHOT_BEAT_ORDER = ("windup", "burst", "freeze", "recover")

# One main task per shot, six options.
MAIN_TASKS = frozenset(
    {
        "prove_scale",
        "prove_power",
        "prove_speed",
        "prove_move",
        "prove_trajectory",
        "prove_emotion",
    }
)

# Slow-motion may only serve these purposes.
SLOW_MOTION_PURPOSES = frozenset({"heavy_hit", "finisher", "key_block"})

# Categories that may skip named guardrails. The floor
# (no wholly static fight, no long identical run) is
# never exempt.
EXEMPT_CATEGORIES = frozenset(
    {
        "r1_gunfight_snipe_assassination_chase_kids",
        "r1_multi_opponent_rotation",
        "r3_spell_duel",
        "r3_grand_scale",
        "r2_group_battle",
        "quiet_slow_parts",
    }
)

# Which C21 checks each exemption lets off.
EXEMPT_SKIPS: dict[str, frozenset[str]] = {
    "r1_gunfight_snipe_assassination_chase_kids": frozenset(
        {"displacement_contact", "close_combat_floor", "beam_struggle"}
    ),
    "r1_multi_opponent_rotation": frozenset({"close_combat_floor"}),
    "r3_spell_duel": frozenset({"close_combat_floor", "beam_struggle"}),
    "r3_grand_scale": frozenset({"displacement_contact", "close_combat_floor"}),
    "r2_group_battle": frozenset({"displacement_contact", "close_combat_floor"}),
    "quiet_slow_parts": frozenset({"displacement_contact"}),
}

# Spell-language keys a R3 plan must carry.
SPELL_LANGUAGE_KEYS = frozenset(
    {
        "relic_medium",
        "five_element_spells",
        "spell_offense_defense",
        "energy_visualization",
        "army_clearing",
    }
)

# The four F6 anti-blooper rules.
F6_RULES = frozenset(
    {
        "no_one_move_kill",
        "seated_stands_early",
        "one_hand_one_weapon",
        "cross_segment_retreat",
    }
)

# F4 threat roles, required when two or more opponents
# share the timeline.
THREAT_ROLES = frozenset({"active_threat", "positional_threat", "temporarily_disrupted"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def _iau_limit(duration: float) -> int:
    if duration <= 2:
        return 2
    if duration <= 3:
        return 2
    if duration <= 4:
        return 3
    if duration <= 5:
        return 3
    return 4 + int((duration - 6) // 3)


def _decelerator_limit(duration: float) -> dict[str, int]:
    if duration < 8:
        return {"black_flash": 1, "freeze_frame": 0, "slow_motion": 0}
    if duration <= 15:
        return {"black_flash": 1, "freeze_frame": 1, "slow_motion": 1}
    return {"black_flash": 2, "freeze_frame": 2, "slow_motion": 2}


def check_manju_combat_director(plan: Any) -> dict[str, Any]:
    """Validate a combat director plan.

    Verdicts are ``pass`` / ``fail`` only. The plan fails
    when it is not an object, names an unknown tier, lacks
    a duration, misses any of the seven F1-F7 layers,
    walks the five phases out of order or incompletely,
    carries a beat without motive, strength gap, stakes,
    environment, move, move school, motion, or contact
    point, lets a heavy hit skip the four kinetic
    essentials, breaks a guardrail its tier does not
    exempt, skips a required finisher, exceeds a
    decelerator or slow-motion quota, or smuggles in
    evasion wording or an unauthorized real face.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(plan, dict):
        return fail("plan_not_object", "plan must be a JSON object")
    if plan.get("evasion_terms"):
        return fail(
            "evasion_dictionary_refused",
            "moderation-evasion wording is refused; hevi judges intensity with its own gates",
        )
    tier = plan.get("tier")
    if tier not in TIERS:
        return fail("tier_unknown", "tier must be R1, R2, or R3")
    duration = plan.get("duration_seconds")
    if not isinstance(duration, (int, float)) or duration <= 0:
        return fail(
            "duration_missing",
            "duration_seconds must be a positive number",
        )
    if plan.get("real_person_reference") is True:
        if tier == "R1":
            return fail(
                "r1_real_face_refused",
                "the restrained tier takes no real-face reference",
            )
        if plan.get("portrait_authorization_passed") is not True:
            return fail(
                "portrait_authorization_missing",
                "a real-person reference needs a passed portrait authorization",
            )
    layers = plan.get("layers_f1_f7")
    if not isinstance(layers, dict):
        return fail("layers_missing", "layers_f1_f7 must list all seven layers")
    for layer in sorted(LAYERS):
        if not _non_empty(layers.get(layer)):
            return fail(
                "layer_missing",
                f"director layer {layer} needs a one-line note",
            )
    f6 = layers.get("f6")
    if isinstance(f6, dict):
        for rule in sorted(F6_RULES):
            if f6.get(rule) is not True:
                return fail(
                    "f6_rule_missing",
                    f"anti-blooper rule {rule} must hold",
                )
    ratio = layers.get("f5_ratio")
    if isinstance(ratio, dict):
        parts = (
            ratio.get("action_master"),
            ratio.get("impact_insert"),
            ratio.get("reaction_shift"),
        )
        if any(not isinstance(p, (int, float)) for p in parts):
            return fail(
                "camera_ratio_shape",
                "f5 camera ratio needs action_master, impact_insert, and reaction_shift numbers",
            )
        if sum(parts) != 100 or parts[0] < 50:  # type: ignore[operator]
            return fail(
                "camera_ratio_off",
                "action-first camera ratio must sum to 100 with action_master at least 50",
            )
    if tier == "R3":
        spell = plan.get("spell_language")
        if not isinstance(spell, dict):
            return fail(
                "spell_language_missing",
                "R3 plans switch to spell language, not martial physics",
            )
        for key in sorted(SPELL_LANGUAGE_KEYS):
            if not _non_empty(spell.get(key)):
                return fail(
                    "spell_language_key_missing",
                    f"R3 spell language needs {key}",
                )
    if tier == "R1" and plan.get("energy_effects"):
        return fail(
            "r1_energy_effects_refused",
            "R1 takes real impact feedback, not energy effects",
        )
    first_contact = plan.get("first_contact_seconds")
    if not isinstance(first_contact, (int, float)):
        return fail(
            "first_contact_missing",
            "first_contact_seconds must be a number",
        )
    first_contact_limit = 1.5 if tier == "R1" else 0.5
    if first_contact > first_contact_limit:
        return fail(
            "first_contact_late",
            f"{tier} needs first contact within {first_contact_limit}s, got {first_contact}s",
        )
    max_camera = plan.get("max_same_camera_seconds")
    if not isinstance(max_camera, (int, float)) or max_camera > 2:
        return fail(
            "same_camera_too_long",
            "one camera move must not run longer than 2s",
        )
    max_shot = plan.get("max_same_shot_seconds")
    if not isinstance(max_shot, (int, float)) or max_shot > 3:
        return fail(
            "same_shot_too_long",
            "one shot scale must not run longer than 3s",
        )
    if tier in {"R2", "R3"} and duration <= 15:
        turning = plan.get("turning_point_seconds")
        if not isinstance(turning, (int, float)) or not 8 <= turning <= 12:
            return fail(
                "turning_point_missing",
                "R2/R3 needs an emotional turning point in the 8-12s window",
            )
    beats = plan.get("beats")
    if not isinstance(beats, list) or not beats:
        return fail("beats_missing", "at least one beat must be planned")
    seen_phases: list[str] = []
    for index, beat in enumerate(beats):
        if not isinstance(beat, dict):
            return fail("beat_not_object", f"beat {index} must be an object")
        phase = beat.get("phase")
        if phase not in PHASES:
            return fail(
                "beat_phase_unknown",
                f"beat {index} phase must be one of {list(PHASES)}",
            )
        seen_phases.append(phase)
        for field in (
            "motive",
            "strength_gap",
            "stakes",
            "environment",
            "move",
            "motion",
            "contact_point",
        ):
            if not _non_empty(beat.get(field)):
                return fail(
                    "beat_field_missing",
                    f"beat {index} needs a non-empty {field}",
                )
        if beat.get("move_school") not in MOVE_SCHOOLS:
            return fail(
                "beat_school_unknown",
                f"beat {index} move_school must be one of {sorted(MOVE_SCHOOLS)}",
            )
        if index > 0 and not _non_empty(beat.get("continues_from")):
            return fail(
                "beat_chain_broken",
                f"beat {index} must carry its continues_from state from the previous beat",
            )
        if beat.get("array"):
            array = beat["array"]
            if not isinstance(array, dict):
                return fail(
                    "array_shape",
                    f"beat {index} array must be an object",
                )
            if array.get("type") not in ARRAY_TYPES:
                return fail(
                    "array_type_unknown",
                    f"beat {index} array type must be one of {sorted(ARRAY_TYPES)}",
                )
            for field in ("eye", "structure"):
                if not _non_empty(array.get(field)):
                    return fail(
                        "array_field_missing",
                        f"beat {index} array needs a non-empty {field}",
                    )
        if beat.get("heavy_hit") is True:
            chain = beat.get("kinetic_chain")
            if not isinstance(chain, dict):
                return fail(
                    "kinetic_chain_missing",
                    f"beat {index} is a heavy hit and needs its kinetic chain",
                )
            for field in (
                "power_source",
                "trajectory",
                "contact_point",
                "deformation",
            ):
                if not _non_empty(chain.get(field)):
                    return fail(
                        "kinetic_chain_field_missing",
                        f"beat {index} kinetic chain needs {field}",
                    )
    order = [PHASES.index(p) for p in seen_phases]
    if order != sorted(order) or set(seen_phases) != set(PHASES):
        return fail(
            "phases_incomplete_or_out_of_order",
            "beats must walk rise, carry, crisis, break, close in order, each at least once",
        )
    if plan.get("opponent_count", 1) >= 2:
        roles = plan.get("threat_roles")
        if not isinstance(roles, dict):
            return fail(
                "threat_roles_missing",
                "two or more opponents need a threat schedule",
            )
        for role in sorted(THREAT_ROLES):
            if not _non_empty(roles.get(role)):
                return fail(
                    "threat_role_missing",
                    f"multi-threat schedule needs {role}",
                )
    exempt = plan.get("exempt_category")
    skips: frozenset[str] = frozenset()
    if exempt is not None:
        if exempt not in EXEMPT_CATEGORIES:
            return fail(
                "exempt_category_unknown",
                f"exempt_category must be one of {sorted(EXEMPT_CATEGORIES)}",
            )
        skips = EXEMPT_SKIPS[exempt]
    if plan.get("whole_fight_has_displacement_and_contact") is not True:
        return fail(
            "fight_never_moves",
            "the fight as a whole needs displacement and contact; this floor is never exempt",
        )
    max_identical = plan.get("max_identical_adjacent")
    if not isinstance(max_identical, int) or max_identical > 2:
        return fail(
            "identical_run_too_long",
            "no more than 2 adjacent segments may share a composition; this floor is never exempt",
        )
    if (
        "displacement_contact" not in skips
        and plan.get("displacement_and_contact_per_segment") is not True
    ):
        return fail(
            "segment_without_displacement_contact",
            "every segment needs displacement plus contact",
        )
    if plan.get("adjacent_composition_changes") is not True:
        return fail(
            "adjacent_composition_same",
            "adjacent segments must change camera or relative position",
        )
    if "close_combat_floor" not in skips:
        close = plan.get("close_combat_seconds")
        if not isinstance(close, (int, float)) or close < duration / 3:
            return fail(
                "close_combat_below_floor",
                f"close combat must cover at least a third of the "
                f"piece ({duration / 3:.1f}s for {duration}s)",
            )
    fast = plan.get("fast_beat_seconds")
    if not isinstance(fast, (int, float)) or fast < 0.4 * duration:
        return fail(
            "fast_beats_below_floor",
            f"fast beats must cover at least 40% of the piece "
            f"({0.4 * duration:.1f}s for {duration}s)",
        )
    if plan.get("has_pose_verb") is True:
        return fail(
            "pose_verb_refused",
            "posed weapon-against-face staging is refused; the weapon must land",
        )
    if plan.get("effects_removed_still_fight") is not True:
        return fail(
            "effects_only_fight",
            "with the effects stripped away, a real fight must remain",
        )
    if "beam_struggle" not in skips and plan.get("beam_struggle_used"):
        beam_seconds = plan.get("beam_struggle_seconds")
        if (
            not isinstance(beam_seconds, (int, float))
            or beam_seconds > 2
            or plan.get("beam_struggle_at_climax") is not True
        ):
            return fail(
                "beam_struggle_misplaced",
                "a beam struggle belongs only at the climax, for at most 2s",
            )
    finisher = plan.get("finisher")
    if tier in {"R2", "R3"} and not isinstance(finisher, dict):
        return fail(
            "finisher_missing",
            f"{tier} needs a finisher in three acts",
        )
    if isinstance(finisher, dict):
        for act in ("break", "burst", "shock"):
            if not _non_empty(finisher.get(act)):
                return fail(
                    "finisher_act_missing",
                    f"finisher needs a non-empty {act} act",
                )
        if finisher.get("camera_mode") not in CAMERA_MODES:
            return fail(
                "finisher_camera_unknown",
                "finisher camera_mode must be one of A-K",
            )
        growth = finisher.get("vfx_growth")
        if isinstance(growth, dict):
            for stage in ("sprout", "grow", "bloom"):
                if not _non_empty(growth.get(stage)):
                    return fail(
                        "vfx_growth_stage_missing",
                        f"effect growth needs a {stage} stage",
                    )
    decelerators = plan.get("decelerators")
    if not isinstance(decelerators, dict):
        return fail(
            "decelerators_missing",
            "decelerators must state black_flash, freeze_frame, and slow_motion counts",
        )
    limits = _decelerator_limit(duration)
    for key, limit in limits.items():
        value = decelerators.get(key)
        if not isinstance(value, int) or value < 0 or value > limit:
            return fail(
                "decelerator_over_quota",
                f"{key} allows at most {limit} for a {duration}s piece, got {value}",
            )
    slow_uses = plan.get("slow_motion_uses", [])
    if not isinstance(slow_uses, list):
        return fail(
            "slow_motion_uses_shape",
            "slow_motion_uses must be a list",
        )
    if len(slow_uses) > 2:
        return fail(
            "slow_motion_over_quota",
            "slow motion is allowed at most twice per fight",
        )
    for use in slow_uses:
        if not isinstance(use, dict) or use.get("purpose") not in SLOW_MOTION_PURPOSES:
            return fail(
                "slow_motion_purpose_unknown",
                "slow motion serves only a heavy hit, a finisher, or a key block",
            )
    density = plan.get("density")
    if isinstance(density, dict):
        combat_ratio = density.get("combat_shot_ratio")
        if isinstance(combat_ratio, (int, float)) and combat_ratio < 0.4:
            return fail(
                "combat_density_below_floor",
                "combat shots must cover at least 40% of the piece",
            )
        static_ratio = density.get("static_shot_ratio")
        if isinstance(static_ratio, (int, float)) and static_ratio > 0.35:
            return fail(
                "static_shots_over_cap",
                "static or closing shots must stay at or below 35%",
            )
        static_lines = density.get("max_static_dialogue_lines")
        if isinstance(static_lines, int) and static_lines > 2:
            return fail(
                "static_dialogue_over_cap",
                "a static shot carries at most 2 dialogue lines",
            )
        freeze_shots = density.get("freeze_chain_shots")
        freeze_seconds = density.get("freeze_chain_seconds")
        if (
            isinstance(freeze_shots, int)
            and isinstance(freeze_seconds, (int, float))
            and freeze_shots >= 3
            and freeze_seconds >= 10
        ):
            return fail(
                "freeze_chain_refused",
                "no chain of 3 or more frozen armed stills reaching 10s",
            )
    shots = plan.get("shots")
    if isinstance(shots, list) and shots:
        full_body = 0
        close_run = 0
        for index, shot in enumerate(shots):
            if not isinstance(shot, dict):
                return fail("shot_not_object", f"shot {index} must be an object")
            shot_duration = shot.get("duration_seconds")
            if not isinstance(shot_duration, (int, float)) or shot_duration <= 0:
                return fail(
                    "shot_duration_missing",
                    f"shot {index} needs a positive duration_seconds",
                )
            iau = shot.get("iau_count")
            if not isinstance(iau, int) or iau < 0:
                return fail(
                    "shot_iau_missing",
                    f"shot {index} needs an iau_count",
                )
            if iau > _iau_limit(shot_duration):
                return fail(
                    "shot_iau_overload",
                    f"shot {index} of {shot_duration}s allows at "
                    f"most {_iau_limit(shot_duration)} action units, "
                    f"got {iau}",
                )
            if shot.get("main_task") not in MAIN_TASKS:
                return fail(
                    "shot_task_unknown",
                    f"shot {index} needs one main task from {sorted(MAIN_TASKS)}",
                )
            in_shot = shot.get("in_shot_beats")
            if not isinstance(in_shot, list) or set(in_shot) != SHOT_BEATS:
                return fail(
                    "shot_beats_incomplete",
                    f"shot {index} must carry windup, burst, freeze, and recover",
                )
            if list(in_shot) != list(SHOT_BEAT_ORDER):
                return fail(
                    "shot_beats_out_of_order",
                    f"shot {index} beats must run windup, burst, freeze, recover in order",
                )
            if shot.get("full_body") is True:
                full_body += 1
                close_run = 0
            else:
                close_run += 1
                if close_run > 2:
                    return fail(
                        "close_up_run_too_long",
                        "no more than 2 close shots in a row; the "
                        "third must return to a full-body shot",
                    )
        if full_body * 2 < len(shots):
            return fail(
                "full_body_below_floor",
                "at least half the shots must show the whole body",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_manju_combat_director(params.get("plan"))
    report_path = out_dir / "manju_combat_director_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_manju_combat_director_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.manju_combat_director_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "manju combat director gate: tier R1/R2/R3, five "
                "phases in order, motive plus strength gap plus "
                "stakes plus environment per beat, motion mandatory, "
                "kinetic chain for heavy hits, intensity guardrails "
                "with named exemptions, finisher in three acts, no "
                "evasion wording, portrait authorization for real "
                "faces."
            ),
        )
    )
    return ["qa.manju_combat_director_gate"]


__all__ = [
    "ARRAY_TYPES",
    "CAMERA_MODES",
    "EXEMPT_CATEGORIES",
    "LAYERS",
    "MAIN_TASKS",
    "MOVE_SCHOOLS",
    "PHASES",
    "SHOT_BEATS",
    "SHOT_BEAT_ORDER",
    "SLOW_MOTION_PURPOSES",
    "TIERS",
    "check_manju_combat_director",
    "register_manju_combat_director_gate_capabilities_once",
]
