"""Voice unify plan gate (``qa.voice_unify_plan_gate``).

Before any unify run, the plan declares its reference
segment, every segment's source, and what is real
versus manufactured. Sources are the user's own or
explicitly authorized voices only; voice cloning is
never a route into this chain. Artificial degradation
used as controlled evidence must be labeled as such,
so synthetic proof is never passed off as a real
talking-head conclusion. A silent or near-silent
reference is refused: matching toward silence
destroys every segment (the 2026-12-20 run found
0.1 s silence placeholder segments on disk).

Clean-room restatement; see ``KOUBO_B2_ATTRIBUTION.md``.
The gate judges plans; it processes no audio.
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

SOURCE_KINDS = frozenset({"own_recording", "authorized_voice", "own_tts", "authorized_tts"})
CLONE_MARKERS = frozenset({"clone", "voice_clone", "clone_voice", "cloned_voice"})
MIN_REFERENCE_RMS_DBFS = -45.0
MIN_REFERENCE_DURATION_S = 0.5


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_voice_unify_plan(plan: Any) -> dict[str, Any]:
    """Validate one voice-unify plan declaration."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "the unify plan must be an object")
    if plan.get("executed_here") is True:
        return fail("plan_claims_execution", "this gate judges plans; it runs no audio")
    segments = plan.get("segments")
    if not isinstance(segments, list) or len(segments) < 2:
        return fail("segments_missing", "at least two segments are declared")
    ids: set[str] = set()
    for seg in segments:
        if not isinstance(seg, dict) or not isinstance(seg.get("segment_id"), str):
            return fail("segment_id_missing", "every segment declares a segment_id")
        if seg["segment_id"] in ids:
            return fail("segment_duplicated", f"segment {seg['segment_id']} declared twice")
        ids.add(seg["segment_id"])
        kind = seg.get("source_kind")
        if kind in CLONE_MARKERS or seg.get("cloned") is True:
            return fail(
                "clone_route_refused",
                "voice cloning is never a route into the unify chain",
            )
        if kind not in SOURCE_KINDS:
            return fail(
                "source_kind_undeclared",
                f"segment {seg['segment_id']} source is own or authorized only",
            )
        if seg.get("artificial_degradation") and seg.get("labeled_artificial") is not True:
            return fail(
                "artificial_unlabeled",
                f"segment {seg['segment_id']} artificial degradation must be labeled",
            )
    reference = plan.get("reference_segment_id")
    if reference not in ids:
        return fail("reference_missing", "the reference segment is one of the declared segments")
    ref = next(s for s in segments if s["segment_id"] == reference)
    rms = ref.get("rms_dbfs")
    if not _is_number(rms) or rms < MIN_REFERENCE_RMS_DBFS:
        return fail(
            "reference_too_quiet",
            "the reference carries real signal, RMS at or above -45 dBFS",
        )
    dur = ref.get("duration_s")
    if not _is_number(dur) or dur < MIN_REFERENCE_DURATION_S:
        return fail("reference_too_short", "the reference runs at least half a second")
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_voice_unify_plan(params.get("plan"))
    report_path = out_dir / "voice_unify_plan_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_voice_unify_plan_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.voice_unify_plan_gate",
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
                "Voice unify plan gate: declared reference with "
                "real signal, own or authorized sources only, "
                "clone route refused, artificial degradation "
                "labeled as such."
            ),
        )
    )
    return ["qa.voice_unify_plan_gate"]


__all__ = [
    "CLONE_MARKERS",
    "MIN_REFERENCE_DURATION_S",
    "MIN_REFERENCE_RMS_DBFS",
    "SOURCE_KINDS",
    "check_voice_unify_plan",
    "register_voice_unify_plan_gate_capabilities_once",
]
