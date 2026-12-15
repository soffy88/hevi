"""Portrait multi-shot asset schema, fake layer.

Contract-only shape of a multi-shot plan: the generation
mode, one-job assets in their locked forms, ordered
segments with shot sizes, and verbatim dialogue placed
where the mouth is visible. This module executes nothing:
``executed_here`` is always false and no video is generated
here. Clean-room contract restating the multi-shot and
asset method measured in the upstream read-only checkout
(see ``REALISTIC_PORTRAIT_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.portrait_multishot_asset_gate import (
    ASSET_KINDS,
    GENERATION_MODES,
    SHOT_SIZES,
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


def compile_portrait_multishot_asset(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("multi-shot plan must be an object")
    if plan.get("generation_mode") not in GENERATION_MODES:
        raise CapabilityError("generation mode is single_multishot or separate_clips")
    assets = plan.get("assets")
    if not isinstance(assets, list) or not assets:
        raise CapabilityError("the asset set is declared")
    for asset in assets:
        if not isinstance(asset, dict) or asset.get("kind") not in ASSET_KINDS:
            raise CapabilityError("asset kind is character, scene, or prop")
        if not _non_empty(asset.get("job")):
            raise CapabilityError("every asset does exactly one named job")
    segments = plan.get("segments")
    if not isinstance(segments, list) or len(segments) < 2:
        raise CapabilityError("a multi-shot piece declares at least two segments")
    for segment in segments:
        if not isinstance(segment, dict) or segment.get("shot_size") not in SHOT_SIZES:
            raise CapabilityError("shot size comes from the fixed set")
    return {
        "contract": "portrait-multishot-asset-v1",
        "generation_mode": plan.get("generation_mode"),
        "asset_count": len(assets),
        "segment_count": len(segments),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_portrait_multishot_asset(params.get("plan"))
    contract_path = out_dir / "portrait_multishot_asset_contract.json"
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


def register_portrait_multishot_asset_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.portrait_multishot_asset_schema",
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
                "portrait multi-shot asset schema: contract-only "
                "shape of a multi-shot plan, one-job assets, ordered "
                "segments with shot sizes; executed_here false."
            ),
        )
    )
    return ["video.portrait_multishot_asset_schema"]


__all__ = [
    "compile_portrait_multishot_asset",
    "register_portrait_multishot_asset_schema_capabilities_once",
]
