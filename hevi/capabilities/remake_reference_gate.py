"""Reference-video remake gate (``qa.remake_reference_gate``).

A remake plan studies a reference piece for its craft -- shot
boundaries, character groupings, beats, and the causal chain
that links them -- then rebuilds every asset from scratch.
The discipline that travels is that separation: analysis may
look at the reference, production may not reuse it. This gate
judges the plan shape before any generation is spent. The
reference source must be declared and authorized (own footage,
licensed material, or public domain); acquiring a third-party
piece by download is not an accepted route. Every character
cluster maps to an original asset, and a real actor photograph
used as a casting reference must already have passed the
portrait consent gate. Beats name their cause and effect and
point at real shots, so the extracted structure is auditable
rather than vibes. Template or stock assets from a third-party
library are refused: rebuilt assets are original or the plan
does not pass.

Clean-room restatement of the remake method measured in the
upstream read-only checkout (see
``OPENDESIGN_TV_ATTRIBUTION.md``). This gate downloads
nothing, detects no faces, calls no model, and spends
nothing; it judges a declared plan.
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

SOURCE_KINDS = ("own_footage", "licensed", "public_domain")
FORBIDDEN_ACQUISITION = ("downloaded_third_party", "ripped", "scraped")
ASSET_ORIGINS = ("original",)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_remake_reference(plan: Any) -> dict[str, Any]:
    """Validate a remake plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "remake plan must be an object")
    reference = plan.get("reference")
    if not isinstance(reference, dict):
        return fail("reference_missing", "the reference source must be declared")
    if reference.get("source_kind") not in SOURCE_KINDS:
        return fail(
            "source_kind_unknown",
            "reference must be own footage, licensed, or public domain",
        )
    if reference.get("authorization_declared") is not True:
        return fail(
            "authorization_undeclared",
            "declare the authorization covering the reference piece",
        )
    if reference.get("acquisition") in FORBIDDEN_ACQUISITION:
        return fail(
            "acquisition_forbidden",
            "downloading a third-party piece to re-perform it is not an accepted route",
        )
    if plan.get("original_assets_only") is not True:
        return fail(
            "original_assets_undeclared",
            "rebuilt assets are original; declare it or do not pass",
        )
    if plan.get("template_assets_used"):
        return fail(
            "template_assets_used",
            "third-party template assets do not enter a remake plan",
        )
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        return fail("shots_missing", "shot detection results are required")
    shot_ids: set[str] = set()
    previous_end = 0.0
    for shot in shots:
        if not isinstance(shot, dict):
            return fail("shot_not_object", "every shot must be an object")
        shot_id = shot.get("id")
        if not _non_empty(shot_id):
            return fail("shot_id_missing", "every shot needs an id")
        if shot_id in shot_ids:
            return fail("shot_id_duplicate", "shot ids must be unique")
        shot_ids.add(shot_id)
        start, end = shot.get("start_sec"), shot.get("end_sec")
        if not _is_number(start) or not _is_number(end) or end <= start:
            return fail("shot_span_invalid", "every shot spans a positive interval")
        if start < previous_end:
            return fail("shots_overlap", "shots are ordered and do not overlap")
        previous_end = float(end)
    characters = plan.get("characters")
    if not isinstance(characters, list) or not characters:
        return fail("characters_missing", "character clusters are required")
    for character in characters:
        if not isinstance(character, dict):
            return fail("character_not_object", "every character must be an object")
        if not _non_empty(character.get("id")):
            return fail("character_id_missing", "every character needs an id")
        cluster = character.get("cluster_size")
        if not isinstance(cluster, int) or isinstance(cluster, bool) or cluster < 1:
            return fail(
                "cluster_size_invalid",
                "a character cluster holds at least one detected face",
            )
        if character.get("asset_origin") not in ASSET_ORIGINS:
            return fail(
                "asset_not_original",
                "each character is rebuilt as an original asset",
            )
        photo = character.get("actor_photo")
        if (
            isinstance(photo, dict)
            and photo.get("real_person")
            and photo.get("portrait_consent_passed") is not True
        ):
            return fail(
                "portrait_consent_missing",
                "a real actor photograph must pass the portrait "
                "consent gate before it anchors a remake",
            )
    beats = plan.get("beats")
    if not isinstance(beats, list) or not beats:
        return fail("beats_missing", "the extracted beat chain is required")
    for beat in beats:
        if not isinstance(beat, dict):
            return fail("beat_not_object", "every beat must be an object")
        if not _non_empty(beat.get("cause")) or not _non_empty(beat.get("effect")):
            return fail(
                "beat_causality_missing",
                "every beat names its cause and its effect",
            )
        refs = beat.get("shot_ids")
        if not isinstance(refs, list) or not refs:
            return fail("beat_shots_missing", "every beat points at its shots")
        if any(ref not in shot_ids for ref in refs):
            return fail("beat_shot_unknown", "beats reference detected shots only")
    return {
        "verdict": "pass",
        "issues": issues,
        "shot_count": len(shots),
        "character_count": len(characters),
        "beat_count": len(beats),
        "reference_reused": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_remake_reference(params.get("plan"))
    report_path = out_dir / "remake_reference_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_remake_reference_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.remake_reference_gate",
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
                "reference remake gate: declared and authorized "
                "reference source, no third-party download route, "
                "ordered detected shots, character clusters rebuilt "
                "as original assets, real actor photos behind the "
                "portrait consent gate, causal beat chain over real "
                "shots, no third-party template assets."
            ),
        )
    )
    return ["qa.remake_reference_gate"]


__all__ = [
    "ASSET_ORIGINS",
    "FORBIDDEN_ACQUISITION",
    "SOURCE_KINDS",
    "check_remake_reference",
    "register_remake_reference_gate_capabilities_once",
]
