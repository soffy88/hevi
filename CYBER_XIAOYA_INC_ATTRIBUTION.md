# cyber-xiaoya-live incremental graft attribution

Source reviewed read-only: cyber-xiaoya/cyber-xiaoya-live,
HEAD d6c7887 (2026-12-26 incremental recheck). The upstream code
is AGPL-3.0. Its NOTICE also places character image material,
cloned-voice reference audio and voice models, persona prompts,
copy, song lists, action libraries, and the upstream name and
logo outside that license. No upstream code, regular expressions,
persona or copy text, image, audio, song or action library, name,
or logo was carried over. Capability names here are neutral hevi
names. No voice-cloning route, paid live-session route, collector,
or cookie collection was connected.

This increment adds method only, clean-room rewritten in hevi's
own terms, on top of the earlier A1-A6 and B1-B4 graft:

1. Structural danmaku attack interception. Markup, script/link,
   prompt-override, role-impersonation, encoded-payload, and
   control-character attacks are dropped as whole messages. A
   dropped attack is never repeated by the host, never enters
   conversation memory, and never triggers an automatic reply.
   The record carries per-category counts and a false-positive
   review channel. Method evidence from the upstream recheck:
   an injected danmaku that was repeated triggered the platform
   audit and forced the live connection to hang up, with sessions
   surviving only about 70 seconds. That incident is the reason
   whole-message dropping and no-repetition are hard rules here;
   hevi's detector categories and patterns are its own.
2. Danmaku-to-command two-layer routing isolation. Local alias
   matching costs zero tokens, a prefilter follows, and an
   isolated compiler receives no chat history and emits structured
   output only, with a slot allowlist and redline refusal.
   Outcomes are fire, none, or deny. Modes are off, confirm, and
   auto; confirmation expires within 180 seconds, and auto firing
   is refused unless the owner has explicitly approved it.
   Commands never enter conversation memory and share neither the
   chat model context nor its cache. This supplements the earlier
   danmaku router gate, which judged queueing, batching, priority,
   and reply discipline rather than compiler isolation.

Both additions are discipline gates plus fake contracts with
executed_here false. Nothing here starts a live session, collects
danmaku, calls a model, spends money, or executes a command.
