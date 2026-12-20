# Koubo B2 voice-unify attribution

Source reviewed read-only: andyhuo520/digital-human-koubo
(Berryxia), HEAD f661a6c, MIT for code and docs, with a
NOTICE carve-out: demo videos and host persona images are
demonstration only and were not carried over. Remotion
templates, Noto assets, persona material ids, and the
Renoise/MiMo account routes were not taken.

What was taken is method only, clean-room rewritten in
hevi's own terms: multi-segment talking-head audio is
unified by 1/3-octave spectral matching toward a
reference segment, dynamic de-ess, one shared room
reverb, and loudness unify, in that order. No upstream
script text, template, image, or persona was copied.
Voice cloning is never a route into this chain; sources
are the user's own or explicitly authorized voices.

Thresholds are not vendor numbers. The author's
13.2 to 5.9 dB figure was not used. Gates carry
thresholds from hevi's own 2026-12-20 evidence run on
real segmented audio (see
~/workspace/hevi-koubo-b2-voice-unify-run.md): LUFS
spread after at most 2 dB, same-voice profile distance
at most 3.5 dB, above 6 dB flagged unrecoverable,
sibilance ratio at or below -16 dB, band gains capped
at 12 dB because missing high frequencies cannot be
invented.
