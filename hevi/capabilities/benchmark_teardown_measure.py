"""Benchmark teardown measurement (``video.benchmark_teardown_measure``).

Clean-room method graft; see ``BENCHMARK_TEARDOWN_ATTRIBUTION.md``.
Measures a local reference clip with ffmpeg/ffprobe and the standard
library only, so a benchmark's structure can be studied from hard
numbers instead of eyeballing: container/stream facts (aspect,
exact duration, fps), scene-cut timestamps, a timestamped contact
sheet, keyframes with a 10 percent coordinate grid burned in for
manual readings, and an audio rhythm summary (estimated BPM and
strong-beat peak timestamps).

Boundaries, same as the rest of the registry:

* Local files only. This module never downloads anything; the caller
  supplies a path plus a ``rights`` declaration (the shared
  ``require_rights`` contract). No declaration, no measurement.
* Teardown studies structure for hevi's own characters and original
  work. It does not extract a face, a persona, a voice, or footage
  to reuse, and the report carries that declaration.
* Anything not actually measured is reported as ``None`` with a
  ``not_measured`` note -- never invented. Grid readings (head top /
  eye line as a percentage of frame height) are a manual interface:
  the module burns the grid and validates caller-supplied readings;
  it does not pretend to see the subject.
* The BPM estimate is a stdlib onset-envelope autocorrelation. It is
  a planning number, labelled ``estimate``; ``audio.music_analyze``
  remains the precise path when librosa analysis is wanted.
"""

from __future__ import annotations

import json
import math
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)
from hevi.capabilities.video_step_segmentation import require_rights

_Registered = False
_PREFIX = "benchmark_teardown_measure: "

ORIGINALITY_DECLARATION = (
    "Teardown only: measurements study structure for hevi's own "
    "characters and original work. Do not reuse the reference's "
    "face, persona, voice, footage, or expression."
)

DEFAULT_SCENE_THRESHOLD = 0.4
DEFAULT_CONTACT_FRAMES = 12
MAX_CONTACT_FRAMES = 48
GRID_STEP_PCT = 10


def _fail(message: str) -> CapabilityError:
    return CapabilityError(_PREFIX + message)


def _run(cmd: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise _fail(f"tool failed to run: {cmd[0]}: {exc}") from exc


def probe_video(video_path: Path) -> dict[str, Any]:
    """ffprobe stream facts; refuses unreadable or video-less files."""
    result = _run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(video_path),
        ]
    )
    if result.returncode != 0:
        raise _fail(f"ffprobe could not read {video_path.name}")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise _fail("ffprobe returned unparseable output") from exc
    streams = payload.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise _fail("file carries no video stream")
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)
    fps = _parse_rate(video.get("avg_frame_rate") or video.get("r_frame_rate"))
    duration = _parse_float((payload.get("format") or {}).get("duration"))
    if duration is None:
        duration = _parse_float(video.get("duration"))
    return {
        "width": width or None,
        "height": height or None,
        "aspect": _aspect_label(width, height),
        "fps": round(fps, 3) if fps else None,
        "duration_s": round(duration, 3) if duration is not None else None,
        "video_codec": video.get("codec_name"),
        "has_audio": audio is not None,
        "audio_codec": audio.get("codec_name") if audio else None,
    }


def _parse_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_rate(value: Any) -> float | None:
    if not isinstance(value, str) or "/" not in value:
        return _parse_float(value)
    num, _, den = value.partition("/")
    try:
        denominator = float(den)
        return float(num) / denominator if denominator else None
    except ValueError:
        return None


def _aspect_label(width: int, height: int) -> str | None:
    if not width or not height:
        return None
    divisor = math.gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def detect_scene_cuts(
    video_path: Path, threshold: float = DEFAULT_SCENE_THRESHOLD
) -> list[float]:
    """Scene-cut timestamps via ffmpeg scene selection (seconds)."""
    if not 0.0 < threshold < 1.0:
        raise _fail("scene_threshold must be between 0 and 1")
    result = _run(
        [
            "ffmpeg", "-hide_banner", "-i", str(video_path),
            "-filter:v", f"select='gt(scene,{threshold})',showinfo",
            "-f", "null", "-",
        ]
    )
    cuts = []
    for match in re.finditer(r"pts_time:([0-9.]+)", result.stderr):
        stamp = float(match.group(1))
        if stamp > 0.05:
            cuts.append(round(stamp, 3))
    return sorted(set(cuts))


def extract_contact_sheet(
    video_path: Path, out_dir: Path, duration_s: float, frames: int
) -> dict[str, Any]:
    """Evenly spaced frames tiled into one sheet, with timestamps."""
    frames = max(1, min(int(frames), MAX_CONTACT_FRAMES))
    stamps = [
        round(duration_s * (index + 0.5) / frames, 3) for index in range(frames)
    ]
    cols = math.ceil(math.sqrt(frames))
    rows = math.ceil(frames / cols)
    sheet = out_dir / "contact_sheet.png"
    interval = duration_s / frames
    result = _run(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(video_path),
            "-vf",
            f"fps=1/{interval:.6f},scale=270:-2,tile={cols}x{rows}",
            "-frames:v", "1", str(sheet),
        ]
    )
    if result.returncode != 0 or not sheet.exists():
        return {"path": None, "frame_timestamps_s": stamps,
                "not_measured": "contact sheet render failed"}
    return {"path": str(sheet), "frame_timestamps_s": stamps,
            "grid": f"{cols}x{rows}"}


