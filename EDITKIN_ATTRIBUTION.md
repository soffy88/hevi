# Editkin Attribution

## Source

- Upstream: **Hao0321/Editkin** — "Community source for Editkin, a
  local-first video editor with an editable timeline and structured
  AI commands"
- License: **GPL-3.0-or-later**
- Snapshot used: **0.15.0-preview.20261029** (frozen public source;
  the README announces this tree no longer updates and the official
  line is now closed-source, v0.34.3 as of 2026-12-05). Features
  from 0.16–0.34 are out of scope.
- Read-only checkout examined: `~/workspace/_editkin/` (tarball
  download; never installed, never run).

## What was grafted (methods only, clean rewrite)

Four method gaps from `~/workspace/hevi-vs-editkin.md`, all
rewritten from scratch in Python under `hevi/capabilities/` —
no upstream code was copied, in any language:

1. **MCP agent-editing contract** (`qa.editkin_mcp_plan_gate`,
   `video.editkin_mcp_plan_schema`): v4 plan, four steps
   prepare → audit → apply → render; audit BLOCK /
   review_required cannot be bypassed; material semantics
   must be recorded via `record_material_semantics` as
   evidence before a plan is issued; inference routing is
   a policy + receipt layer (token budget vs inference
   packet receipt mismatch is refused); the apply receipt
   is single-use and valid ten minutes.
2. **EditGraph command model** (`qa.editkin_editgraph_gate`,
   `video.editkin_editgraph_schema`): schema version 8,
   versions 1–7 upgrade through ordered migrations, every
   change is a structured audited editor command, the
   command is the source of truth, batches nest, and
   undo/redo replay restores the command list.
3. **Auto-roto closed-world routing** (`qa.editkin_auto_roto_route_gate`,
   `video.editkin_auto_roto_route_schema`): three engines
   tiered in a pinned registry (self-authored native /
   ONNX assist / SAM2.1 video memory) with license class,
   product eligibility, and resource caps pinned per
   engine. Only the native tier may enter product; ONNX
   and SAM2.1 are isolated comparison harnesses only
   (research/debug mode, explicitly configured) and are
   never interpreted as downloadable product dependencies.
   Weights are not in the repo: any weights path is refused.
4. **Podcast director** (`qa.editkin_podcast_director_gate`,
   `video.editkin_podcast_director_schema`): user-drawn
   host/guest face rectangles → tracking + local
   speaking-activity estimation + local Whisper speech
   intervals → active-speaker two-up timeline; low
   confidence keeps the two-shot; visual activity is
   explicitly never presented as voiceprint diarization.

## What was NOT grafted

- No upstream code, in any language, at any point. GPL
  code inside hevi would be contamination; this graft is
  method-only and fully isolated.
- No Editkin brand reuse (see upstream `TRADEMARKS.md`):
  the name appears here only as the method source, and in
  capability names as an origin prefix, never as a product
  or brand claim.
- No desktop shell (Tauri/Electron), no phone remote, no
  2.5D scenes, no retired Video Autopilot Kit.
- Deferred items ⑤⑥ from the report (subtitle pipeline,
  ACES + GPU compositing) were not grafted.
- No LLM API is called: Editkin itself calls none, and
  agent keys belong to the user's own Codex/Claude Code
  accounts — hevi never handles them.
- No clone / face-swap / TTS code exists upstream to carry
  and none was invented. No weights, runtimes (FFmpeg,
  whisper.cpp, ONNX Runtime), or model files were copied
  or downloaded; the gates judge declarations only.
- No telemetry: upstream has none; this graft sends nothing
  anywhere.

## Registry

649 → **657** (+8): four A-class gates (`qa.*`, genuinely
testable, oskill) and four B-class fake schemas
(`video.*`, contract-only, `executed_here` false, obase).
Tests: `tests/test_editkin_graft.py`.
