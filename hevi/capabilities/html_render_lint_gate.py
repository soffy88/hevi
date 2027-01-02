"""HTML render lint gate.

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


FORBIDDEN_PROPS = frozenset({"left", "top", "width", "height", "margin", "padding"})
LAYER_LIMIT = 40


def check_html_render_lint(claim):
    issues = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials never enter the record")
    if claim.get("lint_run") is not True:
        return fail("lint", "lint must run before export")
    if claim.get("lint_errors") != 0:
        return fail("lint_errors", "lint errors must be zero before export")
    vids = claim.get("video_ids")
    if not isinstance(vids, list):
        return fail("video_ids", "video element ids must be listed")
    if any(not isinstance(v, str) or not v.strip() for v in vids):
        return fail("video_id_blank", "every video element needs a non-empty id")
    if len(set(vids)) != len(vids):
        return fail(
            "video_id_dup", "video element ids must be unique; duplicates stall offline export"
        )
    if claim.get("animation_properties") is not None:
        props = claim.get("animation_properties")
        if not isinstance(props, list) or set(props) & FORBIDDEN_PROPS:
            return fail("layout_animation", "animate transform only; left/top trigger layout")
    layers = claim.get("blur_gradient_layers")
    if not _num(layers) or layers < 0:
        return fail("layers", "blur/gradient layer count must be declared")
    if layers >= LAYER_LIMIT and claim.get("static_background_prerendered") is not True:
        return fail(
            "layer_budget",
            f"at {LAYER_LIMIT} layers prerender static glow to one image (uncalibrated)",
        )
    if (
        claim.get("pixel_distortion") is True
        and claim.get("distortion_container_fixed_px") is not True
    ):
        return fail("distortion", "pixel distortion containers need fixed pixel size")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "videos_checked": len(vids),
        "thresholds_uncalibrated": True,
        "executed_here": False,
    }


def _render(params, out_dir, *, duration, aspect, seed):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_html_render_lint(params.get("claim"))
    p = out_dir / "html_render_lint_gate_report.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "verdict": report["verdict"]},
    )


def register_html_render_lint_gate_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.html_render_lint_gate",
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
            description="HTML render lint gate: unique video ids, transform-only animation, layer budget, fixed pixel distortion containers, lint before export.",
        )
    )
    return ["qa.html_render_lint_gate"]


__all__ = [
    "FORBIDDEN_PROPS",
    "LAYER_LIMIT",
    "check_html_render_lint",
    "register_html_render_lint_gate_capabilities_once",
]
