# Realistic Portrait Attribution

Clean-room method graft into hevi. Four methods were
restated in hevi words and reimplemented as discipline
gates plus contract schemas. No upstream text, example
prompt, or asset was carried over.

## Source

- Repository: liangdabiao/realistic-portrait-video
- Measured HEAD: 297cd08 (read-only checkout, 2026-12-15)
- License as measured: the README declares MIT, but the
  repository contains no LICENSE file. The graft therefore
  treats the source as method reference only and copies
  nothing verbatim.
- Provenance of the method itself is second-hand: a
  WaytoAGI repost of an X post by @Kainative (2026-11-27),
  public prompts by X user @bobolv235824, a
  seedance-storyboard-generator-realman practice note, and
  the repository author's own project retrospective. Credit
  for the underlying ideas belongs to those originators as
  far as they can be traced; this file records the chain
  rather than claiming originality.

## What was taken (method only)

1. Single-image micro-performance prompting: the face
   belongs to the image, facial-shape words are banned,
   only camera-recordable physical facts are directed,
   blinks sit on a frame grid with varied natural gaps and
   mixed kinds, the eyes-head-hair chain runs in order, the
   clip ends mid-recovery, head turns follow the nose side,
   and anti-drift negative categories are trimmed per
   image. Implemented as `qa.portrait_micro_performance_gate`
   plus `video.portrait_micro_performance_schema`, with the
   negative-category vocabulary written in hevi words.
2. First-frame inspection: exactly one subject face, no
   second face, no interface chrome, watermark declared as
   found, nose direction read before generation, real
   elements inventoried with keep decisions. Implemented
   as `qa.portrait_first_frame_gate` plus
   `video.portrait_first_frame_schema`.
3. Multi-shot generation and asset discipline: one
   multi-shot segment by default, one-job assets with
   locked character and people-free scene forms, verbatim
   dialogue only where the mouth is visible, dialogue
   budgeted at three to three and a half characters per
   second, film-prose prompting. Implemented as
   `qa.portrait_multishot_asset_gate` plus
   `video.portrait_multishot_asset_schema`.
4. Sound prose: cues anchored to physical contacts or
   named sources, gain rising or falling against the
   voice, pauses held by a named sound. Implemented as
   `qa.portrait_sound_prose_gate` plus
   `video.portrait_sound_prose_schema`.

## What was not taken

- No upstream wording, example prompts, or worked cases.
- No paid generation line: the Jimeng/Seedance CLI facts
  measured in the check (mode semantics, credit prices,
  credit-token flow) are archived as reference only and do
  not enter code. No account, key, or credit is touched.
- No clone, face-swap, or voice-cloning route exists in
  the source and none was added. The sound-prose gate
  rejects a cloned voice route outright.
- The source has no portrait authorization check; hevi
  gates add one. A real person in the frame requires
  portrait authorization already passed
  (`qa.portrait_consent_gate`) before any plan passes.
- Author-reported effects (zero face change, blink
  intervals, multi-shot consistency) were not independently
  verified and are not stated as measured results anywhere
  in hevi.
