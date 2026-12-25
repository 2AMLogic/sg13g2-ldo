# signoff/ — klt signoff block manifest and the T1 verdict of record

This directory is this repo's machine-graded **gap-to-T1** state (#44). Issue
#5's hand-maintained checkbox list is retired: the **committed block manifest
is the input**, the **committed tier report is the verdict of record**, and
both are regenerated and gated in CI — so the state cannot go silently stale
the way a hand-read checklist does.

| File | What it is |
| --- | --- |
| `sg13g2-ldo.json` | The **block manifest** for `klt signoff --manifest`: `block: sg13g2-ldo`, `kind: analog`, one pinned evidence citation per T1 item this repo can honestly cite, (item 5) a `spec_rows` declaration of all ten DR-0007 target-spec rows with their ratification state, and (item 6) a declaration of DR-0007's two statistical rows — row 2 cited against its Open target, row 8 declared a `gap` — so the grader computes the coverage gap instead of being told there is none. |
| `sg13g2-ldo.t1-report.json` | The **verdict of record**: the exact `klt signoff --manifest sg13g2-ldo.json --format json` output, committed. `t1_item_count: 11, t1_met_count: 9, tier: null` — this block is **not T1 yet** (items 5 and 6 remain open), and the report says so per item with a `reason`. |

## Reading the report

Today's honest read is **9/11 met** (items 1, 2, 3, 4, 7, 8, 9, 10, 11).
Issue #312 added the first post-layout citation: a measured `klt pex`
schematic-vs-extracted delta over the full 45-corner row-4 grid, so item 7
moved from `unmet / no_evidence` to `met` — for the one ratified row only;
the disclosure below states what that does and does not cover.
Issue #55 added the first graded `klt sim` corner-matrix envelope and cited it under
item 5; the item deliberately still reads `unmet`, now with reason
`partial_coverage` rather than `no_evidence`, because the envelope grades the
one ratified spec row and the manifest declares all ten. Issue #225 did the
same for item 6: the row-2 Monte Carlo campaign is now cited (five
per-corner `klt yield` reports) under a declaration of both statistical rows,
and the item reads `unmet` / `partial_coverage` — row 2 covered against its
still-Open target, row 8 declared a `gap` — instead of `no_evidence`.
`t1_met_count` is unchanged at 8. Citing real evidence that grades the item
`unmet` is the point: the gap is now the grader's arithmetic, not this file's
prose. Issue #67 appended an `EN` port and two devices to `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`. That left the selected PVT record stale against the design, and item 8 dropped to `unmet` (`check_failed`). PR #87 then re-ran the full 45-point grid on the EN design (`EN` tied to `VIN`) on the EDA batch fleet: record `sim/ldo-cmos5l-pvt-sweep/records/20261010-025634-60a3e81`, made with `run_sweep.sh --batch`. Selecting that record makes the characterization artifact current again, so item 8 is `met` once more, in the artifact-completeness sense described below. The enabled-state results differ from the pre-EN record by at most 0.015 deg of phase margin and 0.023 dB of gain margin (DR-0008 addendum). Issue #89 then added a `G1` disable pull-down inside the error amplifier (an `EN` pin on `ldo_erramp_cmos5l`, an inverter and a 1 x 1 um NMOS; DR-0008 addendum "G1 disable pull-down"). Both design netlists changed, so the grid (record `20261011-051956-eda9285`) and the startup campaign (record `20261011-031426-df3f802`) were re-run on the batch fleet and reselected, and the item-5 informational evidence was regenerated for the new record. The enabled state moves by at most -0.0021 deg of phase margin, -0.0086 dB of gain margin and +0.043 nA of Iq; every row verdict is unchanged. The disabled state is measured by the one-corner DC smoke check (`sim/ldo-cmos5l-enable/`, 2.0006 uA at 3.30 V, tt/27C) and by the startup bench's off-state samples (2.000-2.264 uA over 135 PVT points). These are measurements, not a target; no shutdown-current row exists. The layout was regenerated with the three devices, and the DRC/LVS/ERC reports and their item 2/3/4/11 pins were refreshed (`layout/README.md`).

Issue #128 then re-ran the same 45-point grid on the batch fleet with the loop-gain sweep extended from 100 MHz to 10 GHz (record `20261011-070111-5391c68`, same design netlists) and reselected it. Every DC and PSRR column is identical to the previous record. Under the unchanged DR-0014 rules row 10 PM and GM are still 45 `ambiguous` and 0 pass / 0 fail (`ceiling_unbounded`): the loop gain flattens near +1 dB above the second 0 dB crossing instead of falling away. Statuses are unchanged (exit 3, 8/11 met). The item-5 evidence below now lives under that record's `evidence/` directory.

