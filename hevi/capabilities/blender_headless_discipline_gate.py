"""Blender headless discipline gate.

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


DEVICES = frozenset({"OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"})
RENDER_MODES = frozenset({"background_sequence", "background_still"})


def check_blender_headless_discipline(claim):
    issues = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials never enter the record")
    if claim.get("gpu_device_explicit") is not True:
        return fail(
            "gpu_lock",
            "headless script must explicitly enable the GPU device; silent CPU fallback is refused",
        )
    if claim.get("compute_device_type") not in DEVICES:
        return fail("device", "compute device type must be declared")
    ver = claim.get("blender_version")
    if not isinstance(ver, str) or not ver.strip():
        return fail("version", "local Blender version must be read before writing API code")
    major = ver.split(".")[0]
    if claim.get("api_major") != major:
        return fail("api_major", "code must target the installed Blender major API")
    if claim.get("render_mode") not in RENDER_MODES:
        return fail(
            "render_mode",
            "full animation renders run as background sequence renders, not inside MCP calls",
        )
    if claim.get("hero_frame_checked") is not True:
        return fail("hero_frame", "one hero frame must be checked before the full sequence")
    if claim.get("rotating_prop") is True and claim.get("prop_two_sided") is not True:
        return fail("two_sided", "rotating props must be modelled and lit on both sides")
    if claim.get("frame_bounds_checked") is not True:
        return fail("bounds", "first/mid/last frame bounds must be checked")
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
    report = check_blender_headless_discipline(params.get("claim"))
    p = out_dir / "blender_headless_discipline_gate_report.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "verdict": report["verdict"]},
    )


def register_blender_headless_discipline_gate_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.blender_headless_discipline_gate",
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
            description="Blender headless discipline gate: explicit GPU device lock, version-first API, background sequence render, two-sided rotating props.",
        )
    )
    return ["qa.blender_headless_discipline_gate"]


__all__ = [
    "DEVICES",
    "RENDER_MODES",
    "check_blender_headless_discipline",
    "register_blender_headless_discipline_gate_capabilities_once",
]
