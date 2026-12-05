# LiveStudio-Live Attribution

Source: https://github.com/towardsyoung/LiveStudio-Live
Upstream HEAD: `7f1a005a` (created 2026-11-30, 6 commits, star 65)
License: MIT (Copyright (c) 2026 towardsyoung)
Checked read-only: 2026-12-05 (see `~/workspace/hevi-vs-livestudio-live.md`)
Graft branch: `graft/livestudio-live`, base `cb096ca5`

## What was carried (method only, clean-room rewrite)

Three real gaps, in the order of the review report:

1. **Local director workbench UI** (`qa.livestudio_workbench_gate`,
   `video.livestudio_workbench_schema`): five panels -- media
   library, rules editor, event timeline, simulator, 9:16
   output window -- standby rotation pool, trigger rules,
   720x1280 clean output window.
2. **Event-driven clip-insertion state machine**
   (`qa.livestudio_clip_scheduler_gate`,
   `video.livestudio_clip_schedule_schema`): standby pool
   rotation, per-rule rotation, per-type cooldowns (join 10 s
   default), live queue cap 3, 20000 ms event expiry, like
   accumulation against a threshold of 10, gift-only pools,
   `observe` (default) vs `auto_insert` (armed session).
3. **Semantic matching route** (`qa.livestudio_semantic_route_gate`,
   `video.livestudio_semantic_route_schema`): optional,
   default off; LLM picks a rule by description with a
   confidence in [0, 1]; threshold default 0.8, timeout
   default 2500 ms (250-10000), concurrency cap 4, misses
   leaderboard (top 100 by hits). Fail-closed: disabled means
   no match, enabled without a key refuses (`model_key`).

Method gap 4, startup hardening only: a declared collector
must pin its source commit, carry a sha256 digest, and bind
127.0.0.1; a prebuilt executable path is refused. hevi keeps
its own acquisition path (`live_host/ingest/douyin_source.py`
untouched); no douyinLive client code was connected.

## What was NOT carried

- No upstream code, no demo clips, no live recordings, no
  fan avatars, no screenshots. The 9 demo slices and the
  recorded live frames stay upstream (their embedded real
  person material is rights-reserved even though the repo is
  MIT).
- No "小羽" name and no demo clip names: the standby clips
  in tests are generic placeholders (`standby_a`,
  `standby_b`, `welcome`, `thanks`, `gift_a`).
- No key, no account, no endpoint credential: plans carry
  only a boolean `has_key`; a plan smuggling a key value
  fails. The semantic route stays default-off and spends
  nothing here.
- No TTS / voice clone / face swap / lip-sync code: the
  upstream repo has none, and none was invented.
- No Windows prebuilt-exe path (no hash check upstream);
  no Docker image; no streaming/push path (upstream does
  not push either -- output goes to a window for OBS or
  the Douyin companion to capture).
- No duplicate registration against the existing Xiaoya
  danmaku gates: filtering / routing / queue / gift policy
  stay in `qa.xiaoya_danmaku_filter_route_gate` and
  `qa.xiaoya_danmaku_queue_gift_gate`; this graft adds only
  the workbench, the insertion state machine, and the
  semantic route.

## Execution status

- A gates are discipline + a runnable in-memory scheduler
  driven on an injected millisecond clock (no live feed, no
  playback, no network).
- B schemas are contract-only (`executed_here: false`,
  `output_file: None`).
- Broadcast still uses Soffy's own Douyin account and
  self-owned material only.
- Registry: 643 -> 649 (3 gates + 3 schemas).
