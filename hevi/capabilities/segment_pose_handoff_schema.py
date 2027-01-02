"""Segment pose handoff schema, fake layer.

Contract-only shape of segment pose handoffs: each segment
declares structured start and end poses. This module
executes nothing: ``executed_here`` is always false and no
video is generated here. Clean-room contract restating the
segment-joining discipline measured in the upstream
read-only checkout (see ``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``).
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

POSE_FIELDS = ("body_facing", "left_hand", "right_hand", "gaze_target")


def compile_segment_pose_handoff(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("pose handoff plan must be an object")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        raise CapabilityError("the plan needs segments")
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            raise CapabilityError(f"segment {index} must be an object")
        for pose_field in ("start_pose", "end_pose"):
            pose = segment.get(pose_field)
            if not isinstance(pose, dict):
                raise CapabilityError(
                    f"segment {index} must declare {pose_field}"
                )
            for name in POSE_FIELDS:
                value = pose.get(name)
                if not isinstance(value, str) or not value.strip():
                    raise CapabilityError(
                        f"segment {index} {pose_field} must name {name}"
                    )
            props = pose.get("props", [])
            if not isinstance(props, list):
                raise CapabilityError(
                    f"segment {index} {pose_field} props must be a list"
                )
    return {
        "contract": "segment-pose-handoff-v1",
        "segment_count": len(segments),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_segment_pose_handoff(params.get("plan"))
    contract_path = out_dir / "segment_pose_handoff_contract.json"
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


def register_segment_pose_handoff_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.segment_pose_handoff_schema",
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
                "segment pose handoff schema: contract-only "
                "shape of structured start and end poses per "
                "segment; executed_here false."
            ),
        )
    )
    return ["video.segment_pose_handoff_schema"]


__all__ = [
    "compile_segment_pose_handoff",
    "register_segment_pose_handoff_schema_capabilities_once",
]
