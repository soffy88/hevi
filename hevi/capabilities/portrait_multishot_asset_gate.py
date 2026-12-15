"""Portrait multi-shot asset gate (``qa.portrait_multishot_asset_gate``).

A short narrative piece holds together when it is generated
as one multi-shot segment rather than stitched from separate
clips: separate generations share no cross-shot constraint,
so the scene breaks at every join. Splitting into separate
clips is allowed only with a declared continuity plan.
Assets follow a one-job rule. A character asset is derived
image-to-image on a plain ground so the face stays locked, a
scene asset carries no people, and a prop sits alone on a
plain ground; each asset does exactly one job and jobs do
not repeat. Dialogue is written verbatim at the moment it
is spoken and placed only in shot sizes where the mouth is
visible. Its length is budgeted at a natural speaking rate
of three to three and a half characters per second, which
complements the feed gate ceiling: one bound says the line
can be finished, the other says it is not rushed. The
prompt itself is written as film prose, not a checklist.

Clean-room restatement of the multi-shot and asset method
measured in the upstream read-only checkout (see
``REALISTIC_PORTRAIT_ATTRIBUTION.md``). This gate judges the
plan. It generates no video, calls no model, and spends
nothing.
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

GENERATION_MODES = ("single_multishot", "separate_clips")
ASSET_KINDS = ("character", "scene", "prop")
ASSET_FORMS = ("i2i_plain_ground", "t2i", "plain_ground")
SHOT_SIZES = ("close_up", "medium_close", "medium", "wide", "extreme_wide")
DIALOGUE_SHOT_SIZES = ("close_up", "medium_close", "medium")
PROMPT_STYLES = ("film_prose", "checklist")
MIN_CHARS_PER_SEC = 3.0
MAX_CHARS_PER_SEC = 3.5
RATE_EPSILON = 1e-9


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _spoken_chars(text: str) -> int:
    return sum(1 for ch in text if not ch.isspace())


def check_portrait_multishot_asset(plan: Any) -> dict[str, Any]:
    """Validate a multi-shot asset plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "multi-shot plan must be an object")
    mode = plan.get("generation_mode")
    if mode not in GENERATION_MODES:
        return fail(
            "generation_mode_unknown",
            "generation mode is single_multishot or separate_clips",
        )
    if mode == "separate_clips" and not _non_empty(plan.get("continuity_plan")):
        return fail(
            "continuity_plan_missing",
            "separate clips share no cross-shot constraint; declare "
            "how continuity survives the joins, or generate one segment",
        )
    if plan.get("prompt_style") != "film_prose":
        return fail(
            "prompt_not_film_prose",
            "the prompt reads as film prose, not a checklist",
        )
    assets = plan.get("assets")
    if not isinstance(assets, list) or not assets:
        return fail("assets_missing", "the asset set is declared")
    seen_ids: set[str] = set()
    seen_jobs: set[str] = set()
    for asset in assets:
        if not isinstance(asset, dict):
            return fail("asset_not_object", "every asset is an object")
        asset_id = asset.get("id")
        if not _non_empty(asset_id):
            return fail("asset_id_missing", "every asset carries an id")
        if asset_id in seen_ids:
            return fail("asset_id_duplicate", "asset ids are unique")
        seen_ids.add(str(asset_id))
        kind = asset.get("kind")
        if kind not in ASSET_KINDS:
            return fail("asset_kind_unknown", "asset kind is character, scene, or prop")
        form = asset.get("form")
        if form not in ASSET_FORMS:
            return fail("asset_form_unknown", "asset form comes from the fixed set")
        job = asset.get("job")
        if not _non_empty(job):
            return fail("asset_job_missing", "every asset does exactly one named job")
        if job in seen_jobs:
            return fail(
                "asset_job_repeated",
                "one image, one job; no two assets carry the same job",
            )
        seen_jobs.add(str(job))
        if kind == "character" and form != "i2i_plain_ground":
            return fail(
                "character_asset_unlocked",
                "a character asset is derived image-to-image on a plain "
                "ground so the face stays locked",
            )
        if kind == "scene" and asset.get("people_present") is not False:
            return fail(
                "scene_asset_has_people",
                "a scene asset carries no people; people live in character assets",
            )
        if kind == "prop" and form != "plain_ground":
            return fail(
                "prop_asset_not_isolated",
                "a prop asset sits alone on a plain ground",
            )
    segments = plan.get("segments")
    if not isinstance(segments, list) or len(segments) < 2:
        return fail("segments_missing", "a multi-shot piece declares at least two segments")
    previous_end = 0.0
    dialogue_count = 0
    for segment in segments:
        if not isinstance(segment, dict):
            return fail("segment_not_object", "every segment is an object")
        if not _non_empty(segment.get("id")):
            return fail("segment_id_missing", "every segment carries an id")
        start = segment.get("start_sec")
        end = segment.get("end_sec")
        if not _is_number(start) or not _is_number(end) or end <= start:
            return fail("segment_span_invalid", "segment spans are positive and ordered")
        if float(start) < previous_end - RATE_EPSILON:
            return fail("segments_overlap", "segments run in order without overlap")
        previous_end = float(end)
        shot = segment.get("shot_size")
        if shot not in SHOT_SIZES:
            return fail("shot_size_unknown", "shot size comes from the fixed set")
        dialogue = segment.get("dialogue")
        if dialogue is None:
            continue
        if not isinstance(dialogue, dict):
            return fail("dialogue_not_object", "dialogue is an object when present")
        dialogue_count += 1
        text = dialogue.get("text")
        if not _non_empty(text):
            return fail("dialogue_text_missing", "dialogue is written verbatim")
        if dialogue.get("mouth_visible") is not True or shot not in DIALOGUE_SHOT_SIZES:
            return fail(
                "dialogue_mouth_hidden",
                "dialogue sits only where the mouth is visible",
            )
        at = dialogue.get("at_sec")
        if not _is_number(at) or at < start or at > end:
            return fail(
                "dialogue_time_outside_segment",
                "dialogue is timed at the moment it is spoken, inside its segment",
            )
        span = dialogue.get("duration_sec")
        if not _is_number(span) or span <= 0:
            return fail("dialogue_span_invalid", "dialogue duration is positive")
        rate = _spoken_chars(str(text)) / float(span)
        if rate < MIN_CHARS_PER_SEC - RATE_EPSILON or rate > MAX_CHARS_PER_SEC + RATE_EPSILON:
            return fail(
                "dialogue_rate_out_of_band",
                "dialogue length is budgeted at three to three and a half characters per second",
            )
    return {
        "verdict": "pass",
        "issues": issues,
        "generation_mode": mode,
        "asset_count": len(assets),
        "segment_count": len(segments),
        "dialogue_count": dialogue_count,
        "total_span_sec": round(previous_end, 3),
        "video_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_portrait_multishot_asset(params.get("plan"))
    report_path = out_dir / "portrait_multishot_asset_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_portrait_multishot_asset_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.portrait_multishot_asset_gate",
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
                "portrait multi-shot asset gate: one multi-shot "
                "segment by default with a continuity plan required "
                "for separate clips, one-job assets with locked "
                "character and people-free scene forms, verbatim "
                "dialogue only where the mouth is visible at three "
                "to three and a half characters per second, film "
                "prose prompt."
            ),
        )
    )
    return ["qa.portrait_multishot_asset_gate"]


__all__ = [
    "ASSET_FORMS",
    "ASSET_KINDS",
    "DIALOGUE_SHOT_SIZES",
    "GENERATION_MODES",
    "MAX_CHARS_PER_SEC",
    "MIN_CHARS_PER_SEC",
    "SHOT_SIZES",
    "check_portrait_multishot_asset",
    "register_portrait_multishot_asset_gate_capabilities_once",
]