**Items 3, 4 and 11 are current for the EN design (#68), and again for #89's G1 disable pull-down** (three more devices drawn; the item 3/11 pins moved to the new GDS hash and the item 4/11 pins to the new extracted-netlist hash; regraded under the same pinned build, statuses unchanged, 8/11 met). The DRC/LVS/ERC reports were regenerated by `layout/run_flow.sh` on the six-port layout (`EN` port, `XMen` and `XMbdis` drawn with VIN-tied bodies) and their citations re-pinned to the new GDS and extracted-netlist hashes; the pre-EN five-port evidence is superseded and no longer cited. They cover the DRC, LVS and structural-ERC claims described below for the layout only. They say nothing about post-layout performance (item 7's citation is row-4-only — see its bullet below) and no ERC antenna verdict exists (`not_checked`). The LVS compare is device-level for MOS and `rhigh` and name-equality for `cap_cmomi`, unchanged. Items 1, 9 and 10 are tool-produced attestations since #199: `klt signoff --attest` runs each item's own mechanical checks (per-cell netlist freshness, the deck's cold start, the offline audit gates) and derives the envelope's status from them (see below).

Per item:

- **met — item 3 (DRC clean)**: `layout/sg13cmos5l-ldo_core_cmos5l/drc_report.json`, `status: clean`, 0 violations, citation verified against the committed GDS (`input_verified: true`).
- **met — item 4 (LVS clean)**: `layout/sg13cmos5l-ldo_core_cmos5l/lvs_report.json`, `status: match`, 0 errors / 0 mismatches, citation verified against the committed extracted netlist it compared.
- **met — item 8 (characterization report)**: `sim/characterization/characterization-envelope.json`, a hand-rolled `kind: generic` envelope (the one evidence kind item 8 accepts) with `t1_item: 8`, pinned by `content_hash` to the sha256 of the committed aggregate report. **What `met` means here, and what it does not**: the envelope verdict is *artifact completeness and freshness* — every one of the ten target-spec rows appears exactly once with an explicit state, every selected source record matches its sha256 pin, the 45-point PVT grid is whole, and the record is current against the design netlists. It is **not** a claim that the circuit meets its spec: the report lists failing/ambiguous/unmeasured/unimplemented/unratified rows as such (today: 1 not measured, 5 partial-coverage passes, 1 full-coverage pass on the one ratified row, 1 ambiguous, 2 not implemented), and no post-layout performance evidence exists. `klt signoff` does **not** inspect the envelope's `source`, nor re-hash the report (`input_verified: null` for generic envelopes); the content and freshness are verified by this repo's generator and its CI `--check` gate (`python3 sim/characterization/generate.py --check`), which is what makes the pin trustworthy. Other T1 items are not touched by this citation.
- **met — item 11 (power delivery, structural)**: `layout/sg13cmos5l-ldo_core_cmos5l/erc_supply_report.json` (with item 4's LVS report as the second part), `input_verified: true`. VIN/VOUT/VSS each resolve to one island, zero `erc.supply_short`, zero `erc.missing_tie` from three **checked** ties (`nwell_tie_VIN`, `nwell_tie_TAIL`, `substrate_tie_VSS`; `erc_coverage.skipped` empty, nothing `degenerate_*`). **What `met` means here, and what it does not** (the claimant-side disclosures the grader does not enforce): every tie rests on a *caller assertion* — the report's `power_delivery` block lists all three under both `ties_checked_by_assertion` (tap boxes) and `ties_checked_by_well_assertion` (the well side: `well_requires_boxes` selects which NWell each n-tie is about, and the substrate tie sits in native substrate, so its region is asserted via `well_layer: null` + `well_boxes`). The boxes are not hand-typed: they are the generator's own `draw_tap_bar` calls (`layout/sg13cmos5l-ldo_core_cmos5l/erc-tap-boxes.json`, verified against the spec by `layout/erc_ties.py --check` in `layout/run_flow.sh`), and the n-ties are additionally layer-narrowed (`tap_requires` nSD), which this stream can express because it draws implants. The substrate tie's asserted region is the tap bar grown by 20 µm (the PDK deck's LU.b reach), so `erc_coverage.well_assertion_coverage` reports `uncovered_tap_fraction ≈ 0.977`: tap geometry elsewhere in the layout (every n+ source/drain contact is Activ too) was never examined by that tie, only the NMOS-group region was. `erc_coverage.layers_in_stream_without_declaration` is `28/0, 31/2, 44/0, 63/0, 99/39, 111/0` (marker/label layers carrying no routing). A tie-box mutation control (one tap box moved off its tap) MUST raise `erc.missing_tie`; `layout/run_flow.sh` stage 8b runs it. Connectivity of the taps beyond "a contacted tap reaches the net" is `klt lvs`'s job (item 4).
- **met — items 1, 9, 10 (tool-produced attestations, #60/#199) and item 2 (hand-rolled, #60)**: four separate `kind: generic` envelopes under [`evidence/`](evidence/), each declaring its own `t1_item` and naming its audited artifact in `provenance.input.path` (`scope: repo`) with `provenance.input.content_hash`; the manifest cites each with the same `content_hash`, and every row renders `met` with `citation.artifact_binding.input_verified: true`. Because several files back each item, the bound artifact is a committed **inventory** (`evidence/item<N>-<slug>.inventory.json`) rather than a single file. **Scope: the SG13CMOS5L implementation only** (`design/sg13cmos5l/`, `layout/sg13cmos5l-ldo_core_cmos5l/`, the shipped `sim/` benches, repo-level files).

  **Items 1, 9 and 10 are produced by `klt signoff --attest N --inventory … -o …` at the pinned klt (0.9.2), not by this repo** (#199). Their envelopes carry `attestation.producer: "klt signoff --attest"`, and their `status` is **derived**, not asserted: `pass` only when every check the tool ran passed, with `attestation.checks[]` naming each one and `attestation.passed_count`/`check_count` in the summary. Their inventories are the `klt` `t1-attestation-inventory` schema (`schema_version: 1`), which carries **no hashes**: the per-file sha256 is recorded by the producer in the envelope's `present` checks, so an inventoried file's content edit changes the *envelope*, never the inventory the manifest pins. What the manifest pin covers is the envelope's own `provenance.input` binding (klayout-tools#4188): item 1 binds its whole input set (sources + derived + the inventory, `provenance.input.paths`, pinned by the combined digest #3044), items 9 and 10 bind the inventory file alone (pinned by its sha256). `--attest N --inventory … --check <envelope>` re-attests and exits 0 only if the committed envelope still reproduces **and** still passes; it never rewrites it. Per item:
  - **1 design sources** — `sources`: the SG13CMOS5L `.sch`/`.sym`, `design/netlist.py`, its companion `design/test_netlist.py` (see item 9's pairing rule), `design/xschemrc`, `design/README.md`. `derived`: the three `design/sg13cmos5l/netlist/*.spice`, each with the freshness check `python3 design/netlist.py --design sg13cmos5l --cell <cell> --check`. That command — not `klt netlist … --check` — is the one that **reproduces the committed bytes**: the committed netlists are post-processed by `design/netlist.py` (repo-relative `sch_path` line, generated-by header), so a bare `klt netlist --check` reports `drifted` on all three. A present-but-stale netlist therefore fails. `ldo_ilimit_cmos5l` is declared `pending_integration` (`design/netlist.py`, #190) — that only suppresses the *cross-cell* instantiation invariant, which a `--cell` run does not evaluate anyway; its own export reproduces byte-for-byte and is attested fresh on the same footing as the other two, not waived. The SG13G2-branch placeholder sources are not attested. The whole-design `design/netlist.py --design sg13cmos5l --check` (which does evaluate the cross-cell invariants) stays a separate CI step.
  - **2 layout** — the committed GDS, its generator and the shared generator module. **Still hand-rolled**: `klt signoff --attest` deliberately does not attest item 2 (its binding is the committed stream itself, klayout-tools#2718), so `signoff/evidence_inventory.py` remains its producer and its inventory keeps the sorted-paths-plus-sha256 shape.
  - **9 testbenches shipped** — `testbenches`: every `tb_*.spice[.tmpl]` and `run_*.sh` under `sim/`, the `klt sim` request documents including the row-2 negative control, the corner libraries, runner preambles and experiment READMEs. That is the pre-#199 107-file set plus the two row-4 files #55 added (the graded bench's generator and its template), the shared bench renderer #236 added (`sim/tools/render_deck.py`, which every sweep/campaign driver now calls) and the PVT post-processing module #223 carved out of `run_sweep.sh`'s heredoc (`sim/ldo-cmos5l-pvt-sweep/sweep_report.py` and its `test_sweep_report.py`) and, since the #246 pairing rule below, every pinned campaign driver/reducer's companion `test_<name>.py` unit test, kept deliberately: a shipped bench is not a standalone file (it needs its driver, its corner library and its preamble to cold-start), so trimming to the `.spice` files alone would attest a bench set a third party could not run. `cold_start`: `sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --check-env`, run for real — it generates and syntax-checks one netlist per bench at mos_tt/27C and writes no `records/` entry. `pins`: the PDK name/revision (`ihp-sg13cmos5l` at `f7bca326…`, matching `IHP_SG13CMOS5L_COMMIT` and `sim/pdk-cmos5l.json`) plus the klt, ngspice and openvaf-r versions. The cold start resolves `PDK_ROOT` from the environment; `pins` is what declares the revision the committed evidence was produced against. **Pairing rule (#246)**: `signoff/evidence_inventory.py check` requires an item pinning `<dir>/<name>.py` to also pin an existing `<dir>/test_<name>.py`, here and in item 1 (`design/netlist.py`), so weakening one of the cited negative-control tests cannot land without a hash moving. The benches' *results* are still not re-run here — items 5/6/8 own those.
  - **10 repo hygiene** — `hygiene`: `README.md`, `LICENSE`, `CLAUDE.md`, `spec/README.md` and the CI workflow. `checks`: the repo's own offline audit commands for the two things T1 item 10 asks CI to keep valid — `python3 signoff/evidence_inventory.py check` and `python3 -m unittest signoff.test_evidence_inventory` (evidence formats) and `python3 -m unittest discover -s sim/tools -p test_preflight.py` (the simulation harness). None invokes `klt signoff`, so the gate never grades itself. `python3 sim/characterization/generate.py --check` is deliberately **not** declared: it reproduces a float-bearing artifact and is pinned to a specific runner image in its own CI job, and declaring it would make item 10 inherit that sensitivity.

  **Where each attestation is re-checked, and why nothing is `local_only`.** A `local_only: true` command is run by `--attest` but *skipped* by `--attest --check`, which carries the committed outcome through as a visible `skipped_checks` entry. That would mean CI never re-runs the freshness commands or the cold start — the opposite of what this evidence is for — so every declared command is re-run by CI, on a job that has its toolchain:

  | item | CI job | what that job already provides |
  | --- | --- | --- |
  | 1 | `netlist-check` | xschem 3.4.7 + both PDK variants |
  | 9 | `pass-device-screening-check` | ngspice 46 + OSDI + both PDK variants (the `ihp-sg13cmos5l` fetch and its OSDI build were added for this gate) |
  | 10 | `signoff-t1-report` | nothing but Python — every item-10 check is PDK- and simulator-free |

  **What `met` means, and what it does not.** The grader proves that the envelope is declared for this item, names exact bytes, that those bytes re-hash to the pinned value, and that nothing was edited since. For items 1, 9 and 10 the envelope's `status` is additionally **derived from checks the tool ran** — a stale netlist, a cold start that no longer starts, or a failing audit command yields `status: fail`, exit 3 and *no envelope written*, so a failing check cannot be committed as a pass. Three things the attestation still does not do, which `signoff/evidence_inventory.py check` therefore still gates in CI ahead of grading (stdlib only, no PDK, with `signoff/test_evidence_inventory.py` negative controls): (a) **completeness** — `--attest` attests exactly the paths its inventory lists, so a new testbench under `sim/`, or a new file under `design/sg13cmos5l/`, that nobody inventoried would be silently unattested; the completeness globs are re-checked against each committed inventory's own path lists, and so is the #246 pairing rule (a pinned non-test `*.py` whose sibling `test_<name>.py` exists on disk must be pinned too); (b) **content checks beyond existence** — each experiment README naming its cold-start entry point, a negative-control request being inventoried, the Apache-2.0 LICENSE text, the root README's title, and CI still carrying every signoff gate (the grader, this audit and all three `--attest … --check` steps, each matched by its own inventory filename so a dropped step cannot hide behind another's); (c) **item 2 in full** — inventory, envelope and manifest pin, plus the GDSII HEADER-record check. Limits unchanged: no attestation here regenerates or inspects the GDS beyond its first record (DRC/LVS/ERC are items 3/4/11), measures anything, or judges design quality. No spec performance or whole-block T1 claim is made. The grader alone does **not** see an inventoried file's content edit — only the attest `--check` does, which is why it gates CI ahead of grading. Editing an inventoried file means re-running the item's `--attest` (items 1/9/10) or `python3 signoff/evidence_inventory.py write` (item 2).

- **unmet — item 5 (`partial_coverage`; cited, 1 of 10 spec rows covered, #55;
  rows 5 and 7 additionally cited against unratified rows, #318)**:
  `sim/ldo-cmos5l-pvt-sweep/row4-envelope/20261116-080410-7ade0c8f/report.json`,
  a **graded `klt sim` corner-matrix envelope** for the one ratified spec row
  (DR-0007 row 4, dropout @ 50 mA < 300 mV worst corner), pinned by
  `content_hash` to the sha256 of the `tb.spice` the run declares as its input.
  (Re-minted 2026-11-16: #279's prose edit to `sim/pdk-cmos5l.json` invalidated
  the original run's `input_sha256` pin on that file, so the 45-corner run was
  re-submitted on the batch fleet — numbers identical; the superseded
  `20261114-072921-41a8294b/` directory is retained, append-only.)
  The manifest declares all ten DR-0007 rows under `spec_rows["5"]` and the
  citation claims exactly one of them, so **the grader itself reports the
  coverage gap**: the citation grades `met`, and the item grades `unmet` /
  `partial_coverage` with the other nine rows listed under
  `detail.uncovered_rows` *and* `detail.unratified_rows`. `t1_met_count` does
  not move. This is the whole point of citing it: the honest state is
  "one ratified row verified by the tool, nine rows Open", and that is now a
  machine-checked statement in the report instead of prose in this file.
  - **The #318 additions (2026-11-24): two more graded envelopes, cited
    against rows the keys have not released.** The item-5 citation list now
    also carries
    `sim/ldo-cmos5l-pvt-sweep/row7-envelope/20261121-001957-ed6b0587/report.json`
    (`rows: ["dr0007-row7-iq"]`, #317) and
    `sim/ldo-cmos5l-pvt-sweep/row5-envelope/20261123-213711-06bd6576/report.json`
    (`rows: ["dr0007-row5-line-load-regulation"]`, #319), each pinned the
    same way (sha256 of the record's `tb.spice`, re-hashed by the grader).
    Both grade `met` (45/45 corners, tool-computed verdicts, row coverage
    `derived` from the envelopes' own `spec_row` tags), and both rows keep
    `ratified: false` in `spec_rows["5"]`, so the grader moves them out of
    `detail.uncovered_rows` and lists them under `detail.unratified_rows`
    instead — exactly the item-6 pattern row 2 already follows (evidence
    against a proposed limit is provisional). Measured before/after at the
    pinned 0.9.2 build: `t1_met_count` stays 8, item 5 stays
    `unmet` / `partial_coverage`, `unratified_rows` stays nine entries
    (row 4 leaves it never having been in it; rows 2, 5, 7 remain), and
    `uncovered_rows` drops from nine to seven. The citations exist so that
    when the two keys and the operator ratify row 7 (DR-0007
    "Proposal note (2026-11-24)", #318), the graded evidence is already
    pinned; flipping the `ratified` flag is the only edit that ratification
    will need. Row 5 is kept **Open** (DR-0007 "Amendment (2026-12-25)"):
    its envelope samples the absolute-window clause without mismatch.
  - **What makes it an envelope rather than a measurement run.** The request
    declares the ratified requirement as `limits`, so the per-corner `status`
    and the matrix `status: pass` are `klt sim`'s own verdict, computed on the
    fleet worker. `coverage.measurements_with_limits` is 2 of 3 declared
    measurements. Everything else under `sim/ldo-cmos5l-pvt-sweep/` declares no
    limits and reduces its metrics outside klt — real `klt sim` runs, but
    measurement runs, which `klt signoff` cannot grade. Hand-wrapping a reduced
    CSV into a sim-shaped envelope would be a synthesized success and stays
    refused.
  - **Row coverage is derived, not asserted** (klayout-tools#3778). Both graded
    measurements carry `spec_row: "dr0007-row4-dropout"`, so the grader credits
    the row from the envelope's own tags and reports
    `detail.row_sources: {"dr0007-row4-dropout": "derived"}`. A manifest that
    claimed a row the envelope does not grade would not be believed.
  - **The result.** 45/45 coordinates
    (`{tt,ff,ss,sf,fs}` × `{-40,27,125}` °C × `{res_typ,res_bcs,res_wcs}`,
    each exactly once) pass, 0 failed, 0 errored, 0 inconclusive, no
    error-severity diagnostics. Worst corner `ss` / 125 °C / `res_bcs`:
    dropout **237.06 mV**, margin **62.94 mV** to the 300 mV target =
    **1.259 Ω** of series resistance, before any parasitic extraction. The Vin
    axis is 5 mV, so the grid upper bound on that worst value is 242.06 mV —
    still inside the target. The binding corner is the slow/hot one DR-0007
    anticipated, and the value agrees with that record's legacy reading
    (0.20–0.24 V, binding `ss` at 125 °C).
  - **It also removes the floor limitation DR-0007 ratified the row under.**
    That record's row-4 reading came from a Vin axis starting at 2.00 V, so
    36 of 45 points sat at the 0.20 V sweep floor and were *upper bounds*
    ("enough for a `<` row", DR-0007). This envelope sweeps Vin from 1.70 V at
    5 mV, below any possible crossing by construction, and resolves all 45:
    123.96–237.06 mV, no floor flag anywhere, 0 of 45 above the 300 mV target.
    The row's disposition does not change — but the worst-corner number is now
    measured rather than bounded. The stretch target (< 200 mV) stays **not
    ratified** and this envelope does not propose it: exactly 9 of 45
    coordinates exceed 200 mV, the same nine hot-corner points DR-0007
    recorded as exceeding it.
  - **Which dropout definition.** The **legacy** one DR-0007 ratified the row
    with (`dc_metrics.dropout_v_50ma`: lowest Vin whose VOUT is still within
    1 % of the fixed 1.800 V target, minus that target), encoded twice —
    `.meas dc FIND v(vout) AT=2.100` with `limits.min` 1.782 (the requirement
    read literally) and `.meas dc WHEN v(vout)=1.782 RISE=1` with `limits.max`
    2.100 (the measured edge). `vout_nominal_v` (VOUT at Vin = 3.30 V) is
    reported **ungraded and untagged**, because row 2 is Open.
    [`DR-0012`](../spec/decision-records/DR-0012-row4-dropout-measurement.md)'s
    dropout — the same 1 % loss referenced to *the corner's own* regulated
    output instead of to 1.800 V — is **not** what is graded here, for two
    independent reasons: DR-0012 is **PROPOSED**, released by neither
    ratification key, and it is **not expressible as a `klt sim` request**.
  - **Tool gap (why the DR-0012 form cannot be graded).** A `.meas WHEN`
    threshold must be a literal number and cannot reference another
    measurement; `measurements[].expr` cannot read `.meas` results or
    interpolate an abscissa; the declarative crossing forms that *can* take a
    measured level (`crossings.level`'s `sample_at` / `frac_of`) require
    `analysis.kind: "tran"` and grade the crossing **count**, not the swept
    abscissa; `analysis_steps[]` can combine two steps' scalars but cannot feed
    one back in as another step's threshold; `measurements[].search`'s predicate
    level is literal too. So a "crossing at N % of this corner's own operating
    value" figure on a DC sweep can only be reduced off-tool, which costs it
    its `limits` gate. Filed generically as
    [klayout-tools#5703](https://github.com/2AMLogic/klayout-tools/issues/5703).
    Until that lands, the ratified legacy quantity is the one with a gate, and
    DR-0012's remains the campaign record under
    `sim/ldo-cmos5l-pvt-sweep/records/*.dropout.*`.
  - **What the citation does NOT establish.** Nine of ten rows are Open
    (DR-0007) and uncovered. The SG13G2 branch has no closed-loop evidence and
    is predicted to miss this very row with its committed provisional sizing
    (DR-0018); this envelope is SG13CMOS5L, schematic-level, pre-extraction
    (the item-7 pex citation is the post-layout leg of this same row; it is
    a separate artifact, not part of this record). A passing corner matrix
    is not a post-layout result and not a statistical one (item 6).
  - **Anti-rot.** `python3 sim/ldo-cmos5l-pvt-sweep/row2_envelope.py check`,
    `python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py check`,
    `python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py check` and
    `python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py check`
    (CI, offline, stdlib-only, no PDK and no simulator) re-derive every
    committed record's request files from the template plus the record's own
    provenance, re-derive its summary files from the envelope, and re-check
    the envelope's recorded input hash against the committed `tb.spice`, its
    `models_lib_sha256` against the committed `corners.lib`, the recorded
    `limits` against the row gates, and the `spec_row` tags. The row-4 one
    also refuses a manifest that marks any row but row 4 ratified. For the
    **cited** record only, each re-hashes the sha256 of every recorded
    design-netlist / template input, so a design edit makes the citation
    stale here rather than silently. And each driver binds the signoff
    item-5 member for its own envelope directory (shared resolver
    `row_envelope.cited_item5_record`, #358) to a **committed, `definitive`,
    non-`probe` record whose `tb.spice` hashes to the manifest's
    `content_hash`** — a gate the grader cannot express, because a `--probe`
    record's (and row 7's tight-tolerance pair's) `tb.spice` is
    byte-identical to the full matrix's, so the grader's own pin cannot tell
    a 2-corner probe from the full matrix. Row 7 additionally refuses an
    item-5 citation whose `solver_profile` is not `standard`, so the
    byte-identical `tight-1e-10` sensitivity pair cannot be cited in the
    standard matrix's place. The row-5 and row-7 members are absent until
    #318 lands; their checks pass with item 5 unresolved for their directory
    and enforce the contract the moment the citation exists. The row-5/row-7
    checks also keep their `sim/characterization/selection.json` selections
    (item 8, row 7's pair evidence included) pinned and fresh.
    Row 2 has no item-5 citation. Its check also verifies both inclusive
    limits and the row tag on each of the eight operating points.
    `test_row2_envelope.py`, `test_row4_envelope.py`, `test_row5_envelope.py` and
    `test_row7_envelope.py` carry the negative controls (dropped corner,
    duplicated coordinate, a corner that reported values but errored, an
    unreached `.meas`, an ungraded matrix, a relaxed limit, a tampered
    netlist — and, for the item-5 citation: a probe record cited, a
    non-definitive record cited, a tight-profile pair cited, foreign or
    missing `rows`, a duplicate driver member, a wrong `content_hash` pin, a
    tampered netlist or stale input on the cited record).
  - **The pin is live even though the item is `unmet`.** Because the item does
    not grade `met`, the report carries no top-level `citation` block for it
    and therefore no `input_verified` field — only
    `citations_graded[0].status: "met"`. The pin is still checked: mutating the
    item-5 `content_hash` in a copy of the manifest and regrading turns that
    member into `status: unmet`, `reason: stale_evidence`, which is the drift
    the `signoff-t1-report` CI gate fails on. That control was run against
    this build when the citation was added.
  - **The qualified non-gating evidence stays.** The ten-row coverage inventory
    and informational DC summaries under
    [`sim/ldo-cmos5l-pvt-sweep/evidence/20261011-070111-5391c68/20261225-151824-48200fb/`](../sim/ldo-cmos5l-pvt-sweep/evidence/20261011-070111-5391c68/20261225-151824-48200fb/)
    (`coverage-inventory.{json,md}`, `dc-informational-summary.csv`,
    regenerated and byte-checked by `item5_evidence.py --check` in CI) remain
    the *domain* coverage statement. The grader now expresses row coverage as
    well, but only as covered/uncovered/unratified per row id; the inventory
    still carries the measurement definitions, units, tested axes, floor flags
    and branch scope that the grade cannot.
  - **Correction to a claim this file used to make.** The item-6 statement
    below used to say a manifest entry "carries only `file`/`command`/`cwd`/
    `content_hash`" and that "there is no way to tell the grader that the block
    has two statistical rows, that the citation covers only one, or that its
    target is unratified". That was true of the build it was written against;
    it is **not** true of the pinned `0.9.2` build, which accepts
    `spec_rows` with per-row `ratified` and per-citation `rows`
    (klayout-tools#2959/#2908) — exactly what item 5 now uses. Issue #225
    measured the pinned build on a scratch manifest (verdict and negative
    controls recorded in the item-6 statement below) and cited the campaign;
    the statement is rewritten accordingly.

- **unmet — item 6 (`partial_coverage`; cited, 1 of 2 statistical rows covered, #225)**: see "Item 6 coverage statement" below.
- **met — item 7 (`pex`, row-4 post-layout delta, #312)**:
  `layout/sg13cmos5l-ldo_core_cmos5l/pex_row4_report.json`, a measured
  `klt pex` testbench-mode report: the ratified row-4 bench re-simulated on
  both sides of the lumped-RC extraction over the full 45-corner grid, each
  `(corner, measurement)` exactly once — 90 graded comparisons against the
  row-4 limits (all pass) plus the 45 ungraded `vout_nominal_v` diagnostics,
  0 failed / 0 errored. `citation.body_bias` is `biased` (0 unbiased nets) —
  the condition this item's note below makes claimant-owned, stated here.
  The citation's `content_hash` pins the GDS the report extracted from
  (the grader compares it against the report's own
  `provenance.input.content_hash`), and `pex_inputs` re-hashes the design
  netlist (`verified`); the scratch request's bytes are pinned by sha256 but
  disclosed `unverifiable` — the request dir is deleted after the run and
  embeds host PDK paths, so only its hashes are evidence, never its files.
  **Row coverage is a claimant disclosure, not a grader output**: `klt
  signoff` ignores `spec_rows` for item 7 and grades it `met` when every
  cited pex report passes — it does not and cannot check *which* spec rows
  the post-layout evidence covers. See "Claim disclosures the grader cannot
  make for us" for what this citation does and does not establish. The
  report is regenerated by `layout/run_flow.sh pex-row4` (batch fleet,
  `--wait-for-capacity 600`) and re-verified offline by
  `layout/run_flow.sh --check` via `layout/pex_check.py --row4` (stdlib,
  no PDK: re-hashes the GDS, the extracted netlist and the design netlist
  against the report's own pins and validates the 45-corner delta
  coverage); stale-input negative controls run in stage 10b.

## Item 6 coverage statement

T1 item 6 covers **every** statistical row of the target spec. DR-0007 classifies two:

| Row | Ratification | Monte Carlo evidence | Status for item 6 |
|---|---|---|---|
| 2 — Output 1.8 V ±2 % | **Proposed — pending keys** (DR-0007 "Proposal note (2026-11-24)", #318) | `sim/ldo-cmos5l-monte-carlo/` (issue #56): SG13CMOS5L, regulator-only accuracy (ideal 0.90 V reference, reference error excluded), Vin 3.30 V, no load. PDK MOS + `rhigh` mismatch at five process/temperature corners, N = 400 each, fixed seeds, deterministic negative control, per-population `klt yield` reports. Results are in that experiment's record. | **Cited** (#225) — evidence against a **proposed** window, not a ratified one; the grader lists the row under `unratified_rows` covered or not |
| 8 — Current limit 65–80 mA | **Open** | none: no limiter is integrated in the core yet (#164 implements DR-0017, #190 integrates it) | **Declared a `gap`**, not "no statistical row" |

**What is cited (issue #225).** The manifest declares `spec_rows["6"]` — the
two DR-0007 statistical rows, row 2 with `ratified: false`, row 8 as a `gap`
— and cites the campaign record `20261012-093854-934dbd7` under
`evidence["6"]` as a list of five per-population `klt yield` reports (tt 27
°C, ff 125 °C, fs −40 °C, sf 125 °C, ss −40 °C; N = 400 each), each claiming
exactly `dr0007-row2-output`. A yield citation's `content_hash` pin is the
sha256 of the **sample-set document** the report names (the grader's
`_yield_samples_content_hash`), not of the report file — the samples are the
input the staleness gate re-hashes.

**The measured verdict (live run on the then-pinned `klayout-tools==0.8.0`,
2026-11-14; the pin moved to 0.9.2 in #210 and the item-6 verdict is
unchanged there).** Grading this manifest with `klayout-tools==0.8.0` gives
item 6 `unmet` / `partial_coverage`: all five corner citations grade `met`
individually, and
the item's `detail` reports `declared_gaps:
[dr0007-row8-current-limit]`, `unratified_rows: [dr0007-row2-output]`,
`uncovered_rows: []` and `row_sources: {"dr0007-row2-output": "asserted"}`.
The row coverage is asserted by the manifest, not derived from the reports —
`klt yield` reports carry no `spec_row` tags (unlike the item-5 `klt sim`
envelope's derived coverage). The grade cannot flip to `met` by citing more:
a row declared `ratified: false` stays in `unratified_rows` covered or not.
Two negative controls, run on scratch manifests against that same 0.8.0
build, confirm the grade is not permissive: a citation whose `rows` names the
declared-gap row 8 grades `invalid_evidence`, and a `not_applicable` entry
alongside a declared row set grades `invalid_evidence`. The capability is
klayout-tools#2908 (closed completed 2026-10-16) as implemented by #2959; it
ships in the pinned build, and the earlier "there is no way to tell the
grader" paragraph above this section's history was wrong for it — it is
superseded by this section, not by silence.

**What `partial_coverage` means, and what it does not.** It means the
grader's own arithmetic now states the gap: one of two statistical rows is
covered by machine-graded evidence, the other cannot have any yet. Row 2's
citations carry the campaign's discipline: N = 400 per corner, per-population
`sample_size.verdict: sufficient`, fixed seeds recorded in the campaign's
request documents, and — on the `tt` population, where the campaign attaches
it — a deterministic negative control graded `detected`. The other four cited
corner reports declare no negative control, which `klt yield` treats as a
warning (`not_declared`), not a failure; the multi-citation grade does not
restate either field per citation, which is why they are disclosed here — a
grading/disclosure gap filed upstream as klayout-tools#5786 (**open** as of
this edit), the tracker for why this disclosure has to live in prose. It
does **not** mean the row is met or
the block meets its accuracy spec: row 2's evidence is against the **Open**
±2 % window — provisional by construction, and ratifying it is `spec/` +
`ratification/` work (#56), never a `signoff/` edit — and row 8 has no
evidence at all until a limiter exists and its campaign runs. Item 6 stays
`unmet` while any declared row is a gap or unratified; `t1_met_count` is
unchanged at 8.

The grader can now express row coverage, so what separates today's citation
from a future `met` is only evidence: row 2's ratification (two-key review,
#56) and a row-8 campaign (#164, #190). The per-population `klt yield`
reports sit beside their sample-set documents, so each report's `samples`
field resolves relative to the report itself; the experiment's record shows
what a citation grades to, plus a tamper check on a copy.

## Claim disclosures the grader cannot make for us

`klt signoff` reports (not grades) the conditions below; the claim is
incomplete unless they are stated alongside it. Both are part of this
directory's verdict-of-record statement.

- **Item 3's DRC deck coverage** — quoted verbatim from the cited envelope's
  own `coverage` block. The `status: clean` is measured strictly inside
  this scope:
  - `layers_in_stream_without_rules` (14 layers this layout draws that this
    deck carries no rule for): `6/0, 7/0, 8/2, 10/2, 14/0, 28/0, 30/2, 31/0,
    31/2, 44/0, 63/0, 99/39, 111/0, 128/0`
  - `rules_skipped` (11 rules, every one on metal levels above this
    layout's Metal1/Metal2/Metal3 + Via1/Via2 stack, none of which it
    draws): `metal3.enclosing.via3.1, metal4.enclosing.topvia1.1,
    metal4.space.1, metal4.width.1, topmetal1.enclosing.topvia1.1,
    topmetal1.space.1, topmetal1.width.1, topvia1.space.1,
    topvia1.width.1, via3.space.1, via3.width.1`
  - `deck_scope` (which DRM chapters the deck transcribes at all, 8):
    `5.16 Metal1, 5.17 Metaln, 5.19 Via1, 5.20 Vian, 5.21 TopVia1,
    5.22 TopMetal1, 5.5 Activ, 5.8 GatPoly`
- **Item 5's row coverage is now the grader's own statement, not a disclosure
  here** (#55). The manifest declares all ten DR-0007 rows with their
  ratification state and the citation claims one, so `uncovered_rows`,
  `unratified_rows` and `row_sources` are computed. What still cannot be
  expressed in the grade, and therefore belongs with the item-5 bullet above
  and in the coverage inventory, is *what each row is measured as*: the
  measurement definition, units, tested axes, resolution, floor flags and the
  SG13CMOS5L/SG13G2 branch split. A covered row means "some tagged, limited,
  passing measurement graded it", not "the row is verified as specified".
- **Item 7's evidence covers DR-0007 row 4 (dropout) only.** The citation
  grades `met` because the cited pex report passes, but the grader has no
  row arithmetic for item 7 (it ignores `spec_rows`), so the coverage
  statement lives here: the nine Open rows have **no post-layout evidence** —
  row 1 (input range), row 2 (output accuracy), row 3 (load range),
  row 5 (line/load regulation), row 6 (PSRR), row 7 (quiescent current),
  row 8 (current limit), row 9 (startup) and row 10 (stability); PSRR,
  phase-margin and gain-margin rows on the extracted netlist are a later
  slice once those rows have ratified targets. "Item 7 met" therefore means
  "the one ratified row was re-simulated post-layout and still meets its
  target", never "the spec suite was re-run against the extracted netlist".
  Two more limits of the cited artifact, both stated in the report itself
  and quoted in `layout/README.md`: `body_bias.status: biased` (every device
  body reaches a tie — the condition the item-7 note makes claimant-owned),
  and the extraction model — lumped series R per net (star-distributed, not
  a per-segment RC ladder; `distributed_rc: false`, no `--critical-net`
  named), net-to-ground plus vertical-overlap coupling C with no lateral
  same-layer coupling and no fringe shielding, quasi-static (one
  frequency-independent R and C per net; no skin effect, no
  transmission-line behaviour). The measured parasitic shift at the binding
  corner (ss / 125 °C / res_bcs) is 237.76 mV extracted vs 237.06 mV
  schematic, +0.70 mV against a 300 mV target — a statement about this
  lumped model, not about the physical layout.
- **Item 7's cited report carries a non-null `model_mismatch` that `klt
  signoff` reports but does not grade** (#366). The report's own values:
  `model_mismatch.kind = "model_set"`, `reference_only =
  ["ldo_erramp_cmos5l"]`, `extracted_only = []`; `counts.reference` is
  `{cap_cmomi: 1, ldo_erramp_cmos5l: 1, rhigh: 3, sg13_hv_nmos: 5,
  sg13_hv_pmos: 9}` against `counts.extracted` `{cap_cmomi: 1, rhigh: 3,
  sg13_hv_nmos: 5, sg13_hv_pmos: 128}`; and `flatten_schematic: false`.
  The two halves have different causes. `reference_only =
  ["ldo_erramp_cmos5l"]` is a hierarchy artifact (the hierarchical schematic
  DUT declares the local `.subckt` as a model; the flat extraction has none),
  and the report's own `detail` says it "may simply be a
  hierarchy-representation artifact". That half is **not measured**: `klt pex
  --flatten-schematic` is not runnable on this DUT today — at the 0.9.2
  probe it failed with `schematic_flatten_wrapper_pin_unconnected` (no net
  named VIN, VOUT, VSS, VREF, IBIAS, EN for the
  `.subckt sg13cmos5l_ldo_core_cmos5l` wrapper pins). The repro shape was
  klayout-tools#6971, which upstream closed by adding `--schematic-top`
  (what the stage uses) rather than fixing the flatten path. The
  `sg13_hv_pmos` 9 vs 128 gap is **not hierarchy and is measured**: it is
  the card-vs-finger count recorded in `layout/README.md` stage 5 (112
  pass-array + 12 error-amp + 3 enable + 1 inverter fingers = 128; the
  committed `*.pex.spice` has 128 `sg13_hv_pmos` cards), the folding
  `combine_devices` handles on the LVS path; `klt pex`'s `model_mismatch`
  does not fold. Every nested class matches exactly (`sg13_hv_nmos` 5/5,
  `rhigh` 3/3, `cap_cmomi` 1/1), and flattening would not change the pmos
  gap. What supports the citation independently: all 135 schematic-side
  values match the committed 2026-11-16 fleet record at 1e-9 (so the
  schematic leg ran the real design netlist), and the extracted leg differs
  by 0.002–0.067 %, the shape a pure parasitic addition produces. This does
  not change item 7's grade (`met`), `t1_met_count` or the exit code. If a
  later klt release makes the flatten path usable, re-run `pex-row4` to
  confirm the `ldo_erramp_cmos5l` half only.

## Item 8 pin refresh (#55)

The item-8 `content_hash` had gone stale on `main`: `characterization-report.json` pins the root `README.md`'s sha256, which moved in the documentation-guide update (#72) after the pin was written, so the pinned grading build rendered item 8 `unmet / stale_evidence` and `sim/characterization/generate.py --check` failed. This PR also edits a second pinned source, `sim/ldo-cmos5l-pvt-sweep/README.md` (the `superseded_evidence_statement`; it gains the item-5 evidence section). The characterization artifact was therefore regenerated *after* the last edit to either file, and exactly two source pins changed, one line each in `characterization-report.{json,md}`:

- `target_table` `README.md`: `3d8f46e2…` → `29c85891…` (#72)
- `superseded_evidence_statement` `sim/ldo-cmos5l-pvt-sweep/README.md`: `073e2f4e…` → `56db1791…` (#55)

The envelope's `provenance.input.content_hash`, the manifest's item-8 `content_hash` and the cited `content_hash` in `sg13g2-ldo.t1-report.json` all moved from `sha256:5c1393fa…` to `sha256:3db06e10…` (the sha256 of the regenerated report). The tier report was regraded with the pinned build `0.5.0+gb15edf5e3a2e` (exit 3, item 8 `met`, `t1_met_count` 3). No measurement, row state or verdict content changed. Any later edit to a pinned source (see `characterization-report.json` → `sources`) needs the same regeneration in the same order: `generate.py`, then the manifest pin, then the tier report.

## Regenerating

Item 2's inventory first, once the edits to every inventoried file (including
`README.md` and `.github/workflows/ci.yml`) are final:

```bash
python3 signoff/evidence_inventory.py write    # item 2's inventory, envelope and manifest citation
python3 signoff/evidence_inventory.py check    # what CI runs (also audits items 1/9/10's inventories)
```

Then items 1, 9 and 10, with the **pinned** klt (see "The pinned grading build"
below — use the throwaway environment, never a host `klt` of another version).
Order matters: item 10's declared checks include
`signoff/evidence_inventory.py check`, so item 2 must already be current, and
every inventoried file (`ci.yml` included) must be final because the envelope
records each one's sha256.

```bash
# items 1 and 9 need a toolchain; item 10 needs none. See the table above.
#   item 1: xschem >= 3.4.7 and PDK_ROOT holding BOTH ihp-sg13g2 and
#           ihp-sg13cmos5l at IHP_SG13CMOS5L_COMMIT (an older or newer
#           cmos5l revision changes the exported netlist -- e.g. a revision
#           whose MOS symbols emit `mm_ok=1` makes every freshness check
#           fail, which is a PDK mismatch, not a stale netlist)
#   item 9: ngspice >= 46 plus `PDK=ihp-sg13cmos5l sim/tools/build-osdi.sh`
export PDK_ROOT=/path/to/pdk/parent
for n in 1:item1-design-sources 9:item9-testbenches 10:item10-repo-hygiene; do
  item="${n%%:*}"; slug="${n#*:}"
  klt signoff --attest "$item" \
    --inventory "signoff/evidence/${slug}.inventory.json" \
    -o "signoff/evidence/${slug}.envelope.json" > /dev/null
done
```

Exit `0` writes the envelope (only if its bytes changed). Exit `3` means a
declared check failed and **nothing is written** — read
`attestation.checks[]` in the `--format json` output, fix the real failure,
and never relax the check to make it pass. Then repoint each item's manifest
`content_hash` to what the envelope's `provenance.input` binds — at the
pinned `0.9.2` build the two forms differ (klayout-tools#4188): item 1 binds
its **whole input set** (sources, derived netlists and the inventory, via
`provenance.input.paths`), so its pin is the **combined digest** the grader
recomputes from those members; items 9 and 10 bind the **inventory alone**
(`provenance.input.path`/`content_hash`), so their pins are the inventory
sha256. Then re-verify:

```bash
for slug in item9-testbenches item10-repo-hygiene; do
  sha256sum "signoff/evidence/${slug}.inventory.json"   # -> evidence.<N>.content_hash
done
# item 1: the combined digest over its envelope's provenance.input.paths —
# members sorted bytewise by path, sha256 over "<hex>  <path>\n" lines
# (klayout-tools#3044). Easiest check: grade the manifest and read the
# reported `actual` (see below), or read it off the envelope the same way.
# then, per item, the gate CI runs:
klt signoff --attest 10 \
  --inventory signoff/evidence/item10-repo-hygiene.inventory.json \
  --check signoff/evidence/item10-repo-hygiene.envelope.json
```

Then item 8 (its envelope is an input to the manifest's `content_hash` pin;
regenerate it whenever the selected record, `README.md`'s target table, or
DR-0007 changes — see [`sim/characterization/README.md`](../sim/characterization/README.md)):

```bash
python3 sim/characterization/generate.py          # then update the item-8 content_hash in sg13g2-ldo.json
python3 sim/characterization/generate.py --check  # what CI runs
```

Item 5's own evidence is **not** regenerated here: its records are
append-only `klt sim` runs on the EDA batch fleet
(`python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py submit`, and the
row-2/row-5/row-7 drivers likewise; see those directories' READMEs). What CI
re-checks offline, and what you should run after touching the design
netlists, any row template or the manifest's `spec_rows` / item-5 citation,
is:

```bash
python3 sim/ldo-cmos5l-pvt-sweep/row2_envelope.py check
python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py check
python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py check
python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py check
```

It fails if the cited record's recorded inputs no longer match the tree — the
signal to mint a new record and re-pin item 5, never to edit the old one.

Then the tier report:

From the repo root, with the pinned grading build installed (below):

```bash
klt signoff --manifest signoff/sg13g2-ldo.json --format json \
  > signoff/sg13g2-ldo.t1-report.json
```

Exit `0` means every T1 item met (`tier: "T1"`). Exit `3` is a successful,
honest **non-T1** run — the committed record carries code 3's shape today
and that is correct, not a failure. Exit `1` (error envelope) or a drift
between the regenerated and committed file is the rot this directory exists
to catch: regenerate, re-read this README's disclosures, and commit both in
the same PR as whatever moved the evidence.

The citations pin a `content_hash` — the input artifact each cited check
actually ran against (DRC/ERC: the committed GDS; LVS: the committed
extracted netlist) — and the report catches rot on two independent axes:

- **manifest pin vs the envelope's own recorded input hash** — a citation
  whose envelope ran against a different revision than the pin renders
  `unmet` / `stale_evidence`, never a pass.
- **the grader independently re-hashes the input itself** (`input_verified`
  on every met citation, #2196): an artifact whose bytes changed since the
  cited run flips that field to `false`, the regenerated report then
  differs from the committed record, and the CI gate fails — a passing
  report against a since-changed GDS or netlist cannot silently grade
  green. That drift path was verified by a planted-artifact negative
  control during #44 (tamper the GDS → `input_verified: false` → report
  drift → gate failure).

## The pinned grading build

The report's `build` block names the exact `klt` that graded it. The
envelope-grading rules this report depends on — the `erc` evidence kind,
compound item 11 grading, and input-artifact verification (`input_verified`,
which re-hashes the cited input rather than trusting the envelope's say-so)
— shipped upstream **after** the v0.5.0 release, so the manifest is graded
with the released klayout-tools 0.9.2 (#210; it was the released 0.8.0,
#196, before — and a post-release git commit, `b82427b30c96`, before that),
the build whose version stamp the ERC envelope records:

```bash
uv venv /tmp/klt-signoff-venv
uv pip install --python /tmp/klt-signoff-venv/bin/python "klayout-tools==0.9.2"
```

This is the same PyPI install as CI (`KLAYOUT_TOOLS_VERSION` in `.github/workflows/ci.yml`; a release build stamps a bare `klt 0.9.2`, whereas a `pip install git+...@sha` build stamps a dev version and fails an `==0.9.2` pin, klayout-tools#2823).

**No pin bump for #60.** Items 1/2/9/10 cite artifact-anchored generic evidence, which klayout-tools#2843 (merge commit `3a75c3ae705b`) added. The existing pin `b82427b30c96` (`0.7.0+gb82427b30c96`) already descends from that merge, so the tool was not changed. Regrading under the same build changed exactly items 1, 2, 9 and 10 (`unmet` to `met`); items 3, 4, 8 and 11 stayed `met`, and the build block did not move. The root `README.md` status line (4 to 8 of 11) is a pinned item-8 source, so `generate.py` was re-run and the item-8 pin moved to `sha256:53b0a278…`. The item 3/4/11 envelopes were not regenerated.

**#199 conversion, re-produced at the current pin.** Converting items 1, 9 and 10 to `klt signoff --attest` uses a producer both pinned builds ship (klayout-tools#2844, whose `--attest` the pin's `signoff --help` lists). #199 landed while the pin was `0.8.0`; the #210 bump to `0.9.2` post-dates it, so the merge that brought the two together re-produced all three attest envelopes with the pinned `0.9.2` itself — statuses unchanged, still 8/11 met, still exit 3. That re-production updated each envelope's `provenance.klt_version` but initially left item 9's *declared* `pins.tools.klt` on the pre-bump `0.8.0` — one artifact asserting both "produced by 0.9.2" and "pinned toolchain 0.8.0", with the stale value shipping as a passing `pin` check (a `pin` check echoes its declared value, so its correctness is the author's to keep). The inventory now declares `0.9.2` and item 9's envelope was re-produced from it, so the whole evidence set carries one stamp.

**Pin bump (#196).** The grading build moved from the post-release commit `b82427b30c96` to the released `klayout-tools==0.8.0`, installed from PyPI in CI and in the throwaway-environment recipe above; the report's `build` block now carries the bare `0.8.0` stamp. The layout reports the citations point at were regenerated on the same build in the same PR (`layout/README.md`, #196), so the whole evidence set carries one stamp.

**Pin bump (#210).** The grading build moved to the released `klayout-tools==0.9.2` — the first release whose `klt erc` evaluates `erc.supply_short` through the substrate (klayout-tools#5334), discharging the 2026-11-11 operator ruling that had held the bump until the check ran instead of being disclosed `inapplicable`. The ERC report was regenerated with `--deck sg13cmos5l` (see `layout/README.md`, item 11) and every layout report the citations point at was regenerated on the same build in the same PR, so the evidence set again carries one stamp.

Bump the pin deliberately — in the same PR as the regenerated report —
when a `klt` release ships the item-11 grading rules; CI (the
`signoff-t1-report` job) fails on any drift between the pinned build's
output and the committed record, including that pin moving. **Pin bump (#59).** The pin moved from `b15edf5e3a2e` to `b82427b30c96` (`0.7.0+gb82427b30c96`) because the item-11 tie declaration needs `ties[].well_layer: null` + `well_boxes` (klayout-tools#2255) and `ties[].well_requires_boxes` (#2540), which the old build rejects at spec-parse. Regrading the unchanged manifest under the new build changed no item's status (items 3, 4, 8 stay met); only the build block, the grader's item text and `grading_ruleset_id` moved, plus item 11 flipping to met. The new build also rejects unrecognised spec keys (#2243), so the free-form `_comment` array the ERC spec used to carry is gone: its rationale now lives in `layout/sg13cmos5l-ldo_core_cmos5l/erc-supply-spec.md`. **The item 3/4 envelopes were deliberately NOT regenerated**: re-running `layout/run_flow.sh` under the new build changes the `klt extract` netlist dialect (`X... cap_cmomi`/`X... rhigh r=` cards instead of `XD_`/`R` cards), which the committed LVS reference no longer matches, so stages 2-7 of the flow are not reproducible with the pinned-new build until the reference writer is updated. The root `README.md` status line (3 -> 4 of 11) is a pinned item-8 source, so `sim/characterization/generate.py` was re-run and the item-8 pin moved to `sha256:0593923a…`. That is separate work; item 3/4 evidence keeps its original vintage and still grades `met` with `input_verified: true`.

The DRC and LVS
envelopes cited here were refreshed under the previous build (see
`layout/README.md`'s drift note) and carry populated input hashes; the ERC
envelope is from the current build.

## Where the fleet reads this

`klt signoff --fleet` (2AMLogic/2am#956) discovers each block's manifest by
this convention; `block: sg13g2-ldo` is the row identity in the fleet
roll-up. `klt signoff --manifest signoff/sg13g2-ldo.json` (text format)
gives the human rendering of the same grade.
