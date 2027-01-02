# Cash-OneTake method graft attribution

Source checked read-only on 2027-01-02: the public article by
@cashinmyhouse (CASH) on a one-person digital-host pipeline, and
the repository bmz404/Cash-OneTake (MIT licence, Copyright 2026
bmz404; 20 files, 2,396 lines at check time). Star/fork counts
were not read (API rate limit) and are not claimed here.

## What was taken: method only, clean-room

Six methods were re-implemented from scratch as hevi discipline
gates (qa, layer oskill) plus fake contract schemas (video,
layer obase, executed_here false):

1. Word-anchor segment micro-retime for lip sync: move the
   picture, never the voice; ASR word timestamps on both tracks,
   sequence alignment, bounded segment speed, 30fps resample,
   original audio at zero offset.
2. Guided-filter alpha matte refinement: mask tightening plus
   foreground colour decontamination at the hairline, transparent
   foreground composited back over its same-source plate, with a
   hairline close-up check before the full render.
3. Three-layer camera rig: same-source plate, behind-shoulder
   type / transparent 3D mid layer, transparent foreground, all
   in one shared rig.
4. Blender headless discipline: explicit GPU device lock against
   silent CPU fallback, read the installed version before writing
   API code, background sequence renders instead of rendering
   inside MCP calls, two-sided modelling for rotating props.
5. HTML-render lint pitfalls: unique video element ids,
   transform-only animation, a blur/gradient layer budget with
   static prerender, fixed-pixel distortion containers, lint
   clean before export.
6. Cutpoint score QC: transition effects placed on hard cuts,
   voice-band headroom, integrated loudness near -14 LUFS, no
   ducking pumping, QC report kept with the master.

All thresholds are marked uncalibrated until measured on real
hevi productions. Gates judge records; they execute nothing.

## What was not taken

- No upstream code, copy, prompts, assets, or brand. The MIT
  licence would permit copying; hevi policy is clean-room anyway.
- Voice-clone routes (zero-shot engines and trained-voice
  services named upstream) are never connected, including for
  the owner's own voice, without a separate owner decision.
- Paid cloud generation routes are a separate owner decision;
  schemas refuse records claiming them.
- The upstream "hide the host, cut fast" narrative is not
  adopted: hevi acceptance stays people moving and speaking,
  understandable with the sound off.
