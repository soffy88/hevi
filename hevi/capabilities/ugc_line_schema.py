"""UGC talking-head line schema (``video.ugc_line_schema``).

Fake-level contract for one UGC line plan: the script
structure, the segment count, the A-roll shot count,
and the generation segment count, kept as separate
numbers because shot count is not generation count.
The contract certifies the shape of the plan only: it
does not judge claim sourcing, pacing, product
fidelity, or pitfall discipline. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement of the UGC line contract found
in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``).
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
from hevi.capabilities.ugc_line_gate import STRUCTURES

_Registered = False


def compile_ugc_line(plan: Any) -> dict[str, Any]:
    """Compile one UGC line contract.

    ``plan`` carries ``structure`` (one of the six
    named script structures), ``segments`` (non-empty
    list), ``a_roll_shots`` (non-empty list with shot
    ids), and ``generation_segments`` (non-empty list
    mapping to declared shots). Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("ugc line plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    if plan.get("structure") not in STRUCTURES:
        raise CapabilityError("structure must name one of the six script structures")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        raise CapabilityError("at least one segment must be declared")
    shots = plan.get("a_roll_shots")
    if not isinstance(shots, list) or not shots:
        raise CapabilityError("the A-roll shot table must be declared separately")
    shot_ids: set[str] = set()
    for shot in shots:
        if not isinstance(shot, dict) or not isinstance(shot.get("shot_id"), str):
            raise CapabilityError("every A-roll shot needs a shot_id")
        if shot["shot_id"] in shot_ids:
            raise CapabilityError(f"shot {shot['shot_id']} is declared more than once")
        shot_ids.add(shot["shot_id"])
    generation = plan.get("generation_segments")
    if not isinstance(generation, list) or not generation:
        raise CapabilityError("the generation list must be declared separately")
    for item in generation:
        if not isinstance(item, dict):
            raise CapabilityError("every generation segment must be an object")
        covers = item.get("covers_shot_ids")
        if not isinstance(covers, list) or not covers:
            raise CapabilityError("every generation segment must map to declared shots")
        for shot_id in covers:
            if shot_id not in shot_ids:
                raise CapabilityError(f"generation segment covers undeclared shot {shot_id!r}")
    return {
        "contract": "ugc-line-v1",
        "structure": plan.get("structure"),
        "segment_count": len(segments),
        "a_roll_shot_count": len(shots),
        "generation_segment_count": len(generation),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_ugc_line(params.get("plan"))
    contract_path = out_dir / "ugc_line_contract.json"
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


def register_ugc_line_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.ugc_line_schema",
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
                "UGC talking-head line schema: contract-only shape of a "
                "script structure with segment, A-roll shot, and "
                "generation segment counts kept separate; "
                "executed_here false."
            ),
        )
    )
    return ["video.ugc_line_schema"]


__all__ = [
    "compile_ugc_line",
    "register_ugc_line_schema_capabilities_once",
]
