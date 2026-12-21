"""Streaming window protocol gate (``qa.streaming_window_protocol_gate``).

Discipline for one realtime streaming-engine session record:
control messages travel on their own channel, separate from
video and audio window frames; frame sequence numbers strictly
increase and frame times never go backwards; generation is
cancelled only at a window boundary, and a cancellation is
never claimed stopped without an engine receipt; idle periods
cross-fade instead of cutting; the video worker stays resident
across voice switches; voices are own or authorized only, a
cloned voice is refused; an uploaded real-person portrait
passes portrait authorization first. No engine is connected
here and no key ever enters a session record.

Clean-room restatement; see ``LOCAVATAR_ATTRIBUTION.md``.
The gate judges session records; it streams nothing.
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

CHANNELS = frozenset({"control", "video", "audio"})
FRAME_KINDS = frozenset({"control", "video", "audio"})
VOICE_SOURCES = frozenset({"own", "authorized"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_streaming_window_protocol(record: Any) -> dict[str, Any]:
    """Validate one realtime streaming session record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the session record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it streams nothing")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "keys and secrets never enter a session record")
    if record.get("voice_source") == "cloned":
        return fail("cloned_voice_refused", "a cloned voice is never a route here")
    if record.get("voice_source") not in VOICE_SOURCES:
        return fail("voice_source_undeclared", "the voice is declared own or authorized")
    if record.get("portrait_source") == "uploaded_real_person" and (
        record.get("portrait_authorized") is not True
    ):
        return fail(
            "portrait_unauthorized",
            "an uploaded real-person portrait passes portrait authorization first",
        )
    channels = record.get("channels")
    if not isinstance(channels, dict) or set(channels) != CHANNELS:
        return fail("channels_incomplete", "control, video, and audio channels are all declared")
    values = list(channels.values())
    if not all(isinstance(v, str) and v for v in values) or len(set(values)) != len(values):
        return fail(
            "channels_not_separate",
            "control messages and media frames travel on separate channels",
        )
    frames = record.get("frames")
    if not isinstance(frames, list) or not frames:
        return fail("frames_missing", "the frame log is a non-empty list")
    last_seq: Any = None
    last_at: Any = None
    for frame in frames:
        if not isinstance(frame, dict) or frame.get("kind") not in FRAME_KINDS:
            return fail("frame_kind_invalid", "every frame declares a known kind")
        seq = frame.get("seq")
        at = frame.get("at_ms")
        if not isinstance(seq, int) or isinstance(seq, bool) or not _is_number(at):
            return fail("frame_stamp_missing", "every frame carries a sequence and a time")
        if last_seq is not None and seq <= last_seq:
            return fail("frame_seq_not_monotonic", "frame sequences strictly increase")
        if last_at is not None and at < last_at:
            return fail("frame_time_regresses", "frame times never go backwards")
        last_seq = seq
        last_at = at
    windows = record.get("windows")
    if not isinstance(windows, list) or not windows:
        return fail("windows_missing", "the window list is a non-empty list")
    window_ids = set()
    last_end: Any = None
    for window in windows:
        if not isinstance(window, dict) or not window.get("window_id"):
            return fail("window_id_missing", "every window carries an id")
        start = window.get("start_seq")
        end = window.get("end_seq")
        if not isinstance(start, int) or not isinstance(end, int) or end < start:
            return fail("window_span_invalid", "a window spans start_seq to end_seq in order")
        if last_end is not None and start <= last_end:
            return fail("windows_overlap", "windows never overlap and stay in order")
        window_ids.add(window["window_id"])
        last_end = end
    for cancel in record.get("cancellations") or []:
        if not isinstance(cancel, dict) or cancel.get("window_id") not in window_ids:
            return fail("cancel_window_unknown", "a cancellation names a declared window")
        if cancel.get("at_boundary") is not True:
            return fail(
                "cancel_not_at_boundary",
                "generation is cancelled only at a window boundary",
            )
        if cancel.get("claimed_stopped") is True and cancel.get("receipt") is not True:
            return fail(
                "stopped_claimed_without_receipt",
                "a cancellation is never claimed stopped without an engine receipt",
            )
    crossfade = record.get("idle_crossfade")
    if not isinstance(crossfade, dict) or crossfade.get("enabled") is not True:
        return fail("idle_crossfade_missing", "idle periods cross-fade instead of cutting")
    if not _is_number(crossfade.get("duration_ms")) or crossfade["duration_ms"] <= 0:
        return fail("idle_crossfade_duration", "the cross-fade duration is a positive number")
    worker = record.get("worker")
    if not isinstance(worker, dict) or worker.get("resident") is not True:
        return fail("worker_not_resident", "the video worker stays resident across switches")
    if worker.get("voice_switch_restarts_worker") is True:
        return fail(
            "voice_switch_restarts_worker",
            "switching voice never restarts the resident worker",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_streaming_window_protocol(params.get("record"))
    report_path = out_dir / "streaming_window_protocol_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_streaming_window_protocol_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.streaming_window_protocol_gate",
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
                "Streaming window protocol gate: control and "
                "media channels separate, frame sequence and "
                "time monotonic, cancellation at window "
                "boundaries only and never claimed stopped "
                "without a receipt, idle cross-fade, resident "
                "worker across voice switches, cloned voice "
                "and unauthorized portraits refused."
            ),
        )
    )
    return ["qa.streaming_window_protocol_gate"]


__all__ = [
    "CHANNELS",
    "FRAME_KINDS",
    "SECRET_FIELDS",
    "VOICE_SOURCES",
    "check_streaming_window_protocol",
    "register_streaming_window_protocol_gate_capabilities_once",
]
