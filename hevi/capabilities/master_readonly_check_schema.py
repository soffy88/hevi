"""Master read-only check schema
(``video.master_readonly_check_schema``).

Fake-level contract for one master check record: the
frame count, the mix count, the reel seam count, and
the exit code, kept as separate fields because a clean
exit code over an unchecked seam proves nothing. The
contract certifies the shape of the record only: it
does not judge findings or exit-code consistency.
Every compiled contract declares ``executed_here:
false`` and ``output_file: None``.

Clean-room restatement of the master check contract
found in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.master_readonly_check_gate import EXIT_CODES
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_master_readonly_check(plan: Any) -> dict[str, Any]:
    """Compile one master read-only check contract.

    ``plan`` carries ``read_only`` (true), ``exit_code``
    (0, 1, or 2), ``frame_grid`` (with frame_count),
    ``mixes`` (at least two, with ids), and
    ``reel_seams`` (list, may be empty). Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("master check record must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    if plan.get("read_only") is not True:
        raise CapabilityError("the master is checked without being touched")
    if plan.get("exit_code") not in EXIT_CODES:
        raise CapabilityError("exit code is 0 clean, 1 findings, or 2 check failed")
    grid = plan.get("frame_grid")
    if not isinstance(grid, dict):
        raise CapabilityError("the frame grid record is required")
    frame_count = grid.get("frame_count")
    if not isinstance(frame_count, int) or isinstance(frame_count, bool) or frame_count <= 0:
        raise CapabilityError("the frame grid needs a positive frame_count")
    mixes = plan.get("mixes")
    if not isinstance(mixes, list) or len(mixes) < 2:
        raise CapabilityError("at least two mixes are compared")
    mix_ids: set[str] = set()
    for mix in mixes:
        if not isinstance(mix, dict) or not isinstance(mix.get("mix_id"), str):
            raise CapabilityError("every mix needs a mix_id")
        if mix["mix_id"] in mix_ids:
            raise CapabilityError(f"mix {mix['mix_id']} is declared twice")
        mix_ids.add(mix["mix_id"])
    seams = plan.get("reel_seams") or []
    if not isinstance(seams, list):
        raise CapabilityError("reel seams must be a list")
    return {
        "contract": "master-readonly-check-v1",
        "frame_count": frame_count,
        "mix_count": len(mixes),
        "reel_seam_count": len(seams),
        "exit_code": plan.get("exit_code"),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_master_readonly_check(params.get("plan"))
    contract_path = out_dir / "master_readonly_check_contract.json"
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


def register_master_readonly_check_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.master_readonly_check_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "Master read-only check schema: contract-only shape "
                "of frame count, mix count, reel seam count, and "
                "exit code kept separate; executed_here false."
            ),
        )
    )
    return ["video.master_readonly_check_schema"]


__all__ = [
    "compile_master_readonly_check",
    "register_master_readonly_check_schema_capabilities_once",
]
