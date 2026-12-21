"""Critic feedback schema (``video.critic_feedback_schema``).

Fake-level contract for one critic feedback record: scene_id and
status. The contract certifies shape only; it
criticises, revises, and quizzes nothing. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement; see ``CODE2VIDEO_ATTRIBUTION.md``.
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


def compile_critic_feedback(record: Any) -> dict[str, Any]:
    """Compile one critic feedback contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("critic feedback record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    scene_id = record.get("scene_id")
    if not isinstance(scene_id, str) or not scene_id:
        raise CapabilityError("scene_id must be a non-empty string")
    status = record.get("status")
    if status is None:
        raise CapabilityError("status must be declared")
    return {
        "contract": "critic-feedback-v1",
        "scene_id": scene_id,
        "status": status,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_critic_feedback(params.get("record"))
    contract_path = out_dir / "critic_feedback_contract.json"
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


def register_critic_feedback_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.critic_feedback_schema",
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
            description=(
                "Critic feedback schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.critic_feedback_schema"]


__all__ = [
    "compile_critic_feedback",
    "register_critic_feedback_schema_capabilities_once",
]
