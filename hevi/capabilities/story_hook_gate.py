"""Story hook gate (``qa.story_hook_gate``).

The opening seconds decide whether a narrated piece gets
watched, so openings are produced as a small set of variants
and judged before one is picked. Two tracks carry their own
mechanism taxonomy, stated here in hevi words: history pieces
open by paradox, countdown, reversal, stakes, mystery,
contrast, scale, verdict, or scene; character pieces open by
peak number, reversal, hardship scene, identity gap, or
legacy. Only the classification travels; no upstream wording,
example, or corpus text is carried. A plan offers three to
five variants, no two sharing a mechanism, each opening line
short enough to land inside the golden three seconds at
narration pace, each naming the question it leaves open, and
the picked variant recorded with a reason. A hook may not
promise a fact the piece does not deliver: every variant
declares the payoff it points at, and an undeclared payoff
fails here rather than as a viewer complaint.

Clean-room restatement of the hook method measured in the
upstream read-only checkout (see
``STORY_STUDIO_ATTRIBUTION.md``). This gate judges the shape
and the discipline of an opening plan. It writes no script,
calls no model, and spends nothing.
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

HISTORY_MECHANISMS = (
    "paradox",
    "countdown",
    "reversal",
    "stakes",
    "mystery",
    "contrast",
    "scale",
    "verdict",
    "scene",
)
CHARACTER_MECHANISMS = (
    "peak_number",
    "reversal",
    "hardship_scene",
    "identity_gap",
    "legacy",
)
TRACKS = {
    "history": HISTORY_MECHANISMS,
    "character": CHARACTER_MECHANISMS,
}
MIN_VARIANTS = 3
MAX_VARIANTS = 5
GOLDEN_WINDOW_SEC = 3.0
# Narration pace ceiling used for the golden-window estimate.
MAX_CHARS_PER_SEC = 7.0


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _spoken_chars(text: str) -> int:
    return sum(1 for ch in text if not ch.isspace())


def check_story_hooks(plan: Any) -> dict[str, Any]:
    """Validate an opening-hook plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "hook plan must be an object")
    track = plan.get("track")
    if track not in TRACKS:
        return fail("track_unknown", "track must be history or character")
    mechanisms = TRACKS[track]
    variants = plan.get("variants")
    if not isinstance(variants, list) or not (MIN_VARIANTS <= len(variants) <= MAX_VARIANTS):
        return fail(
            "variant_count_out_of_band",
            "offer three to five opening variants to pick from",
        )
    seen_ids: set[str] = set()
    seen_mechanisms: set[str] = set()
    for variant in variants:
        if not isinstance(variant, dict):
            return fail("variant_not_object", "every variant must be an object")
        variant_id = variant.get("id")
        if not _non_empty(variant_id):
            return fail("variant_id_missing", "every variant needs an id")
        if variant_id in seen_ids:
            return fail("variant_id_duplicate", "variant ids must be unique")
        seen_ids.add(variant_id)
        mechanism = variant.get("mechanism")
        if mechanism not in mechanisms:
            return fail(
                "mechanism_unknown",
                "mechanism must come from the track taxonomy",
            )
        if mechanism in seen_mechanisms:
            return fail(
                "mechanism_repeated",
                "no two variants share a mechanism; variety is the point",
            )
        seen_mechanisms.add(mechanism)
        opening = variant.get("opening_line")
        if not _non_empty(opening):
            return fail("opening_missing", "every variant carries its opening line")
        seconds = _spoken_chars(str(opening)) / MAX_CHARS_PER_SEC
        if seconds > GOLDEN_WINDOW_SEC:
            return fail(
                "opening_too_long",
                "the opening line lands inside the golden three seconds at narration pace",
            )
        if not _non_empty(variant.get("open_question")):
            return fail(
                "open_question_missing",
                "every variant names the question it leaves open",
            )
        if not _non_empty(variant.get("payoff")):
            return fail(
                "payoff_undeclared",
                "a hook may not promise a fact the piece does not deliver; "
                "declare the payoff it points at",
            )
    picked = plan.get("picked_id")
    if picked is not None:
        if picked not in seen_ids:
            return fail("picked_unknown", "the picked variant must be one of the set")
        if not _non_empty(plan.get("picked_reason")):
            return fail(
                "picked_reason_missing",
                "the pick is recorded with a reason, not by feel",
            )
    return {
        "verdict": "pass",
        "issues": issues,
        "track": track,
        "variant_count": len(variants),
        "mechanisms": sorted(seen_mechanisms),
        "picked_id": picked,
        "golden_window_sec": GOLDEN_WINDOW_SEC,
        "longest_opening_sec": round(
            max(
                _spoken_chars(str(v.get("opening_line", ""))) / MAX_CHARS_PER_SEC for v in variants
            ),
            3,
        )
        if variants
        else math.nan,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_story_hooks(params.get("plan"))
    report_path = out_dir / "story_hook_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_story_hook_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.story_hook_gate",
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
                "story hook gate: history and character mechanism "
                "taxonomies, three to five opening variants with no "
                "repeated mechanism, golden three-second opening "
                "estimate, open question and declared payoff per "
                "variant, pick recorded with a reason."
            ),
        )
    )
    return ["qa.story_hook_gate"]


__all__ = [
    "CHARACTER_MECHANISMS",
    "GOLDEN_WINDOW_SEC",
    "HISTORY_MECHANISMS",
    "MAX_VARIANTS",
    "MIN_VARIANTS",
    "TRACKS",
    "check_story_hooks",
    "register_story_hook_gate_capabilities_once",
]
