"""Story Jianying export schema, fake layer.

Contract-only shape of an editable Jianying Pro draft export
job: vertical canvas, clip spans with slow push/pull moves,
punch zoom at cuts, self-contained assets, editable subtitle
and audio tracks, and the optional pinned draft library on
an isolated path. This module executes nothing:
``executed_here`` is always false, ``draft_file`` is always
null, and no editor or library is installed, probed, or
invoked. Real export runs through hevi existing native path
as a separate case. Clean-room contract restating the export
method measured in the upstream read-only checkout (see
``STORY_STUDIO_ATTRIBUTION.md``); no upstream code, text,
corpus, or reference image is carried.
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
MOVES = frozenset({"push", "pull", "hold"})


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def compile_story_jianying_export(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("export plan must be an object")
    if plan.get("canvas") != [1080, 1920]:
        raise CapabilityError("contract canvas is 1080x1920")
    if plan.get("fps") != 30:
        raise CapabilityError("contract fps is 30")
    clips = plan.get("clips")
    if not isinstance(clips, list) or not clips:
        raise CapabilityError("at least one clip is required")
    for clip in clips:
        if not isinstance(clip, dict):
            raise CapabilityError("every clip must be an object")
        if not _non_empty(clip.get("id")):
            raise CapabilityError("every clip needs an id")
        if not _num(clip.get("start_sec")) or not _num(clip.get("end_sec")):
            raise CapabilityError("every clip carries its span")
        if clip.get("move") not in MOVES:
            raise CapabilityError("move must be push, pull, or hold")
    library = plan.get("draft_library")
    if library is not None and (
        not isinstance(library, dict) or not _non_empty(library.get("pin"))
    ):
        raise CapabilityError("the optional draft library is version-pinned")
    return {
        "contract": "story-jianying-export-v1",
        "clip_count": len(clips),
        "executed_here": False,
        "draft_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_story_jianying_export(params.get("plan"))
    contract_path = out_dir / "story_jianying_export_contract.json"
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


def register_story_jianying_export_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.story_jianying_export_schema",
            kind="video",
            aspects=["9:16"],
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
                "story jianying export schema: contract-only shape of "
                "an editable draft export job, canvas, clips, moves, "
                "pinned optional library; executed_here false."
            ),
        )
    )
    return ["video.story_jianying_export_schema"]


__all__ = [
    "compile_story_jianying_export",
    "register_story_jianying_export_schema_capabilities_once",
]
