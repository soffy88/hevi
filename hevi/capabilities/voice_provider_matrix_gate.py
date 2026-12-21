"""Voice provider matrix gate (``qa.voice_provider_matrix_gate``).

Preset voices come from several providers whose abilities
differ: some allow text dialogue, some allow switching
voice mid-session, some offer previews or categories.
The discipline: the provider-by-capability matrix is
explicit, every entry carries its verification date and
source, a stale entry never routes a selection, an
incompatible requirement is refused instead of silently
degraded, and a cloned-voice capability is never a route
-- voices are preset or the user's own authorized voice.
No provider voice list is carried over; the matrix holds
capability bits, not catalogs, and no API key enters it.

Clean-room restatement; see ``XIAOYU_ATTRIBUTION.md``.
The gate judges matrix declarations; it calls no provider.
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

CAPABILITY_BITS = frozenset(
    {"text_dialogue", "preview", "categories", "switch_during_session"}
)
CLONE_BITS = frozenset({"cloned_voice", "voice_clone", "clone_voice"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})
MAX_ENTRY_AGE_DAYS = 30


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def check_voice_provider_matrix(matrix: Any) -> dict[str, Any]:
    """Validate one voice provider compatibility matrix."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(matrix, dict):
        return fail("matrix_not_object", "the provider matrix must be an object")
    if matrix.get("executed_here") is True:
        return fail("matrix_claims_execution", "this gate judges declarations only")
    for field in SECRET_FIELDS:
        if field in matrix:
            return fail("secret_in_matrix", "no key or secret ever enters the matrix")
    as_of = _parse_date(matrix.get("as_of"))
    if as_of is None:
        return fail("as_of_missing", "the matrix declares the date it is read as of")
    providers = matrix.get("providers")
    if not isinstance(providers, list) or not providers:
        return fail("providers_missing", "the matrix declares at least one provider")
    by_id: dict[str, dict[str, Any]] = {}
    ages: dict[str, int] = {}
    for provider in providers:
        if not isinstance(provider, dict) or not isinstance(
            provider.get("provider_id"), str
        ):
            return fail("provider_id_missing", "every provider declares a provider_id")
        pid = provider["provider_id"]
        if pid in by_id:
            return fail("provider_duplicated", f"provider {pid} declared twice")
        by_id[pid] = provider
        for field in SECRET_FIELDS:
            if field in provider:
                return fail("secret_in_matrix", "no key or secret ever enters the matrix")
        capabilities = provider.get("capabilities")
        if not isinstance(capabilities, dict):
            return fail("capabilities_missing", f"provider {pid} declares capability bits")
        for bit, enabled in capabilities.items():
            if bit in CLONE_BITS and enabled is True:
                return fail(
                    "clone_route_refused",
                    "a cloned-voice capability is never a route",
                )
            if bit not in CAPABILITY_BITS and bit not in CLONE_BITS:
                return fail("capability_bit_unknown", f"unknown capability bit {bit!r}")
        verified_on = _parse_date(provider.get("verified_on"))
        if verified_on is None or not isinstance(provider.get("source"), str):
            return fail(
                "entry_unverified",
                f"provider {pid} entry carries verification date and source",
            )
        ages[pid] = (as_of - verified_on).days
        if ages[pid] < 0:
            return fail("entry_from_future", f"provider {pid} verified after the read date")
    selection = matrix.get("selection")
    if selection is not None:
        if not isinstance(selection, dict):
            return fail("selection_not_object", "the selection is an object")
        chosen = by_id.get(selection.get("provider_id"))
        if chosen is None:
            return fail("selection_unknown_provider", "the selection names a matrix provider")
        if ages[chosen["provider_id"]] > MAX_ENTRY_AGE_DAYS:
            return fail(
                "stale_entry_routed",
                "a stale matrix entry never routes a selection",
            )
        required = selection.get("required_capabilities", [])
        if not isinstance(required, list):
            return fail("required_not_list", "required capabilities are a list")
        for bit in required:
            if bit in CLONE_BITS:
                return fail("clone_route_refused", "a cloned voice is never required")
            if chosen["capabilities"].get(bit) is not True:
                return fail(
                    "incompatible_selection",
                    f"provider {chosen['provider_id']} lacks required {bit}",
                )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_voice_provider_matrix(params.get("matrix"))
    report_path = out_dir / "voice_provider_matrix_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_voice_provider_matrix_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.voice_provider_matrix_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"matrix": {"type": "object"}},
                "required": ["matrix"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Voice provider matrix gate: explicit "
                "capability bits with verification date and "
                "source, stale entries never route, "
                "incompatible selections refused, cloned "
                "voice never a route, no secrets."
            ),
        )
    )
    return ["qa.voice_provider_matrix_gate"]


__all__ = [
    "CAPABILITY_BITS",
    "CLONE_BITS",
    "MAX_ENTRY_AGE_DAYS",
    "SECRET_FIELDS",
    "check_voice_provider_matrix",
    "register_voice_provider_matrix_gate_capabilities_once",
]