def extract_grid_keyframes(
    video_path: Path,
    out_dir: Path,
    stamps: list[float],
    width: int | None,
    height: int | None,
) -> list[dict[str, Any]]:
    """Keyframes with a burned-in 10 percent coordinate grid.

    The grid is for a human (or a vision pass elsewhere) to read
    subject placement as a percentage of frame height. This module
    measures nothing about the subject itself.
    """
    entries = []
    for index, stamp in enumerate(stamps):
        frame = out_dir / f"grid_keyframe_{index:02d}.png"
        vf = "scale=540:-2"
        if width and height:
            vf += (
                ",drawgrid=w=iw/10:h=ih/10:t=1:color=white@0.45"
            )
        result = _run(
            [
                "ffmpeg", "-hide_banner", "-y", "-ss", f"{stamp:.3f}",
                "-i", str(video_path), "-vf", vf,
                "-frames:v", "1", str(frame),
            ]
        )
        ok = result.returncode == 0 and frame.exists()
        entries.append(
            {
                "timestamp_s": stamp,
                "path": str(frame) if ok else None,
                "grid_step_pct": GRID_STEP_PCT if ok else None,
                "readings": None,
                "not_measured": None if ok else "keyframe extract failed",
            }
        )
    return entries


def validate_grid_readings(readings: Any) -> dict[str, Any]:
    """Validate caller-supplied manual grid readings (percentages)."""
    if readings is None:
        return {"status": "not_measured",
                "note": "no manual grid readings supplied"}
    if not isinstance(readings, list) or not readings:
        raise _fail("grid_readings must be a non-empty list when supplied")
    cleaned = []
    for entry in readings:
        if not isinstance(entry, dict):
            raise _fail("each grid reading must be an object")
        stamp = _parse_float(entry.get("timestamp_s"))
        if stamp is None or stamp < 0:
            raise _fail("grid reading timestamp_s must be a non-negative number")
        item: dict[str, Any] = {"timestamp_s": round(stamp, 3)}
        for field in ("head_top_pct", "eye_line_pct", "subject_width_pct"):
            value = entry.get(field)
            if value is None:
                item[field] = None
                continue
            number = _parse_float(value)
            if number is None or not 0.0 <= number <= 100.0:
                raise _fail(f"grid reading {field} must be within 0-100")
            item[field] = round(number, 2)
        anchor = entry.get("constant_anchor")
        item["constant_anchor"] = anchor.strip() if isinstance(anchor, str) else None
        cleaned.append(item)
    return {"status": "manual", "readings": cleaned}


