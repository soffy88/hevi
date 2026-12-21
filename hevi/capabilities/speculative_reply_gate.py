"""Speculative reply gate (``qa.speculative_reply_gate``).

Discipline for one speculative-reply record: ASR partial
results may start a speculative reply early, but nothing is
released to the listener before the final transcript confirms
it, and released content matches the final transcript;
greetings and common replies may be pre-rendered only with a
declared invalidation condition and an own or authorized
voice, a cloned voice is refused; a warmup claim carries its
measured duration as evidence.

Clean-room restatement; see ``LOCAVATAR_ATTRIBUTION.md``.
The gate judges reply records; it answers nothing.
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

PRERENDER_KINDS = frozenset({"greeting", "common_reply", "idle_loop"})
VOICE_SOURCES = frozenset({"own", "authorized"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_speculative_reply(record: Any) -> dict[str, Any]:
    """Validate one speculative reply record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the reply record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it answers nothing")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "keys and secrets never enter a reply record")
    partials = record.get("asr_partials")
    if not isinstance(partials, list) or not partials:
        return fail("partials_missing", "the ASR partial log is a non-empty list")
    last_at: Any = None
    for partial in partials:
        if not isinstance(partial, dict) or not _is_number(partial.get("at_ms")):
            return fail("partial_time_missing", "every ASR partial carries its time")
        if last_at is not None and partial["at_ms"] < last_at:
            return fail("partial_time_regresses", "partial times never go backwards")
        last_at = partial["at_ms"]
    final_at = record.get("final_transcript_at_ms")
    if not _is_number(final_at):
        return fail("final_transcript_missing", "the final transcript time is recorded")
    if final_at < last_at:
        return fail("final_before_partials", "the final transcript follows the partials")
    speculative_at = record.get("speculative_started_at_ms")
    if speculative_at is not None and not _is_number(speculative_at):
        return fail("speculative_time_invalid", "the speculative start is a number when present")
    released_at = record.get("released_at_ms")
    if released_at is not None:
        if not _is_number(released_at):
            return fail("release_time_invalid", "the release time is a number when present")
        if released_at < final_at:
            return fail(
                "released_before_final",
                "nothing is released before the final transcript confirms it",
            )
        if record.get("released_matches_final") is not True:
            return fail(
                "released_content_unconfirmed",
                "released content matches the final transcript",
            )
    if record.get("unconfirmed_released") is True:
        return fail(
            "unconfirmed_content_released",
            "speculative content is never released unconfirmed",
        )
    for item in record.get("prerendered") or []:
        if not isinstance(item, dict) or item.get("kind") not in PRERENDER_KINDS:
            return fail("prerender_kind_invalid", "pre-rendered items declare a known kind")
        if item.get("voice_source") == "cloned":
            return fail("cloned_voice_refused", "a cloned voice is never a route here")
        if item.get("voice_source") not in VOICE_SOURCES:
            return fail("voice_source_undeclared", "the voice is declared own or authorized")
        invalidated_when = item.get("invalidated_when")
        if not isinstance(invalidated_when, str) or not invalidated_when:
            return fail(
                "prerender_invalidation_missing",
                "every pre-rendered item declares when it is invalidated",
            )
    warmup = record.get("warmup")
    if record.get("warmup_claimed") is True:
        if not isinstance(warmup, dict) or warmup.get("performed") is not True:
            return fail("warmup_not_performed", "a warmup claim means warmup was performed")
        if not _is_number(warmup.get("duration_ms")) or warmup["duration_ms"] <= 0:
            return fail(
                "warmup_evidence_missing",
                "a warmup claim carries its measured duration as evidence",
            )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_speculative_reply(params.get("record"))
    report_path = out_dir / "speculative_reply_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_speculative_reply_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.speculative_reply_gate",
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
                "Speculative reply gate: ASR partials may "
                "start a reply early, nothing releases before "
                "the final transcript confirms it, released "
                "content matches the final, pre-rendered items "
                "declare invalidation and an own or authorized "
                "voice, warmup claims carry measured duration."
            ),
        )
    )
    return ["qa.speculative_reply_gate"]


__all__ = [
    "PRERENDER_KINDS",
    "SECRET_FIELDS",
    "VOICE_SOURCES",
    "check_speculative_reply",
    "register_speculative_reply_gate_capabilities_once",
]
