"""Danmaku command routing isolation schema.

Fake-level contract only; see ``CYBER_XIAOYA_INC_ATTRIBUTION.md``.
It certifies declaration shape, routes nothing, and always declares
``executed_here: false`` with ``output_file: None``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.danmaku_command_routing_isolation_gate import MODES
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_danmaku_command_routing_isolation(record: Any) -> dict[str, Any]:
    """Compile one command-routing isolation contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("danmaku command routing record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract routes nothing")
    mode = record.get("mode")
    if mode not in MODES:
        raise CapabilityError("mode must be off, confirm, or auto")
    if mode == "auto" and record.get("auto_approved_by_owner") is not True:
        raise CapabilityError("auto mode requires explicit owner approval")
    if record.get("compiler_history_included") is not False:
        raise CapabilityError("the command compiler must receive no chat history")
    if record.get("commands_enter_conversation_memory") is not False:
        raise CapabilityError("commands must stay out of conversation memory")
    return {
        "contract": "danmaku-command-routing-isolation-v1",
        "mode": mode,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_danmaku_command_routing_isolation(params.get("record"))
    contract_path = out_dir / "danmaku_command_routing_isolation_contract.json"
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


def register_danmaku_command_routing_isolation_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.danmaku_command_routing_isolation_schema",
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
                "Danmaku command routing isolation schema: contract-only shape; "
                "executed_here false."
            ),
        )
    )
    return ["video.danmaku_command_routing_isolation_schema"]


__all__ = [
    "compile_danmaku_command_routing_isolation",
    "register_danmaku_command_routing_isolation_schema_capabilities_once",
]
