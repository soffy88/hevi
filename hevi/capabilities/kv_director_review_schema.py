"""KV-to-video director review schema (``video.kv_director_review_schema``).

Fake-level contract for one director review record: the
list of issues, each with a dimension, a symptom, an
evidence type, a decision, and a priority. The contract
certifies the shape of the record only: it does not
judge causes, decisions, scope, or the stop rule. Every
compiled contract declares ``executed_here: false`` and
``output_file: None``.

Clean-room restatement of the review contract found in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.kv_director_review_gate import (
    DECISIONS,
    DIMENSIONS,
    EVIDENCE_LABELS,
    EVIDENCE_TYPES,
    PRIORITIES,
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


def compile_kv_director_review(review: Any) -> dict[str, Any]:
    """Compile one director review contract.

    ``review`` carries ``issues`` (a non-empty list of
    issue objects with a dimension, a non-empty symptom,
    an evidence type, a decision, a priority, and an
    evidence label). Raises :class:`CapabilityError` on
    any shape violation. The returned contract records
    that nothing was executed here.
    """
    if not isinstance(review, dict):
        raise CapabilityError("kv director review must be an object")
    if review.get("executed_here") is True:
        raise CapabilityError("review claims are refused here; this contract builds nothing")
    issues = review.get("issues")
    if not isinstance(issues, list) or not issues:
        raise CapabilityError("at least one issue must be recorded")
    for issue in issues:
        if not isinstance(issue, dict):
            raise CapabilityError("every issue must be an object")
        if issue.get("dimension") not in DIMENSIONS:
            raise CapabilityError("issue dimension is unknown")
        if not _non_empty(issue.get("symptom")):
            raise CapabilityError("every issue needs an observed symptom")
        if issue.get("evidence_type") not in EVIDENCE_TYPES:
            raise CapabilityError("issue evidence_type is unknown")
        if issue.get("decision") not in DECISIONS:
            raise CapabilityError("issue decision is unknown")
        if issue.get("priority") not in PRIORITIES:
            raise CapabilityError("issue priority is unknown")
        if issue.get("evidence_label") not in EVIDENCE_LABELS:
            raise CapabilityError("issue evidence_label is unknown")
    return {
        "contract": "kv-director-review-v1",
        "issue_count": len(issues),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_kv_director_review(params.get("review"))
    contract_path = out_dir / "kv_director_review_contract.json"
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


def register_kv_director_review_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.kv_director_review_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "review": {"type": "object"},
                },
                "required": ["review"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "kv-to-video director review schema: contract-only shape "
                "of a review record with issues carrying dimension, "
                "symptom, evidence type, decision, priority, and "
                "evidence label; executed_here false."
            ),
        )
    )
    return ["video.kv_director_review_schema"]


__all__ = [
    "compile_kv_director_review",
    "register_kv_director_review_schema_capabilities_once",
]
