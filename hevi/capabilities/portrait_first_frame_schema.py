"""Portrait first-frame schema, fake layer.

Contract-only shape of a first-frame inspection record: the
subject and its authorization state, frame dimensions, the
faces found, interface-chrome and watermark declarations,
nose direction, and the inventoried real elements with keep
decisions. This module executes nothing: ``executed_here``
is always false and no pixels are read here. Clean-room
contract restating the first-frame inspection method
measured in the upstream read-only checkout (see
``REALISTIC_PORTRAIT_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.portrait_first_frame_gate import (
    ELEMENT_KINDS,
    NOSE_DIRECTIONS,
    SUBJECT_SOURCES,
    WATERMARK_KINDS,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_portrait_first_frame(record: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(record, dict):
        raise CapabilityError("inspection record must be an object")
    subject = record.get("subject")
    if not isinstance(subject, dict) or subject.get("source") not in SUBJECT_SOURCES:
        raise CapabilityError("subject source must come from the fixed set")
    frame = record.get("frame")
    if not isinstance(frame, dict):
        raise CapabilityError("frame dimensions are recorded")
    if not isinstance(frame.get("width_px"), int) or not isinstance(frame.get("height_px"), int):
        raise CapabilityError("frame width and height are pixel counts")
    faces = record.get("faces")
    if not isinstance(faces, list) or not faces:
        raise CapabilityError("every face found in the frame is listed")
    watermark = record.get("watermark")
    if not isinstance(watermark, dict) or watermark.get("kind") not in WATERMARK_KINDS:
        raise CapabilityError("watermark kind comes from the fixed set")
    if record.get("nose_direction") not in NOSE_DIRECTIONS:
        raise CapabilityError("nose direction is left, right, or front")
    elements = record.get("elements")
    if not isinstance(elements, list) or not elements:
        raise CapabilityError("real elements in the frame are inventoried")
    for element in elements:
        if not isinstance(element, dict) or element.get("kind") not in ELEMENT_KINDS:
            raise CapabilityError("element kind comes from the fixed set")
    return {
        "contract": "portrait-first-frame-v1",
        "subject_source": subject.get("source"),
        "face_count": len(faces),
        "element_count": len(elements),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_portrait_first_frame(params.get("plan"))
    contract_path = out_dir / "portrait_first_frame_contract.json"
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


def register_portrait_first_frame_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.portrait_first_frame_schema",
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
                "portrait first-frame schema: contract-only shape of "
                "an inspection record, faces, watermark declaration, "
                "nose direction, inventoried elements; executed_here "
                "false."
            ),
        )
    )
    return ["video.portrait_first_frame_schema"]


__all__ = [
    "compile_portrait_first_frame",
    "register_portrait_first_frame_schema_capabilities_once",
]
