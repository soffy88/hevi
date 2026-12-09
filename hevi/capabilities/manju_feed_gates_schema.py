"""Manju feed gates schema (``video.manju_feed_gates_schema``).

Fake-level contract for one feed packet: the output
mode, the word tier, the asset form, and the segments
with their word counts and image references. The
contract certifies the shape of the packet only: it
does not judge rhythm, dialogue time, or the gates.
Every compiled contract declares ``executed_here:
false`` and ``output_file: None``.

Clean-room restatement of the feed packet contract
found in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.manju_feed_gates_gate import (
    FORMS,
    MODES,
    WORD_BUDGETS,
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


def compile_manju_feed_gates(feed: Any) -> dict[str, Any]:
    """Compile one feed gates contract.

    ``feed`` carries ``mode``, ``word_tier``, ``form``,
    and a non-empty ``segments`` list (each segment with
    a word count inside the tier hard cap). Raises
    :class:`CapabilityError` on any shape violation. The
    returned contract records that nothing was executed
    here.
    """
    if not isinstance(feed, dict):
        raise CapabilityError("feed packet must be an object")
    if feed.get("executed_here") is True:
        raise CapabilityError("feed claims are refused here; this contract builds nothing")
    if feed.get("mode") not in MODES:
        raise CapabilityError("feed mode must be A, B, or C")
    tier = feed.get("word_tier")
    if tier not in WORD_BUDGETS:
        raise CapabilityError("feed word_tier must be free or paid")
    if feed.get("form") not in FORMS:
        raise CapabilityError("feed form must be M0, M1, or M2")
    segments = feed.get("segments")
    if not isinstance(segments, list) or not segments:
        raise CapabilityError("at least one segment must be fed")
    hard_cap = WORD_BUDGETS[tier]["hard"]
    for segment in segments:
        if not isinstance(segment, dict):
            raise CapabilityError("every segment must be an object")
        word_count = segment.get("word_count")
        if not isinstance(word_count, int) or word_count < 0:
            raise CapabilityError("every segment needs a word_count")
        if word_count > hard_cap:
            raise CapabilityError(
                f"segment word count {word_count} is over the {tier} hard cap of {hard_cap}"
            )
    shot_numbers = feed.get("shot_numbers")
    if shot_numbers is not None:
        if not isinstance(shot_numbers, list) or not shot_numbers:
            raise CapabilityError("shot_numbers must be a non-empty list")
        if shot_numbers != list(range(1, len(shot_numbers) + 1)):
            raise CapabilityError("shot numbers must run consecutively from 1")
    return {
        "contract": "manju-feed-gates-v1",
        "mode": feed["mode"],
        "word_tier": tier,
        "form": feed["form"],
        "segment_count": len(segments),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_manju_feed_gates(params.get("feed"))
    contract_path = out_dir / "manju_feed_gates_contract.json"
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


def register_manju_feed_gates_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.manju_feed_gates_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "feed": {"type": "object"},
                },
                "required": ["feed"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "manju feed gates schema: contract-only shape of a "
                "feed packet with mode, word tier, segments, word "
                "counts, and asset form; executed_here false."
            ),
        )
    )
    return ["video.manju_feed_gates_schema"]


__all__ = [
    "compile_manju_feed_gates",
    "register_manju_feed_gates_schema_capabilities_once",
]
