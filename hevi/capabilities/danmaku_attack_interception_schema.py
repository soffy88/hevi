"""Danmaku attack interception schema.

Fake-level contract only; see ``CYBER_XIAOYA_INC_ATTRIBUTION.md``.
It certifies declaration shape, intercepts nothing, and always
declares ``executed_here: false`` with ``output_file: None``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.danmaku_attack_interception_gate import ATTACK_CATEGORIES
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_danmaku_attack_interception(record: Any) -> dict[str, Any]:
    """Compile one attack-interception contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("danmaku attack interception record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract intercepts nothing")
    categories = record.get("declared_categories")
    if not isinstance(categories, list) or set(categories) != ATTACK_CATEGORIES:
        raise CapabilityError("declared_categories must cover every structural attack category")
    if record.get("disposition") != "dropped_whole":
        raise CapabilityError("structural attacks must declare whole-message dropping")
    if record.get("entered_conversation_memory") is not False:
        raise CapabilityError("intercepted attacks must stay out of conversation memory")
    if record.get("auto_reply_triggered") is not False:
        raise CapabilityError("interception must not trigger an automatic reply")
    return {
        "contract": "danmaku-attack-interception-v1",
        "categories_declared": sorted(ATTACK_CATEGORIES),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_danmaku_attack_interception(params.get("record"))
    contract_path = out_dir / "danmaku_attack_interception_contract.json"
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


def register_danmaku_attack_interception_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.danmaku_attack_interception_schema",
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
                "Danmaku attack interception schema: contract-only shape; "
                "executed_here false."
            ),
        )
    )
    return ["video.danmaku_attack_interception_schema"]


__all__ = [
    "compile_danmaku_attack_interception",
    "register_danmaku_attack_interception_schema_capabilities_once",
]
