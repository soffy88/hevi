"""Head fitting gate (``qa.head_fitting_gate``).

Fitting a parametric head to reference images or video is
an identity-replication capability, so the discipline is
stricter than the geometry: every input shares the one
identity, per-input landmark uncertainty is recorded and
an over-threshold input is refused instead of fitted
anyway, anatomical constraints and (for video) temporal
smoothing are declared, and a real person's photo or
video passes the hevi portrait authorization gate first.
The kids line never fits a real person. Face-swap and
clone routes are never a fitting purpose. No upstream
weights or sample material is carried over.

Clean-room restatement; see ``GNM_ATTRIBUTION.md``.
The gate judges fitting records; it fits nothing.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

MAX_UNCERTAINTY = 0.30
MAX_RESIDUAL = 0.05
SUBJECT_KINDS = frozenset({"synthetic", "real_person"})
LINES = frozenset({"general", "kids"})
REFUSED_PURPOSES = frozenset({"face_swap", "identity_clone", "voice_clone"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})


def _unit_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and 0.0 <= value <= 1.0
    )


def check_head_fitting(record: Any) -> dict[str, Any]:
    """Validate one head fitting declaration."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the fitting record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records only")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "no key or secret ever enters the record")
    if record.get("purpose") in REFUSED_PURPOSES:
        return fail("refused_purpose", "face-swap and clone routes are never a purpose")
    fit_id = record.get("fit_id")
    if not isinstance(fit_id, str) or not fit_id:
        return fail("fit_id_missing", "the fitting declares a fit_id")
    line = record.get("line", "general")
    if line not in LINES:
        return fail("line_unknown", "the line is general or kids")
    subject_kind = record.get("subject_kind")
    if subject_kind not in SUBJECT_KINDS:
        return fail("subject_kind_unknown", "the subject is synthetic or real_person")
    if line == "kids" and subject_kind == "real_person":
        return fail(
            "kids_real_person_refused",
            "the kids line never fits a real person",
        )
    if subject_kind == "real_person":
        authorization = record.get("portrait_authorization")
        if not isinstance(authorization, dict) or authorization.get("granted") is not True:
            return fail(
                "portrait_authorization_missing",
                "a real person passes the portrait authorization gate first",
            )
        scopes = authorization.get("scopes")
        if not isinstance(scopes, list) or "head_fitting" not in scopes:
            return fail(
                "portrait_scope_missing",
                "the authorization scope covers head_fitting",
            )
    identity_id = record.get("identity_id")
    if not isinstance(identity_id, str) or not identity_id:
        return fail("identity_id_missing", "the fitting names the one identity_id")
    if record.get("shared_identity") is not True:
        return fail(
            "identity_not_shared",
            "all inputs share the one identity",
        )
    inputs = record.get("inputs")
    if not isinstance(inputs, list) or not inputs:
        return fail("inputs_missing", "the fitting declares at least one input")
    seen: set[str] = set()
    for item in inputs:
        if not isinstance(item, dict) or not isinstance(item.get("input_id"), str):
            return fail("input_invalid", "every input names an input_id")
        if item["input_id"] in seen:
            return fail("input_duplicated", f"input {item['input_id']} declared twice")
        seen.add(item["input_id"])
        if item.get("identity_id") != identity_id:
            return fail(
                "input_identity_mismatch",
                "every input belongs to the one shared identity",
            )
        uncertainty = item.get("uncertainty")
        if not _unit_number(uncertainty):
            return fail(
                "uncertainty_missing",
                "per-input landmark uncertainty is recorded in [0, 1]",
            )
        if uncertainty > MAX_UNCERTAINTY:
            return fail(
                "uncertainty_over_threshold",
                "an over-threshold input is refused, not fitted anyway",
            )
    constraints = record.get("anatomical_constraints")
    if not isinstance(constraints, list) or not constraints:
        return fail(
            "anatomical_constraints_missing",
            "anatomical constraints are declared",
        )
    if (record.get("input_kind") == "video" or len(inputs) > 1) and (
        record.get("temporal_smoothing") is not True
    ):
        return fail(
            "temporal_smoothing_missing",
            "multi-input and video fitting declare temporal smoothing",
        )
    residual = record.get("residual")
    if residual is not None:
        if not _unit_number(residual):
            return fail("residual_invalid", "the fitting residual is recorded in [0, 1]")
        if residual > MAX_RESIDUAL:
            return fail(
                "residual_over_threshold",
                "an over-threshold residual does not pass as fitted",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_head_fitting(params.get("record"))
    report_path = out_dir / "head_fitting_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_head_fitting_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.head_fitting_gate",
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
                "Head fitting gate: one shared identity across "
                "inputs, recorded uncertainty with refusal over "
                "threshold, anatomical constraints and temporal "
                "smoothing declared, real persons pass portrait "
                "authorization first, kids line never fits a "
                "real person, swap and clone purposes refused."
            ),
        )
    )
    return ["qa.head_fitting_gate"]


__all__ = [
    "LINES",
    "MAX_RESIDUAL",
    "MAX_UNCERTAINTY",
    "REFUSED_PURPOSES",
    "SECRET_FIELDS",
    "SUBJECT_KINDS",
    "check_head_fitting",
    "register_head_fitting_gate_capabilities_once",
]
