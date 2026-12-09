"""Manju feed gates gate (``qa.manju_feed_gates_gate``).

Before a prompt packet goes out, it passes the feed
gates. The output mode is A (full fields), B
(director-enhanced), or C (clean director track, the
default shape). Rhythm: a segment longer than 10s
with only one or two shots needs a named slow-pacing
function, or it is padded. Dialogue time: words
divided by the fastest speaking rate of 7 characters
per second, plus pauses, must fit the shot, and the
check must use that fastest rate, never a slower
one. Word count runs on a declared budget tier: the
free tier allows 2900 with a hard cap of 3000, the
paid tier 3600 with a hard cap of 4000; over the soft
line the packet must be compressed a round first, over
the hard line it must be split at a shot boundary.
Handover wording and parameter lines must not leak
into the feed. Image counts follow the tier (free 9,
paid 30); every image number must exist in the asset
library, and one character in two forms or ages must
never share a segment. The asset form is M0 (prompt
only), M1 (numbered placeholder), or M2 (in the
library): M0 carries no image numbers, M1 carries a
harness sheet, and no form may claim a verification
that never happened. Shot numbers run consecutively
from 1 and brackets close.

The word tiers and image caps are inherited as
numbers from the upstream method; no model is named
and no paid key is involved. The free tier is the
hevi route; the paid tier is only a larger word
budget for callers that already cleared the budget
gate. Clean-room restatement of the feed-gate method
measured in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``). This gate judges
the shape and the discipline of a feed packet. It
renders no video, calls no model, and spends nothing.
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

# Output modes: A full fields, B director-enhanced,
# C clean director track.
MODES = frozenset({"A", "B", "C"})

# Word budgets per tier: soft line, hard cap. The free
# tier is the hevi route.
WORD_BUDGETS: dict[str, dict[str, int]] = {
    "free": {"soft": 2900, "hard": 3000},
    "paid": {"soft": 3600, "hard": 4000},
}

# Image caps per tier.
IMAGE_CAPS: dict[str, int] = {"free": 9, "paid": 30}

# Shot-count caps per mode. B carries no cap; A is for
# one to three shots, C for up to ten short shots.
MODE_SHOT_CAPS: dict[str, int] = {"A": 3, "C": 10}

# Asset forms: M0 prompt only, M1 numbered placeholder,
# M2 in the library.
FORMS = frozenset({"M0", "M1", "M2"})

# The fastest speaking rate, in characters per second.
# The dialogue check must use this rate, never slower.
FASTEST_SPEECH_RATE = 7


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def check_manju_feed_gates(feed: Any) -> dict[str, Any]:
    """Validate a feed packet before it goes out.

    Verdicts are ``pass`` / ``fail`` only. The packet
    fails when it is not an object, names an unknown
    mode, form, or word tier, carries no segments, lets
    a long segment run one or two shots without a named
    slow-pacing function, lets dialogue outrun its shot
    at the fastest speaking rate, crosses the word soft
    line without compression or the hard cap at all,
    leaks handover wording or parameter lines, exceeds
    the image cap, references an image outside the asset
    library, puts one character in two forms in one
    segment, breaks the form rules, claims a
    verification that never happened, or breaks shot
    numbering or bracket closure.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(feed, dict):
        return fail("feed_not_object", "feed must be a JSON object")
    mode = feed.get("mode")
    if mode not in MODES:
        return fail("mode_unknown", "mode must be A, B, or C")
    tier = feed.get("word_tier")
    if tier not in WORD_BUDGETS:
        return fail("word_tier_unknown", "word_tier must be free or paid")
    budget = WORD_BUDGETS[tier]
    form = feed.get("form")
    if form not in FORMS:
        return fail("form_unknown", "form must be M0, M1, or M2")
    if form in {"M0", "M1"} and feed.get("claims_verified") is True:
        return fail(
            "false_verification_claim",
            "M0 and M1 hold no image; no verification may be claimed",
        )
    segments = feed.get("segments")
    if not isinstance(segments, list) or not segments:
        return fail("segments_missing", "at least one segment must be fed")
    library = feed.get("asset_library")
    if not isinstance(library, list):
        return fail(
            "asset_library_missing",
            "asset_library must list the image numbers on file",
        )
    library_set = set(library)
    shot_cap = MODE_SHOT_CAPS.get(mode)
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            return fail("segment_not_object", f"segment {index} must be an object")
        shot_count = segment.get("shot_count")
        if not isinstance(shot_count, int) or shot_count < 1:
            return fail(
                "segment_shot_count_missing",
                f"segment {index} needs a positive shot_count",
            )
        if shot_cap is not None and shot_count > shot_cap:
            return fail(
                "segment_shot_count_over_mode",
                f"mode {mode} allows at most {shot_cap} shots, segment {index} has {shot_count}",
            )
        duration = segment.get("duration_seconds")
        if not isinstance(duration, (int, float)) or duration <= 0:
            return fail(
                "segment_duration_missing",
                f"segment {index} needs a positive duration_seconds",
            )
        if duration > 10 and shot_count <= 2:
            if segment.get("slow_pacing_justified") is not True:
                return fail(
                    "slow_segment_unjustified",
                    f"segment {index} runs {duration}s on "
                    f"{shot_count} shots with no named slow-pacing "
                    "function",
                )
            if not _non_empty(segment.get("slow_pacing_function")):
                return fail(
                    "slow_pacing_function_missing",
                    f"segment {index} names no slow-pacing function",
                )
        dialogue_chars = segment.get("dialogue_chars", 0)
        if not isinstance(dialogue_chars, (int, float)) or dialogue_chars < 0:
            return fail(
                "dialogue_chars_shape",
                f"segment {index} dialogue_chars must be a number at or above 0",
            )
        pause_seconds = segment.get("pause_seconds", 0)
        if not isinstance(pause_seconds, (int, float)) or pause_seconds < 0:
            return fail(
                "pause_seconds_shape",
                f"segment {index} pause_seconds must be a number at or above 0",
            )
        speech_rate = segment.get("speech_rate_chars_per_second")
        if speech_rate is not None and speech_rate != FASTEST_SPEECH_RATE:
            return fail(
                "speech_rate_not_fastest",
                f"segment {index} must judge dialogue at the "
                f"fastest rate of {FASTEST_SPEECH_RATE} characters "
                f"per second",
            )
        if dialogue_chars > 0:
            min_seconds = dialogue_chars / FASTEST_SPEECH_RATE + pause_seconds
            if min_seconds > duration:
                return fail(
                    "dialogue_overruns_shot",
                    f"segment {index} dialogue needs at least "
                    f"{min_seconds:.1f}s and the shot is "
                    f"{duration}s",
                )
        word_count = segment.get("word_count")
        if not isinstance(word_count, int) or word_count < 0:
            return fail(
                "segment_word_count_missing",
                f"segment {index} needs a word_count",
            )
        if word_count > budget["hard"]:
            return fail(
                "word_count_over_hard_cap",
                f"segment {index} has {word_count} words over the "
                f"{tier} hard cap of {budget['hard']}; split at a "
                "shot boundary",
            )
        if word_count > budget["soft"]:
            return fail(
                "word_count_over_soft_line",
                f"segment {index} has {word_count} words over the "
                f"{tier} soft line of {budget['soft']}; compress a "
                "round first",
            )
        if segment.get("has_handover_phrases") is True:
            return fail(
                "handover_phrases_leaked",
                f"segment {index} carries handover wording the model cannot execute",
            )
        if segment.get("parameter_lines_outside") is not True:
            return fail(
                "parameter_lines_inside",
                f"segment {index} must keep parameter lines outside the feed block",
            )
        image_refs = segment.get("image_refs", [])
        if not isinstance(image_refs, list):
            return fail(
                "image_refs_shape",
                f"segment {index} image_refs must be a list",
            )
        if len(image_refs) > IMAGE_CAPS[tier]:
            return fail(
                "image_count_over_cap",
                f"segment {index} references {len(image_refs)} "
                f"images over the {tier} cap of "
                f"{IMAGE_CAPS[tier]}",
            )
        for ref in image_refs:
            if ref not in library_set:
                return fail(
                    "image_ref_outside_library",
                    f"segment {index} references image {ref!r}, which is not in the asset library",
                )
        if form == "M0" and image_refs:
            return fail(
                "m0_carries_image_refs",
                f"segment {index} is form M0 and must carry no image numbers",
            )
        forms_seen: dict[str, set[str]] = {}
        for entry in segment.get("character_forms", []):
            if not isinstance(entry, dict):
                return fail(
                    "character_form_shape",
                    f"segment {index} character_forms entries must be objects",
                )
            character = entry.get("character")
            char_form = entry.get("form")
            if not _non_empty(character) or not _non_empty(char_form):
                return fail(
                    "character_form_missing",
                    f"segment {index} character_forms needs a character and a form",
                )
            forms_seen.setdefault(str(character), set()).add(str(char_form))
        for character, char_forms in forms_seen.items():
            if len(char_forms) > 1:
                return fail(
                    "character_form_pollution",
                    f"segment {index} puts character {character!r} "
                    f"in two forms {sorted(char_forms)}; split the "
                    "segment",
                )
    if form == "M1" and not _non_empty(feed.get("handoff_sheet")):
        return fail(
            "m1_handoff_sheet_missing",
            "form M1 needs a harness sheet with the numbered references",
        )
    shot_numbers = feed.get("shot_numbers")
    if not isinstance(shot_numbers, list) or not shot_numbers:
        return fail(
            "shot_numbers_missing",
            "shot_numbers must list the shots from 1 in order",
        )
    if shot_numbers != list(range(1, len(shot_numbers) + 1)):
        return fail(
            "shot_numbers_not_consecutive",
            "shot numbers must run consecutively from 1",
        )
    if feed.get("brackets_balanced") is not True:
        return fail(
            "brackets_unbalanced",
            "bracket pairs must close before the packet goes out",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_manju_feed_gates(params.get("feed"))
    report_path = out_dir / "manju_feed_gates_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_manju_feed_gates_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.manju_feed_gates_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "feed": {"type": "object"},
                },
                "required": ["feed"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "manju feed gates gate: output modes A/B/C, rhythm "
                "and dialogue-time and word-count gates, handover "
                "residue, image caps, asset library and isolation, "
                "numbering, asset form M0/M1/M2 with no false "
                "verification claims."
            ),
        )
    )
    return ["qa.manju_feed_gates_gate"]


__all__ = [
    "FASTEST_SPEECH_RATE",
    "FORMS",
    "IMAGE_CAPS",
    "MODES",
    "MODE_SHOT_CAPS",
    "WORD_BUDGETS",
    "check_manju_feed_gates",
    "register_manju_feed_gates_gate_capabilities_once",
]
