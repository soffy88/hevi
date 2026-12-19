"""Single-clock handoff schema
(``video.single_clock_handoff_schema``).

Fake-level contract for one single-clock handoff plan:
the clock timebase and fps, the track count, the beat
count, and the handoff count, kept as separate numbers
because joins are one fewer than beats. The contract
certifies the shape of the plan only: it does not judge
beat readability or seam tolerances. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement of the single-clock handoff
contract found in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``).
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
from hevi.capabilities.single_clock_handoff_gate import TIMEBASES

_Registered = False


def compile_single_clock_handoff(plan: Any) -> dict[str, Any]:
    """Compile one single-clock handoff contract.

    ``plan`` carries ``clock`` (absolute timebase,
    positive fps, track list), ``beats`` (non-empty
    list with beat ids), and ``handoffs`` (one per join
    between beats). Raises :class:`CapabilityError` on
    any shape violation. The returned contract records
    that nothing was executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("single-clock handoff plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    clock = plan.get("clock")
    if not isinstance(clock, dict):
        raise CapabilityError("one absolute clock must be declared")
    if clock.get("timebase") not in TIMEBASES:
        raise CapabilityError("the clock timebase must be absolute_seconds")
    fps = clock.get("fps")
    if not isinstance(fps, (int, float)) or isinstance(fps, bool) or fps <= 0:
        raise CapabilityError("the clock needs a positive fps")
    tracks = clock.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        raise CapabilityError("the clock tracks must be declared")
    beats = plan.get("beats")
    if not isinstance(beats, list) or not beats:
        raise CapabilityError("at least one beat must be declared")
    beat_ids: set[str] = set()
    for beat in beats:
        if not isinstance(beat, dict) or not isinstance(beat.get("beat_id"), str):
            raise CapabilityError("every beat needs a beat_id")
        if beat["beat_id"] in beat_ids:
            raise CapabilityError(f"beat {beat['beat_id']} is declared more than once")
        beat_ids.add(beat["beat_id"])
    handoffs = plan.get("handoffs") or []
    if not isinstance(handoffs, list):
        raise CapabilityError("handoffs must be a list")
    if len(handoffs) != max(len(beats) - 1, 0):
        raise CapabilityError("every join between beats declares one handoff")
    return {
        "contract": "single-clock-handoff-v1",
        "timebase": clock.get("timebase"),
        "fps": fps,
        "track_count": len(tracks),
        "beat_count": len(beats),
        "handoff_count": len(handoffs),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_single_clock_handoff(params.get("plan"))
    contract_path = out_dir / "single_clock_handoff_contract.json"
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


def register_single_clock_handoff_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.single_clock_handoff_schema",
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
                "Single-clock handoff schema: contract-only shape of "
                "one absolute clock with track, beat, and handoff "
                "counts kept separate; executed_here false."
            ),
        )
    )
    return ["video.single_clock_handoff_schema"]


__all__ = [
    "compile_single_clock_handoff",
    "register_single_clock_handoff_schema_capabilities_once",
]
