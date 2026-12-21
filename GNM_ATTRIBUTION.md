# GNM method graft attribution

Source checked read-only: google/GNM, HEAD 3d1b7758a,
Apache-2.0 for code and weights per the repository
LICENSE and model cards. Check report:
`~/workspace/hevi-vs-gnm.md` (2026-12-21).

This graft is a clean-room restatement of method only.
No upstream code, weights, sample material (including the
Veo sample faces), label lists, sampling weights, or
mapping tables were copied, downloaded, or installed.
No tensorflow/jax dependency and no weight download route
were connected. Channel names in the OpenXR export gate
are the industry-standard blendshape names; the mapping
structure is hevi's own declaration.

Capabilities added:

- `qa.parametric_head_asset_gate` (oskill) and
  `video.parametric_head_asset_schema` (obase):
  identity/expression spaces declared decoupled, mesh
  parts complete, one identity locked across scenes,
  source and authorization declared, texture layout
  stated.
- `qa.head_fitting_gate` (oskill) and
  `video.head_fitting_schema` (obase): one shared
  identity across inputs, recorded uncertainty with
  refusal over threshold, anatomical constraints and
  temporal smoothing declared, real persons pass the
  hevi portrait authorization gate first, the kids line
  never fits a real person.
- `qa.semantic_sampling_vocabulary_gate` (oskill) and
  `video.semantic_sampling_vocabulary_schema` (obase):
  hevi's own declared labels with sampling ranges and
  verification dates, seed and scope declared, stale
  entries never route sampling.
- `qa.openxr_blendshape_export_gate` (oskill) and
  `video.openxr_blendshape_export_schema` (obase):
  explicit 68-channel list, values in [0, 1], missing
  channels named with declared handling, source asset
  and identity lock declared.

Red lines kept: face-swap and clone routes are refused
in every gate; real-person identity fitting requires
portrait authorization with head_fitting scope; identity
sampling never replicates a real person. A-class gates
judge records only; B-class schemas are fake contracts
with `executed_here: false`.
