"""Second-level storyboard schema, fake layer.

Contract-only shape of a second-level storyboard: a declared
total duration and timed segments that each carry dialogue,
expression, gaze, and action fields. This module executes
nothing: ``executed_here`` is always false and no video is
generated here. Clean-room contract restating the storyboard
discipline measured in the upstream read-only checkout (see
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

REQUIRED_FIELDS = ("dialogue", "expression", "gaze", "action")


def compile_second_level_storyboard(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("storyboard plan must be an object")
    total = plan.get("total_duration_sec")
    if not isinstance(total, (int, float)) or isinstance(total, bool) or total <= 0:
        raise CapabilityError("declare the total clip duration in seconds")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        raise CapabilityError("the storyboard needs segments")
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            raise CapabilityError(f"segment {index} must be an object")
        for field in ("start_sec", "end_sec"):
            value = segment.get(field)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise CapabilityError(
                    f"segment {index} needs numeric {field}"
                )
        for field in REQUIRED_FIELDS:
            value = segment.get(field)
            if not isinstance(value, str) or not value.strip():
                raise CapabilityError(f"segment {index} must write its {field}")
    return {
        "contract": "second-level-storyboard-v1",
        "segment_count": len(segments),
        "total_duration_sec": float(total),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_second_level_storyboard(params.get("plan"))
    contract_path = out_dir / "second_level_storyboard_contract.json"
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


def register_second_level_storyboard_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.second_level_storyboard_schema",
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
                "second-level storyboard schema: contract-only "
                "shape of timed segments with dialogue, "
                "expression, gaze, and action fields; "
                "executed_here false."
            ),
        )
    )
    return ["video.second_level_storyboard_schema"]


__all__ = [
    "compile_second_level_storyboard",
    "register_second_level_storyboard_schema_capabilities_once",
]
