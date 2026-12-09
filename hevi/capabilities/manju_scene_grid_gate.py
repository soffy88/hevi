"""Manju scene grid gate (``qa.manju_scene_grid_gate``).

A scene is locked with a five-cell grid on a 16:9
board: one wide aerial cell taking the left two
thirds, and four equal cells down the right third for
front, back, left, and right. Exactly five cells, no
sixth, and the right four must be locatable inside
the aerial view. The board is pure scene: no people,
no shadows of people, no animals. One light is
shared across all five cells, with a direction, a
colour temperature, and a ratio. Named anchors
(furniture and fixtures with fixed positions) are
restated in full from the second segment onward; a
shorthand reference to an earlier segment is not a
restatement. Stationing is one plan only: C (a single
master image), C+ (a template image plus a white
model image), or C++ (one merged real-scene image,
which needs its three roof locks: a fully enclosed
room, a roof anchor in up-shots, and a ban on
open-top leakage). The asset form is M0, M1, or M2,
and no form may claim a verification that never
happened.

Clean-room restatement of the scene-grid method
measured in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``). This gate judges
the shape and the discipline of a scene grid. It
renders no video, calls no model, and spends nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

# The five cells: one aerial, four directions.
CELL_VIEWS = frozenset({"aerial", "front", "back", "left", "right"})
CELL_ORDER = ("aerial", "front", "back", "left", "right")

# Grid content modes: A single scene across cameras,
# B several sub-areas.
GRID_MODES = frozenset({"A", "B"})

# Stationing plans, mutually exclusive.
STATIONING_PLANS = frozenset({"C", "C+", "C++"})

# Asset forms: M0 prompt only, M1 numbered placeholder,
# M2 in the library.
FORMS = frozenset({"M0", "M1", "M2"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def check_manju_scene_grid(grid: Any) -> dict[str, Any]:
    """Validate a scene grid.

    Verdicts are ``pass`` / ``fail`` only. The grid fails
    when it is not an object, is not 16:9, does not carry
    exactly the five cells aerial, front, back, left, and
    right, shows a person or an animal, splits the light
    across cells, names no anchors, leans on a shorthand
    reference from the second segment onward, picks two
    stationing plans at once, misses the images or roof
    locks its stationing plan needs, or breaks the form
    rules or claims a verification that never happened.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(grid, dict):
        return fail("grid_not_object", "grid must be a JSON object")
    if grid.get("aspect") != "16:9":
        return fail("aspect_not_16_9", "the scene grid is a 16:9 board")
    if grid.get("mode") not in GRID_MODES:
        return fail(
            "grid_mode_unknown",
            "grid mode must be A (one scene, several cameras) or B (several sub-areas)",
        )
    cells = grid.get("cells")
    if not isinstance(cells, list) or len(cells) != 5:
        return fail(
            "cell_count_wrong",
            "the grid carries exactly five cells, no more, no fewer",
        )
    views = []
    for index, cell in enumerate(cells):
        if not isinstance(cell, dict):
            return fail("cell_not_object", f"cell {index} must be an object")
        view = cell.get("view")
        if view not in CELL_VIEWS:
            return fail(
                "cell_view_unknown",
                f"cell {index} view must be one of {sorted(CELL_VIEWS)}",
            )
        views.append(view)
        if not _non_empty(cell.get("description")):
            return fail(
                "cell_description_missing",
                f"cell {index} needs a description",
            )
    if views != list(CELL_ORDER):
        return fail(
            "cell_order_wrong",
            "cells run aerial, front, back, left, right in order",
        )
    if grid.get("has_people") is True or grid.get("has_animals") is True:
        return fail(
            "grid_not_pure_scene",
            "the grid is pure scene: no people, no animals",
        )
    if grid.get("cross_locatable") is not True:
        return fail(
            "cells_not_locatable",
            "the right four cells must be locatable inside the aerial cell",
        )
    light = grid.get("shared_light")
    if not isinstance(light, dict):
        return fail(
            "shared_light_missing",
            "all five cells share one light",
        )
    if not _non_empty(light.get("direction")):
        return fail(
            "light_direction_missing",
            "the shared light needs a direction",
        )
    color_temp = light.get("color_temp_k")
    if not isinstance(color_temp, int) or not 2000 <= color_temp <= 10000:
        return fail(
            "light_color_temp_out_of_range",
            "the shared light colour temperature must sit between 2000K and 10000K",
        )
    if not _non_empty(light.get("ratio")):
        return fail(
            "light_ratio_missing",
            "the shared light needs a ratio",
        )
    if light.get("consistent_across_cells") is not True:
        return fail(
            "light_inconsistent",
            "the light direction must match across all five cells",
        )
    anchors = grid.get("anchors")
    if not isinstance(anchors, list) or not anchors:
        return fail(
            "anchors_missing",
            "at least one named anchor must be fixed in place",
        )
    for index, anchor in enumerate(anchors):
        if not isinstance(anchor, dict):
            return fail("anchor_not_object", f"anchor {index} must be an object")
        if not _non_empty(anchor.get("name")):
            return fail(
                "anchor_name_missing",
                f"anchor {index} needs a name",
            )
        if not _non_empty(anchor.get("position")):
            return fail(
                "anchor_position_missing",
                f"anchor {index} needs a fixed position",
            )
    segment_index = grid.get("segment_index", 1)
    if (
        isinstance(segment_index, int)
        and segment_index >= 2
        and grid.get("anchors_fully_restated") is not True
    ):
        return fail(
            "anchors_not_restated",
            "from the second segment onward the anchor list "
            "must be restated in full, never by shorthand",
        )
    if grid.get("anchor_reference_shorthand") is True:
        return fail(
            "anchor_shorthand_refused",
            "an anchor list is never referenced by shorthand",
        )
    if (
        grid.get("chinese_labels_failed") is True
        and grid.get("number_labels_with_table") is not True
    ):
        return fail(
            "label_fallback_missing",
            "when Chinese cell labels fail to render, the grid "
            "falls back to numbers 1-5 plus a table outside "
            "the image",
        )
    stationing = grid.get("stationing")
    stationing_options = grid.get("stationing_options")
    if isinstance(stationing_options, list) and len(stationing_options) > 1:
        return fail(
            "stationing_not_exclusive",
            "stationing is one plan only; C, C+, and C++ are mutually exclusive",
        )
    if stationing is not None:
        if stationing not in STATIONING_PLANS:
            return fail(
                "stationing_unknown",
                "stationing must be C, C+, or C++",
            )
        if stationing == "C" and not _non_empty(grid.get("master_image")):
            return fail(
                "stationing_c_master_missing",
                "plan C needs its master image",
            )
        if stationing == "C+":
            if not _non_empty(grid.get("template_image")):
                return fail(
                    "stationing_c_plus_template_missing",
                    "plan C+ needs its template image",
                )
            if not _non_empty(grid.get("white_model_image")):
                return fail(
                    "stationing_c_plus_model_missing",
                    "plan C+ needs its white model image",
                )
        if stationing == "C++":
            if not _non_empty(grid.get("merged_image")):
                return fail(
                    "stationing_c_plus_plus_image_missing",
                    "plan C++ needs its merged real-scene image",
                )
            roof_locks = grid.get("roof_locks")
            if not isinstance(roof_locks, list) or len(roof_locks) != 3:
                return fail(
                    "stationing_c_plus_plus_roof_locks_missing",
                    "plan C++ needs exactly its three roof locks",
                )
            for lock in roof_locks:
                if not _non_empty(lock):
                    return fail(
                        "stationing_c_plus_plus_roof_lock_empty",
                        "each roof lock must be stated",
                    )
    form = grid.get("form")
    if form not in FORMS:
        return fail("form_unknown", "form must be M0, M1, or M2")
    if form in {"M0", "M1"} and grid.get("claims_verified") is True:
        return fail(
            "false_verification_claim",
            "M0 and M1 hold no image; no verification may be claimed",
        )
    if form == "M0" and grid.get("image_refs"):
        return fail(
            "m0_carries_image_refs",
            "form M0 must carry no image numbers",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_manju_scene_grid(params.get("grid"))
    report_path = out_dir / "manju_scene_grid_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_manju_scene_grid_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.manju_scene_grid_gate",
            kind="line",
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
            layer="oskill",
            description=(
                "manju scene grid gate: exactly five cells on a "
                "16:9 board, pure scene with no people, one shared "
                "light, anchors restated in full from segment two, "
                "stationing C/C+/C++ mutually exclusive, asset form "
                "M0/M1/M2 with no false verification claims."
            ),
        )
    )
    return ["qa.manju_scene_grid_gate"]


__all__ = [
    "CELL_ORDER",
    "CELL_VIEWS",
    "FORMS",
    "GRID_MODES",
    "STATIONING_PLANS",
    "check_manju_scene_grid",
    "register_manju_scene_grid_gate_capabilities_once",
]
