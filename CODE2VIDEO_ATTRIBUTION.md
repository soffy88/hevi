# Code2Video attribution

Method source: showlab/Code2Video (ICML 2026 research
repository), reviewed read-only at HEAD 6375092 on
2026-12-21. License verified from the repository LICENSE
file: MIT, Copyright (c) 2025 Anno Yanzhe Chen.

Soffy approved borrowing the Critic method on 2026-12-21.
This graft is a clean-room restatement of method only:

- `qa.visual_anchor_table_gate` -- declared grid anchors
  as the shared vocabulary between scene author and
  critic, with overlap and bounds checks.
- `qa.critic_feedback_gate` -- structured findings
  (element, problem, solution) judged against the anchor
  table. One upstream behaviour is deliberately inverted:
  a failed or unavailable critic fails closed here,
  never reads as "no issues".
- `qa.critic_revision_loop_gate` -- bounded critic
  rounds, backup before each round, restore before
  retry, identical findings end rejected, acceptance
  only on a clean round or a named waiver.
- `qa.teach_quiz_eval_gate` -- teaching judged by
  declared questions with a mandatory baseline; learning
  gain is post minus baseline, recomputed.
- Four matching `video.*_schema` contracts, shape only,
  `executed_here: false`.

Not carried: any upstream code, prompt text, grid
reference image, icon asset, benchmark question, or
benchmark video. Benchmark material in the source
repository derives from third-party videos and is not
MIT; none of it enters hevi. The source also contains a
hardcoded third-party API key in its run configuration;
it was not read into any hevi file and no route here
calls any external API. No paid model route, no
narration or subtitle pipeline, and no rendering body
is added by this graft; the gates judge records only.
