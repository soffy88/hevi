"""Manju scene grid schema (``video.manju_scene_grid_schema``).

Fake-level contract for one scene grid: the five cells
with their views, the anchors, the stationing plan,
and the asset form. The contract certifies the shape
of the grid only: it does not judge the light, the
restatement, or the stationing locks. Every compiled
contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement of the scene grid contract
found in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.manju_scene_grid_gate import (
    CELL_ORDER,
    CELL_VIEWS,
    FORMS,
    GRID_MODES,
    STATIONING_PLANS,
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


def compile_manju_scene_grid(grid: Any) -> dict[str, Any]:
    """Compile one scene grid contract.

    ``grid`` carries ``aspect`` 16:9, exactly five
    ``cells`` (aerial, front, back, left, right in
    order), a non-empty ``anchors`` list, and, when
    present, a stationing plan of C, C+, or C++ with
    its images or roof locks. Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(grid, dict):
        raise CapabilityError("scene grid must be an object")
    if grid.get("executed_here") is True:
        raise CapabilityError("grid claims are refused here; this contract builds nothing")
    if grid.get("aspect") != "16:9":
        raise CapabilityError("the scene grid is a 16:9 board")
    if grid.get("mode") not in GRID_MODES:
        raise CapabilityError("grid mode must be A or B")
    cells = grid.get("cells")
    if not isinstance(cells, list) or len(cells) != 5:
        raise CapabilityError("the grid carries exactly five cells")
    views = []
    for cell in cells:
        if not isinstance(cell, dict):
            raise CapabilityError("every cell must be an object")
        if cell.get("view") not in CELL_VIEWS:
            raise CapabilityError("cell view is unknown")
        views.append(cell["view"])
        if not _non_empty(cell.get("description")):
            raise CapabilityError("every cell needs a description")
    if views != list(CELL_ORDER):
        raise CapabilityError("cells run aerial, front, back, left, right in order")
    anchors = grid.get("anchors")
    if not isinstance(anchors, list) or not anchors:
        raise CapabilityError("at least one named anchor must be fixed in place")
    for anchor in anchors:
        if not isinstance(anchor, dict):
            raise CapabilityError("every anchor must be an object")
        if not _non_empty(anchor.get("name")):
            raise CapabilityError("every anchor needs a name")
    stationing = grid.get("stationing")
    if stationing is not None:
        if stationing not in STATIONING_PLANS:
            raise CapabilityError("stationing must be C, C+, or C++")
        if stationing == "C++":
            roof_locks = grid.get("roof_locks")
            if not isinstance(roof_locks, list) or len(roof_locks) != 3:
                raise CapabilityError("plan C++ needs exactly its three roof locks")
    if grid.get("form") not in FORMS:
        raise CapabilityError("grid form must be M0, M1, or M2")
    return {
        "contract": "manju-scene-grid-v1",
        "cell_count": 5,
        "anchor_count": len(anchors),
        "stationing": stationing,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_manju_scene_grid(params.get("grid"))
    contract_path = out_dir / "manju_scene_grid_contract.json"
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


def register_manju_scene_grid_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.manju_scene_grid_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "grid": {"type": "object"},
                },
                "required": ["grid"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "manju scene grid schema: contract-only shape of a "
                "scene grid with five cells, anchors, stationing "
                "option, and asset form; executed_here false."
            ),
        )
    )
    return ["video.manju_scene_grid_schema"]


__all__ = [
    "compile_manju_scene_grid",
    "register_manju_scene_grid_schema_capabilities_once",
]
