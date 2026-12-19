"""Review symptom schema (``video.review_symptom_schema``).

Fake-level contract for one review symptom record: the
fps, the reviewed frame count, the finding count, and
the symptom classes present, kept as separate fields
because a clean review and an unreviewed film both
have zero findings and only the reviewed span tells
them apart. The contract certifies the shape of the
record only: it does not judge verification methods or
evidence. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the review symptom contract
found in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``).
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
from hevi.capabilities.review_symptom_gate import SYMPTOMS

_Registered = False


def compile_review_symptoms(plan: Any) -> dict[str, Any]:
    """Compile one review symptom contract.

    ``plan`` carries ``fps`` (positive),
    ``reviewed_frames`` (positive count), and
    ``findings`` (list, may be empty, with ids and
    known symptom classes). Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("review symptom record must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    fps = plan.get("fps")
    if not isinstance(fps, (int, float)) or isinstance(fps, bool) or fps <= 0:
        raise CapabilityError("the review needs a positive fps")
    reviewed = plan.get("reviewed_frames")
    if not isinstance(reviewed, int) or isinstance(reviewed, bool) or reviewed <= 0:
        raise CapabilityError("the review declares how many frames were reviewed")
    findings = plan.get("findings")
    if not isinstance(findings, list):
        raise CapabilityError("findings are declared as a list, empty when clean")
    finding_ids: set[str] = set()
    symptom_classes: set[str] = set()
    for finding in findings:
        if not isinstance(finding, dict) or not isinstance(finding.get("finding_id"), str):
            raise CapabilityError("every finding needs a finding_id")
        if finding["finding_id"] in finding_ids:
            raise CapabilityError(f"finding {finding['finding_id']} is declared twice")
        finding_ids.add(finding["finding_id"])
        if finding.get("symptom") not in SYMPTOMS:
            raise CapabilityError("symptom is one of the named fault classes")
        symptom_classes.add(finding["symptom"])
    return {
        "contract": "review-symptom-v1",
        "fps": fps,
        "reviewed_frames": reviewed,
        "finding_count": len(findings),
        "symptom_classes": sorted(symptom_classes),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_review_symptoms(params.get("plan"))
    contract_path = out_dir / "review_symptom_contract.json"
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


def register_review_symptom_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.review_symptom_schema",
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
                "Review symptom schema: contract-only shape of fps, "
                "reviewed frame count, finding count, and symptom "
                "classes kept separate; executed_here false."
            ),
        )
    )
    return ["video.review_symptom_schema"]


__all__ = [
    "compile_review_symptoms",
    "register_review_symptom_schema_capabilities_once",
]
