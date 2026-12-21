"""Teach-quiz evaluation schema (``video.teach_quiz_eval_schema``).

Fake-level contract for one teach-quiz evaluation record: concept and
question_count. The contract certifies shape only; it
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


def compile_teach_quiz_eval(record: Any) -> dict[str, Any]:
    """Compile one teach-quiz evaluation contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("teach-quiz evaluation record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract builds nothing")
    concept = record.get("concept")
    if not isinstance(concept, str) or not concept:
        raise CapabilityError("concept must be a non-empty string")
    question_count = record.get("question_count")
    if question_count is None:
        raise CapabilityError("question_count must be declared")
    return {
        "contract": "teach-quiz-eval-v1",
        "concept": concept,
        "question_count": question_count,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_teach_quiz_eval(params.get("record"))
    contract_path = out_dir / "teach_quiz_eval_contract.json"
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


def register_teach_quiz_eval_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.teach_quiz_eval_schema",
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
                "Teach-quiz evaluation schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.teach_quiz_eval_schema"]


__all__ = [
    "compile_teach_quiz_eval",
    "register_teach_quiz_eval_schema_capabilities_once",
]
