"""Visual anchor table gate (``qa.visual_anchor_table_gate``).

Before a rendered scene can be criticised, every element
that matters declares where it is supposed to sit: a named
anchor on a declared grid, one cell or one rectangular
area, with an optional scale. The table is the shared
vocabulary between the scene author and any later critic:
feedback that cannot name an anchor cannot be acted on,
and two anchors fighting for the same cells is a layout
defect found before a single frame is rendered.

The discipline: the grid is declared and bounded, element
names are unique, every cell and area lies inside the
grid with ordered corners, scale stays in a sane band,
and overlapping anchors fail unless both declare distinct
z-layers. The gate judges the table only; it renders
nothing and looks at no frame.

Clean-room restatement of the visual-anchor method in
showlab/Code2Video (MIT, Copyright (c) 2025 Anno Yanzhe
Chen; see ``CODE2VIDEO_ATTRIBUTION.md``). No upstream
code, prompt, grid image, or asset is copied; the anchor
vocabulary and checks here are hevi's own.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

MAX_GRID_COLS = 12
MAX_GRID_ROWS = 12
MIN_SCALE = 0.1
MAX_SCALE = 4.0
_CELL_RE = re.compile(r"^([A-Z])([1-9][0-9]?)$")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _parse_cell(text: Any, cols: int, rows: int) -> tuple[int, int] | None:
    if not isinstance(text, str):
        return None
    match = _CELL_RE.match(text.strip())
    if not match:
        return None
    col = ord(match.group(1)) - ord("A") + 1
    row = int(match.group(2))
    if col > cols or row > rows:
        return None
    return (col, row)


def check_visual_anchor_table(record: Any) -> dict[str, Any]:
    """Validate one visual anchor table record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the anchor table record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges tables; it renders nothing")
    if not isinstance(record.get("scene_id"), str) or not record["scene_id"]:
        return fail("scene_id_missing", "the table declares its scene")
    grid = record.get("grid")
    if not isinstance(grid, dict):
        return fail("grid_missing", "the grid is declared before any anchor")
    cols = grid.get("cols")
    rows = grid.get("rows")
    if not isinstance(cols, int) or isinstance(cols, bool) or not 1 <= cols <= MAX_GRID_COLS:
        return fail("grid_cols_invalid", "grid columns stay within the declared bound")
    if not isinstance(rows, int) or isinstance(rows, bool) or not 1 <= rows <= MAX_GRID_ROWS:
        return fail("grid_rows_invalid", "grid rows stay within the declared bound")
    anchors = record.get("anchors")
    if not isinstance(anchors, list) or not anchors:
        return fail("anchors_missing", "at least one anchor is declared")
    seen_elements: set[str] = set()
    placed: list[tuple[str, int, int, int, int, Any]] = []
    for anchor in anchors:
        if not isinstance(anchor, dict):
            return fail("anchor_not_object", "every anchor is an object")
        element = anchor.get("element")
        if not isinstance(element, str) or not element:
            return fail("element_missing", "every anchor names its element")
        if element in seen_elements:
            return fail("element_duplicated", f"element {element!r} anchors twice")
        seen_elements.add(element)
        cell = anchor.get("cell")
        area = anchor.get("area")
        if (cell is None) == (area is None):
            return fail(
                "anchor_position_ambiguous",
                "an anchor declares exactly one of cell or area",
            )
        if cell is not None:
            parsed = _parse_cell(cell, cols, rows)
            if parsed is None:
                return fail("cell_outside_grid", f"cell {cell!r} is not inside the grid")
            x0 = x1 = parsed[0]
            y0 = y1 = parsed[1]
        else:
            if not isinstance(area, str) or "-" not in area:
                return fail("area_malformed", "an area is written as two cells joined by a dash")
            start_text, _, end_text = area.partition("-")
            start = _parse_cell(start_text, cols, rows)
            end = _parse_cell(end_text, cols, rows)
            if start is None or end is None:
                return fail("area_outside_grid", f"area {area!r} is not inside the grid")
            if end[0] < start[0] or end[1] < start[1]:
                return fail("area_corners_unordered", "area corners run top-left to bottom-right")
            x0, y0 = start
            x1, y1 = end
        scale = anchor.get("scale_factor")
        if scale is not None and (not _is_number(scale) or not MIN_SCALE <= scale <= MAX_SCALE):
            return fail("scale_out_of_band", "anchor scale stays within the declared band")
        placed.append((element, x0, y0, x1, y1, anchor.get("z_layer")))
    for index, first in enumerate(placed):
        for second in placed[index + 1 :]:
            overlaps = (
                first[1] <= second[3]
                and second[1] <= first[3]
                and first[2] <= second[4]
                and second[2] <= first[4]
            )
            if not overlaps:
                continue
            layers = (first[5], second[5])
            if layers[0] is None or layers[1] is None or layers[0] == layers[1]:
                return fail(
                    "anchors_overlap",
                    f"anchors {first[0]!r} and {second[0]!r} share cells "
                    "without distinct z-layers",
                )
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
        "anchor_count": len(placed),
        "elements": sorted(seen_elements),
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_visual_anchor_table(params.get("record"))
    report_path = out_dir / "visual_anchor_table_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_visual_anchor_table_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.visual_anchor_table_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"record": {"type": "object"}},
                "required": ["record"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Visual anchor table gate: declared bounded grid, unique "
                "elements, cells and areas inside the grid, scale in band, "
                "overlaps only on distinct z-layers."
            ),
        )
    )
    return ["qa.visual_anchor_table_gate"]


__all__ = [
    "MAX_GRID_COLS",
    "MAX_GRID_ROWS",
    "MAX_SCALE",
    "MIN_SCALE",
    "check_visual_anchor_table",
    "register_visual_anchor_table_gate_capabilities_once",
]
