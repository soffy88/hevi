"""KV-to-video handoff schema (``video.kv_handoff_schema``).

Fake-level contract for one KV-to-video production
handoff: the approved KV, the eight decomposition
fields, the coverage strategy, the causal beats, the
post notes, the claims, and the final frame. The
contract certifies the shape of the handoff only: it
does not judge coverage logic, beat causality, portrait
authorization, or claim truth. Every compiled contract
declares ``executed_here: false`` and ``output_file:
None``.

Clean-room restatement of the handoff contract found in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.kv_handoff_gate import (
    COVERAGE_PURPOSES,
    DECOMPOSITION_FIELDS,
    SHOT_TYPES,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def compile_kv_handoff(handoff: Any) -> dict[str, Any]:
    """Compile one KV-to-video handoff contract.

    ``handoff`` carries ``kv`` (an object with a
    non-empty kv_id), ``decomposition`` (an object with
    all eight mandatory fields present), ``duration_s``
    (a positive number), ``beats`` (a non-empty list of
    beat objects with start and end times), ``post_notes``
    (an object), and ``final_frame`` (an object with a
    description). Raises :class:`CapabilityError` on any
    shape violation. The returned contract records that
    nothing was executed here.
    """
    if not isinstance(handoff, dict):
        raise CapabilityError("kv handoff must be an object")
    if handoff.get("executed_here") is True:
        raise CapabilityError("handoff claims are refused here; this contract builds nothing")
    kv = handoff.get("kv")
    if not isinstance(kv, dict) or not _non_empty(kv.get("kv_id")):
        raise CapabilityError("kv must carry a non-empty kv_id")
    decomposition = handoff.get("decomposition")
    if not isinstance(decomposition, dict):
        raise CapabilityError("decomposition must be an object")
    for field in DECOMPOSITION_FIELDS:
        if field not in decomposition:
            raise CapabilityError(f"decomposition field {field} is missing")
    coverage = decomposition.get("coverage_strategy")
    if not isinstance(coverage, list) or not coverage:
        raise CapabilityError("coverage_strategy must be a non-empty list")
    for choice in coverage:
        if not isinstance(choice, dict):
            raise CapabilityError("every coverage choice must be an object")
        if choice.get("shot") not in SHOT_TYPES:
            raise CapabilityError("coverage shot is unknown")
        if choice.get("purpose") not in COVERAGE_PURPOSES:
            raise CapabilityError("coverage choice needs a purpose")
    if not _is_number(handoff.get("duration_s")) or handoff["duration_s"] <= 0:
        raise CapabilityError("duration_s must be a positive number")
    beats = handoff.get("beats")
    if not isinstance(beats, list) or not beats:
        raise CapabilityError("beats must be a non-empty list")
    for beat in beats:
        if not isinstance(beat, dict):
            raise CapabilityError("every beat must be an object")
        if not _is_number(beat.get("start_s")) or not _is_number(beat.get("end_s")):
            raise CapabilityError("every beat needs numeric start_s and end_s")
    if not isinstance(handoff.get("post_notes"), dict):
        raise CapabilityError("post_notes must be an object")
    final_frame = handoff.get("final_frame")
    if not isinstance(final_frame, dict) or not _non_empty(final_frame.get("description")):
        raise CapabilityError("final_frame must be described")
    return {
        "contract": "kv-handoff-v1",
        "kv_id": kv["kv_id"],
        "decomposition_fields": list(DECOMPOSITION_FIELDS),
        "beat_count": len(beats),
        "duration_s": handoff["duration_s"],
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_kv_handoff(params.get("handoff"))
    contract_path = out_dir / "kv_handoff_contract.json"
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


def register_kv_handoff_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.kv_handoff_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "handoff": {"type": "object"},
                },
                "required": ["handoff"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "kv-to-video handoff schema: contract-only shape of a "
                "KV handoff with eight decomposition fields, coverage "
                "strategy, causal beats, post notes, and final frame; "
                "executed_here false."
            ),
        )
    )
    return ["video.kv_handoff_schema"]


__all__ = [
    "compile_kv_handoff",
    "register_kv_handoff_schema_capabilities_once",
]
