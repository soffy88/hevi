"""Provider queue schema, fake layer.

Contract-only shape of a scheduling plan: providers with
concurrency ceilings and jobs carrying idempotency keys and
known states. This module executes nothing:
``executed_here`` is always false, no provider is contacted,
and no key is read. Clean-room contract restating the
queue-scheduling method measured in the upstream read-only
checkout (see ``OPENDESIGN_TV_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.provider_queue_gate import JOB_STATES
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def compile_provider_queue(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("queue plan must be an object")
    providers = plan.get("providers")
    if not isinstance(providers, list) or not providers:
        raise CapabilityError("at least one provider must be declared")
    job_count = 0
    for provider in providers:
        if not isinstance(provider, dict) or not _non_empty(provider.get("id")):
            raise CapabilityError("every provider needs an id")
        for job in provider.get("jobs") or []:
            if not isinstance(job, dict) or not _non_empty(job.get("id")):
                raise CapabilityError("every job needs an id")
            if job.get("state") not in JOB_STATES:
                raise CapabilityError("job state must be a known state")
            job_count += 1
    return {
        "contract": "provider-queue-v1",
        "provider_count": len(providers),
        "job_count": job_count,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_provider_queue(params.get("plan"))
    contract_path = out_dir / "provider_queue_contract.json"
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


def register_provider_queue_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.provider_queue_schema",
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
                "provider queue schema: contract-only shape of "
                "providers, ceilings, and keyed jobs; executed_here "
                "false."
            ),
        )
    )
    return ["video.provider_queue_schema"]


__all__ = [
    "compile_provider_queue",
    "register_provider_queue_schema_capabilities_once",
]
