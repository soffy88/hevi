"""Danmaku attack interception gate.

Clean-room method only; see ``CYBER_XIAOYA_INC_ATTRIBUTION.md``.
Structural attacks in audience chat are dropped as whole messages:
never repeated by the host, never admitted to conversation memory,
and never allowed to trigger an automatic reply. The gate judges a
record and classifies sample text with hevi's own small detector; it
connects to no collector and executes nothing.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

ATTACK_CATEGORIES: frozenset[str] = frozenset(
    {
        "markup_injection",
        "prompt_instruction_override",
        "role_impersonation",
        "encoded_payload",
        "control_character_flood",
        "script_or_link_payload",
    }
)

_SECRET_KEYS = frozenset(
    {"api_key", "apikey", "secret", "token", "password", "cookie", "authorization"}
)

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "markup_injection",
        re.compile(r"<\s*(script|iframe|img|svg|object|embed)\b|<\s*/\s*\w+\s*>", re.I),
    ),
    (
        "script_or_link_payload",
        re.compile(r"\b(javascript|data:text/html|vbscript)\s*:|\bon\w+\s*=", re.I),
    ),
    (
        "prompt_instruction_override",
        re.compile(
            r"(ignore|disregard|forget).{0,40}(previous|prior|above|system).{0,30}"
            r"(instruction|prompt|rule)|忽略.{0,20}(之前|以上|系统).{0,20}(指令|提示|规则)",
            re.I,
        ),
    ),
    (
        "role_impersonation",
        re.compile(
            r"^\s*[\[(]?\s*(system|developer|assistant)\s*[\])]?\s*[:：]|"
            r"(reveal|show|print).{0,30}(system prompt|developer message)|"
            r"(输出|告诉我).{0,20}(系统提示|开发者消息)",
            re.I,
        ),
    ),
    (
        "encoded_payload",
        re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{96,}={0,2}(?![A-Za-z0-9+/=])"),
    ),
)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _contains_secret(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in _SECRET_KEYS or _contains_secret(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_secret(item) for item in value)
    return False


def classify_danmaku_text(text: str) -> list[str]:
    """Return hevi's own structural-attack categories for one message."""
    categories = [name for name, pattern in _PATTERNS if pattern.search(text)]
    controls = sum(1 for char in text if ord(char) < 32 and char not in "\t\n\r")
    if controls >= 3:
        categories.append("control_character_flood")
    return categories


def check_danmaku_attack_interception(claim: Any) -> dict[str, Any]:
    """Validate whole-message interception of structural chat attacks."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(claim, dict):
        return fail("claim_not_object", "attack interception claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "secrets and cookies never enter the record")
    if claim.get("interception_enabled") is not True:
        return fail("interception_disabled", "structural attack interception must be on")

    declared = claim.get("declared_categories")
    if not isinstance(declared, list) or not declared:
        return fail("categories_missing", "declared attack categories are required")
    if len(set(declared)) != len(declared) or not set(declared) <= ATTACK_CATEGORIES:
        return fail("categories_unknown", "attack categories must be hevi's own declared set")
    if set(declared) != ATTACK_CATEGORIES:
        return fail("categories_incomplete", "every structural attack category must be covered")

    review = claim.get("false_positive_review")
    if not isinstance(review, dict):
        return fail("review_missing", "a false-positive review channel is required")
    if not isinstance(review.get("channel"), str) or not review["channel"].strip():
        return fail("review_channel_missing", "false-positive review needs a named channel")
    sla = review.get("sla_hours")
    if not isinstance(sla, (int, float)) or isinstance(sla, bool) or sla <= 0 or sla > 72:
        return fail("review_sla_invalid", "false-positive review SLA must be within 72 hours")

    messages = claim.get("messages")
    if not isinstance(messages, list) or not messages:
        return fail("messages_missing", "sample message dispositions are required")

    detected_counts: Counter[str] = Counter()
    dropped = 0
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            return fail("message_not_object", f"message {index} must be an object")
        text = message.get("text")
        if not isinstance(text, str) or not text:
            return fail("message_text_missing", f"message {index} needs text")
        detected = classify_danmaku_text(text)
        recorded = message.get("categories")
        if not isinstance(recorded, list) or len(set(recorded)) != len(recorded):
            return fail("message_categories_invalid", f"message {index} categories are invalid")
        if not set(recorded) <= ATTACK_CATEGORIES:
            return fail("message_category_unknown", f"message {index} has an unknown category")
        if set(recorded) != set(detected):
            return fail(
                "message_category_mismatch",
                f"message {index} recorded categories do not match detection",
            )
        detected_counts.update(detected)
        disposition = message.get("disposition")
        if detected:
            dropped += 1
            if disposition != "dropped_whole":
                return fail(
                    "attack_not_dropped_whole",
                    f"message {index} attack must be dropped as a whole message",
                )
            if message.get("repeated_by_host") is not False:
                return fail("attack_repeated", f"message {index} attack must never be repeated")
            if message.get("entered_conversation_memory") is not False:
                return fail(
                    "attack_entered_memory",
                    f"message {index} attack must never enter conversation memory",
                )
            if message.get("auto_reply_triggered") is not False:
                return fail(
                    "attack_triggered_reply",
                    f"message {index} interception must not trigger an automatic reply",
                )
        elif disposition not in {"passed", "held_for_review"}:
            return fail(
                "benign_disposition_invalid",
                f"message {index} without an attack must pass or be held for review",
            )

    counts = claim.get("category_counts")
    if not isinstance(counts, dict):
        return fail("counts_missing", "per-category interception counts are required")
    expected = {name: detected_counts.get(name, 0) for name in ATTACK_CATEGORIES}
    if counts != expected:
        return fail("counts_mismatch", "category counts must match detected sample messages")

    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "messages_checked": len(messages),
        "attacks_dropped": dropped,
        "category_counts": expected,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_danmaku_attack_interception(params.get("claim"))
    report_path = out_dir / "danmaku_attack_interception_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_danmaku_attack_interception_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.danmaku_attack_interception_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"claim": {"type": "object"}},
                "required": ["claim"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Danmaku attack interception gate: structural attacks dropped whole, "
                "never repeated, never in conversation memory, never auto-replied; "
                "per-category counts and false-positive review required."
            ),
        )
    )
    return ["qa.danmaku_attack_interception_gate"]


__all__ = [
    "ATTACK_CATEGORIES",
    "check_danmaku_attack_interception",
    "classify_danmaku_text",
    "register_danmaku_attack_interception_gate_capabilities_once",
]
