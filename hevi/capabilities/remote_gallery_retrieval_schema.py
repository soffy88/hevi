"""Remote gallery retrieval schema.

Fake-level contract only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
It certifies declaration shape, executes nothing, and always
declares ``executed_here: false`` with ``output_file: None``.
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
from hevi.capabilities.remote_gallery_retrieval_gate import FALLBACKS, READ_ONLY_TOOLS

_Registered = False


def compile_remote_gallery_retrieval(record: Any) -> dict[str, Any]:
    """Compile one remote retrieval contract from a declaration."""
    if not isinstance(record, dict):
        raise CapabilityError("remote retrieval record must be an object")
    if record.get("executed_here") is True:
        raise CapabilityError("execution claims are refused; this contract retrieves nothing")
    tools = record.get("tools")
    if not isinstance(tools, list) or not tools or not set(tools) <= READ_ONLY_TOOLS:
        raise CapabilityError("tools must be a non-empty subset of the read-only allowlist")
    if record.get("credentials_sent") is not False:
        raise CapabilityError("retrieval must declare credentials_sent false")
    if record.get("sfw_default") is not True:
        raise CapabilityError("SFW filtering must default on")
    if record.get("fallback") not in FALLBACKS:
        raise CapabilityError("a local fallback must be declared")
    return {
        "contract": "remote-gallery-retrieval-v1",
        "tools_declared": sorted(tools),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_remote_gallery_retrieval(params.get("record"))
    contract_path = out_dir / "remote_gallery_retrieval_contract.json"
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


def register_remote_gallery_retrieval_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.remote_gallery_retrieval_schema",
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
                "Remote gallery retrieval schema: contract-only shape; executed_here false."
            ),
        )
    )
    return ["video.remote_gallery_retrieval_schema"]


__all__ = [
    "compile_remote_gallery_retrieval",
    "register_remote_gallery_retrieval_schema_capabilities_once",
]
