"""Portrait sound-prose schema, fake layer.

Contract-only shape of a sound-prose plan: the voice route,
cues anchored to physical contacts or named sources with
their gain relation against the voice, and pauses with
their holders. This module executes nothing:
``executed_here`` is always false and no audio is
synthesized here. Clean-room contract restating the
sound-prose method measured in the upstream read-only
checkout (see ``REALISTIC_PORTRAIT_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.portrait_sound_prose_gate import (
    CUE_SOURCES,
    GAIN_RELATIONS,
    VOICE_ROUTES,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def compile_portrait_sound_prose(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("sound-prose plan must be an object")
    if plan.get("voice_route") not in VOICE_ROUTES:
        raise CapabilityError("voice route is preset, supplied_recording, or model_native")
    cues = plan.get("cues")
    if not isinstance(cues, list) or not cues:
        raise CapabilityError("the sound cues are declared")
    for cue in cues:
        if not isinstance(cue, dict) or cue.get("source") not in CUE_SOURCES:
            raise CapabilityError("cue source is contact, voice, or ambience")
        if not _non_empty(cue.get("physical_anchor")):
            raise CapabilityError("every sound hangs on a physical anchor")
        if cue.get("gain_relation") not in GAIN_RELATIONS:
            raise CapabilityError("gain relation comes from the fixed set")
    pauses = plan.get("pauses", [])
    if not isinstance(pauses, list):
        raise CapabilityError("pauses are a list when present")
    return {
        "contract": "portrait-sound-prose-v1",
        "voice_route": plan.get("voice_route"),
        "cue_count": len(cues),
        "pause_count": len(pauses),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_portrait_sound_prose(params.get("plan"))
    contract_path = out_dir / "portrait_sound_prose_contract.json"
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


def register_portrait_sound_prose_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.portrait_sound_prose_schema",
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
                "portrait sound-prose schema: contract-only shape of "
                "a sound description plan, anchored cues with gain "
                "relations, held pauses; executed_here false."
            ),
        )
    )
    return ["video.portrait_sound_prose_schema"]


__all__ = [
    "compile_portrait_sound_prose",
    "register_portrait_sound_prose_schema_capabilities_once",
]
