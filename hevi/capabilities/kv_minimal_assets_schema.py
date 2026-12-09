"""KV-to-video minimal asset schema (``video.kv_minimal_assets_schema``).

Fake-level contract for one minimal character asset
plan: the character list and the asset list, each asset
with a stable id, a source KV, a target, an extraction
mode, and a list of needs. The contract certifies the
shape of the plan only: it does not judge whether an
asset is needed, whether a sheet mixes people, or
whether a low-age depiction was adapted. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement of the asset contract found in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.kv_minimal_assets_gate import (
    ASSET_NEEDS,
    EXTRACTION_MODES,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def compile_kv_minimal_assets(asset_plan: Any) -> dict[str, Any]:
    """Compile one minimal asset plan contract.

    ``asset_plan`` carries ``characters`` (a list of
    character objects with a non-empty character_id) and
    ``assets`` (a list of asset objects with a
    non-empty asset_id, a character_id, a source_kv, a
    target, an extraction mode, and a list of needs).
    Raises :class:`CapabilityError` on any shape
    violation. The returned contract records that
    nothing was executed here.
    """
    if not isinstance(asset_plan, dict):
        raise CapabilityError("kv minimal asset plan must be an object")
    if asset_plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    characters = asset_plan.get("characters")
    if not isinstance(characters, list):
        raise CapabilityError("characters must be a list")
    character_ids: set[str] = set()
    for character in characters:
        if not isinstance(character, dict):
            raise CapabilityError("every character must be an object")
        if not _non_empty_str(character.get("character_id")):
            raise CapabilityError("every character needs a non-empty character_id")
        character_ids.add(character["character_id"])
    assets = asset_plan.get("assets")
    if not isinstance(assets, list):
        raise CapabilityError("assets must be a list")
    asset_ids: set[str] = set()
    for asset in assets:
        if not isinstance(asset, dict):
            raise CapabilityError("every asset must be an object")
        if not _non_empty_str(asset.get("asset_id")):
            raise CapabilityError("every asset needs a non-empty asset_id")
        asset_ids.add(asset["asset_id"])
        if asset.get("character_id") not in character_ids:
            raise CapabilityError("every asset must name a known character_id")
        if not _non_empty_str(asset.get("source_kv")):
            raise CapabilityError("every asset needs a source_kv")
        if not _non_empty_str(asset.get("target")):
            raise CapabilityError("every asset needs a target")
        if asset.get("extraction") not in EXTRACTION_MODES:
            raise CapabilityError("every asset extraction must be strict or adaptation")
        needs = asset.get("needs")
        if not isinstance(needs, list):
            raise CapabilityError("every asset needs a list")
        for need in needs:
            if need not in ASSET_NEEDS:
                raise CapabilityError(f"asset need {need!r} is unknown")
    return {
        "contract": "kv-minimal-assets-v1",
        "character_count": len(character_ids),
        "asset_count": len(asset_ids),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_kv_minimal_assets(params.get("asset_plan"))
    contract_path = out_dir / "kv_minimal_assets_contract.json"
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


def register_kv_minimal_assets_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.kv_minimal_assets_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "asset_plan": {"type": "object"},
                },
                "required": ["asset_plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "kv-to-video minimal asset schema: contract-only shape "
                "of a character asset plan with character ids, asset "
                "ids, extraction modes, and needs; executed_here false."
            ),
        )
    )
    return ["video.kv_minimal_assets_schema"]


__all__ = [
    "compile_kv_minimal_assets",
    "register_kv_minimal_assets_schema_capabilities_once",
]
