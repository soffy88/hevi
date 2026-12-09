"""Manju combat director schema (``video.manju_combat_director_schema``).

Fake-level contract for one combat director plan: the
tier, the beats with their phases and move schools,
the finisher, and the rhythm parts. The contract
certifies the shape of the plan only: it does not
judge intensity, guardrails, or the stop rule. Every
compiled contract declares ``executed_here: false``
and ``output_file: None``.

Clean-room restatement of the combat plan contract
found in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.manju_combat_director_gate import (
    CAMERA_MODES,
    LAYERS,
    MOVE_SCHOOLS,
    PHASES,
    TIERS,
)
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


def compile_manju_combat_director(plan: Any) -> dict[str, Any]:
    """Compile one combat director plan contract.

    ``plan`` carries ``tier``, a non-empty ``beats``
    list (each beat with a phase and a move school),
    the seven ``layers_f1_f7`` notes, and, when present,
    a ``finisher`` with three acts and a camera mode.
    Raises :class:`CapabilityError` on any shape
    violation. The returned contract records that
    nothing was executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("combat director plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    if plan.get("tier") not in TIERS:
        raise CapabilityError("plan tier must be R1, R2, or R3")
    beats = plan.get("beats")
    if not isinstance(beats, list) or not beats:
        raise CapabilityError("at least one beat must be planned")
    for beat in beats:
        if not isinstance(beat, dict):
            raise CapabilityError("every beat must be an object")
        if beat.get("phase") not in PHASES:
            raise CapabilityError("beat phase is unknown")
        if beat.get("move_school") not in MOVE_SCHOOLS:
            raise CapabilityError("beat move_school is unknown")
        if not _non_empty(beat.get("move")):
            raise CapabilityError("every beat needs a named move")
    layers = plan.get("layers_f1_f7")
    if not isinstance(layers, dict):
        raise CapabilityError("layers_f1_f7 must list all seven layers")
    for layer in sorted(LAYERS):
        if not _non_empty(layers.get(layer)):
            raise CapabilityError(f"director layer {layer} needs a note")
    finisher = plan.get("finisher")
    if finisher is not None:
        if not isinstance(finisher, dict):
            raise CapabilityError("finisher must be an object")
        for act in ("break", "burst", "shock"):
            if not _non_empty(finisher.get(act)):
                raise CapabilityError(f"finisher needs a {act} act")
        if finisher.get("camera_mode") not in CAMERA_MODES:
            raise CapabilityError("finisher camera_mode must be one of A-K")
    return {
        "contract": "manju-combat-director-v1",
        "tier": plan["tier"],
        "beat_count": len(beats),
        "has_finisher": finisher is not None,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_manju_combat_director(params.get("plan"))
    contract_path = out_dir / "manju_combat_director_contract.json"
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


def register_manju_combat_director_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.manju_combat_director_schema",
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
                "manju combat director schema: contract-only shape "
                "of a combat plan with tier, beats, finisher, and "
                "rhythm parts; executed_here false."
            ),
        )
    )
    return ["video.manju_combat_director_schema"]


__all__ = [
    "compile_manju_combat_director",
    "register_manju_combat_director_schema_capabilities_once",
]
