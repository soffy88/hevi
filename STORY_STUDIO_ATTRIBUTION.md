# Story Studio graft attribution

Source measured read-only: konlu/story-studio, HEAD 6a95820,
read-only checkout at ~/workspace/_story-studio/ on the
operator machine. License: CC BY-NC-SA 4.0 (attribution,
non-commercial, share-alike). Because of that license, and
because the upstream corpus is third-party material, this
graft carries method only, restated clean-room in hevi own
words:

- Zero upstream code copied.
- Zero upstream rule text, DNA text, or wording copied.
- Zero corpus material carried (the 356 third-party
  transcripts never enter hevi, and no paraphrase-reuse of
  them is made either).
- Zero reference images carried.
- No upstream brand, account name, or style name is used as
  a hevi capability name.

What was taken, as method only:

1. Jianying Pro draft export readiness: vertical canvas,
   slow push/pull amplitude discipline, punch zoom at cut
   points, self-contained assets, editable subtitle and
   audio tracks. hevi already carried a plan-only draft
   plan, a contract adapter, and a native studio export
   path before this graft; the new gate judges export
   readiness and the new schema records the export job
   contract. The optional draft library pyJianYingDraft is
   Apache-2.0, already declared in hevi pyproject as
   pyJianYingDraft>=0.3.1 and installed at 0.3.1 in the
   main venv when measured; this graft adds no dependency
   and installs nothing.
2. Audio-first board discipline: measured cue timing,
   shots near eight seconds cut on cue boundaries, first
   shot at frame zero, verbatim visual anchor per shot,
   semantic alignment of declared subject to narration
   span before export.
3. Opening hook classification and multi-variant process:
   two mechanism taxonomies restated in hevi words, three
   to five variants, golden three-second estimate, open
   question and declared payoff per variant. No upstream
   hook wording or example is carried.
4. Fact table first: documented / contested / dramatized
   grading, exact numbers and verbatim quotes need a
   documented source, ordered timeline, script length
   within five percent of target, duplicate check against
   hevi own drafts only.

Red lines honored:

- The upstream voice-cloning route (Doubao seed-icl-2.0)
  is not connected. This graft connects no TTS and no key;
  the export gate refuses cloned voice routes outright and
  accepts only preset voices or supplied recordings.
- Real-person imagery stays under hevi portrait
  authorization gate; the upstream retrieve-a-reference-
  photo default action is not carried.
- No paid model, no API key, no weights, no telemetry, no
  publishing step is added by this graft.

Capabilities added (registry 673 to 681):

- qa.story_jianying_export_gate (oskill, real checks)
- qa.story_audio_first_gate (oskill, real checks)
- qa.story_hook_gate (oskill, real checks)
- qa.story_fact_table_gate (oskill, real checks)
- video.story_jianying_export_schema (obase, fake contract,
  executed_here false)
- video.story_audio_first_schema (obase, fake contract,
  executed_here false)
- video.story_hook_schema (obase, fake contract,
  executed_here false)
- video.story_fact_table_schema (obase, fake contract,
  executed_here false)
