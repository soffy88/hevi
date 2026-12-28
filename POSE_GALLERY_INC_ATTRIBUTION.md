# ai-pose-gallery-zh incremental graft attribution

Source reviewed read-only: anhao/ai-pose-gallery-zh, HEAD b32ad4d
(2026-12-28 recheck), plus its public read-only Remote MCP endpoint
probed without credentials. Upstream code is MIT. The gallery
images are not: pose, costume, and portrait images belong to the
original creator (giaaibusi) and are non-commercial, no resale or
redistribution; the portrait CC0 wording and the blanket image
notice remain unreconciled, so hevi keeps the non-commercial
reading. The 1,000 character cards are declared original AI assets
by the project and are likewise personal-learning only, no resale.
No upstream code, image, card data, copy text, or brand name was
carried over; capability names here are neutral hevi names. This
increment builds on the earlier A1-A9 and B1-B6 graft (842fb175)
and does not redo it. The local 667M collection stays as an offline
fallback; no image sync was performed.

This increment adds method only, clean-room rewritten:

1. Remote gallery retrieval contract. The public endpoint is
   stateless streamable HTTP, credential-free, with eight read-only
   tools (verified live 2026-12-28: initialize, tools/list, stats
   7,162 items, and a pose search sample carrying per-item license
   lines and depth URLs; a bare request was refused with 403 while
   a browser user agent passed, hence the user-agent rule). Only
   the eight read-only tools may be declared; write and generation
   tools are refused, no key or cookie is sent, SFW defaults on and
   include_nsfw needs explicit owner authorization, requests are
   self-limited and cached, bulk downloading is refused, and a
   local fallback is mandatory because a personal site has no SLA.
   Character search has no server-side SFW switch, so client-side
   category interception is a hard requirement.
2. Character card index discipline. One thousand cards in thirteen
   categories; sensitive categories (pure-desire, swimwear,
   sweet-girl, academy-uniform in hevi's own codes) are blocked by
   default and released only with explicit authorization plus adult
   confirmation; minor-related material is never released. Entries
   carry style, front/side/back views, costume breakdown, and a
   color palette, under a personal-learning non-commercial scope.
3. Character card recipe discipline. A card plus pose (optional
   costume or portrait) under identity, outfit, and pose anchors,
   per-component source and license lines with attribution kept,
   adult-safety linkage for sensitive categories, portrait
   authorization or reference-only use, and skeleton-only reference
   for sexy-system poses.
4. Character sheet layout discipline. Four declared layouts, core
   sections (front/side/back, costume breakdown, color palette),
   one locked identity with outfit and palette held across views,
   and prompts written as physical instructions; empty praise
   words are refused.

All four additions are discipline gates plus fake contracts with
executed_here false. Nothing here connects to the endpoint, fetches
an image, generates media, or spends money; wiring a live retrieval
adapter is a separate case.
