# Manju-Laoli Attribution

Source: **lixiaoxiao9888-create/manju-laoli-skill**
(漫剧老李 · AIGC 短剧/漫剧全流程 Skill).
Version: **V8.2.0-SLIM**, HEAD **daee36f**.
License: **MIT** (Copyright (c) 2026 Short-Drama Director
Suite contributors). Upstream describes itself as a test
version re-edited and integrated from open-source
content, and its CHANGELOG names several absorbed
sources without stating their original licenses, so
MIT is taken to cover this repository only. Method was
learned and rewritten clean-room; no upstream text,
code, or sample material was copied.

## What was taken (methods only, clean rewrite)

Four items, as eight hevi capabilities (four A-class
gates, four B-class contract-only schemas):

1. **Combat director** (`qa.manju_combat_director_gate`,
   `video.manju_combat_director_schema`): intensity
   tiers R1/R2/R3, F1-F7 seven-layer director
   architecture, five-phase rhythm (rise, carry, crisis,
   break, close), motive plus strength gap plus stakes
   plus environment per beat, motion mandatory, kinetic
   chain essentials for heavy hits, intensity guardrails
   with named exemptions, finisher in three acts with
   camera modes A-K, rhythm parts and decelerator
   quotas, move schools (50 base moves in seven
   schools) and array types (10 kinds, six types).
2. **Precommit locks** (`qa.manju_precommit_locks_gate`,
   `video.manju_precommit_locks_schema`): seven locks
   (source, route, aspect, delivery, board format,
   scene plan, style) plus a seam lock for multi-segment
   jobs, each chosen by the user one at a time with
   verbatim evidence and a timestamp in a lock ledger,
   no defaults, no shortcut pack, frozen style lock,
   machine check fails the job before any later stage.
3. **Feed gates** (`qa.manju_feed_gates_gate`,
   `video.manju_feed_gates_schema`): output modes A/B/C,
   rhythm and dialogue-time gates (fastest rate 7
   characters per second), word budgets (free 2900/3000,
   paid 3600/4000), handover residue, image caps
   (free 9, paid 30), asset library and isolation,
   numbering, asset form M0/M1/M2 with no false
   verification claims.
4. **Scene grid** (`qa.manju_scene_grid_gate`,
   `video.manju_scene_grid_schema`): five-cell grid on
   a 16:9 board (aerial plus front/back/left/right),
   pure scene, one shared light, anchors restated in
   full from the second segment onward, stationing
   C/C+/C++ mutually exclusive (C++ needs its three
   roof locks), asset form M0/M1/M2.

## What was NOT taken

- **Platform safety compliance guide**: the upstream
  `platform-safety-compliance-guide.md` is a gore and
  violence wording translation table for evading
  platform moderation. hevi does not take it, copy it,
  or reference it. hevi judges intensity with its own
  gates, and any evasion wording is refused on sight.
- **Seedance model line**: the upstream model line is
  Seedance 2.5/2.0 only (paid cloud). hevi runs the
  free route; no paid model is selected, no paid key
  is connected. Word tiers and image caps were kept as
  numbers only, never as model selection.
- **Sponsor referral links** (MiniMax H3, OmniBoard,
  DogCoding API, 点众 IP library, 浮瑞万相 AI): not
  carried.
- **Dialogue personification engine** and the other
  smaller gaps (offline board export, recon cards,
  style cards): out of scope for this graft.
- **Upstream self-reported test claims** ("10 checks
  all pass", "4 regression suites all pass"): not
  verified here, not repeated as measured fact.

## Full-tree text audit (before any code)

Scope: the read-only copy at
`~/workspace/_manju-laoli-skill/`, 174 files in the
extracted tree (139 Markdown, 27 Python, 8 other:
5 sponsor images, 2 LICENSE files, 1 .gitignore),
plus the tarball itself. Pure text search only: no
script was run, nothing was unpacked again, no git,
no package manager.

- **No clone / face-swap / TTS code**: zero `clone`
  hits in Python files; the 9 `换脸` hits in Markdown
  are all anti-face-swap consistency anchors ("prevent
  cross-shot face swap", "close-ups swap faces most
  easily"); `CLONED_CHARACTER_VOICE` is a script term
  for consistent dialogue style; the "soundmark anchor"
  is a waveform picture drawn at the bottom of a
  character sheet, and the upstream text states it is
  not a voiceprint and does not claim to lock a voice.
- **No minor sexualization**: zero hits for loli, porn,
  or csam anywhere; the single `未成年人` hit is a
  risk-review checklist line (self-harm, extreme
  violence, minors, discrimination, sexual suggestion,
  illegal imitation, real-person portrait and voice).
- **No credentials, no network calls**: zero network
  imports (`requests`, `urllib`, `socket`, `openai`,
  `anthropic`, `http.client`) in Python files; the only
  key-like literal in the tree is a placeholder
  `api_key="<redacted>"` in a ComfyUI example document
  pointing at `api.example.com`. `subprocess` appears
  in 8 Python files, all running sibling self-test
  scripts locally (`sys.executable ... --self-test`,
  gate checks against a sibling validator).
- **Compliance guide confirmed**: 14 lines in the
  read-only copy (the check report counted 15 in the
  tarball listing), a gore/violence euphemism
  dictionary for evading moderation. Not grafted, not
  referenced.

## hevi-added boundaries

- **Portrait authorization gate**: upstream has none.
  A real-person reference needs a passed hevi portrait
  authorization; the restrained R1 tier takes no
  real-face reference at all.
- **Soundmark anchor**: a waveform picture only. hevi
  never claims it locks a voice.
- **Evidence honesty**: nothing the upstream author
  self-reports about test passes is stated as a hevi
  measurement. Only hevi's own test runs count.
- **Free route first**: the route lock refuses paid
  cloud model names. A larger word budget tier exists
  as a number only; it does not authorize paid use.
