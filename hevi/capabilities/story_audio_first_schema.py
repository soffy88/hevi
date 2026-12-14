"""Story audio-first schema, fake layer.

Contract-only shape of an audio-first board: measured
narration cues, shots cut near eight seconds on cue
boundaries, a verbatim visual anchor and a declared subject
per shot, and the semantic alignment record that ties each
shot to its narration span. This module executes nothing:
``executed_here`` is always false and no transcription,
alignment, or rendering runs here. Clean-room contract
restating the audio-first method measured in the upstream
read-only checkout (see ``STORY_STUDIO_ATTRIBUTION.md``);
no upstream code, text, corpus, or reference image is
carried.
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

_Registered = False


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def compile_story_audio_first(board: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(board, dict):
        raise CapabilityError("board must be an object")
    if board.get("timing_source") != "measured_cues":
        raise CapabilityError("contract timing comes from measured cues")
    cues = board.get("cues")
    if not isinstance(cues, list) or not cues:
        raise CapabilityError("at least one cue is required")
    shots = board.get("shots")
    if not isinstance(shots, list) or not shots:
        raise CapabilityError("at least one shot is required")
    for shot in shots:
        if not isinstance(shot, dict):
            raise CapabilityError("every shot must be an object")
        if not _non_empty(shot.get("id")):
            raise CapabilityError("every shot needs an id")
        if not _num(shot.get("start_sec")) or not _num(shot.get("end_sec")):
            raise CapabilityError("every shot carries its span")
        if not _non_empty(shot.get("visual_anchor")):
            raise CapabilityError("every shot names a visual anchor")
        if not _non_empty(shot.get("subject")):
            raise CapabilityError("every shot declares its subject")
    return {
        "contract": "story-audio-first-v1",
        "cue_count": len(cues),
        "shot_count": len(shots),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_story_audio_first(params.get("board"))
    contract_path = out_dir / "story_audio_first_contract.json"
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


def register_story_audio_first_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.story_audio_first_schema",
            kind="video",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"board": {"type": "object"}},
                "required": ["board"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "story audio-first schema: contract-only shape of a "
                "board cut from measured narration cues with visual "
                "anchors and declared subjects; executed_here false."
            ),
        )
    )
    return ["video.story_audio_first_schema"]


__all__ = [
    "compile_story_audio_first",
    "register_story_audio_first_schema_capabilities_once",
]
