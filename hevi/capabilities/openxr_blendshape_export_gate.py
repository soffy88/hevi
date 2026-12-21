"""OpenXR blendshape export gate.

Capability: ``qa.openxr_blendshape_export_gate``.

Exporting expression parameters to the standard 68-channel
OpenXR blendshape set is a contract, not a silent mapping:
the channel list is explicit, every value sits in [0, 1],
missing channels are named with a declared handling, the
present plus missing channels account for the full set,
and the export record carries its source asset with the
identity-lock declaration. Channel names are the industry
standard set; the mapping from hevi parameters is hevi's
own declaration. No upstream mapping table is carried.

Clean-room restatement; see ``GNM_ATTRIBUTION.md``.
The gate judges export records; it drives no engine.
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

CHANNEL_COUNT = 68
MISSING_HANDLINGS = frozenset({"zero_fill", "hold_last", "refuse"})
REFUSED_PURPOSES = frozenset({"face_swap", "identity_clone", "voice_clone"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})
# A small industry-standard core every export accounts for,
# present or explicitly missing; the full list is declared
# per export, not carried from any upstream table.
CORE_CHANNELS = frozenset(
    {
        "eyeBlinkLeft",
        "eyeBlinkRight",
        "jawOpen",
        "mouthSmileLeft",
        "mouthSmileRight",
        "browDownLeft",
        "browDownRight",
    }
)


def check_openxr_blendshape_export(record: Any) -> dict[str, Any]:
    """Validate one OpenXR blendshape export declaration."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the export record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records only")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "no key or secret ever enters the record")
    if record.get("purpose") in REFUSED_PURPOSES:
        return fail("refused_purpose", "face-swap and clone routes are never a purpose")
    export_id = record.get("export_id")
    if not isinstance(export_id, str) or not export_id:
        return fail("export_id_missing", "the export declares an export_id")
    if not isinstance(record.get("source_asset_id"), str) or not record["source_asset_id"]:
        return fail("source_asset_missing", "the export names its source asset")
    if record.get("identity_locked") is not True:
        return fail(
            "identity_not_locked",
            "the export carries the identity-lock declaration",
        )
    if record.get("channel_count", CHANNEL_COUNT) != CHANNEL_COUNT:
        return fail(
            "channel_count_invalid",
            f"the standard set has {CHANNEL_COUNT} channels",
        )
    channels = record.get("channels")
    if not isinstance(channels, list) or not channels:
        return fail("channels_missing", "the channel list is explicit")
    present: set[str] = set()
    for channel in channels:
        if not isinstance(channel, dict) or not isinstance(channel.get("name"), str):
            return fail("channel_invalid", "every channel names itself")
        name = channel["name"]
        if name in present:
            return fail("channel_duplicated", f"channel {name} declared twice")
        present.add(name)
        value = channel.get("value")
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or not 0.0 <= value <= 1.0
        ):
            return fail(
                "channel_value_out_of_range",
                f"channel {name} value sits in [0, 1]",
            )
        if not isinstance(channel.get("source_param"), str) or not channel["source_param"]:
            return fail(
                "mapping_missing",
                f"channel {name} declares its source parameter mapping",
            )
    missing = record.get("missing_channels", [])
    if not isinstance(missing, list) or not all(isinstance(name, str) for name in missing):
        return fail("missing_channels_invalid", "missing channels are named")
    if len(set(missing)) != len(missing):
        return fail("missing_channel_duplicated", "each missing channel is named once")
    overlap = present & set(missing)
    if overlap:
        return fail(
            "channel_present_and_missing",
            f"channels both present and missing {sorted(overlap)}",
        )
    if len(present) + len(missing) != CHANNEL_COUNT:
        return fail(
            "channels_unaccounted",
            "present plus missing channels account for the full set",
        )
    unaccounted_core = CORE_CHANNELS - present - set(missing)
    if unaccounted_core:
        return fail(
            "core_channels_unaccounted",
            f"core channels unaccounted {sorted(unaccounted_core)}",
        )
    if missing:
        handling = record.get("missing_handling")
        if handling not in MISSING_HANDLINGS:
            return fail(
                "missing_handling_undeclared",
                "missing channels declare zero_fill, hold_last, or refuse",
            )
        if handling == "refuse":
            return fail(
                "missing_channels_refused",
                "the declared handling refuses an incomplete export",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_openxr_blendshape_export(params.get("record"))
    report_path = out_dir / "openxr_blendshape_export_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_openxr_blendshape_export_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.openxr_blendshape_export_gate",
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
                "OpenXR blendshape export gate: explicit "
                "68-channel list with values in [0, 1], missing "
                "channels named with declared handling, full "
                "set accounted, source asset and identity lock "
                "declared, swap and clone purposes refused."
            ),
        )
    )
    return ["qa.openxr_blendshape_export_gate"]


__all__ = [
    "CHANNEL_COUNT",
    "CORE_CHANNELS",
    "MISSING_HANDLINGS",
    "REFUSED_PURPOSES",
    "SECRET_FIELDS",
    "check_openxr_blendshape_export",
    "register_openxr_blendshape_export_gate_capabilities_once",
]
