# OpenDesign TV graft attribution

Four methods were clean-room restated into hevi from a
read-only check of an upstream repository. Only the methods
travel; no upstream code, template, cover, finished piece,
or other asset is carried.

## Source

- Repository: `nexu-io/opendesign-tv`
- Checked HEAD: `431c494`
- License: Apache-2.0 (Copyright 2026 OpenTV Contributors /
  OpenDesign), with a NOTICE file; upstream projects named
  there are likewise Apache-2.0.
- Check report: `hevi-vs-opendesign-tv.md` in the operator
  workspace (100 lines at check time).

## What was taken, as method only

1. Reference-video remake pipeline discipline: shot
   detection, character clustering, beat and causal-chain
   extraction, and the rule that every rebuilt asset is
   original. Restated as `qa.remake_reference_gate` plus
   `video.remake_reference_schema`.
2. Canvas DAG orchestration contract: typed node ports,
   atomic batch graph edits, a SHA-256 optimistic lock, and
   take branching. Restated as `qa.canvas_dag_gate` plus
   `video.canvas_dag_schema`. No canvas user interface is
   built.
3. Multi-provider queue and rate-limit scheduling:
   concurrency ceilings with queued overflow, cancellation
   discipline, and verifying an unknown outcome before any
   retry so one shot is not billed twice. Restated as
   `qa.provider_queue_gate` plus
   `video.provider_queue_schema`.
4. Model preset price-table structure: model, provider,
   billing unit, and unit price fields with a verification
   date, a source, and a staleness window. Restated as
   `qa.model_price_table_gate` plus
   `video.model_price_table_schema`. No upstream price
   number is copied; entries must be verified before they
   may drive a gating decision.

## What was deliberately not taken

- Templates, covers, and finished pieces: third-party
  copyright (194 sets from 140 creators at check time),
  explicitly not covered by the code license. None is
  carried, and the remote Prism catalog sync is not wired.
- The reference-download route: fetching a third-party
  piece to re-perform it carries copyright and platform
  terms risk. The gate accepts only own, licensed, or
  public-domain references with declared authorization,
  and a real actor photograph must pass the hevi portrait
  consent gate (`qa.portrait_consent_gate`) first.
- Telemetry: upstream ships analytics enabled by default.
  This graft carries no telemetry and no outbound call.
- Paid cloud binding: no provider key, no subscription
  login, no wallet or top-up module is wired. Vendor cost,
  model-count, and template-count claims from upstream are
  treated as unverified self-report, never as conclusions.
- Local model weights: not downloaded; the local inference
  route needs a GPU and is out of scope here.

## Boundaries kept in hevi

- Gates judge declared plans; schemas are contract-only
  with `executed_here` false.
- No clone, face-swap, or voice-clone route is added.
- No credential material belongs in any plan; the queue
  gate refuses fields that look like keys or secrets.
