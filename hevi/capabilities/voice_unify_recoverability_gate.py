"""Voice unify recoverability gate
(``qa.voice_unify_recoverability_gate``).

Spectral matching redistributes energy; it cannot
invent spectrum that was never recorded. In hevi's
2026-12-20 evidence run, muffled (low-passed) and
telephone (band-passed) segments pinned multiple
high bands at the 12 dB gain cap and still landed
8.9-9.4 dB from the reference profile, while gain,
boom, and wet-room segments recovered to 3.5 dB or
better. Cross-voice segments likewise stayed above
6 dB. This gate forces the honest call: saturated
bands or a far profile mean re-record or re-generate,
declared before the segment ships.

Clean-room restatement; see ``KOUBO_B2_ATTRIBUTION.md``.
The gate judges declarations; it processes no audio.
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
from hevi.capabilities.voice_unify_chain_gate import saturated_bands
from hevi.capabilities.voice_unify_measurement_gate import PROFILE_FLAG_DB

_Registered = False

MAX_SATURATED_BANDS_OK = 2
REMEDIES = frozenset({"re_record", "re_generate", "accept_flagged"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_voice_unify_recoverability(record: Any) -> dict[str, Any]:
    """Validate recoverability declarations for unify segments."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the recoverability record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it runs no audio")
    segments = record.get("segments")
    if not isinstance(segments, list) or not segments:
        return fail("segments_missing", "at least one segment is declared")
    for seg in segments:
        if not isinstance(seg, dict) or not isinstance(seg.get("segment_id"), str):
            return fail("segment_id_missing", "every segment declares a segment_id")
        gains = seg.get("band_gains_db")
        if not isinstance(gains, list) or not gains or any(not _is_number(g) for g in gains):
            return fail(
                "band_gains_missing",
                f"segment {seg['segment_id']} declares its applied band gains",
            )
        dist = seg.get("profile_dist_after_db")
        if not _is_number(dist):
            return fail(
                "profile_distance_missing",
                f"segment {seg['segment_id']} declares its profile distance after",
            )
        saturated = saturated_bands([float(g) for g in gains])
        unrecoverable = saturated > MAX_SATURATED_BANDS_OK or float(dist) > PROFILE_FLAG_DB
        if unrecoverable:
            if seg.get("flagged_unrecoverable") is not True:
                return fail(
                    "unrecoverable_unflagged",
                    f"segment {seg['segment_id']} saturates {saturated} bands or stays "
                    "far from the reference and must be flagged",
                )
            if seg.get("remedy") not in REMEDIES:
                return fail(
                    "remedy_missing",
                    f"segment {seg['segment_id']} declares re_record, re_generate, "
                    "or accept_flagged",
                )
        if seg.get("same_voice") is False and seg.get("cross_voice_declared") is not True:
            return fail(
                "cross_voice_undeclared",
                f"segment {seg['segment_id']} is a different voice and must say so; "
                "unify does not make voices identical",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_voice_unify_recoverability(params.get("plan"))
    report_path = out_dir / "voice_unify_recoverability_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_voice_unify_recoverability_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.voice_unify_recoverability_gate",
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
                "Voice unify recoverability gate: more than two "
                "saturated bands or profile above 6 dB must be "
                "flagged with a remedy; cross-voice segments "
                "declare themselves."
            ),
        )
    )
    return ["qa.voice_unify_recoverability_gate"]


__all__ = [
    "MAX_SATURATED_BANDS_OK",
    "REMEDIES",
    "check_voice_unify_recoverability",
    "register_voice_unify_recoverability_gate_capabilities_once",
]
