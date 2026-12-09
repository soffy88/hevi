"""Manju precommit locks schema (``video.manju_precommit_locks_schema``).

Fake-level contract for one precommit lock ledger: the
locks, each with a value, a source, evidence, and a
timestamp, plus the frozen style lock. The contract
certifies the shape of the ledger only: it does not
judge whether the user really chose the values. Every
compiled contract declares ``executed_here: false``
and ``output_file: None``.

Clean-room restatement of the lock ledger contract
found in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.manju_precommit_locks_gate import LOCK_NAMES
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def compile_manju_precommit_locks(ledger: Any) -> dict[str, Any]:
    """Compile one precommit locks contract.

    ``ledger`` carries a non-empty ``locks`` list (each
    lock with a known name, a value, a source of
    ``user``, evidence, and a timestamp) and a frozen
    style lock. Raises :class:`CapabilityError` on any
    shape violation. The returned contract records that
    nothing was executed here.
    """
    if not isinstance(ledger, dict):
        raise CapabilityError("lock ledger must be an object")
    if ledger.get("executed_here") is True:
        raise CapabilityError("ledger claims are refused here; this contract builds nothing")
    if ledger.get("shortcut_pack"):
        raise CapabilityError("a shortcut pack may not lock several items at once")
    locks = ledger.get("locks")
    if not isinstance(locks, list) or not locks:
        raise CapabilityError("at least one lock must be recorded")
    seen: set[str] = set()
    for lock in locks:
        if not isinstance(lock, dict):
            raise CapabilityError("every lock must be an object")
        name = lock.get("name")
        if name not in LOCK_NAMES:
            raise CapabilityError("lock name is unknown")
        if name in seen:
            raise CapabilityError(f"lock {name} appears twice")
        seen.add(name)  # type: ignore[arg-type]
        if not _non_empty(lock.get("value")):
            raise CapabilityError(f"lock {name} needs a value")
        if lock.get("src") != "user":
            raise CapabilityError(f"lock {name} source must be user")
        if not _non_empty(lock.get("evidence")):
            raise CapabilityError(f"lock {name} needs evidence")
        if not _non_empty(lock.get("ts")):
            raise CapabilityError(f"lock {name} needs a timestamp")
    if ledger.get("style_frozen") is not True:
        raise CapabilityError("the style lock must be frozen")
    return {
        "contract": "manju-precommit-locks-v1",
        "lock_count": len(locks),
        "multi_segment": ledger.get("multi_segment") is True,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_manju_precommit_locks(params.get("ledger"))
    contract_path = out_dir / "manju_precommit_locks_contract.json"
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


def register_manju_precommit_locks_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.manju_precommit_locks_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "ledger": {"type": "object"},
                },
                "required": ["ledger"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "manju precommit locks schema: contract-only shape "
                "of a lock ledger with locks and a frozen style "
                "lock; executed_here false."
            ),
        )
    )
    return ["video.manju_precommit_locks_schema"]


__all__ = [
    "compile_manju_precommit_locks",
    "register_manju_precommit_locks_schema_capabilities_once",
]
