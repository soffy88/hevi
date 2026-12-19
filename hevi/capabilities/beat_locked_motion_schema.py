"""Beat-locked motion schema
(``video.beat_locked_motion_schema``).

Fake-level contract for one beat-locked motion plan:
the fps, the music beat count, the event count, and
the seam count, kept as separate numbers because beats
are music facts and events are motion facts. The
contract certifies the shape of the plan only: it does
not judge beat alignment, seam speed, or path
overshoot. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the beat-locked motion
contract found in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.beat_locked_motion_gate import EVENT_KINDS
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_beat_locked_motion(plan: Any) -> dict[str, Any]:
    """Compile one beat-locked motion contract.

    ``plan`` carries ``fps`` (positive), ``music_beats_s``
    (non-empty list), ``events`` (non-empty list with
    ids and known kinds), and ``seams`` (list, may be
    empty). Raises :class:`CapabilityError` on any
    shape violation. The returned contract records
    that nothing was executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("beat-locked motion plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    fps = plan.get("fps")
    if not isinstance(fps, (int, float)) or isinstance(fps, bool) or fps <= 0:
        raise CapabilityError("the plan needs a positive fps")
    beats = plan.get("music_beats_s")
    if not isinstance(beats, list) or not beats:
        raise CapabilityError("music beat times must be declared")
    events = plan.get("events")
    if not isinstance(events, list) or not events:
        raise CapabilityError("at least one beat-locked event is declared")
    event_ids: set[str] = set()
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get("event_id"), str):
            raise CapabilityError("every event needs an event_id")
        if event["event_id"] in event_ids:
            raise CapabilityError(f"event {event['event_id']} is declared more than once")
        event_ids.add(event["event_id"])
        if event.get("kind") not in EVENT_KINDS:
            raise CapabilityError("event kind is contact or accent")
    seams = plan.get("seams") or []
    if not isinstance(seams, list):
        raise CapabilityError("seams must be a list")
    return {
        "contract": "beat-locked-motion-v1",
        "fps": fps,
        "music_beat_count": len(beats),
        "event_count": len(events),
        "seam_count": len(seams),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_beat_locked_motion(params.get("plan"))
    contract_path = out_dir / "beat_locked_motion_contract.json"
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


def register_beat_locked_motion_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.beat_locked_motion_schema",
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
                "Beat-locked motion schema: contract-only shape of "
                "fps with music beat, event, and seam counts kept "
                "separate; executed_here false."
            ),
        )
    )
    return ["video.beat_locked_motion_schema"]


__all__ = [
    "compile_beat_locked_motion",
    "register_beat_locked_motion_schema_capabilities_once",
]