def analyze_audio_rhythm(video_path: Path, out_dir: Path) -> dict[str, Any]:
    """Stdlib rhythm summary: strong-beat peaks and a BPM estimate."""
    wav_path = out_dir / "_teardown_audio.wav"
    result = _run(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(video_path),
            "-vn", "-ac", "1", "-ar", "16000", str(wav_path),
        ]
    )
    if result.returncode != 0 or not wav_path.exists():
        return {"bpm_estimate": None, "strong_beats": [],
                "not_measured": "no decodable audio track"}
    try:
        with wave.open(str(wav_path), "rb") as handle:
            rate = handle.getframerate()
            width = handle.getsampwidth()
            raw = handle.readframes(handle.getnframes())
    except (wave.Error, EOFError):
        return {"bpm_estimate": None, "strong_beats": [],
                "not_measured": "extracted audio unreadable"}
    finally:
        wav_path.unlink(missing_ok=True)
    if width != 2 or not raw:
        return {"bpm_estimate": None, "strong_beats": [],
                "not_measured": "unexpected audio sample format"}
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    hop = max(1, rate // 100)  # 10 ms envelope steps
    envelope = []
    for start in range(0, len(samples) - hop, hop):
        chunk = samples[start:start + hop]
        envelope.append(math.sqrt(sum(s * s for s in chunk) / len(chunk)))
    if len(envelope) < 50:
        return {"bpm_estimate": None, "strong_beats": [],
                "not_measured": "audio too short to measure rhythm"}
    peaks = _strong_beats(envelope, hop / rate)
    bpm = _estimate_bpm(envelope, hop / rate)
    return {
        "bpm_estimate": bpm,
        "bpm_method": "onset-envelope autocorrelation (estimate only; "
                      "audio.music_analyze is the precise path)",
        "strong_beats": peaks,
        "not_measured": None if bpm else "no periodic beat found",
    }


def _strong_beats(envelope: list[float], step_s: float) -> list[dict[str, Any]]:
    mean = sum(envelope) / len(envelope)
    variance = sum((v - mean) ** 2 for v in envelope) / len(envelope)
    threshold = mean + 2.0 * math.sqrt(variance)
    beats = []
    index = 1
    while index < len(envelope) - 1:
        value = envelope[index]
        if value > threshold and value >= envelope[index - 1] \
                and value >= envelope[index + 1]:
            beats.append(
                {
                    "timestamp_s": round(index * step_s, 3),
                    "level_db_over_mean": round(
                        20 * math.log10(value / mean), 1
                    ) if mean > 0 else None,
                }
            )
            index += max(1, int(0.15 / step_s))  # 150 ms refractory
        else:
            index += 1
    return beats[:200]


def _estimate_bpm(envelope: list[float], step_s: float) -> float | None:
    onset = [0.0] + [
        max(0.0, envelope[i] - envelope[i - 1])
        for i in range(1, len(envelope))
    ]
    mean = sum(onset) / len(onset)
    onset = [v - mean for v in onset]
    if sum(v * v for v in onset) <= 0:
        return None
    min_lag = int(60.0 / 200.0 / step_s)   # 200 BPM ceiling
    max_lag = int(60.0 / 40.0 / step_s)    # 40 BPM floor
    max_lag = min(max_lag, len(onset) // 2)
    if max_lag <= min_lag:
        return None
    best_lag, best_score = None, 0.0
    for lag in range(min_lag, max_lag + 1):
        score = sum(onset[i] * onset[i - lag] for i in range(lag, len(onset)))
        if score > best_score:
            best_lag, best_score = lag, score
    if best_lag is None:
        return None
    return round(60.0 / (best_lag * step_s), 1)


def measure_benchmark_teardown(
    video_path: Any,
    rights: Any,
    out_dir: Any,
    *,
    scene_threshold: float = DEFAULT_SCENE_THRESHOLD,
    contact_frames: int = DEFAULT_CONTACT_FRAMES,
    grid_readings: Any = None,
) -> dict[str, Any]:
    """Full teardown measurement of one local clip."""
    rights_decl = require_rights(rights)
    path = Path(str(video_path))
    if not path.is_file():
        raise _fail(f"video file not found: {path}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    probe = probe_video(path)
    duration = probe["duration_s"]
    if not duration:
        raise _fail("could not measure clip duration")
    cuts = detect_scene_cuts(path, scene_threshold)
    contact = extract_contact_sheet(path, out, duration, contact_frames)
    key_stamps = [0.0, round(duration / 2, 3)]
    for cut in cuts[:4]:
        if all(abs(cut - s) > 0.2 for s in key_stamps):
            key_stamps.append(cut)
    grid_frames = extract_grid_keyframes(
        path, out, sorted(key_stamps), probe["width"], probe["height"]
    )
    rhythm = (
        analyze_audio_rhythm(path, out)
        if probe["has_audio"]
        else {"bpm_estimate": None, "strong_beats": [],
              "not_measured": "clip has no audio track"}
    )
    return {
        "declaration": ORIGINALITY_DECLARATION,
        "source_file": path.name,
        "rights": rights_decl,
        "probe": probe,
        "single_take": len(cuts) == 0,
        "scene_cuts_s": cuts,
        "contact_sheet": contact,
        "grid_keyframes": grid_frames,
        "grid_readings": validate_grid_readings(grid_readings),
        "audio_rhythm": rhythm,
        "executed_here": True,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = measure_benchmark_teardown(
        params.get("video_path"),
        params.get("rights"),
        out,
        scene_threshold=float(
            params.get("scene_threshold", DEFAULT_SCENE_THRESHOLD)
        ),
        contact_frames=int(params.get("contact_frames", DEFAULT_CONTACT_FRAMES)),
        grid_readings=params.get("grid_readings"),
    )
    report_path = out / "benchmark_teardown_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=report["probe"]["duration_s"] or 0.0,
        sha256=compute_sha256(report_path),
        qa={
            "report_json": str(report_path),
            "scene_cuts": len(report["scene_cuts_s"]),
            "single_take": report["single_take"],
        },
    )


def register_benchmark_teardown_measure_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.benchmark_teardown_measure",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "video_path": {"type": "string"},
                    "rights": {"type": "object"},
                    "scene_threshold": {"type": "number"},
                    "contact_frames": {"type": "integer"},
                    "grid_readings": {"type": "array"},
                },
                "required": ["video_path", "rights"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Benchmark teardown measurement: local clip only with a "
                "rights declaration; aspect/duration/fps, scene cuts, "
                "contact sheet, 10 percent grid keyframes with manual "
                "readings, BPM estimate and strong-beat peaks; structure "
                "study for own characters, never face/persona reuse."
            ),
        )
    )
    return ["video.benchmark_teardown_measure"]


__all__ = [
    "ORIGINALITY_DECLARATION",
    "analyze_audio_rhythm",
    "detect_scene_cuts",
    "measure_benchmark_teardown",
    "probe_video",
    "register_benchmark_teardown_measure_capabilities_once",
    "validate_grid_readings",
]
