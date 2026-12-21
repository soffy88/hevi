"""Realtime session billing schema (``video.realtime_session_billing_schema``).

Fake-level contract for one realtime session billing
record: session kind and final state. The contract
certifies shape only; it opens no session, bills nothing,
and executes nothing. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement; see ``XIAOYU_ATTRIBUTION.md``.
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


def compile_realtime_session_billing(record: Any) -> dict[str, Any]:
    """Compile one realtime session billing contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("realtime session billing record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused here; this contract opens nothing")
    session_kind = record.get("session_kind")
    if not isinstance(session_kind, str) or not session_kind:
        raise CapabilityError("session_kind must be a non-empty string")
    final_state = record.get("final_state")
    if not isinstance(final_state, str) or not final_state:
        raise CapabilityError("final_state must be a non-empty string")
    transitions = record.get("transitions")
    if not isinstance(transitions, list) or not transitions:
        raise CapabilityError("transitions must be a non-empty list")
    return {
        "contract": "realtime-session-billing-v1",
        "session_kind": session_kind,
        "final_state": final_state,
        "transitions_count": len(transitions),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_realtime_session_billing(params.get("record"))
    contract_path = out_dir / "realtime_session_billing_contract.json"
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


def register_realtime_session_billing_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.realtime_session_billing_schema",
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
                "Realtime session billing schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.realtime_session_billing_schema"]


__all__ = [
    "compile_realtime_session_billing",
    "register_realtime_session_billing_schema_capabilities_once",
]
