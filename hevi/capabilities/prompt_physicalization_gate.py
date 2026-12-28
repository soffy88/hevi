"""Prompt physicalization gate (``qa.prompt_physicalization_gate``).

Clean-room method graft; see ``BENCHMARK_TEARDOWN_ATTRIBUTION.md``.
Video models cannot execute abstract praise words; left in a prompt
they are filled by random completion, which is how faces drift and
shot sizes wander. This gate audits a generation prompt for empty
quality words and reports, per hit, which physical instruction
family should replace it (depth of field and light, facial structure,
speed and weight transfer, imaging defects). It judges a record and
suggests rewrites; it never rewrites the prompt itself and never
blocks generation -- enforcement is the owner's call.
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

# Empty word -> (family, physical replacement guidance in hevi's words).
EMPTY_WORD_RULES: dict[str, tuple[str, str]] = {
    "高级感": ("optics_and_light",
               "name the lens behaviour and light instead: focal-length "
               "depth falloff, single-side soft window light, white "
               "balance, shadow detail, grain level"),
    "电影级": ("optics_and_light",
               "replace with shot scale, depth of field, light direction "
               "and colour temperature in kelvin"),
    "电影感": ("optics_and_light",
               "replace with shot scale, depth of field, light direction "
               "and colour temperature in kelvin"),
    "氛围感": ("light_and_air",
               "name the two light sources with colour temperatures, "
               "what moves in the air, and background bokeh behaviour"),
    "唯美": ("light_and_air",
             "name light sources, colour temperatures and what the "
             "background does instead of grading the mood"),
    "绝美": ("facial_structure",
             "describe face shape, eye shape and spacing, eyelid, nose "
             "bridge and lip colour as measurable structure"),
    "精致五官": ("facial_structure",
                 "describe face shape, eye shape and spacing, eyelid, "
                 "nose bridge and lip colour as measurable structure"),
    "网红脸": ("facial_structure",
               "describe face shape, eye shape and spacing, eyelid, "
               "nose bridge and lip colour as measurable structure"),
    "动作流畅": ("speed_and_weight",
                 "state playback speed, where weight lands each step, "
                 "accent stops, turn angle, and motion-blur behaviour"),
    "张力": ("speed_and_weight",
             "state speed, weight transfer, accent stops and which "
             "body part leads the movement"),
    "超写实": ("imaging_defects",
               "name the capture device feel, resolution/compression, "
               "visible pores, handheld drift, and what sharpening or "
               "HDR processing is forbidden"),
    "8K": ("imaging_defects",
           "state the native output ceiling honestly and describe "
           "capture texture instead of a resolution slogan"),
    "真实感": ("imaging_defects",
               "name capture texture: grain, compression, handheld "
               "drift, uneven blink timing, shadow side"),
    "高级": ("optics_and_light",
             "name lens behaviour, light direction and materials "
             "instead of grading quality"),
    "质感": ("optics_and_light",
             "name the surface, light direction and shadow behaviour "
             "that produce the texture"),
}

# Physical anchors whose presence shows a prompt already speaks the
# model's language; used for the coverage summary, not as a pass bar.
PHYSICAL_ANCHORS: tuple[str, ...] = (
    "mm", "景深", "色温", "3200K", "5600K", "窗光", "逆光", "侧光",
    "占画高", "占画宽", "固定机位", "禁数字变焦", "观看者视角",
    "1倍速", "慢动作", "重心", "转身", "动态拖影", "颗粒", "毛孔",
    "手持", "眨眼", "眼球先动", "恒定锚点", "BPM", "秒",
)


def audit_prompt_physicalization(prompt: Any) -> dict[str, Any]:
    """Audit one prompt; verdict pass only with zero empty words."""
    if not isinstance(prompt, str) or not prompt.strip():
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [{"code": "prompt_missing",
                        "detail": "prompt must be a non-empty string"}],
            "hits": [],
            "executed_here": False,
        }
    hits = []
    for word, (family, guidance) in EMPTY_WORD_RULES.items():
        count = prompt.count(word)
        if count:
            hits.append(
                {
                    "word": word,
                    "count": count,
                    "family": family,
                    "rewrite_guidance": guidance,
                }
            )
    anchors = [anchor for anchor in PHYSICAL_ANCHORS if anchor in prompt]
    issues = [
        {
            "code": "empty_word",
            "detail": f"{hit['word']} x{hit['count']}: {hit['rewrite_guidance']}",
        }
        for hit in hits
    ]
    return {
        "verdict": "pass" if not hits else "fail",
        "ok": not hits,
        "issues": issues,
        "hits": hits,
        "physical_anchors_present": anchors,
        "prompt_chars": len(prompt),
        "auto_rewritten": False,
        "blocks_generation": False,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = audit_prompt_physicalization(params.get("prompt"))
    report_path = out_dir / "prompt_physicalization_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_prompt_physicalization_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.prompt_physicalization_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"prompt": {"type": "string"}},
                "required": ["prompt"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Prompt physicalization gate: audits generation prompts "
                "for abstract praise words and reports the physical "
                "instruction family that should replace each; judges a "
                "record, never auto-rewrites, never blocks generation."
            ),
        )
    )
    return ["qa.prompt_physicalization_gate"]


__all__ = [
    "EMPTY_WORD_RULES",
    "PHYSICAL_ANCHORS",
    "audit_prompt_physicalization",
    "register_prompt_physicalization_gate_capabilities_once",
]
