"""Story hook schema, fake layer.

Contract-only shape of an opening-hook plan: a track
(history or character), three to five variants each naming a
mechanism from the track taxonomy, an opening line, the open
question, and the declared payoff, plus the recorded pick.
Only the classification travels; no upstream wording,
example, or corpus text is carried. This module executes
nothing: ``executed_here`` is always false and no script is
written here. Clean-room contract restating the hook method
measured in the upstream read-only checkout (see
``STORY_STUDIO_ATTRIBUTION.md``).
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
from hevi.capabilities.story_hook_gate import TRACKS

_Registered = False


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def compile_story_hooks(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("hook plan must be an object")
    track = plan.get("track")
    if track not in TRACKS:
        raise CapabilityError("track must be history or character")
    variants = plan.get("variants")
    if not isinstance(variants, list) or not (3 <= len(variants) <= 5):
        raise CapabilityError("three to five variants are required")
    for variant in variants:
        if not isinstance(variant, dict):
            raise CapabilityError("every variant must be an object")
        if not _non_empty(variant.get("id")):
            raise CapabilityError("every variant needs an id")
        if variant.get("mechanism") not in TRACKS[track]:
            raise CapabilityError("mechanism must come from the track taxonomy")
        if not _non_empty(variant.get("opening_line")):
            raise CapabilityError("every variant carries its opening line")
    return {
        "contract": "story-hook-v1",
        "track": track,
        "variant_count": len(variants),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_story_hooks(params.get("plan"))
    contract_path = out_dir / "story_hook_contract.json"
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


def register_story_hook_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.story_hook_schema",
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
                "story hook schema: contract-only shape of an opening "
                "plan, track taxonomy mechanisms, three to five "
                "variants; executed_here false."
            ),
        )
    )
    return ["video.story_hook_schema"]


__all__ = [
    "compile_story_hooks",
    "register_story_hook_schema_capabilities_once",
]
