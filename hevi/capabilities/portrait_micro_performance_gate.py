"""Portrait micro-performance gate (``qa.portrait_micro_performance_gate``).

Animating one still portrait without changing the person is
mostly a discipline of what the prompt refuses to say. The
face belongs to the image; the words only direct motion.
Facial-shape vocabulary in the text fights the reference
image, and the model tends to obey the text, so shape terms
are banned outright and only facts a camera could record are
allowed: a blink, a breath, a gaze shift. The motion itself
is laid out on a frame grid. Blink onsets land on whole
frames, the gaps between blinks vary inside a natural band
instead of ticking metronomically, blink kinds mix, and the
small causal chain runs eyes first, then head, then hair.
The clip ends mid-recovery from a blink rather than on a
frozen stare. Head turns stay on the side the nose already
points toward, so the model is never asked to invent the
unseen half of a face. Anti-drift negative terms are picked
per image from a fixed category set and trimmed to what the
frame actually contains. A real person in the frame needs
portrait authorization already passed; this gate never
grants it.

Clean-room restatement of the single-image micro-performance
method measured in the upstream read-only checkout (see
``REALISTIC_PORTRAIT_ATTRIBUTION.md``). This gate judges the
shape and discipline of a plan. It generates no video, calls
no model, and spends nothing.
"""

from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

