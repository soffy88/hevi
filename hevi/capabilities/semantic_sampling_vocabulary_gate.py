"""Semantic sampling vocabulary gate.

Capability: ``qa.semantic_sampling_vocabulary_gate``.

Sampling expression or identity parameters from semantic
labels is only reproducible when the vocabulary is hevi's
own declaration, every entry states its sampling range and
verification date, and the sampling run declares its seed
and scope. Identity sampling never targets replicating a
real person, and a stale vocabulary entry never routes a
sampling run. No upstream label list or sampling weights
are carried over; labels here are declared by hevi.

Clean-room restatement; see ``GNM_ATTRIBUTION.md``.
The gate judges vocabulary declarations; it samples nothing.
"""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

ENTRY_KINDS = frozenset({"expression", "identity"})
REFUSED_PURPOSES = frozenset(
    {"real_person_replication", "face_swap", "identity_clone", "voice_clone"}
)
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})
MAX_ENTRY_AGE_DAYS = 180


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def check_semantic_sampling_vocabulary(record: Any) -> dict[str, Any]:
    """Validate one semantic sampling vocabulary declaration."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the vocabulary record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records only")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "no key or secret ever enters the record")
    if record.get("purpose") in REFUSED_PURPOSES:
        return fail(
            "refused_purpose",
            "sampling never replicates a real person or clones an identity",
        )
    vocabulary_id = record.get("vocabulary_id")
    if not isinstance(vocabulary_id, str) or not vocabulary_id:
        return fail("vocabulary_id_missing", "the vocabulary declares a vocabulary_id")
    if record.get("declared_by") != "hevi":
        return fail(
            "vocabulary_not_own",
            "the vocabulary is hevi's own declaration, not a carried list",
        )
    as_of = _parse_date(record.get("as_of"))
    if as_of is None:
        return fail("as_of_missing", "the record declares the date it is read as of")
    entries = record.get("entries")
    if not isinstance(entries, list) or not entries:
        return fail("entries_missing", "the vocabulary declares at least one entry")
    by_label: dict[str, dict[str, Any]] = {}
    ages: dict[str, int] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("label"), str):
            return fail("entry_invalid", "every entry names a label")
        label = entry["label"]
        if label in by_label:
            return fail("label_duplicated", f"label {label} declared twice")
        by_label[label] = entry
        if entry.get("kind") not in ENTRY_KINDS:
            return fail("entry_kind_unknown", "entry kind is expression or identity")
        if entry.get("purpose") in REFUSED_PURPOSES:
            return fail(
                "refused_purpose",
                "an identity entry never targets a real person",
            )
        sample_range = entry.get("range")
        if (
            not isinstance(sample_range, list)
            or len(sample_range) != 2
            or not all(_finite_number(bound) for bound in sample_range)
            or sample_range[0] >= sample_range[1]
        ):
            return fail(
                "range_invalid",
                f"entry {label} declares a sampling range [min, max] with min < max",
            )
        verified_on = _parse_date(entry.get("verified_on"))
        if verified_on is None:
            return fail(
                "entry_unverified",
                f"entry {label} carries a verification date",
            )
        age = (as_of - verified_on).days
        if age < 0:
            return fail("entry_from_future", f"entry {label} verified after the read date")
        ages[label] = age
    sampling = record.get("sampling")
    if sampling is not None:
        if not isinstance(sampling, dict):
            return fail("sampling_not_object", "the sampling run is an object")
        seed = sampling.get("seed")
        if not isinstance(seed, int) or isinstance(seed, bool):
            return fail("seed_missing", "the sampling run declares its seed")
        scope = sampling.get("scope")
        if not isinstance(scope, list) or not scope:
            return fail("scope_missing", "the sampling run declares its label scope")
        for label in scope:
            entry = by_label.get(label)
            if entry is None:
                return fail("scope_label_unknown", f"scope label {label!r} is not declared")
            if ages[label] > MAX_ENTRY_AGE_DAYS:
                return fail(
                    "stale_entry_sampled",
                    "a stale vocabulary entry never routes a sampling run",
                )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_semantic_sampling_vocabulary(params.get("record"))
    report_path = out_dir / "semantic_sampling_vocabulary_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_semantic_sampling_vocabulary_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.semantic_sampling_vocabulary_gate",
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
                "Semantic sampling vocabulary gate: hevi's own "
                "declared labels with sampling ranges and "
                "verification dates, seed and scope declared, "
                "stale entries never route sampling, identity "
                "sampling never replicates a real person."
            ),
        )
    )
    return ["qa.semantic_sampling_vocabulary_gate"]


__all__ = [
    "ENTRY_KINDS",
    "MAX_ENTRY_AGE_DAYS",
    "REFUSED_PURPOSES",
    "SECRET_FIELDS",
    "check_semantic_sampling_vocabulary",
    "register_semantic_sampling_vocabulary_gate_capabilities_once",
]
