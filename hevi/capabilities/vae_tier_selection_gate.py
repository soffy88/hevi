"""VAE tier selection gate (``qa.vae_tier_selection_gate``).

Discipline for one decoder-tier selection record: tiers carry
hevi's own names, never upstream product names; each tier
declares speed, sharpness, and VRAM figures; selection rests
on a controlled A/B where input, seed, and hardware stay
fixed and only the tier varies; the chosen tier has an A/B
run behind it and the conclusion carries its evidence and
date.

Clean-room restatement; see ``LOCAVATAR_ATTRIBUTION.md``.
The gate judges selection records; it decodes nothing.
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

UPSTREAM_TIER_NAMES = frozenset({"fast8", "sol-24l", "full", "full 36l"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_vae_tier_selection(record: Any) -> dict[str, Any]:
    """Validate one VAE tier selection record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the selection record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it decodes nothing")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "keys and secrets never enter a selection record")
    tiers = record.get("tiers")
    if not isinstance(tiers, list) or len(tiers) < 2:
        return fail("tiers_too_few", "at least two tiers are declared for a selection")
    tier_names = set()
    for tier in tiers:
        if not isinstance(tier, dict) or not isinstance(tier.get("name"), str) or not tier["name"]:
            return fail("tier_name_missing", "every tier carries a name")
        if tier["name"].strip().lower() in UPSTREAM_TIER_NAMES:
            return fail(
                "upstream_tier_name",
                "tiers carry hevi's own names, never upstream product names",
            )
        if tier["name"] in tier_names:
            return fail("tier_name_duplicate", "tier names are unique")
        tier_names.add(tier["name"])
        for field in ("speed_ms", "sharpness_score", "vram_gib"):
            if not _is_number(tier.get(field)) or tier[field] < 0:
                return fail(
                    "tier_figures_missing",
                    "every tier declares speed, sharpness, and VRAM figures",
                )
    runs = record.get("ab_runs")
    if not isinstance(runs, list) or len(runs) < 2:
        return fail("ab_runs_too_few", "a controlled A/B needs at least two runs")
    control: Any = None
    run_tiers = set()
    for run in runs:
        if not isinstance(run, dict) or run.get("tier") not in tier_names:
            return fail("ab_run_tier_unknown", "every A/B run names a declared tier")
        run_tiers.add(run["tier"])
        fixed = (run.get("input_id"), run.get("seed"), run.get("hardware"))
        if not fixed[0] or fixed[1] is None or not fixed[2]:
            return fail(
                "ab_control_undeclared",
                "every A/B run declares input, seed, and hardware",
            )
        if control is None:
            control = fixed
        elif fixed != control:
            return fail(
                "ab_not_controlled",
                "input, seed, and hardware stay fixed; only the tier varies",
            )
    if len(run_tiers) < 2:
        return fail("ab_single_tier", "the A/B compares at least two distinct tiers")
    selection = record.get("selection")
    if not isinstance(selection, dict) or selection.get("tier") not in tier_names:
        return fail("selection_tier_unknown", "the selection names a declared tier")
    if selection["tier"] not in run_tiers:
        return fail("selection_without_run", "the chosen tier has an A/B run behind it")
    evidence = selection.get("evidence")
    if not isinstance(evidence, str) or not evidence:
        return fail("selection_evidence_missing", "the conclusion carries its evidence")
    decided_on = selection.get("decided_on")
    if not isinstance(decided_on, str) or not decided_on:
        return fail("selection_date_missing", "the conclusion carries its date")
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_vae_tier_selection(params.get("record"))
    report_path = out_dir / "vae_tier_selection_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_vae_tier_selection_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.vae_tier_selection_gate",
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
                "VAE tier selection gate: hevi's own tier "
                "names, speed/sharpness/VRAM figures per tier, "
                "controlled A/B with input, seed, and hardware "
                "fixed, chosen tier backed by a run, conclusion "
                "carries evidence and date."
            ),
        )
    )
    return ["qa.vae_tier_selection_gate"]


__all__ = [
    "SECRET_FIELDS",
    "UPSTREAM_TIER_NAMES",
    "check_vae_tier_selection",
    "register_vae_tier_selection_gate_capabilities_once",
]
