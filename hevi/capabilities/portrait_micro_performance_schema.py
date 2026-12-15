"""Portrait micro-performance schema, fake layer.

Contract-only shape of a single-image micro-performance plan:
a subject with its source and authorization state, prompt
discipline with no facial-shape terms, a frame-grid blink
timeline, head-turn geometry, and per-image anti-drift
negative categories. This module executes nothing:
``executed_here`` is always false and no video is generated
here. Clean-room contract restating the micro-performance
method measured in the upstream read-only checkout (see
``REALISTIC_PORTRAIT_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.portrait_micro_performance_gate import (
    BLINK_KINDS,
    NEGATIVE_CATEGORIES,
    SUBJECT_SOURCES,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_portrait_micro_performance(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("micro-performance plan must be an object")
    subject = plan.get("subject")
    if not isinstance(subject, dict) or subject.get("source") not in SUBJECT_SOURCES:
        raise CapabilityError("subject source must come from the fixed set")
    prompt = plan.get("prompt")
    if not isinstance(prompt, dict) or not isinstance(prompt.get("face_shape_terms"), list):
        raise CapabilityError("face shape terms are declared, even when empty")
    if prompt.get("face_shape_terms"):
        raise CapabilityError("facial-shape terms are banned; the face belongs to the image")
    timeline = plan.get("timeline")
    if not isinstance(timeline, dict) or timeline.get("fps") not in (24, 25, 30):
        raise CapabilityError("timeline fps is one of 24, 25, 30")
    blinks = timeline.get("blinks")
    if not isinstance(blinks, list) or len(blinks) < 2:
        raise CapabilityError("at least two blinks anchor the plan")
    for blink in blinks:
        if not isinstance(blink, dict) or blink.get("kind") not in BLINK_KINDS:
            raise CapabilityError("blink kind is short, shallow, or slow_close")
    negatives = plan.get("negative_terms")
    if not isinstance(negatives, dict):
        raise CapabilityError("anti-drift negatives are declared")
    categories = negatives.get("categories")
    if not isinstance(categories, list) or any(c not in NEGATIVE_CATEGORIES for c in categories):
        raise CapabilityError("negative categories come from the fixed set")
    return {
        "contract": "portrait-micro-performance-v1",
        "subject_source": subject.get("source"),
        "fps": timeline.get("fps"),
        "blink_count": len(blinks),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_portrait_micro_performance(params.get("plan"))
    contract_path = out_dir / "portrait_micro_performance_contract.json"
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


def register_portrait_micro_performance_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.portrait_micro_performance_schema",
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
                "portrait micro-performance schema: contract-only shape "
                "of a single-image animation plan, no facial-shape "
                "terms, frame-grid blinks, trimmed anti-drift "
                "categories; executed_here false."
            ),
        )
    )
    return ["video.portrait_micro_performance_schema"]


__all__ = [
    "compile_portrait_micro_performance",
    "register_portrait_micro_performance_schema_capabilities_once",
]
