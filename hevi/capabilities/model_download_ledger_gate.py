"""Model download ledger gate (``qa.model_download_ledger_gate``).

Discipline for one model download ledger: every download
records its source, size, SHA-256, and declared license, and
supports resumable transfer; license obligations (attribution,
excluded regions, revenue threshold) are registered before a
model may be enabled; a download that failed verification is
never enabled; voice-clone, character-swap, face-swap, and
virtual-try-on purposes are refused outright -- they never
become capabilities here.

Clean-room restatement; see ``LOCAVATAR_ATTRIBUTION.md``.
The gate judges ledger records; it downloads nothing.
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

FORBIDDEN_PURPOSES = frozenset(
    {"voice_clone", "character_swap", "face_swap", "virtual_tryon"}
)
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_model_download_ledger(record: Any) -> dict[str, Any]:
    """Validate one model download ledger record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the ledger record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it downloads nothing")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "keys and secrets never enter a ledger record")
    downloads = record.get("downloads")
    if not isinstance(downloads, list) or not downloads:
        return fail("downloads_missing", "the download list is a non-empty list")
    for item in downloads:
        if not isinstance(item, dict) or not isinstance(item.get("model"), str) or not item["model"]:
            return fail("model_name_missing", "every download names its model")
        if item.get("purpose") in FORBIDDEN_PURPOSES:
            return fail(
                "forbidden_purpose",
                "clone, swap, and try-on purposes never become capabilities here",
            )
        source = item.get("source")
        if not isinstance(source, str) or not source:
            return fail("source_missing", "every download records its source")
        if not _is_number(item.get("size_bytes")) or item["size_bytes"] <= 0:
            return fail("size_missing", "every download records its size")
        sha256 = item.get("sha256")
        if not isinstance(sha256, str) or not _SHA256_RE.match(sha256):
            return fail("sha256_invalid", "every download records a valid SHA-256")
        license_declared = item.get("license_declared")
        if not isinstance(license_declared, str) or not license_declared:
            return fail("license_undeclared", "every download declares its license")
        if item.get("resume_supported") is not True:
            return fail("resume_unsupported", "downloads support resumable transfer")
        obligations = item.get("obligations")
        if item.get("enabled") is True:
            if item.get("verification_failed") is True or item.get("verified") is not True:
                return fail(
                    "unverified_enabled",
                    "a download that failed verification is never enabled",
                )
            if not isinstance(obligations, dict):
                return fail(
                    "obligations_unregistered",
                    "license obligations are registered before a model is enabled",
                )
            if not isinstance(obligations.get("attribution_required"), bool):
                return fail(
                    "attribution_obligation_missing",
                    "the attribution obligation is registered explicitly",
                )
            if not isinstance(obligations.get("regions_excluded"), list):
                return fail(
                    "region_obligation_missing",
                    "excluded regions are registered explicitly",
                )
            threshold = obligations.get("revenue_threshold_usd")
            if threshold is not None and not _is_number(threshold):
                return fail(
                    "revenue_threshold_invalid",
                    "the revenue threshold is a number or explicitly none",
                )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_model_download_ledger(params.get("record"))
    report_path = out_dir / "model_download_ledger_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_model_download_ledger_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.model_download_ledger_gate",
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
                "Model download ledger gate: source, size, "
                "SHA-256, and declared license per download, "
                "resumable transfer, obligations registered "
                "before enabling, unverified downloads never "
                "enabled, clone/swap/try-on purposes refused."
            ),
        )
    )
    return ["qa.model_download_ledger_gate"]


__all__ = [
    "FORBIDDEN_PURPOSES",
    "SECRET_FIELDS",
    "check_model_download_ledger",
    "register_model_download_ledger_gate_capabilities_once",
]
