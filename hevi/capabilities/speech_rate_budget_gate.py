"""Speech-rate budget gate (``qa.speech_rate_budget_gate``).

Lip sync breaks when a script asks a voice to speak faster
than the generating model can articulate. The safe rate is
model-dependent: hevi's existing discipline budgets roughly
3-3.5 spoken characters per second for one model family,
while the upstream recipe budgets 4-5 for another. Writing
either number down as universal would be wrong for the
other. This gate therefore budgets by declared model
profile: the plan names its profile, dialogue characters are
counted, pause time is budgeted in three tiers (short comma
pause, sentence pause, thinking pause), breathing room of
10-15 percent of the clip is reserved for pauses and
reactions, sentences stay short, and the resulting speaking
rate must land inside the profile band. Thresholds are
discipline approximations from the two source recipes and
are marked uncalibrated against hevi-measured output.

Clean-room restatement of the speech-rate discipline
measured in the upstream read-only checkout, reconciled
with hevi's existing rate discipline (see
``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``). This gate judges a
declared plan; it synthesizes no voice, clones nothing, and
calls no paid model.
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

# Spoken characters per second, by declared model profile.
# Both bands are recipe discipline, not hevi measurements.
MODEL_PROFILES: dict[str, tuple[float, float]] = {
    "seedance": (3.0, 3.5),
    "wan_family": (4.0, 5.0),
}
# Pause tiers in seconds: comma, sentence, thinking.
PAUSE_TIERS: dict[str, tuple[float, float]] = {
    "comma": (0.2, 0.3),
    "sentence": (0.5, 0.8),
    "thinking": (0.8, 1.2),
}
BREATHING_ROOM_MIN = 0.10
BREATHING_ROOM_MAX = 0.15
SENTENCE_MAX_CHARS = 15
_SPOKEN_RE = re.compile(r"[0-9A-Za-z\u4e00-\u9fff]")
_SENTENCE_SPLIT_RE = re.compile(r"[。！？!?；;\n]+")
_SECRET_KEYS = ("api_key", "apikey", "token", "secret", "password", "cookie")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _secret_key_present(node: Any) -> bool:
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).lower() in _SECRET_KEYS:
                return True
            if _secret_key_present(value):
                return True
    elif isinstance(node, list):
        return any(_secret_key_present(item) for item in node)
    return False


def spoken_char_count(text: str) -> int:
    """Count spoken characters, ignoring punctuation and spaces."""
    return len(_SPOKEN_RE.findall(text))


def check_speech_rate_budget(plan: Any) -> dict[str, Any]:
    """Validate a speech budget plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "speech budget plan must be an object")
    if _secret_key_present(plan):
        return fail("secret_in_plan", "credentials never belong in a plan")
    profile = plan.get("model_profile")
    if profile not in MODEL_PROFILES:
        return fail(
            "model_profile_unknown",
            "declare the model profile: "
            + ", ".join(sorted(MODEL_PROFILES)),
        )
    rate_min, rate_max = MODEL_PROFILES[str(profile)]
    total = plan.get("total_duration_sec")
    if not _is_number(total) or float(total) <= 0:
        return fail(
            "total_duration_invalid",
            "declare the total clip duration in seconds",
        )
    total_f = float(total)
    dialogue = plan.get("dialogue")
    if not isinstance(dialogue, str) or not dialogue.strip():
        return fail("dialogue_missing", "the plan needs its dialogue text")
    chars = spoken_char_count(dialogue)
    if chars == 0:
        return fail("dialogue_empty", "dialogue has no spoken characters")

    sentences = [
        part for part in _SENTENCE_SPLIT_RE.split(dialogue) if part.strip()
    ]
    long_sentences = [
        spoken_char_count(part)
        for part in sentences
        if spoken_char_count(part) > SENTENCE_MAX_CHARS
    ]
    if long_sentences:
        return fail(
            "sentence_too_long",
            f"sentences run at most {SENTENCE_MAX_CHARS} spoken "
            f"characters; found {long_sentences}",
        )
    if plan.get("lip_closure_checked") is not True:
        return fail(
            "lip_closure_unchecked",
            "declare that closed-lip sounds (b/p/m) and labial "
            "sounds (f) were checked against the mouth plan",
        )

    pauses = plan.get("pauses")
    if not isinstance(pauses, list) or not pauses:
        return fail(
            "pauses_missing",
            "budget pauses by tier: comma, sentence, thinking",
        )
    pause_sec = 0.0
    pause_counts: dict[str, int] = {}
    for index, pause in enumerate(pauses):
        if not isinstance(pause, dict):
            return fail(
                "pause_not_object", f"pause {index} must be an object"
            )
        tier = pause.get("tier")
        if tier not in PAUSE_TIERS:
            return fail(
                "pause_tier_unknown",
                f"pause {index} tier must be comma, sentence, "
                "or thinking",
            )
        seconds = pause.get("seconds")
        low, high = PAUSE_TIERS[str(tier)]
        if not _is_number(seconds) or not low <= float(seconds) <= high:
            return fail(
                "pause_seconds_out_of_tier",
                f"pause {index} is a {tier} pause and runs "
                f"{low}-{high}s",
            )
        pause_sec += float(seconds)
        pause_counts[str(tier)] = pause_counts.get(str(tier), 0) + 1

    breathing_room = pause_sec / total_f
    if not BREATHING_ROOM_MIN <= breathing_room <= BREATHING_ROOM_MAX:
        return fail(
            "breathing_room_out_of_range",
            f"pauses take {breathing_room:.1%} of the clip; "
            f"reserve {BREATHING_ROOM_MIN:.0%}-"
            f"{BREATHING_ROOM_MAX:.0%} for pauses and reactions",
        )
    speaking_sec = total_f - pause_sec
    if speaking_sec <= 0:
        return fail(
            "no_speaking_time", "pauses consume the whole clip"
        )
    rate = chars / speaking_sec
    if not rate_min <= rate <= rate_max:
        return fail(
            "speech_rate_out_of_profile",
            f"{chars} spoken characters over {speaking_sec:.2f}s "
            f"of speaking time is {rate:.2f} chars/sec; the "
            f"{profile} profile budgets {rate_min}-{rate_max}",
        )
    return {
        "verdict": "pass",
        "issues": issues,
        "model_profile": profile,
        "dialogue_chars": chars,
        "sentence_count": len(sentences),
        "pause_counts": pause_counts,
        "pause_sec": round(pause_sec, 3),
        "breathing_room": round(breathing_room, 3),
        "chars_per_sec": round(rate, 3),
        "calibration": "uncalibrated_against_hevi_measured_output",
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_speech_rate_budget(params.get("plan"))
    report_path = out_dir / "speech_rate_budget_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_speech_rate_budget_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.speech_rate_budget_gate",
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
                "speech-rate budget gate: rate band by declared "
                "model profile (seedance 3-3.5, wan_family 4-5 "
                "chars/sec), three pause tiers, 10-15 percent "
                "breathing room, short sentences, lip-closure "
                "check declared; thresholds uncalibrated."
            ),
        )
    )
    return ["qa.speech_rate_budget_gate"]


__all__ = [
    "MODEL_PROFILES",
    "PAUSE_TIERS",
    "check_speech_rate_budget",
    "register_speech_rate_budget_gate_capabilities_once",
    "spoken_char_count",
]
