"""Cutpoint score QC gate.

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


CUT_TOLERANCE_S = 0.08
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.0
MIN_HEADROOM_DB = 6.0


def check_cutpoint_score_qc(claim):
    issues = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials never enter the record")
    cuts = claim.get("hard_cuts_s")
    fx = claim.get("transition_fx_s")
    if not isinstance(cuts, list) or not isinstance(fx, list):
        return fail("cuts", "hard cuts and transition effect times must be listed")
    if not all(_num(x) for x in cuts + fx):
        return fail("cut_numbers", "cut and effect times must be numeric")
    for t in fx:
        if not any(abs(t - c) <= CUT_TOLERANCE_S for c in cuts):
            return fail(
                "fx_off_cut", f"transition effect at {t}s is not on a hard cut (uncalibrated)"
            )
    lufs = claim.get("integrated_lufs")
    if not _num(lufs) or abs(lufs - TARGET_LUFS) > LUFS_TOLERANCE:
        return fail("lufs", f"integrated loudness must be near {TARGET_LUFS} LUFS (uncalibrated)")
    head = claim.get("voice_band_headroom_db")
    if not _num(head) or head < MIN_HEADROOM_DB:
        return fail(
            "headroom", f"voice band headroom must be at least {MIN_HEADROOM_DB}dB (uncalibrated)"
        )
    if claim.get("ducking_pumping") is not False:
        return fail("pumping", "ducking pumping must be absent")
    if claim.get("qc_report_kept") is not True:
        return fail("report", "loudness/spectrum QC report must be kept with the master")
    if claim.get("score_original") is not True:
        return fail("score", "score must be original or licensed; unlicensed tracks are refused")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "cuts_checked": len(cuts),
        "thresholds_uncalibrated": True,
        "executed_here": False,
    }


def _render(params, out_dir, *, duration, aspect, seed):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_cutpoint_score_qc(params.get("claim"))
    p = out_dir / "cutpoint_score_qc_gate_report.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "verdict": report["verdict"]},
    )


def register_cutpoint_score_qc_gate_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.cutpoint_score_qc_gate",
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
            description="Cutpoint score QC gate: transition effects on hard cuts, voice band headroom, integrated loudness target, no ducking pumping, QC report kept.",
        )
    )
    return ["qa.cutpoint_score_qc_gate"]


__all__ = [
    "CUT_TOLERANCE_S",
    "LUFS_TOLERANCE",
    "MIN_HEADROOM_DB",
    "TARGET_LUFS",
    "check_cutpoint_score_qc",
    "register_cutpoint_score_qc_gate_capabilities_once",
]
