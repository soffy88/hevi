"""Camera rig layer gate.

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


LAYER_ORDER = ["plate", "mid_type_3d", "transparent_foreground"]
MOVES = frozenset({"locked", "push_in", "pan", "orbit"})


def check_camera_rig_layer(claim):
    issues = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials never enter the record")
    layers = claim.get("layers")
    if layers != LAYER_ORDER:
        return fail(
            "layer_order", "layers must be plate, mid type/3D, transparent foreground in order"
        )
    if claim.get("shared_camera_rig") is not True:
        return fail("rig", "all layers must share one camera rig")
    if claim.get("same_source_plate") is not True:
        return fail("plate", "plate and foreground must come from the same source take")
    if claim.get("foreground_transparent") is not True:
        return fail("foreground", "foreground person layer must be transparent")
    if claim.get("mid_layer_behind_shoulder") is not True:
        return fail("mid_layer", "mid type/3D must pass behind the shoulder")
    move = claim.get("camera_move")
    if move not in MOVES:
        return fail("move", "camera move must be declared")
    if move != "locked" and claim.get("rig_sync_checked") is not True:
        return fail("sync", "moving rig needs a layer sync check")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "layers_checked": 3,
        "thresholds_uncalibrated": True,
        "executed_here": False,
    }


def _render(params, out_dir, *, duration, aspect, seed):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_camera_rig_layer(params.get("claim"))
    p = out_dir / "camera_rig_layer_gate_report.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "verdict": report["verdict"]},
    )


def register_camera_rig_layer_gate_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.camera_rig_layer_gate",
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
            description="Camera rig layer gate: same-source plate, behind-shoulder type and transparent 3D mid layer, transparent foreground, one shared rig.",
        )
    )
    return ["qa.camera_rig_layer_gate"]


__all__ = [
    "LAYER_ORDER",
    "MOVES",
    "check_camera_rig_layer",
    "register_camera_rig_layer_gate_capabilities_once",
]
