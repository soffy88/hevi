# astra-animation graft attribution

Source: systoai-design/astra-animation (GitHub),
read-only checkout HEAD `5edb3b0`, checked 2026-12-20.
The upstream skill code is MIT licensed (Copyright
(c) 2026 Pragma). The upstream `docs/media` material
is explicitly excluded from that license (brand film
frames and clips, all rights reserved, shown for
display only) and the downloadable soundtrack carries
its own license file. This graft is a clean-room
restatement of four methods only. No upstream code,
rule text, script, media, soundtrack, character,
brand, or marketing wording was copied into hevi;
every threshold and category below is stated in
hevi's own terms. The upstream brand name is never
reused.

## What was taken (method only)

1. Single-clock handoff continuity
   (`qa.single_clock_handoff_gate`,
   `video.single_clock_handoff_schema`): one absolute
   clock sampled by picture, music, and narration;
   beat table first; one followable thing per beat,
   readable with the sound off; joins between beats
   hand off rather than cut, matched on screen
   position, size, speed, and camera inside declared
   tolerances.
2. Beat-locked motion mathematics
   (`qa.beat_locked_motion_gate`,
   `video.beat_locked_motion_schema`): music first,
   contact lands on the beat; a beat time becomes a
   frame by rounding exactly once; monotone keyframed
   paths never overshoot and carry speed through a
   seam; a bounce flight makes contact at a fixed
   fraction of the flight. The three pure functions
   are restated from the method, not ported from any
   upstream source file.
3. Master read-only check contract
   (`qa.master_readonly_check_gate`,
   `video.master_readonly_check_schema`): regular
   frame grid with no duplicated timestamps,
   byte-identical picture across mixes, audio packets
   copied and proven at packet level rather than
   re-encoded, frame comparison for freeze runs and
   one-frame offsets, checked reel seams, and a
   three-way exit code (0 clean, 1 findings, 2 check
   failed) that must agree with the findings.
4. Review symptom taxonomy (`qa.review_symptom_gate`,
   `video.review_symptom_schema`): findings located
   at the frame, named by fault class (missing frame,
   freeze frame, seam speed change, playback
   overload, one-frame offset, audio drift), each
   verified by the method its class requires, with
   evidence fields that separate neighbouring faults
   that look alike to the eye.

## What was not taken

- The skill package itself: no parallel skill system
  is installed in hevi.
- All media and the soundtrack: excluded from the
  upstream MIT license, never carried, in whole or
  in part.
- The three.js and Blender rendering bodies: hevi
  keeps its own code-animation lines.
- The local full-song recipe (ACE-Step class): it
  needs GPU decoding and the server GPU is dead; the
  method name is recorded in the check report only.
- Resume-render discipline: recorded as a method
  name in the check report, not grafted.
- Any clone, face-swap, or voice-cloning route: the
  upstream has none, and hevi's clone routes stay
  hard-blocked regardless.
