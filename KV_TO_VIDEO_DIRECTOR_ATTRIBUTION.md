# KV-to-Video Director attribution

## Source

- Upstream: `mwddmmde12-del/kv-to-video-director-clean`
- Version: v1.3.0 (2026-12-08)
- Read-only checkout HEAD: `64bd71f`
- License: MIT (Copyright (c) 2026 MA WEN DUO)
- Upstream description: "One Banner to Video Ad. 少抽卡、低成本、免导演经验，
  让广告创意快速变成可投放视频。Open-source AI Skill."

## What was grafted (method only, clean rewrite)

Four methods, restated in hevi's own words and implemented as
discipline gates (A) plus contract-only schemas (B). No upstream
text was copied into hevi, and no upstream file was moved into
the repo.

1. Budget routing A/B/C + cheap-first decision
   (`qa.kv_budget_route_gate`, `video.kv_budget_route_schema`):
   route by expected cost per accepted video, unknown budget
   defaults to route A, over-cap routes refused, costlier-than-
   fallback selections need a written justification.
2. KV-to-video production handoff
   (`qa.kv_handoff_gate`, `video.kv_handoff_schema`): eight
   mandatory decomposition fields, coverage choices with a
   purpose each, contiguous 3-7 second causal beats, KV not
   frame one by default, UI/CTA in post, verified claims only.
3. Minimal character asset discipline
   (`qa.kv_minimal_assets_gate`, `video.kv_minimal_assets_schema`):
   sheets only where continuity is needed, one person per sheet,
   four-view sheets are one person in four angles, neutral reset,
   existing assets reused.
4. Director review and repair loop
   (`qa.kv_director_review_gate`, `video.kv_director_review_schema`):
   cause plus alternative per issue, revise with before/after
   and retest, accepted shots kept unless named explicitly, no
   invented timestamps, stop when no hard failure remains.

## What was NOT taken

- The 798 lines of upstream Markdown were not moved into hevi;
  only the methods above were restated.
- Model selection was not copied. The upstream validated path
  (GPT Image 2 + Seedance 2.5, HappyWan via fal.ai) is paid
  cloud only and conflicts with hevi's free-route-first rule.
  The gates require a free-route-unavailable reason for any
  selected paid route and never name a paid model as a default.
- MCP / CLI integration was not grafted: the upstream lists it
  as a future direction and has not implemented it.
- The upstream "clean" in the repository name means a cleaned
  public release (internal and client material stripped), not a
  removed feature; nothing about it changes the graft.

## Boundaries added by hevi (upstream has none of these)

- Portrait authorization: when the KV shows a real,
  identifiable person, character extraction and reuse require
  a passed `qa.portrait_consent_gate` verdict. The upstream
  skill only bars minors in adult ads and bars fabricated
  testimony; it sets no portrait gate. hevi's gate is stricter
  and governs.
- Evidence honesty: the upstream case evidence is anonymized
  creator self-report, not independent verification, and
  carries no cost, retry, or success-rate data. Nothing in
  this graft claims a hevi-measured result. Methods are
  borrowed; outcomes are untested by hevi until a real run
  says otherwise.

## License note

MIT permits this use. The graft still follows hevi's clean-
rewrite rule: methods learned, text rewritten, no upstream
code or prose copied. Keep this file with the graft; do not
strip the source, version, or license lines.
