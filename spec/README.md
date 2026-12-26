# spec

The specification surface for this block. Nothing here is ratified merely by
being present; ratification state is stated per row.

- [`decision-records/`](decision-records/) — numbered decision records.
  `DR-0001` (pass-device flavor), `DR-0002`–`DR-0006` (SG13CMOS5L branch
  topology, sizing, compensation, resistor corners, PDK `rhigh` finding).
  [`DR-0007`](decision-records/DR-0007-target-spec-row-ratification.md) is the
  row-by-row ratification record for the target table in the root
  [`README.md`](../README.md): one disposition per row (Ratified as written /
  Revised / Open), evidence citations, deterministic-vs-statistical
  classification, and the inputs handed to #55 (corner verification) and
  #56 (Monte Carlo). A row is ratified only after both non-author review
  keys (`ratification/ee-key/`, `ratification/market-key/`) have posted and
  any request-changes/escalate verdict is resolved; until then rows are
  *proposed* or *Open*. Current state: row 4 (dropout @ 50 mA) has its `< 300 mV`
  *target* ratified by the two key reviews on pull request #65; rows 2
  and 7 are **proposed** to the keys (row 2 as "Revised (proposed — pending
  keys)", row 7 as "Ratified as written (proposed — pending keys)") by the
  #318 amendment (DR-0007 "Proposal note
  (2026-11-24)") and are not ratified until both keys post on that PR and
  the operator ratifies; the other seven rows are Open (row 5 was proposed
  and is kept Open, DR-0007 "Amendment (2026-12-25)"). Target ratification is
  not implementation compliance:
  the SG13CMOS5L branch (2800 µm pass device, transistor-level amplifier)
  meets row 4 at schematic level, while the SG13G2 branch (300 µm
  provisional pass device, behavioural amplifier) has no closed-loop row
  evidence and is predicted to miss with that sizing (PR #65 review's
  screening-derived estimate of about 47 ohm / about 2.35 V at 50 mA, implied
  width 2169–2351 µm; not a closed-loop measurement; snapshot `origin/main`
  `028a3f8`, 2026-10-10). See
  [`DR-0018`](decision-records/DR-0018-row4-branch-status-clarification.md).
- [`DR-0012`](decision-records/DR-0012-row4-dropout-measurement.md)
  (**proposed**, not ratified) defines how row 4 (dropout @ 50 mA) is
  measured: 1 % loss against the corner's own regulated output, interpolated
  crossing, `VIN - VOUT(actual)`, 5 mV grid down to 1.70 V. It keeps the
  `< 300 mV` target unchanged and does not alter `DR-0007`; the row-4 wording
  there stays as is until both review keys release the proposal.
  *Alias:* it was drafted as "DR-0009". Artifacts under
  `sim/ldo-cmos5l-pvt-sweep/` named or labelled `DR-0009` (the dropout
  testbench template, the netlist snapshots and record of run
  `20261010-111618-19e8e39`, `test_dropout_dr0009.py`, `dropout_metrics.py`,
  `dropout_campaign.py`) belong to `DR-0012`, not to
  [`DR-0009`](decision-records/DR-0009-sg13cmos5l-startup-measurement-methodology.md)
  (startup measurement methodology).
- [`DR-0014`](decision-records/DR-0014-row10-stability-margin-classification.md)
  (**proposed**, not ratified) defines how row 10 (stability) margins are read
  from a loop-gain trace: every 0 dB and -180 deg crossing in the sweep counts
  (minimum; PM signed by in-band encirclement), a miss inside the sweep is a
  fail, and a pass needs a bounded sweep ceiling. A trace with no -180 deg
  crossing is neither a miss nor infinite margin. It keeps the
  `PM >= 45 deg` / `GM >= 10 dB` targets unchanged, and row 10 stays Open in
  `DR-0007`.
- [`DR-0020`](decision-records/DR-0020-sg13cmos5l-startup-remedy-plan.md)
  (**proposed**, not ratified) is the row-9 startup remedy plan: it states the
  overshoot mechanism from committed evidence (rail-to-rail error-amplifier
  saturation, cold start and re-enable), compares four candidate remedies
  (output-network specification, internal reference ramp, pass-gate slew
  limit, reliance on the `DR-0017` limiter), recommends the internal
  reference ramp with unvalidated candidate values and a bounded
  confirm/reject experiment, and carries the consumer inventory a follow-up
  implementation would make stale. It keeps the row-9 target (`monotonic,
  controlled ramp, inside ±2% within 3 ms of enable`) and every other target
  unchanged, and row 9 stays Open in `DR-0007`.
- [`porting-plan.md`](porting-plan.md) — informational port plan from the
  gf180/sky130 siblings; not a spec and not a decision record.

Spec changes go through a decision record. Targets are never relaxed to make
a measured result pass.
