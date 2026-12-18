"""Model price table gate (``qa.model_price_table_gate``).

A curated price table is useful only while its numbers are
honest about their age. Each entry names the model, the
provider, the billing unit, the unit price, and the currency
-- and, just as load-bearing, the date the price was verified
and the source it was verified against. An entry past its
staleness window is marked stale in the report; a stale or
unverified entry may sit in the table as a reference, but it
may not drive a gating decision, because a budget gate fed a
stale price approves spending that no longer matches the
bill. Duplicate rows for one model and unit are refused so
two prices never compete silently. Vendor-published numbers
enter this table only after verification, never by copying a
marketing page.

Clean-room restatement of the price-preset structure
measured in the upstream read-only checkout (see
``OPENDESIGN_TV_ATTRIBUTION.md``). No price is copied from
upstream, no provider is contacted, and nothing is spent.
"""

from __future__ import annotations

import json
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

BILLING_UNITS = (
    "per_second",
    "per_image",
    "per_clip",
    "per_1k_tokens",
    "per_1k_chars",
    "per_minute",
)
DEFAULT_STALE_AFTER_DAYS = 30


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def check_model_price_table(plan: Any) -> dict[str, Any]:
    """Validate a price table. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "price table must be an object")
    as_of = _parse_date(plan.get("as_of"))
    if as_of is None:
        return fail(
            "as_of_missing",
            "the table is judged as of a named date, not whenever",
        )
    entries = plan.get("entries")
    if not isinstance(entries, list) or not entries:
        return fail("entries_missing", "the table needs at least one entry")
    seen: set[tuple[str, str]] = set()
    stale_models: list[str] = []
    gating_count = 0
    for entry in entries:
        if not isinstance(entry, dict):
            return fail("entry_not_object", "every entry must be an object")
        model = entry.get("model_id")
        if not _non_empty(model) or not _non_empty(entry.get("provider")):
            return fail(
                "entry_identity_missing",
                "every entry names its model and provider",
            )
        unit = entry.get("unit")
        if unit not in BILLING_UNITS:
            return fail("unit_unknown", "the billing unit must be a known unit")
        if (str(model), str(unit)) in seen:
            return fail(
                "entry_duplicate",
                "one price per model and unit; two never compete silently",
            )
        seen.add((str(model), str(unit)))
        price = entry.get("unit_price")
        if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
            return fail("price_invalid", "the unit price is a positive number")
        if not _non_empty(entry.get("currency")):
            return fail("currency_missing", "every price names its currency")
        verified_on = _parse_date(entry.get("verified_on"))
        verified = verified_on is not None and _non_empty(entry.get("source"))
        stale_after = entry.get("stale_after_days", DEFAULT_STALE_AFTER_DAYS)
        if not isinstance(stale_after, int) or isinstance(stale_after, bool) or stale_after < 1:
            return fail(
                "staleness_window_invalid",
                "the staleness window is a positive day count",
            )
        stale = verified_on is not None and (as_of - verified_on).days > stale_after
        if stale:
            stale_models.append(str(model))
        if entry.get("used_for_gating"):
            gating_count += 1
            if not verified:
                return fail(
                    "unverified_price_gates",
                    "an unverified price may be a reference, never a gating criterion",
                )
            if stale:
                return fail(
                    "stale_price_gates",
                    "a stale price may be a reference, never a gating "
                    "criterion; re-verify it first",
                )
    return {
        "verdict": "pass",
        "issues": issues,
        "entry_count": len(entries),
        "gating_count": gating_count,
        "stale_models": stale_models,
        "as_of": as_of.isoformat(),
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_model_price_table(params.get("plan"))
    report_path = out_dir / "model_price_table_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_model_price_table_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.model_price_table_gate",
            kind="line",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"plan": {"type": "object"}},
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "model price table gate: model, provider, billing "
                "unit, unit price and currency per entry, each "
                "carrying its verification date and source, stale "
                "entries marked, stale or unverified prices barred "
                "from gating decisions, no duplicate model-unit "
                "rows."
            ),
        )
    )
    return ["qa.model_price_table_gate"]


__all__ = [
    "BILLING_UNITS",
    "DEFAULT_STALE_AFTER_DAYS",
    "check_model_price_table",
    "register_model_price_table_gate_capabilities_once",
]
