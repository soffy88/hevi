# Digital-human-real graft attribution

Four methods were clean-room restated into hevi from a
read-only check of an upstream repository. Only the methods
travel; no upstream text, template, demo media, or brand
name is carried.

## Source

- Repository: `lonely-dance-lab/digital-human-real-skill`
- Checked HEAD: `6da958e` (2 commits, created 2026-12-24)
- License: MIT (Copyright 2026 lonely-dance-lab), covering
  the documentation. The demo GIF carries no separate
  rights statement and its person's identity and source are
  unstated; it is treated as rights-unknown and not reused.
- Check report: `hevi-vs-digital-human-real-skill.md` in
  the operator workspace (60 lines at check time).
- Upstream is a pure Markdown prompt recipe with no code,
  no tests, and no measured evidence chain. Its effect
  claims (one or two generations to a finished clip, no
  re-rolls) are unverified author self-report and are not
  used as a basis for any gate threshold here.

## What was taken, as method only

1. Second-level storyboard format: 2-5 second segments,
   continuous timing from 0.0 summing to the declared
   total, and dialogue/expression/gaze/action written per
   segment. Restated as `qa.second_level_storyboard_gate`
   plus `video.second_level_storyboard_schema`.
2. Segment pose handoff: the end pose of one segment is
   the start pose of the next, and actions return to rest.
   Upstream states this in prose only; the structured pose
   representation (body facing, hands, gaze target, props)
   and teleport-risk marking are hevi's own. Restated as
   `qa.segment_pose_handoff_gate` plus
   `video.segment_pose_handoff_schema`.
3. Gaze and small-detail coverage: gaze leaves the lens
   for a named reason for 0.5-1.5 seconds, eyes move
   before the head, reactions land late, the mouth relaxes
   between sentences, hands have a rest position, and
   every segment carries a small human detail. Vocabulary
   codes are hevi's own. Blink timing is already governed
   more strictly at frame level elsewhere in hevi and is
   not repeated. Restated as
   `qa.gaze_detail_coverage_gate` plus
   `video.gaze_detail_coverage_schema`.
4. Speech-rate budgeting by model profile: upstream
   budgets 4-5 spoken characters per second for its model
   family while hevi's existing discipline budgets 3-3.5
   for another, so the gate keeps both bands under
   declared profiles instead of one universal number,
   with three pause tiers and 10-15 percent breathing
   room. Thresholds are recipe discipline, marked
   uncalibrated against hevi-measured output. Restated as
   `qa.speech_rate_budget_gate` plus
   `video.speech_rate_budget_schema`.

## What was deliberately not taken

- The skill package itself: installing it would create a
  parallel prompt system; methods were restated into
  hevi gates instead. No upstream wording is copied.
- The demo GIF and its presenter image: rights unknown,
  not reused; the upstream brand name is not a hevi
  capability name.
- Voice-line and state references: upstream allows
  attaching reference audio/video to lock voice timbre and
  speaking rhythm. That is a voice-clone-adjacent route;
  it is not wired here, and any future use must pass
  hevi's own-or-authorized voice gate. Unauthorized real
  voices and likenesses are never connected.
- Paid cloud models: the upstream route depends on
  closed cloud audio-video models behind a paid account
  and API key. No account, key, or paid route is wired;
  a measured trial is a separate owner decision.
- First-frame discipline: hevi's existing first-frame
  inspection and face-lock rules are stricter; upstream
  first-frame points are a subset and were not duplicated.
  A real-person first frame remains under hevi's portrait
  consent gate.

## Boundaries kept in hevi

- Gates judge declared plans; schemas are contract-only
  with `executed_here` false.
- No clone, face-swap, or voice-clone route is added.
- No credential material belongs in any plan; gates
  refuse fields that look like keys or secrets.
- No minors, adult-companion, or review-bypass content
  is introduced; hevi age and consent rules are unchanged.
