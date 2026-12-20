"""Voice unify measurement gate
(``qa.voice_unify_measurement_gate``).

A unify run is only as good as its before/after
measurements. Every segment declares integrated LUFS,
RMS, spectral centroid, sibilance ratio, and 1/3-octave
profile distance to the reference, before and after.
Thresholds come from hevi's 2026-12-20 evidence run on
real segmented audio: loudness spread across segments
collapsed from 14.2 dB to 1.9 dB (controlled set) and
6.9 dB to 1.4 dB (real cross-engine set), so the gate
requires at most 2 dB after. Same-voice profile
distance landed at or below 3.5 dB; cross-voice and
missing-high-frequency segments stayed above 6 dB and
must be flagged unrecoverable instead of passed.

Clean-room restatement; see ``KOUBO_B2_ATTRIBUTION.md``.
The gate judges measurement records; it measures no
audio itself and spends nothing.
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

MAX_LUFS_SPREAD_AFTER_DB = 2.0
PROFILE_PASS_DB = 3.5
PROFILE_FLAG_DB = 6.0
MAX_SIBILANCE_RATIO_AFTER_DB = -16.0
MEASURE_FIELDS = ("lufs", "rms_dbfs", "centroid_hz", "sibilance_ratio_db", "profile_dist_db")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_voice_unify_measurement(record: Any) -> dict[str, Any]:
    """Validate one before/after measurement record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the measurement record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it measures nothing")
    segments = record.get("segments")
    if not isinstance(segments, list) or len(segments) < 2:
        return fail("segments_missing", "at least two measured segments are declared")
    lufs_after: list[float] = []
    for seg in segments:
        if not isinstance(seg, dict) or not isinstance(seg.get("segment_id"), str):
            return fail("segment_id_missing", "every segment declares a segment_id")
        for tag in ("before", "after"):
            m = seg.get(tag)
            if not isinstance(m, dict) or any(not _is_number(m.get(f)) for f in MEASURE_FIELDS):
                return fail(
                    "measurement_incomplete",
                    f"segment {seg['segment_id']} declares full {tag} measurements",
                )
        lufs_after.append(float(seg["after"]["lufs"]))
        dist = float(seg["after"]["profile_dist_db"])
        if dist > PROFILE_FLAG_DB and seg.get("flagged_unrecoverable") is not True:
            return fail(
                "profile_distance_unflagged",
                f"segment {seg['segment_id']} stays above 6 dB from the reference "
                "and must be flagged unrecoverable, not passed",
            )
        if (
            dist > PROFILE_PASS_DB
            and seg.get("same_voice") is True
            and seg.get("flagged_unrecoverable") is not True
        ):
            return fail(
                "same_voice_profile_too_far",
                f"same-voice segment {seg['segment_id']} lands within 3.5 dB "
                "or is flagged",
            )
        if float(seg["after"]["sibilance_ratio_db"]) > MAX_SIBILANCE_RATIO_AFTER_DB:
            return fail(
                "sibilance_still_hot",
                f"segment {seg['segment_id']} sibilance ratio stays at or below -16 dB",
            )
    spread = max(lufs_after) - min(lufs_after)
    if spread > MAX_LUFS_SPREAD_AFTER_DB:
        return fail(
            "loudness_spread_too_wide",
            "segment LUFS spread after unify stays within 2 dB",
        )
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
        "lufs_spread_after_db": round(spread, 2),
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_voice_unify_measurement(params.get("plan"))
    report_path = out_dir / "voice_unify_measurement_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_voice_unify_measurement_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.voice_unify_measurement_gate",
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
                "Voice unify measurement gate: full before/after "
                "records per segment, LUFS spread after within "
                "2 dB, same-voice profile within 3.5 dB, above "
                "6 dB flagged unrecoverable, sibilance at or "
                "below -16 dB."
            ),
        )
    )
    return ["qa.voice_unify_measurement_gate"]


__all__ = [
    "MAX_LUFS_SPREAD_AFTER_DB",
    "MAX_SIBILANCE_RATIO_AFTER_DB",
    "MEASURE_FIELDS",
    "PROFILE_FLAG_DB",
    "PROFILE_PASS_DB",
    "check_voice_unify_measurement",
    "register_voice_unify_measurement_gate_capabilities_once",
]
