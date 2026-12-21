# LocAvatar realtime-engine discipline attribution

Source reviewed read-only: locraftapp/locavatar, HEAD 61c5f1c.
The upstream project's own code carries no permissive license
declaration; its root LICENSE is the Vidu S3 Community Model
License and the H3 weights sit under the MiniMax H3 Community
License (both exclude the EU, UK, US, and Korea, require
on-screen model attribution for commercial use, forbid
training other models on outputs and removing AI marks, and
set revenue thresholds of USD 1M and USD 20M per year). No
upstream code, no weights, no demo material, and no engine
(Vidu S3, MiniMax-H3, MOSS-TTS, or any other) was carried
over or connected. Its built-in zero-shot voice cloning and
its video character replacement are never routes here;
virtual try-on stays a method name only and never becomes a
capability. Uploaded portraits pass hevi's portrait
authorization gate, which upstream does not check.

What was taken is method only, clean-room rewritten in
hevi's own terms, five disciplines:

1. Streaming window protocol: control messages on their own
   channel apart from video and audio window frames, frame
   sequence and time monotonic, generation cancelled only
   at a window boundary and never claimed stopped without
   an engine receipt, idle cross-fade, and a video worker
   that stays resident across voice switches.
2. Speculative reply and warmup: ASR partials may start a
   reply early, nothing releases before the final transcript
   confirms it and released content matches the final;
   pre-rendered greetings and common replies declare their
   invalidation condition; warmup claims carry measured
   duration as evidence.
3. Latency and VRAM budget table: every stage (VAD, ASR,
   LLM, TTS, video, upscale) budgeted with a measured value,
   its measurement source, and the hardware; upstream
   author-reported numbers never serve as the threshold
   basis; over-budget results are refused or downgraded.
4. VAE tier selection contract: hevi's own tier names (never
   upstream product names), speed/sharpness/VRAM figures per
   tier, and a controlled A/B with input, seed, and hardware
   fixed so only the tier varies; the conclusion carries
   evidence and date.
5. Model download management: resumable transfer, SHA-256
   verification, and a ledger of source, size, hash, and
   declared license; license obligations (attribution,
   excluded regions, revenue threshold) are registered
   before a model may be enabled, and a download that
   failed verification is never enabled.
