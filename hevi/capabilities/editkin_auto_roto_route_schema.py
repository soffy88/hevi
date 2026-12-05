"""Editkin auto-roto route schema (``video.editkin_auto_roto_route_schema``).

Fake-level contract for one closed-world auto-roto
routing request: a mode (product, research, or debug),
a requested engine (native, ONNX assist, or SAM2.1
video memory), a three-engine registry pinning each
engine's license class, product eligibility, and
artifact isolation, and the engine's configured flag.
No entry may declare a weights path or a weights URL:
weights are not in the repo. The contract certifies the
shape of the request only: it does not resolve a route
and it loads no model. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the routing method found in
the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.editkin_auto_roto_route_gate import (
    ENGINES,
    MODES,
    PINNED,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_editkin_auto_roto_route(request: Any) -> dict[str, Any]:
    """Compile one auto-roto routing request contract.

    ``request`` carries ``mode`` (product, research, or
    debug), ``requested_engine`` (native, onnx_assist,
    or sam21_video_memory), and ``registry`` (exactly
    the three engines, each with the pinned license
    class, product eligibility, and artifact isolation,
    and no weights path or URL). Raises
    :class:`CapabilityError` on any shape violation. The
    returned contract records that nothing was executed
    here.
    """
    if not isinstance(request, dict):
        raise CapabilityError("editkin auto-roto request must be an object")
    if request.get("executed_here") is True:
        raise CapabilityError("request claims are refused here; this contract builds nothing")
    if request.get("mode") not in MODES:
        raise CapabilityError("mode must be product, research, or debug")
    if request.get("requested_engine") not in ENGINES:
        raise CapabilityError("requested_engine must be native, onnx_assist, or sam21_video_memory")
    registry = request.get("registry")
    if not isinstance(registry, list):
        raise CapabilityError("registry must be a list")
    by_engine = {e.get("engine"): e for e in registry if isinstance(e, dict)}
    if set(by_engine) != ENGINES:
        raise CapabilityError("registry must list exactly the three engines")
    for engine, entry in by_engine.items():
        if entry.get("weights_path") or entry.get("weights_url"):
            raise CapabilityError("weights are not in the repo; a weights path is refused")
        pin = PINNED[engine]
        if (
            entry.get("license_class") != pin["license_class"]
            or entry.get("product_eligibility") != pin["product_eligibility"]
            or entry.get("artifact_isolation") != pin["artifact_isolation"]
        ):
            raise CapabilityError(f"registry entry for {engine} disagrees with its pin")
    return {
        "contract": "editkin-auto-roto-route",
        "mode": request["mode"],
        "requested_engine": request["requested_engine"],
        "engines": sorted(ENGINES),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_editkin_auto_roto_route(params.get("request"))
    contract_path = out_dir / "editkin_auto_roto_route_contract.json"
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(contract_path),
        qa={
            "report_json": str(contract_path),
            "contract": contract["contract"],
            "executed_here": False,
        },
    )


def register_editkin_auto_roto_route_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.editkin_auto_roto_route_schema",
            kind="video",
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
            layer="obase",
            description=(
                "editkin auto-roto route schema: contract-only "
                "shape of a closed-world routing request with a "
                "three-engine pinned registry and no weights "
                "paths; executed_here false."
            ),
        )
    )
    return ["video.editkin_auto_roto_route_schema"]


__all__ = [
    "compile_editkin_auto_roto_route",
    "register_editkin_auto_roto_route_schema_capabilities_once",
]
