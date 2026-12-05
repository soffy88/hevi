"""Editkin EditGraph command-model gate (``qa.editkin_editgraph_gate``).

A project document is an EditGraph: the schema version
is 8, versions 1-7 upgrade to 8 through ordered
migrations (anything else is refused), and every change
is a structured editor command -- the command is the
source of truth, carries its audit record, and is what
undo/redo replays. A batch command nests further
commands. This gate validates the document and runs a
history probe: apply every command, undo them all, redo
them all, and require the visible command list to come
back exactly.

Clean-room restatement of the command model measured in
the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``). The history probe runs
in-memory on plain command records; it renders nothing
and touches no project file.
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

# The current EditGraph schema version; 1-7 migrate up.
CURRENT_SCHEMA_VERSION = 8
SUPPORTED_SCHEMA_VERSIONS = frozenset({1, 2, 3, 4, 5, 6, 7, 8})

# The structured command types. A command is the only way
# a project changes; UI, agent, and plugin paths share it.
COMMAND_TYPES: frozenset[str] = frozenset(
    {
        "add_clip",
        "add_track",
        "move_clip",
        "move_clip_to_track",
        "update_clip_transform",
        "update_clip_transform_3d",
        "add_native_effect",
        "update_native_effect",
        "remove_native_effect",
        "add_clip_mask",
        "update_clip_mask",
        "add_keyframe",
        "update_keyframe",
        "add_motion_track",
        "add_motion_graphic",
        "update_motion_graphic",
        "add_caption",
        "update_caption",
        "add_director_marker",
        "update_director_marker",
        "batch",
    }
)

# Commands that must name the clip they act on.
CLIP_COMMANDS = frozenset(
    {
        "move_clip",
        "move_clip_to_track",
        "update_clip_transform",
        "update_clip_transform_3d",
        "add_native_effect",
        "update_native_effect",
        "remove_native_effect",
        "add_clip_mask",
        "update_clip_mask",
        "add_keyframe",
        "update_keyframe",
    }
)

MAX_BATCH_DEPTH = 3


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class EditGraphHistory:
    """In-memory undo/redo over applied command records.

    ``past`` holds applied commands in order; ``undo``
    moves the newest to ``future``; ``redo`` moves it
    back. Applying a new command clears the future: a
    redo is only valid for the exact commands undone.
    """

    def __init__(self) -> None:
        self.past: list[dict[str, Any]] = []
        self.future: list[dict[str, Any]] = []

    def apply(self, command: dict[str, Any]) -> None:
        self.past.append(command)
        self.future.clear()

    def undo(self) -> dict[str, Any] | None:
        if not self.past:
            return None
        command = self.past.pop()
        self.future.append(command)
        return command

    def redo(self) -> dict[str, Any] | None:
        if not self.future:
            return None
        command = self.future.pop()
        self.past.append(command)
        return command

    def visible(self) -> list[dict[str, Any]]:
        return list(self.past)


def verify_history_roundtrip(commands: list[dict[str, Any]]) -> bool:
    """Apply, undo all, redo all; the list must come back."""
    history = EditGraphHistory()
    for command in commands:
        history.apply(command)
    undone = 0
    while history.undo() is not None:
        undone += 1
    if undone != len(commands) or history.visible():
        return False
    redone = 0
    while history.redo() is not None:
        redone += 1
    return redone == len(commands) and history.visible() == commands


def _check_command(command: Any, depth: int, issues: list[dict[str, Any]]) -> bool:
    if not isinstance(command, dict):
        issues.append(_issue("command_not_object", "every command must be an object"))
        return False
    ctype = command.get("type")
    if ctype not in COMMAND_TYPES:
        issues.append(_issue("command_type_unknown", f"unknown command type {ctype!r}"))
        return False
    audit = command.get("audit")
    if not isinstance(audit, dict) or not audit.get("actor"):
        issues.append(_issue("command_without_audit", f"command {ctype} needs an audit actor"))
        return False
    if not _is_int(audit.get("at")) or audit["at"] < 0:
        issues.append(_issue("command_audit_without_time", f"command {ctype} needs an audit time"))
        return False
    if ctype in CLIP_COMMANDS and not command.get("clipId"):
        issues.append(_issue("command_without_clip", f"command {ctype} needs a clipId"))
        return False
    if ctype == "add_clip":
        clip = command.get("clip")
        if not isinstance(clip, dict) or not clip.get("id"):
            issues.append(_issue("add_clip_without_id", "add_clip needs a clip with an id"))
            return False
    if ctype == "move_clip":
        start = command.get("timelineStart")
        if not _is_number(start) or start < 0:
            issues.append(_issue("move_clip_negative_start", "move_clip needs timelineStart >= 0"))
            return False
    if ctype == "batch":
        if depth >= MAX_BATCH_DEPTH:
            issues.append(
                _issue("batch_too_deep", f"batch nesting is limited to {MAX_BATCH_DEPTH}")
            )
            return False
        nested = command.get("commands")
        if not isinstance(nested, list) or not nested:
            issues.append(_issue("batch_empty", "a batch command needs at least one command"))
            return False
        for sub in nested:
            if not _check_command(sub, depth + 1, issues):
                return False
    return True


def check_editkin_editgraph(project: Any) -> dict[str, Any]:
    """Validate an EditGraph project document.

    Verdicts are ``pass`` / ``fail`` only. The project
    fails when it is not an object, when its schema
    version is outside 1-8, when a version below 8 lacks
    the ordered migrations stepping it up to 8, when the
    revision is negative, when any command has an unknown
    type, no audit record, or a missing clip reference,
    when a batch is empty or nested too deep, or when
    the undo/redo round-trip probe does not restore the
    command list exactly.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(project, dict):
        return fail("project_not_object", "project must be a JSON object")
    version = project.get("schemaVersion")
    if not _is_int(version) or version not in SUPPORTED_SCHEMA_VERSIONS:
        return fail(
            "schema_unsupported",
            "schemaVersion must be 1-8; anything else is refused",
        )
    if version < CURRENT_SCHEMA_VERSION:
        migrations = project.get("migrations")
        expected = [
            {"from_version": v, "to_version": v + 1} for v in range(version, CURRENT_SCHEMA_VERSION)
        ]
        if not isinstance(migrations, list) or migrations != expected:
            return fail(
                "migrations_incomplete",
                f"schemaVersion {version} needs ordered migrations "
                f"{version}..{CURRENT_SCHEMA_VERSION}",
            )
    if not _is_int(project.get("revision")) or project["revision"] < 0:
        return fail(
            "revision_negative",
            "revision must be a non-negative integer",
        )
    if not project.get("id") or not project.get("name"):
        return fail("project_without_identity", "project needs an id and a name")
    if not _is_int(project.get("width")) or project["width"] <= 0:
        return fail("project_width_invalid", "project width must be a positive integer")
    if not _is_int(project.get("height")) or project["height"] <= 0:
        return fail("project_height_invalid", "project height must be a positive integer")
    if not _is_number(project.get("fps")) or project["fps"] <= 0:
        return fail("project_fps_invalid", "project fps must be positive")
    commands = project.get("commands")
    if not isinstance(commands, list):
        return fail("commands_missing", "commands must be a list (possibly empty)")
    for command in commands:
        if not _check_command(command, 0, issues):
            return fail(issues[-1]["code"], issues[-1]["detail"])
    if commands and not verify_history_roundtrip(commands):
        return fail(
            "history_roundtrip_failed",
            "undo-all then redo-all did not restore the command list",
        )
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_editkin_editgraph(params.get("project"))
    report_path = out_dir / "editkin_editgraph_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_editkin_editgraph_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.editkin_editgraph_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "project": {"type": "object"},
                },
                "required": ["project"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "editkin EditGraph gate: schema version 8 with "
                "ordered migrations from 1-7, every change a "
                "structured audited command, batches nest at "
                "most three deep, undo/redo round-trip restores "
                "the command list."
            ),
        )
    )
    return ["qa.editkin_editgraph_gate"]


__all__ = [
    "COMMAND_TYPES",
    "CURRENT_SCHEMA_VERSION",
    "MAX_BATCH_DEPTH",
    "SUPPORTED_SCHEMA_VERSIONS",
    "EditGraphHistory",
    "check_editkin_editgraph",
    "register_editkin_editgraph_gate_capabilities_once",
    "verify_history_roundtrip",
]
