"""Review contact sheet gate.

Capability ``qa.ugc_review_contact_sheet_gate``. A
generated segment is reviewed against evidence, not
against memory: frames pulled from the segment are
tiled into one contact sheet beside the mother image
and the product image, so identity drift and product
warping are judged side by side in a single artifact.
The gate judges the declared sheet record: both
reference images named, frame timestamps inside the
segment and in order, enough frames to see drift, a
grid that fits the frame count, and verdict fields
for identity and product recorded separately. A sheet
that claims a pass while either verdict field says
fail is refused. The gate runs no ffmpeg and reads no
media; it judges the record of the sheet.

Clean-room restatement of the review-sheet method
measured in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``).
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

VERDICTS = frozenset({"pass", "fail"})
MIN_FRAMES = 3


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_ugc_review_contact_sheet(plan: Any) -> dict[str, Any]:
    """Validate one review contact sheet record.

    Verdicts are ``pass`` / ``fail`` only. The record
    fails when it is not an object, when the mother
    image or product image reference is missing, when
    the segment duration is not positive, when fewer
    than three frames are declared, when a frame
    timestamp falls outside the segment or the
    timestamps are not increasing, when the grid
    cannot hold the frames plus both references, when
    identity or product verdict fields are missing or
    unknown, or when the overall verdict claims pass
    while a field verdict is fail.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(plan, dict):
        return fail("plan_not_object", "plan must be a JSON object")
    if not _non_empty_str(plan.get("mother_image_ref")):
        return fail(
            "mother_image_missing",
            "the sheet tiles frames beside the mother image; name it",
        )
    if not _non_empty_str(plan.get("product_image_ref")):
        return fail(
            "product_image_missing",
            "the sheet tiles frames beside the product image; name it",
        )
    duration = plan.get("segment_duration_s")
    if not _is_number(duration) or duration <= 0:
        return fail(
            "segment_duration_missing",
            "segment_duration_s must be a positive number",
        )
    frames = plan.get("frame_timestamps_s")
    if not isinstance(frames, list) or len(frames) < MIN_FRAMES:
        return fail(
            "frames_too_few",
            f"at least {MIN_FRAMES} frames are pulled so drift is visible",
        )
    previous = None
    for stamp in frames:
        if not _is_number(stamp) or stamp < 0 or stamp > duration:
            return fail(
                "frame_timestamp_outside_segment",
                "every frame timestamp falls inside the segment",
            )
        if previous is not None and stamp <= previous:
            return fail(
                "frame_timestamps_not_increasing",
                "frame timestamps are declared in increasing order",
            )
        previous = stamp
    grid = plan.get("grid")
    if not isinstance(grid, dict):
        return fail("grid_missing", "the tile grid must be declared")
    cols = grid.get("cols")
    rows = grid.get("rows")
    if (
        not _is_number(cols)
        or not _is_number(rows)
        or int(cols) != cols
        or int(rows) != rows
        or cols < 1
        or rows < 1
    ):
        return fail(
            "grid_invalid",
            "grid cols and rows are positive integers",
        )
    if cols * rows < len(frames) + 2:
        return fail(
            "grid_too_small",
            "the grid holds every frame plus the mother and product reference tiles",
        )
    for field in ("identity_verdict", "product_verdict", "overall_verdict"):
        if plan.get(field) not in VERDICTS:
            return fail(
                "verdict_field_unknown",
                f"{field} must be pass or fail, recorded separately",
            )
    if plan["overall_verdict"] == "pass" and (
        plan["identity_verdict"] == "fail" or plan["product_verdict"] == "fail"
    ):
        return fail(
            "overall_pass_contradicts_fields",
            "identity or product failed; the sheet cannot claim an overall pass",
        )
    if not _non_empty_str(plan.get("reviewer")):
        return fail(
            "reviewer_missing",
            "the sheet names who judged it",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_ugc_review_contact_sheet(params.get("plan"))
    report_path = out_dir / "ugc_review_contact_sheet_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_ugc_review_contact_sheet_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.ugc_review_contact_sheet_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "review contact sheet gate: segment frames tiled beside "
                "the mother and product images, timestamps inside the "
                "segment and increasing, grid fits frames plus both "
                "references, identity and product verdicts separate."
            ),
        )
    )
    return ["qa.ugc_review_contact_sheet_gate"]


__all__ = [
    "MIN_FRAMES",
    "VERDICTS",
    "check_ugc_review_contact_sheet",
    "register_ugc_review_contact_sheet_gate_capabilities_once",
]