SUBJECT_SOURCES = ("synthetic_character", "authorized_portrait", "real_person")
BLINK_KINDS = ("short", "shallow", "slow_close")
CHAIN_PARTS = ("eyes", "head", "hair")
NOSE_DIRECTIONS = ("left", "right", "front")
TURN_DIRECTIONS = ("left", "right", "none")
END_CUTS = ("during_blink_recovery", "mid_motion")
# Negative-term categories, stated in hevi words. A plan picks
# the categories its frame needs instead of pasting a fixed list.
NEGATIVE_CATEGORIES = (
    "identity_drift",
    "face_morph",
    "extra_face",
    "plastic_skin",
    "frozen_stare",
    "rubber_motion",
    "background_warp",
    "hand_deform",
    "text_or_watermark",
    "cartoon_filter",
)
MIN_BLINK_GAP_SEC = 1.3
MAX_BLINK_GAP_SEC = 2.6
FRAME_EPSILON = 1e-6
MIN_NEGATIVE_CATEGORIES = 3


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_portrait_micro_performance(plan: Any) -> dict[str, Any]:
    """Validate a micro-performance plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "micro-performance plan must be an object")
    subject = plan.get("subject")
    if not isinstance(subject, dict):
        return fail("subject_missing", "the plan names its subject")
    source = subject.get("source")
    if source not in SUBJECT_SOURCES:
        return fail(
            "subject_source_unknown",
            "subject source is synthetic_character, authorized_portrait, or real_person",
        )
    if source != "synthetic_character" and subject.get("portrait_authorization_passed") is not True:
        return fail(
            "portrait_authorization_missing",
            "a real person in the frame needs portrait authorization "
            "already passed before any animation plan",
        )
    prompt = plan.get("prompt")
    if not isinstance(prompt, dict):
        return fail("prompt_missing", "the plan carries its prompt discipline")
    face_terms = prompt.get("face_shape_terms")
    if not isinstance(face_terms, list):
        return fail("face_terms_undeclared", "face shape terms are declared, even when empty")
    if face_terms:
        return fail(
            "face_shape_terms_present",
            "the face belongs to the image; facial-shape words in the "
            "text fight the reference and invite a face change",
        )
    facts = prompt.get("physical_facts")
    if not isinstance(facts, list) or not facts or not all(_non_empty(f) for f in facts):
        return fail(
            "physical_facts_missing",
            "the words direct only facts a camera could record",
        )
    timeline = plan.get("timeline")
    if not isinstance(timeline, dict):
        return fail("timeline_missing", "motion is laid out on a frame grid")
    fps = timeline.get("fps")
    if fps not in (24, 25, 30):
        return fail("fps_unknown", "fps is one of 24, 25, 30 so frame times are exact")
    duration = timeline.get("duration_sec")
    if not _is_number(duration) or duration <= 0:
        return fail("duration_invalid", "duration_sec is a positive number")
    blinks = timeline.get("blinks")
    if not isinstance(blinks, list) or len(blinks) < 2:
        return fail("blinks_missing", "at least two blinks anchor the micro-performance")
    onsets: list[float] = []
    kinds: set[str] = set()
    for blink in blinks:
        if not isinstance(blink, dict):
            return fail("blink_not_object", "every blink is an object")
        at = blink.get("at_sec")
        if not _is_number(at) or at < 0 or at > duration:
            return fail("blink_time_invalid", "blink onsets sit inside the clip")
        frames = float(at) * fps
        if abs(frames - round(frames)) > FRAME_EPSILON:
            return fail(
                "blink_off_frame_grid",
                "blink onsets land on whole frames, not between them",
            )
        if blink.get("kind") not in BLINK_KINDS:
            return fail("blink_kind_unknown", "blink kind is short, shallow, or slow_close")
        onsets.append(float(at))
        kinds.add(str(blink.get("kind")))
    if onsets != sorted(onsets):
        return fail("blinks_unordered", "blinks are listed in time order")
    gaps = [b - a for a, b in pairwise(onsets)]
    for gap in gaps:
        if gap < MIN_BLINK_GAP_SEC or gap > MAX_BLINK_GAP_SEC:
            return fail(
                "blink_gap_out_of_band",
                "blink gaps stay inside the natural 1.3 to 2.6 second band",
            )
    if len(gaps) >= 2 and max(gaps) - min(gaps) < 0.05:
        return fail(
            "blink_gaps_metronomic",
            "blink gaps vary; an even tick reads as a machine, not a person",
        )
    if len(blinks) >= 3 and len(kinds) < 2:
        return fail("blink_kinds_uniform", "short, shallow, and slow blinks mix")
    events = timeline.get("chain_events")
    if not isinstance(events, list) or not events:
        return fail("chain_events_missing", "the eyes-head-hair chain is declared")
    first_seen: dict[str, float] = {}
    for event in events:
        if not isinstance(event, dict):
            return fail("chain_event_not_object", "every chain event is an object")
        part = event.get("part")
        if part not in CHAIN_PARTS:
            return fail("chain_part_unknown", "chain parts are eyes, head, hair")
        at = event.get("at_sec")
        if not _is_number(at) or at < 0 or at > duration:
            return fail("chain_time_invalid", "chain events sit inside the clip")
        if not _non_empty(event.get("action")):
            return fail("chain_action_missing", "every chain event says what moves")
        if part not in first_seen:
            first_seen[part] = float(at)
    ordered = [first_seen[p] for p in CHAIN_PARTS if p in first_seen]
    if ordered != sorted(ordered):
        return fail(
            "chain_order_wrong",
            "the chain runs eyes first, then head, then hair",
        )
    if timeline.get("end_cut") not in END_CUTS:
        return fail(
            "end_cut_frozen",
            "the clip ends during blink recovery or mid-motion, never on a frozen stare",
        )
    turn = plan.get("head_turn")
    if not isinstance(turn, dict):
        return fail("head_turn_missing", "head-turn geometry is declared")
    nose = turn.get("nose_direction")
    if nose not in NOSE_DIRECTIONS:
        return fail("nose_direction_unknown", "nose direction is left, right, or front")
    direction = turn.get("turn_direction")
    if direction not in TURN_DIRECTIONS:
        return fail("turn_direction_unknown", "turn direction is left, right, or none")
    if nose in ("left", "right") and direction not in ("none", nose):
        return fail(
            "turn_against_nose",
            "turn toward the side the nose already points; never ask "
            "the model to invent the unseen half of the face",
        )
    negatives = plan.get("negative_terms")
    if not isinstance(negatives, dict):
        return fail("negative_terms_missing", "anti-drift negatives are declared")
    categories = negatives.get("categories")
    if not isinstance(categories, list) or len(categories) < MIN_NEGATIVE_CATEGORIES:
        return fail(
            "negative_categories_thin",
            "pick at least three anti-drift categories for this frame",
        )
    if any(c not in NEGATIVE_CATEGORIES for c in categories):
        return fail("negative_category_unknown", "categories come from the fixed set")
    if len(set(categories)) != len(categories):
        return fail("negative_category_repeated", "each category is picked once")
    if "identity_drift" not in categories:
        return fail(
            "identity_drift_uncovered",
            "identity drift is always guarded when a face must stay itself",
        )
    if negatives.get("trimmed_to_image") is not True:
        return fail(
            "negatives_not_trimmed",
            "negatives are trimmed to what this frame actually contains",
        )
    return {
        "verdict": "pass",
        "issues": issues,
        "subject_source": source,
        "fps": fps,
        "duration_sec": duration,
        "blink_count": len(blinks),
        "blink_kinds": sorted(kinds),
        "blink_gaps_sec": [round(g, 3) for g in gaps],
        "negative_categories": sorted(categories),
        "video_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_portrait_micro_performance(params.get("plan"))
    report_path = out_dir / "portrait_micro_performance_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_portrait_micro_performance_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.portrait_micro_performance_gate",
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
                "portrait micro-performance gate: face belongs to the "
                "image and shape terms are banned, physical facts only, "
                "frame-grid blinks with varied 1.3-2.6s gaps and mixed "
                "kinds, eyes-head-hair chain, end cut mid-recovery, "
                "turn toward the nose side, per-image trimmed anti-drift "
                "negatives, portrait authorization for real people."
            ),
        )
    )
    return ["qa.portrait_micro_performance_gate"]


__all__ = [
    "BLINK_KINDS",
    "CHAIN_PARTS",
    "END_CUTS",
    "MAX_BLINK_GAP_SEC",
    "MIN_BLINK_GAP_SEC",
    "NEGATIVE_CATEGORIES",
    "SUBJECT_SOURCES",
    "check_portrait_micro_performance",
    "register_portrait_micro_performance_gate_capabilities_once",
]
