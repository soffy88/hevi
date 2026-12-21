# Xiaoyu realtime-session discipline attribution

Source reviewed read-only: hsuehly/xiaoyu, HEAD aa6f959,
AGPL-3.0-only for the code; brand marks and third-party
material are outside that license. No upstream code, no
action vocabulary text, no voice catalog, no persona or
brand material was carried over. The upstream product is
a consumer companion app; that positioning does not
enter hevi -- session kinds here stay neutral hosting or
presenting roles, and companion kinds are refused by the
gate. Its planned in-app voice cloning is never a route
here; no Vidu, Agora, Qwen, or Doubao account route, key,
or paid dependency was taken.

What was taken is method only, clean-room rewritten in
hevi's own terms, four disciplines:

1. Realtime session lifecycle and billing reconciliation:
   billing starts only after the platform acknowledges
   the connection; a local stop without platform
   confirmation stays pending reconciliation, is
   re-checked on the next start, and never proves
   billing stopped; the ledger stays open while
   reconciliation is unresolved; unknown outcomes are
   reconciled before any retry; minimizing the client
   does not pause billing.
2. Quick action catalog discipline: hevi's own declared
   vocabulary in declared categories, a dispatch
   cooldown, live-session dispatch only, and missing
   execution receipts flagged -- never claimed performed.
3. Voice provider compatibility matrix: capability bits
   per provider with verification date and source, stale
   entries never route a selection, incompatible
   requirements refused, cloned voice never a route.
4. Avatar asset readiness sync: created/processing/ready
   state machine, bounded non-overlapping polling, a
   session only on a ready synced asset, account binding
   enforced, and portrait authorization before any
   real-person asset is built.
