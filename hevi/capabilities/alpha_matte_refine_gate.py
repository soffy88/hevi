"""Alpha matte refine gate.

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


METHODS = frozenset({"guided_filter", "guided_filter_plus_distance"})
OUTPUTS = frozenset({"transparent_webm", "prores_4444", "png_sequence"})
MAX_FRINGE_PX = 2


def check_alpha_matte_refine(claim):
    issues = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials never enter the record")
    if claim.get("method") not in METHODS:
        return fail("method", "matte refinement method must be declared")
    r, eps = claim.get("guided_radius"), claim.get("guided_eps")
    if not _num(r) or r < 1 or r > 16:
        return fail("radius", "guided filter radius out of range (uncalibrated)")
    if not _num(eps) or eps <= 0 or eps > 0.01:
        return fail("eps", "guided filter eps out of range (uncalibrated)")
    if claim.get("foreground_decontamination") is not True:
        return fail("decontamination", "hairline foreground colour decontamination is required")
    if claim.get("same_source_plate") is not True:
        return fail("plate", "transparent foreground must composite over its same-source plate")
    if claim.get("output_format") not in OUTPUTS:
        return fail("output", "transparent output format must be declared")
    if claim.get("hairline_closeup_checked") is not True:
        return fail("closeup", "a hairline close-up frame check is required before full render")
    fringe = claim.get("max_fringe_px")
    if not _num(fringe) or fringe < 0 or fringe > MAX_FRINGE_PX:
        return fail("fringe", f"dark fringe must be within {MAX_FRINGE_PX}px (uncalibrated)")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "thresholds_uncalibrated": True,
        "executed_here": False,
    }


def _render(params, out_dir, *, duration, aspect, seed):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_alpha_matte_refine(params.get("claim"))
    p = out_dir / "alpha_matte_refine_gate_report.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "verdict": report["verdict"]},
    )


def register_alpha_matte_refine_gate_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.alpha_matte_refine_gate",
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
            description="Alpha matte refine gate: guided-filter mask tightening, foreground decontamination, same-source plate, transparent output, hairline close-up check.",
        )
    )
    return ["qa.alpha_matte_refine_gate"]


__all__ = [
    "MAX_FRINGE_PX",
    "METHODS",
    "OUTPUTS",
    "check_alpha_matte_refine",
    "register_alpha_matte_refine_gate_capabilities_once",
]
