"""Word-anchor retime gate.

Clean-room method only; see ``CASH_ONETAKE_ATTRIBUTION.md``.
The gate judges a record; it executes nothing. Thresholds are
uncalibrated until measured on real hevi productions.
"""

from __future__ import annotations

import json
from pathlib import Path

from hevi.capabilities.registry import Capability, CapabilityResult, compute_sha256, register

_Registered = False
_SECRET_KEYS = frozenset(
    {"api_key", "apikey", "secret", "token", "password", "cookie", "authorization"}
)


def _issue(code, detail):
    return {"code": code, "detail": detail}


def _contains_secret(value):
    if isinstance(value, dict):
        return any(str(k).lower() in _SECRET_KEYS or _contains_secret(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_contains_secret(v) for v in value)
    return False


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _fail_factory(issues):
    def fail(code, detail):
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    return fail


ANCHOR_SOURCES = frozenset({"faster_whisper_word_timestamps", "whisperx_word_timestamps"})
ALIGNMENTS = frozenset({"sequence_matcher", "edit_distance"})
SPEED_MIN = 0.85
SPEED_MAX = 1.18
MAX_DRIFT_MS = 80


def check_word_anchor_retime(claim):
    issues = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials never enter the record")
    if claim.get("voice_clone_route") is not False:
        return fail("clone_route", "voice clone routes are never connected")
    if claim.get("audio_untouched") is not True:
        return fail("audio_moved", "original voice track must stay untouched; move picture only")
    if claim.get("audio_offset_ms") != 0:
        return fail("audio_offset", "original audio total offset must be zero")
    if claim.get("anchor_source") not in ANCHOR_SOURCES:
        return fail("anchor_source", "word anchors must come from ASR word timestamps")
    if claim.get("alignment") not in ALIGNMENTS:
        return fail("alignment", "dual-track alignment method must be declared")
    if claim.get("target_fps") != 30:
        return fail("fps", "resample target must be 30fps")
    segs = claim.get("segments")
    if not isinstance(segs, list) or not segs:
        return fail("segments_missing", "retime segments are required")
    prev = -1.0
    for i, s in enumerate(segs):
        if not isinstance(s, dict):
            return fail("segment_not_object", f"segment {i} must be an object")
        a, b, sp = s.get("start_s"), s.get("end_s"), s.get("speed")
        if not all(_num(x) for x in (a, b, sp)):
            return fail("segment_numbers", f"segment {i} needs numeric start/end/speed")
        if a < prev or b <= a:
            return fail("segment_order", f"segment {i} must be ordered and positive")
        if sp < SPEED_MIN or sp > SPEED_MAX:
            return fail(
                "speed_out_of_range",
                f"segment {i} speed outside micro-retime bounds (uncalibrated)",
            )
        prev = b
    drift = claim.get("max_anchor_drift_ms")
    if not _num(drift) or drift < 0 or drift > MAX_DRIFT_MS:
        return fail("drift", f"max anchor drift must be within {MAX_DRIFT_MS}ms (uncalibrated)")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "segments_checked": len(segs),
        "thresholds_uncalibrated": True,
        "executed_here": False,
    }


def _render(params, out_dir, *, duration, aspect, seed):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_word_anchor_retime(params.get("claim"))
    p = out_dir / "word_anchor_retime_gate_report.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "verdict": report["verdict"]},
    )


def register_word_anchor_retime_gate_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.word_anchor_retime_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"claim": {"type": "object"}},
                "required": ["claim"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description="Word-anchor retime gate: move picture not voice, dual-track word anchors, segment micro-speed within bounds, 30fps resample, original audio zero offset.",
        )
    )
    return ["qa.word_anchor_retime_gate"]


__all__ = [
    "ALIGNMENTS",
    "ANCHOR_SOURCES",
    "MAX_DRIFT_MS",
    "SPEED_MAX",
    "SPEED_MIN",
    "check_word_anchor_retime",
    "register_word_anchor_retime_gate_capabilities_once",
]
