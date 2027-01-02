"""Gaze and small-detail coverage schema, fake layer.

Contract-only shape of a gaze/detail plan: per-segment gaze
target, away timing, and small details from closed
vocabularies. This module executes nothing: ``executed_here``
is always false and no video is generated here. Clean-room
contract restating the liveliness-detail discipline measured
in the upstream read-only checkout (see
``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_gaze_detail_coverage(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("gaze plan must be an object")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        raise CapabilityError("the plan needs segments")
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            raise CapabilityError(f"segment {index} must be an object")
        gaze = segment.get("gaze_target")
        if not isinstance(gaze, str) or not gaze.strip():
            raise CapabilityError(f"segment {index} must name a gaze_target")
        details = segment.get("small_details")
        if not isinstance(details, list) or not details:
            raise CapabilityError(
                f"segment {index} carries at least one small detail"
            )
    return {
        "contract": "gaze-detail-coverage-v1",
        "segment_count": len(segments),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_gaze_detail_coverage(params.get("plan"))
    contract_path = out_dir / "gaze_detail_coverage_contract.json"
    contract_path.write_text(
        json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(contract_path),
        qa={
            "report_json": str(contract_path),
            "contract": contract["contract"],
            "executed_here": False,
        },
    )


def register_gaze_detail_coverage_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.gaze_detail_coverage_schema",
            kind="video",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"plan": {"type": "object"}},
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "gaze and small-detail coverage schema: "
                "contract-only shape of per-segment gaze and "
                "small details; executed_here false."
            ),
        )
    )
    return ["video.gaze_detail_coverage_schema"]


__all__ = [
    "compile_gaze_detail_coverage",
    "register_gaze_detail_coverage_schema_capabilities_once",
]
