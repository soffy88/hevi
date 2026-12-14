"""Story fact table schema, fake layer.

Contract-only shape of a fact-first writing payload: a fact
table with documented, contested, or dramatized grades, an
ordered timeline pointing at table facts, the script with
its target length, and the own-draft set used for the
duplicate check. No outside corpus is consulted or carried.
This module executes nothing: ``executed_here`` is always
false and no script is written here. Clean-room contract
restating the fact-first method measured in the upstream
read-only checkout (see ``STORY_STUDIO_ATTRIBUTION.md``);
no upstream code, text, corpus, or reference image is
carried.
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
from hevi.capabilities.story_fact_table_gate import GRADES

_Registered = False


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def compile_story_fact_table(payload: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(payload, dict):
        raise CapabilityError("payload must be an object")
    facts = payload.get("facts")
    if not isinstance(facts, list) or not facts:
        raise CapabilityError("at least one fact is required")
    for fact in facts:
        if not isinstance(fact, dict):
            raise CapabilityError("every fact must be an object")
        if not _non_empty(fact.get("id")):
            raise CapabilityError("every fact needs an id")
        if not _non_empty(fact.get("statement")):
            raise CapabilityError("every fact states what it claims")
        if fact.get("grade") not in GRADES:
            raise CapabilityError("grade must be documented, contested, or dramatized")
    return {
        "contract": "story-fact-table-v1",
        "fact_count": len(facts),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_story_fact_table(params.get("payload"))
    contract_path = out_dir / "story_fact_table_contract.json"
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


def register_story_fact_table_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.story_fact_table_schema",
            kind="video",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"payload": {"type": "object"}},
                "required": ["payload"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "story fact table schema: contract-only shape of a "
                "graded fact table with timeline and script target; "
                "executed_here false."
            ),
        )
    )
    return ["video.story_fact_table_schema"]


__all__ = [
    "compile_story_fact_table",
    "register_story_fact_table_schema_capabilities_once",
]
