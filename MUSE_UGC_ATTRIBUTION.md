# muse-ugc-skills graft attribution

Source: Frio99/muse-ugc-skills (GitHub), read-only
checkout HEAD `fa027b6`, checked 2026-12-17. The
upstream repository is MIT licensed (Copyright (c)
2026 Frio). This graft is a clean-room restatement
of four methods only. No upstream code, rule text,
prompt template, step file, or example wording was
copied into hevi; structure names (PAS, BAB,
Hook-Story-Offer) are generic marketing shapes, and
every threshold and category below is stated in
hevi's own terms.

## What was taken (method only)

1. UGC talking-head line discipline
   (`qa.ugc_line_gate`, `video.ugc_line_schema`):
   named script structures, product claims sourced
   from the user only, segments of at most ten
   seconds paced near twenty characters per second,
   an A-roll shot table kept separate from the
   generation list, a product-fidelity check
   (warped packaging, garbled label text, mirrored
   lettering reads as fake), and the pitfall list
   (one mother image as the only face source, no
   seeding from the previous segment's frame grab,
   neutral full-face first frame, fine finger
   actions blacklisted, reveal hold, English
   prompts).
2. Review calibration graduation
   (`qa.ugc_review_graduation_gate`,
   `video.ugc_review_graduation_schema`): user
   feedback becomes checkable rules in a rule book;
   a step with two consecutive films and no new
   rule graduates to self-review; one veto returns
   it to per-item confirmation.
3. Review contact sheet
   (`qa.ugc_review_contact_sheet_gate`,
   `video.ugc_review_contact_sheet_schema`):
   segment frames tiled beside the mother image and
   the product image as one evidence artifact, with
   identity and product verdicts recorded
   separately.
4. Photo reverse-prompt discipline
   (`qa.ugc_photo_reverse_gate`,
   `video.ugc_photo_reverse_schema`): 350-450
   English words built from 5-10 visible identity
   details; identity, age, and ethnicity never
   guessed; text only downstream; the result is
   de-identified and must not resemble the person
   in the reference photo.

## What was not taken

- The muse2api reverse proxy and its concurrency
  patch: an unofficial wrapper around a Muse web
  session. Not connected, not referenced by any
  capability. No cookie or session handling of any
  kind was added to hevi, and no customer session
  is collected.
- Gemini API image generation and Hypit editing:
  no key, no account, no external service was
  connected by this graft.
- Upstream skill text, step files, prompt
  templates, and example scripts: zero verbatim
  carry-over.
- Any auto-publish or bulk-posting step: the line
  stops at the finished film, matching hevi's
  standing rule that publishing is the user's own
  step.

## hevi-side boundaries added

- A real person's photo passes
  `qa.portrait_consent_gate` before line planning
  or reverse work; upstream has no authorization
  check, hevi supplies it.
- De-identification is a gate condition, not a
  suggestion: reference images are never attached
  downstream and resemblance to the reference
  person fails the gate.
- Gates judge plan and record discipline only.
  They call no model, spend nothing, read no
  media, and generate no video; schema contracts
  declare `executed_here: false`.
