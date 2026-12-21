"""Parametric head asset gate (``qa.parametric_head_asset_gate``).

A parametric 3D head asset is only reusable across scenes
when its identity and expression parameter spaces are
declared separately, its mesh structure is complete, the
same identity stays locked from scene to scene, and the
asset source and authorization are stated up front. The
discipline: identity/expression dimensions are declared
and decoupled, the required mesh parts are all present,
every scene use names the one locked identity, the source
kind is own/licensed/synthetic/public-domain with
authorization declared, and the texture layout is stated.
Face-swap and clone routes are never a use. No upstream
model, weights, or sample material is carried over; the
part list here is hevi's own structure.

Clean-room restatement; see ``GNM_ATTRIBUTION.md``.
The gate judges asset records; it renders nothing.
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

REQUIRED_PARTS = frozenset({"skin", "eyeballs", "teeth", "tongue"})
SOURCE_KINDS = frozenset({"own", "licensed", "synthetic", "public_domain"})
REFUSED_USES = frozenset({"face_swap", "identity_clone", "voice_clone"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})


def _positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def check_parametric_head_asset(record: Any) -> dict[str, Any]:
    """Validate one parametric head asset declaration."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the asset record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records only")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "no key or secret ever enters the record")
    asset_id = record.get("asset_id")
    if not isinstance(asset_id, str) or not asset_id:
        return fail("asset_id_missing", "the asset declares an asset_id")
    identity = record.get("identity")
    if not isinstance(identity, dict):
        return fail("identity_missing", "the asset declares its identity space")
    identity_id = identity.get("identity_id")
    if not isinstance(identity_id, str) or not identity_id:
        return fail("identity_id_missing", "the identity space names one identity_id")
    if not _positive_int(identity.get("dimensions")):
        return fail("identity_dimensions_invalid", "identity dimensions are a positive count")
    if identity.get("locked") is not True:
        return fail("identity_not_locked", "the identity stays locked across scenes")
    expression = record.get("expression")
    if not isinstance(expression, dict):
        return fail("expression_missing", "the asset declares its expression space")
    if not _positive_int(expression.get("dimensions")):
        return fail(
            "expression_dimensions_invalid", "expression dimensions are a positive count"
        )
    if record.get("decoupled") is not True:
        return fail(
            "spaces_not_decoupled",
            "identity and expression spaces are declared decoupled",
        )
    identity_params = identity.get("params")
    expression_params = expression.get("params")
    if identity_params is not None or expression_params is not None:
        if not isinstance(identity_params, list) or not isinstance(expression_params, list):
            return fail("params_not_lists", "declared parameter names are lists")
        overlap = set(identity_params) & set(expression_params)
        if overlap:
            return fail(
                "params_overlap",
                f"identity and expression share parameters {sorted(overlap)}",
            )
    parts = record.get("parts")
    if not isinstance(parts, list) or not parts:
        return fail("parts_missing", "the mesh part list is declared")
    if len(set(parts)) != len(parts):
        return fail("parts_duplicated", "each mesh part is declared once")
    missing = REQUIRED_PARTS - set(parts)
    if missing:
        return fail("parts_incomplete", f"mesh parts missing {sorted(missing)}")
    source = record.get("source")
    if not isinstance(source, dict):
        return fail("source_missing", "the asset source is declared")
    if source.get("kind") not in SOURCE_KINDS:
        return fail(
            "source_kind_refused",
            "source kind is own, licensed, synthetic, or public_domain",
        )
    if source.get("authorization_declared") is not True:
        return fail(
            "authorization_not_declared",
            "the asset authorization is declared before use",
        )
    texture = record.get("texture")
    if not isinstance(texture, dict) or not isinstance(texture.get("layout"), str):
        return fail("texture_layout_missing", "the texture layout is declared")
    if not _positive_int(texture.get("tiles")):
        return fail("texture_tiles_invalid", "texture tile count is a positive count")
    uses = record.get("scene_uses", [])
    if not isinstance(uses, list):
        return fail("scene_uses_not_list", "scene uses are a list")
    for use in uses:
        if not isinstance(use, dict) or not isinstance(use.get("scene_id"), str):
            return fail("scene_use_invalid", "every scene use names a scene_id")
        if use.get("identity_id") != identity_id:
            return fail(
                "identity_changed_in_scene",
                "every scene use keeps the one locked identity",
            )
        if use.get("use") in REFUSED_USES:
            return fail("refused_use", "face-swap and clone routes are never a use")
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_parametric_head_asset(params.get("record"))
    report_path = out_dir / "parametric_head_asset_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_parametric_head_asset_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.parametric_head_asset_gate",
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
                "Parametric head asset gate: identity and "
                "expression spaces declared decoupled, mesh "
                "parts complete, one identity locked across "
                "scenes, source and authorization declared, "
                "texture layout stated, swap and clone uses "
                "refused, no secrets."
            ),
        )
    )
    return ["qa.parametric_head_asset_gate"]


__all__ = [
    "REFUSED_USES",
    "REQUIRED_PARTS",
    "SECRET_FIELDS",
    "SOURCE_KINDS",
    "check_parametric_head_asset",
    "register_parametric_head_asset_gate_capabilities_once",
]
