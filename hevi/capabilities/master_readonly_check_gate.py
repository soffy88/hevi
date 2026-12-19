"""Master read-only check gate
(``qa.master_readonly_check_gate``).

Before a finished film ships, its master is checked
without being touched: the frame grid is regular with
no duplicated timestamps, every mix of the same film
carries byte-identical picture, the audio packets were
copied rather than re-encoded and the copy is proven at
packet level, a frame-by-frame comparison finds no
freeze runs and no one-frame offsets, and every reel
seam is checked with no gap and no overlap. The check
reports with a three-way exit code: zero clean, one
findings, two the check itself failed. A declared exit
code that disagrees with the declared findings is
itself a failure, because a green light nobody can
trust is worse than none.

Clean-room restatement of the master check contract
measured in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``). This gate judges a
check record declaration only; it opens no media file,
rewrites nothing, and complements final QC rather than
repeating it.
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

EXIT_CLEAN = 0
EXIT_FINDINGS = 1
EXIT_CHECK_FAILED = 2
EXIT_CODES = frozenset({EXIT_CLEAN, EXIT_FINDINGS, EXIT_CHECK_FAILED})
PACKET_PROOF_METHODS = frozenset({"packet_hash", "packet_count_and_hash"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_master_readonly(record: Any) -> dict[str, Any]:
    """Validate one master read-only check record.

    Verdicts are ``pass`` / ``fail`` only. The record
    fails when it is not an object, when the check was
    not read-only, when the frame grid is missing or
    carries duplicated timestamps, when fewer than two
    mixes are compared or their picture bytes differ,
    when audio was re-encoded or the packet copy is
    unproven, when the frame comparison reports freeze
    runs or one-frame offsets, when a reel seam is
    unchecked or carries a gap or overlap, or when the
    exit code is unknown or inconsistent with the
    findings.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(record, dict):
        return fail("record_not_object", "record must be a JSON object")
    if record.get("read_only") is not True:
        return fail(
            "check_not_read_only",
            "the master is checked without being touched: read_only must be true",
        )
    exit_code = record.get("exit_code")
    if exit_code not in EXIT_CODES:
        return fail(
            "exit_code_unknown",
            "exit code is 0 clean, 1 findings, or 2 the check itself failed",
        )
    if exit_code == EXIT_CHECK_FAILED:
        return fail(
            "check_itself_failed",
            "the check itself failed; a master nobody checked does not ship",
        )
    grid = record.get("frame_grid")
    if not isinstance(grid, dict):
        return fail("frame_grid_missing", "the frame grid record is required")
    fps = grid.get("fps")
    frame_count = grid.get("frame_count")
    if not _is_number(fps) or fps <= 0:
        return fail("frame_grid_fps_missing", "the frame grid needs a positive fps")
    if not isinstance(frame_count, int) or isinstance(frame_count, bool) or frame_count <= 0:
        return fail(
            "frame_grid_count_missing",
            "the frame grid needs a positive frame_count",
        )
    duplicates = grid.get("duplicate_timestamps")
    if not isinstance(duplicates, int) or isinstance(duplicates, bool) or duplicates < 0:
        return fail(
            "duplicate_timestamps_missing",
            "the frame grid declares its duplicated timestamp count",
        )
    mixes = record.get("mixes")
    if not isinstance(mixes, list) or len(mixes) < 2:
        return fail(
            "mixes_missing",
            "at least two mixes are compared: one mix proves nothing about picture identity",
        )
    mix_ids: set[str] = set()
    picture_hashes: set[str] = set()
    for mix in mixes:
        if not isinstance(mix, dict) or not _non_empty_str(mix.get("mix_id")):
            return fail("mix_not_object", "every mix needs a mix_id")
        if mix["mix_id"] in mix_ids:
            return fail("mix_duplicated", f"mix {mix['mix_id']} is declared twice")
        mix_ids.add(mix["mix_id"])
        if not _non_empty_str(mix.get("picture_sha256")):
            return fail(
                "mix_picture_hash_missing",
                "every mix declares its picture hash",
            )
        picture_hashes.add(mix["picture_sha256"])
        if mix.get("audio_reencoded") is not False:
            return fail(
                "audio_reencoded",
                "audio packets are copied, never re-encoded, between mixes",
            )
        if mix.get("audio_packet_copy") is not True:
            return fail(
                "audio_packet_copy_missing",
                "every mix declares its audio packet copy",
            )
    proof = record.get("packet_copy_proof")
    if not isinstance(proof, dict):
        return fail(
            "packet_copy_proof_missing",
            "the packet-level copy proof record is required",
        )
    if proof.get("method") not in PACKET_PROOF_METHODS:
        return fail(
            "packet_copy_proof_method_unknown",
            "the copy is proven at packet level, by hash",
        )
    if proof.get("verified") is not True:
        return fail(
            "packet_copy_unproven",
            "an unverified packet copy is a claim, not a proof",
        )
    compare = record.get("frame_compare")
    if not isinstance(compare, dict):
        return fail(
            "frame_compare_missing",
            "the frame-by-frame comparison record is required",
        )
    freeze_runs = compare.get("freeze_runs")
    one_frame_offsets = compare.get("one_frame_offsets")
    if not isinstance(freeze_runs, list) or not isinstance(one_frame_offsets, list):
        return fail(
            "frame_compare_invalid",
            "the comparison declares freeze runs and one-frame offsets as lists, empty when clean",
        )
    seams = record.get("reel_seams") or []
    if not isinstance(seams, list):
        return fail("reel_seams_not_list", "reel seams must be a list")
    seam_ids: set[str] = set()
    for seam in seams:
        if not isinstance(seam, dict) or not _non_empty_str(seam.get("seam_id")):
            return fail("reel_seam_not_object", "every reel seam needs a seam_id")
        if seam["seam_id"] in seam_ids:
            return fail(
                "reel_seam_duplicated",
                f"reel seam {seam['seam_id']} is declared twice",
            )
        seam_ids.add(seam["seam_id"])
        if seam.get("checked") is not True:
            return fail(
                "reel_seam_unchecked",
                "every reel seam is checked before the master ships",
            )
        for field in ("gap_frames", "overlap_frames"):
            value = seam.get(field)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                return fail(
                    "reel_seam_count_missing",
                    f"a reel seam declares its {field}",
                )
    findings = (
        duplicates > 0
        or len(picture_hashes) > 1
        or bool(freeze_runs)
        or bool(one_frame_offsets)
        or any(seam.get("gap_frames", 0) > 0 or seam.get("overlap_frames", 0) > 0 for seam in seams)
    )
    if findings and exit_code == EXIT_CLEAN:
        return fail(
            "exit_code_inconsistent",
            "findings are declared but the exit code claims clean; a "
            "green light nobody can trust is worse than none",
        )
    if findings:
        return fail(
            "master_findings_present",
            "the master carries findings: duplicated timestamps, "
            "differing picture bytes, freeze runs, one-frame offsets, "
            "or seam gaps and overlaps must be fixed, not shipped",
        )
    if exit_code != EXIT_CLEAN:
        return fail(
            "exit_code_inconsistent",
            "no findings are declared but the exit code does not claim clean",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_master_readonly(params.get("plan"))
    report_path = out_dir / "master_readonly_check_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_master_readonly_check_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.master_readonly_check_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Master read-only check gate: regular frame grid with "
                "no duplicated timestamps, byte-identical picture "
                "across mixes, audio packet copy proven by hash and "
                "never re-encoded, no freeze runs or one-frame "
                "offsets, checked reel seams, and a three-way exit "
                "code consistent with the findings."
            ),
        )
    )
    return ["qa.master_readonly_check_gate"]


__all__ = [
    "EXIT_CHECK_FAILED",
    "EXIT_CLEAN",
    "EXIT_CODES",
    "EXIT_FINDINGS",
    "PACKET_PROOF_METHODS",
    "check_master_readonly",
    "register_master_readonly_check_gate_capabilities_once",
]
