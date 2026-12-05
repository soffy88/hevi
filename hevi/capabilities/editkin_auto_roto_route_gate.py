"""Editkin auto-roto closed-world routing gate
(``qa.editkin_auto_roto_route_gate``).

Three engines are tiered in a pinned registry: the
self-authored native engine, an ONNX assist engine, and
a SAM2.1 video-memory engine. Each registry entry pins
a license class, a product eligibility, and resource
caps. Only the native engine may enter product; the
ONNX and SAM2.1 engines are isolated comparison
harnesses (research or debug mode only, configured
explicitly) and are never product dependencies. Weights
are not in the repo: any entry declaring a weights path
or a download location is refused outright.

Clean-room restatement of the routing method measured
in the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``). This gate resolves a route
from a declared registry and request only; it loads no
model, downloads nothing, and runs no segmentation.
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

# The three engines, by tier.
ENGINE_NATIVE = "native"
ENGINE_ONNX = "onnx_assist"
ENGINE_SAM21 = "sam21_video_memory"
ENGINES: frozenset[str] = frozenset({ENGINE_NATIVE, ENGINE_ONNX, ENGINE_SAM21})

# License classes, as pinned in the upstream registry.
LICENSE_NATIVE = "editkin-owned"
LICENSE_ONNX = "unattested-external-model-and-runtime"
LICENSE_SAM21 = "permissive-model-partial-runtime-attestation"

# Product eligibility: only the native tier is eligible.
ELIGIBLE = "eligible"
FORBIDDEN = "forbidden"

# Artifact isolation: research engines are debug-only.
ISOLATION_PRODUCT = "compiled-product"
ISOLATION_RESEARCH = "debug-research-only"

# Route modes.
MODE_PRODUCT = "product"
MODE_RESEARCH = "research"
MODE_DEBUG = "debug"
MODES: frozenset[str] = frozenset({MODE_PRODUCT, MODE_RESEARCH, MODE_DEBUG})

# hevi-chosen resource ceiling for the native product
# tier: 30 seconds at 30 fps, 1080p RGB24 frames plus
# an 8-bit alpha plane per frame. Research tiers carry
# no product ceiling (null caps) because they never
# enter product.
HEVI_NATIVE_CAPS: dict[str, int] = {
    "max_duration_seconds": 30,
    "max_frames": 900,
    "max_rgb_bytes": 5598720000,
    "max_alpha_bytes": 1866240000,
}

# The pinned license class, eligibility, and isolation
# for each engine. A registry that disagrees is refused.
PINNED: dict[str, dict[str, str]] = {
    ENGINE_NATIVE: {
        "license_class": LICENSE_NATIVE,
        "product_eligibility": ELIGIBLE,
        "artifact_isolation": ISOLATION_PRODUCT,
    },
    ENGINE_ONNX: {
        "license_class": LICENSE_ONNX,
        "product_eligibility": FORBIDDEN,
        "artifact_isolation": ISOLATION_RESEARCH,
    },
    ENGINE_SAM21: {
        "license_class": LICENSE_SAM21,
        "product_eligibility": FORBIDDEN,
        "artifact_isolation": ISOLATION_RESEARCH,
    },
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _receipt(
    request: dict[str, Any],
    status: str,
    reason: str,
    selected: str | None,
) -> dict[str, Any]:
    return {
        "schema": "hevi.editkin.auto-roto-route-receipt/v1",
        "policy_version": "v1",
        "mode": request.get("mode"),
        "requested_engine": request.get("requested_engine"),
        "selected_engine": selected,
        "status": status,
        "reason_code": reason,
    }


def resolve_editkin_auto_roto_route(request: Any) -> dict[str, Any]:
    """Resolve one closed-world auto-roto route.

    Returns a receipt with ``status`` selected or
    rejected and a ``reason_code``. Product mode admits
    only the native engine; research/debug modes admit
    the ONNX/SAM2.1 harnesses only when explicitly
    configured; any weights path in the registry, any
    unknown engine, any unconfigured engine, and any
    native product request over the resource ceiling are
    rejected.
    """
    if not isinstance(request, dict):
        return _receipt({}, "rejected", "request_not_object", None)
    mode = request.get("mode")
    if mode not in MODES:
        return _receipt(request, "rejected", "mode_unknown", None)
    engine = request.get("requested_engine")
    if engine not in ENGINES:
        return _receipt(request, "rejected", "unknown-engine", None)
    registry = request.get("registry")
    if not isinstance(registry, list):
        return _receipt(request, "rejected", "registry_missing", None)
    by_engine = {e.get("engine"): e for e in registry if isinstance(e, dict)}
    if set(by_engine) != ENGINES:
        return _receipt(request, "rejected", "registry_incomplete", None)
    for entry in by_engine.values():
        if entry.get("weights_path") or entry.get("weights_url"):
            return _receipt(request, "rejected", "weights-not-in-repo", None)
    entry = by_engine[engine]
    for pinned_engine, pinned_entry in by_engine.items():
        pin = PINNED[pinned_engine]
        if (
            pinned_entry.get("license_class") != pin["license_class"]
            or pinned_entry.get("product_eligibility") != pin["product_eligibility"]
            or pinned_entry.get("artifact_isolation") != pin["artifact_isolation"]
        ):
            return _receipt(request, "rejected", "registry_pin_mismatch", None)
    if mode == MODE_PRODUCT and entry.get("product_eligibility") != ELIGIBLE:
        return _receipt(
            request,
            "rejected",
            "product-policy-self-authored-engine-only",
            None,
        )
    configured = request.get("configured")
    if not isinstance(configured, dict) or configured.get(engine) is not True:
        return _receipt(request, "rejected", "requested-engine-not-configured", None)
    if mode == MODE_PRODUCT and engine == ENGINE_NATIVE:
        ceiling = entry.get("resource_ceiling")
        if not isinstance(ceiling, dict):
            return _receipt(request, "rejected", "resource_ceiling_missing", None)
        for key, cap in HEVI_NATIVE_CAPS.items():
            value = ceiling.get(key)
            if not _is_int(value) or value <= 0 or value > cap:
                return _receipt(request, "rejected", "resource_ceiling_exceeded", None)
        usage = request.get("usage")
        if isinstance(usage, dict):
            usage_map = {
                "duration_seconds": "max_duration_seconds",
                "frames": "max_frames",
                "rgb_bytes": "max_rgb_bytes",
                "alpha_bytes": "max_alpha_bytes",
            }
            for used_key, cap_key in usage_map.items():
                used = usage.get(used_key)
                if used is not None:
                    if not _is_int(used) or used < 0:
                        return _receipt(request, "rejected", "usage_invalid", None)
                    if used > ceiling.get(cap_key, 0):
                        return _receipt(
                            request,
                            "rejected",
                            "resource_ceiling_exceeded",
                            None,
                        )
        return _receipt(request, "selected", "selected-self-authored-default", engine)
    if engine == ENGINE_NATIVE:
        return _receipt(request, "selected", "selected-self-authored-default", engine)
    return _receipt(request, "selected", f"selected-explicit-{mode}-route", engine)


def check_editkin_auto_roto_route(request: Any) -> dict[str, Any]:
    """Validate an auto-roto routing request.

    Verdicts are ``pass`` / ``fail`` only. The request
    fails when the route receipt is rejected: unknown
    engine, incomplete or mis-pinned registry, weights
    declared in the repo, a research engine requested in
    product mode, an unconfigured engine, or a native
    product request over the resource ceiling.
    """
    receipt = resolve_editkin_auto_roto_route(request)
    if receipt["status"] != "selected":
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [
                {
                    "code": receipt["reason_code"],
                    "detail": f"auto-roto route rejected: {receipt['reason_code']}",
                }
            ],
            "receipt": receipt,
            "executed_here": False,
        }
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "receipt": receipt,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_editkin_auto_roto_route(params.get("request"))
    report_path = out_dir / "editkin_auto_roto_route_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_editkin_auto_roto_route_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.editkin_auto_roto_route_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "request": {"type": "object"},
                },
                "required": ["request"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "editkin auto-roto route gate: three engines "
                "tiered in a pinned registry (native eligible, "
                "ONNX and SAM2.1 research-only), product mode "
                "admits only the native engine, weights never "
                "in the repo, native product requests capped."
            ),
        )
    )
    return ["qa.editkin_auto_roto_route_gate"]


__all__ = [
    "ELIGIBLE",
    "ENGINES",
    "ENGINE_NATIVE",
    "ENGINE_ONNX",
    "ENGINE_SAM21",
    "FORBIDDEN",
    "HEVI_NATIVE_CAPS",
    "MODE_DEBUG",
    "MODE_PRODUCT",
    "MODE_RESEARCH",
    "PINNED",
    "check_editkin_auto_roto_route",
    "register_editkin_auto_roto_route_gate_capabilities_once",
    "resolve_editkin_auto_roto_route",
]
