"""Blender headless discipline gate schema. Fake-level contract only; executed_here false."""

from __future__ import annotations

import json
from pathlib import Path

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import Capability, CapabilityResult, compute_sha256, register

_Registered = False


def compile_blender_headless_discipline_schema(record):
    if not isinstance(record, dict):
        raise CapabilityError("record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract executes nothing")
    if record.get("voice_clone_route") is True:
        raise CapabilityError("voice clone routes are never connected")
    if record.get("paid_generation_route") is True:
        raise CapabilityError("paid generation routes are a separate owner decision")
    return {
        "contract": "blender-headless-discipline-schema-v1",
        "executed_here": False,
        "output_file": None,
    }


def _render(params, out_dir, *, duration, aspect, seed):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_blender_headless_discipline_schema(params.get("record"))
    p = out_dir / "blender_headless_discipline_schema_contract.json"
    p.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(p),
        qa={"report_json": str(p), "contract": contract["contract"], "executed_here": False},
    )


def register_blender_headless_discipline_schema_capabilities_once():
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.blender_headless_discipline_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"record": {"type": "object"}},
                "required": ["record"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description="Blender headless discipline gate schema: contract-only shape; executed_here false.",
        )
    )
    return ["video.blender_headless_discipline_schema"]


__all__ = [
    "compile_blender_headless_discipline_schema",
    "register_blender_headless_discipline_schema_capabilities_once",
]
