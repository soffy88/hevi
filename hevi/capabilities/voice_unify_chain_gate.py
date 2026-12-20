"""Voice unify chain gate (``qa.voice_unify_chain_gate``).

Multi-segment talking-head audio drifts between takes:
level, tone, sibilance, and room change at every join.
The unify chain fixes the joins in a fixed order --
1/3-octave spectral match toward a reference segment,
dynamic de-ess, one shared room reverb for every
segment, then loudness unify -- so no step undoes the
previous one. Band gains are capped: missing high
frequencies cannot be invented by boosting, and the
2026-12-20 evidence run showed muffled and telephone
segments staying far from the reference even at the
cap. Those segments must be flagged, not forced.

Clean-room restatement of the voice-unify method in
the digital-human-koubo review (see
``KOUBO_B2_ATTRIBUTION.md``); no upstream script text
was copied. Thresholds come from hevi's own evidence
run on real segmented audio, not vendor numbers.
The gate judges a declared chain plan; it processes
no audio and spends nothing.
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

CHAIN_STEPS = ("spectral_match", "de_ess", "shared_reverb", "loudness")
BAND_COUNT = 22
MAX_BAND_GAIN_DB = 12.0
MAX_MATCH_STRENGTH = 0.85
DEESS_BAND_HZ = (5000, 9000)
MAX_DEESS_REDUCTION_DB = 8.0
SHARED_REVERB_WET_DB_RANGE = (-26.0, -14.0)
TARGET_RMS_DB_RANGE = (-24.0, -16.0)
PEAK_CEILING_DB = -1.0


def band_gains_db(
    profile_db: list[float],
    reference_db: list[float],
    strength: float = MAX_MATCH_STRENGTH,
) -> list[float]:
    """Capped per-band gains moving a profile to the reference.

    Both profiles are level-normalized first, so pure
    level differences are left to the loudness step.
    """
    if len(profile_db) != BAND_COUNT or len(reference_db) != BAND_COUNT:
        raise ValueError("profiles carry 22 third-octave bands")
    p_mean = sum(profile_db) / BAND_COUNT
    r_mean = sum(reference_db) / BAND_COUNT
    gains = []
    for p, r in zip(profile_db, reference_db, strict=True):
        delta = (r - r_mean) - (p - p_mean)
        gains.append(max(-MAX_BAND_GAIN_DB, min(MAX_BAND_GAIN_DB, delta * strength)))
    return gains


def saturated_bands(gains_db: list[float]) -> int:
    """Bands pinned at the gain cap: spectrum the chain cannot fix."""
    return sum(1 for g in gains_db if abs(g) >= MAX_BAND_GAIN_DB - 1e-9)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_voice_unify_chain(plan: Any) -> dict[str, Any]:
    """Validate one declared voice-unify chain plan."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "the chain plan must be an object")
    if plan.get("executed_here") is True:
        return fail("plan_claims_execution", "this gate judges plans; it runs no audio")
    steps = plan.get("steps")
    if steps != list(CHAIN_STEPS):
        return fail(
            "chain_order_wrong",
            "steps run spectral_match, de_ess, shared_reverb, loudness in order",
        )
    strength = plan.get("match_strength", MAX_MATCH_STRENGTH)
    if not _is_number(strength) or not 0 < strength <= MAX_MATCH_STRENGTH:
        return fail("match_strength_out_of_range", "match strength stays at or below 0.85")
    cap = plan.get("max_band_gain_db", MAX_BAND_GAIN_DB)
    if not _is_number(cap) or cap > MAX_BAND_GAIN_DB:
        return fail("band_gain_cap_too_high", "band gains cap at 12 dB; missing highs stay missing")
    deess = plan.get("de_ess") or {}
    if deess.get("band_hz") != list(DEESS_BAND_HZ):
        return fail("deess_band_wrong", "de-ess watches the 5-9 kHz sibilance band")
    reduction = deess.get("max_reduction_db", MAX_DEESS_REDUCTION_DB)
    if not _is_number(reduction) or reduction > MAX_DEESS_REDUCTION_DB:
        return fail("deess_reduction_too_deep", "de-ess reduction caps at 8 dB")
    wet = plan.get("shared_reverb_wet_db")
    lo, hi = SHARED_REVERB_WET_DB_RANGE
    if not _is_number(wet) or not lo <= wet <= hi:
        return fail("reverb_wet_out_of_range", "one shared room, wet level between -26 and -14 dB")
    if plan.get("reverb_seed") is None:
        return fail("reverb_seed_missing", "the shared room is fixed by a declared seed")
    target = plan.get("target_rms_db")
    lo, hi = TARGET_RMS_DB_RANGE
    if not _is_number(target) or not lo <= target <= hi:
        return fail("loudness_target_out_of_range", "loudness target RMS between -24 and -16 dBFS")
    ceiling = plan.get("peak_ceiling_db", PEAK_CEILING_DB)
    if not _is_number(ceiling) or ceiling > PEAK_CEILING_DB:
        return fail("peak_ceiling_too_high", "peak ceiling stays at or below -1 dBFS")
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_voice_unify_chain(params.get("plan"))
    report_path = out_dir / "voice_unify_chain_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_voice_unify_chain_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.voice_unify_chain_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"plan": {"type": "object"}},
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Voice unify chain gate: spectral match, de-ess, "
                "shared reverb, loudness in fixed order; band gains "
                "capped at 12 dB, de-ess 5-9 kHz capped at 8 dB, "
                "one seeded room for every segment."
            ),
        )
    )
    return ["qa.voice_unify_chain_gate"]


__all__ = [
    "BAND_COUNT",
    "CHAIN_STEPS",
    "DEESS_BAND_HZ",
    "MAX_BAND_GAIN_DB",
    "MAX_DEESS_REDUCTION_DB",
    "MAX_MATCH_STRENGTH",
    "PEAK_CEILING_DB",
    "SHARED_REVERB_WET_DB_RANGE",
    "TARGET_RMS_DB_RANGE",
    "band_gains_db",
    "check_voice_unify_chain",
    "register_voice_unify_chain_gate_capabilities_once",
    "saturated_bands",
]
