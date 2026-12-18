"""Review contact sheet schema.

Capability ``video.ugc_review_contact_sheet_schema``.
Fake-level contract for one review contact sheet
record: both reference images, the frame count, the
grid, and the three verdict fields. The contract
certifies the shape of the record only: it does not
pull frames, tile images, or judge identity or
product match. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the review-sheet contract
found in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``).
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
from hevi.capabilities.ugc_review_contact_sheet_gate import VERDICTS

_Registered = False


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def compile_ugc_review_contact_sheet(plan: Any) -> dict[str, Any]:
    """Compile one review contact sheet contract.

    ``plan`` carries ``mother_image_ref``,
    ``product_image_ref``, ``frame_timestamps_s`` (a
    non-empty list), ``grid`` (cols and rows), and
    ``identity_verdict`` / ``product_verdict`` /
    ``overall_verdict`` fields. Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("ugc review contact sheet plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    if not _non_empty_str(plan.get("mother_image_ref")):
        raise CapabilityError("the mother image reference must be named")
    if not _non_empty_str(plan.get("product_image_ref")):
        raise CapabilityError("the product image reference must be named")
    frames = plan.get("frame_timestamps_s")
    if not isinstance(frames, list) or not frames:
        raise CapabilityError("at least one frame timestamp must be declared")
    grid = plan.get("grid")
    if not isinstance(grid, dict) or "cols" not in grid or "rows" not in grid:
        raise CapabilityError("the tile grid cols and rows must be declared")
    for field in ("identity_verdict", "product_verdict", "overall_verdict"):
        if plan.get(field) not in VERDICTS:
            raise CapabilityError(f"{field} must be pass or fail")
    return {
        "contract": "ugc-review-contact-sheet-v1",
        "frame_count": len(frames),
        "grid": {"cols": grid["cols"], "rows": grid["rows"]},
        "identity_verdict": plan["identity_verdict"],
        "product_verdict": plan["product_verdict"],
        "overall_verdict": plan["overall_verdict"],
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_ugc_review_contact_sheet(params.get("plan"))
    contract_path = out_dir / "ugc_review_contact_sheet_contract.json"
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


def register_ugc_review_contact_sheet_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.ugc_review_contact_sheet_schema",
            kind="video",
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
            layer="obase",
            description=(
                "review contact sheet schema: contract-only shape of a "
                "frame tile record with both reference images, grid, "
                "and separate verdict fields; executed_here false."
            ),
        )
    )
    return ["video.ugc_review_contact_sheet_schema"]


__all__ = [
    "compile_ugc_review_contact_sheet",
    "register_ugc_review_contact_sheet_schema_capabilities_once",
]
