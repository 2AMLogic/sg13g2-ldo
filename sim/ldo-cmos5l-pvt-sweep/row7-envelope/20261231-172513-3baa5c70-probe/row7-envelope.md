# Row-7 graded `klt sim` corner-matrix envelope `20261231-172513-3baa5c70-probe`

DR-0007 row 7, **Iq (excluding load) < 30 uA at no load and at full load** -- an Open row of the target spec. The verdict below is `klt sim`'s own: all six graded measurements carry `limits` in `request.json`, so each corner's pass/fail and the matrix verdict (`status`) are computed by the tool, not by this repo.

Measurement definition: |i(VIN)| - Iload per (Vin, Iload) operating point; the same quantity the legacy evidence base recorded as iq_a (includes the 2 uA mirror-reference leg and the divider standing current, excludes the load). Graded over the full Input-row supply window at both load states -- six `analysis_steps[]` operating points per corner (Vin 2.97 / 3.30 / 3.63 V x Iload 0 / 50 mA), the graded figures derived `expr` measurements over each step's raw supply current.

> **PROBE RECORD.** A capacity / toolchain probe over 2 coordinates, never cited as row evidence.

- Corners: 2/2 reported, every coordinate exactly once: True; all six steps ok at every reported corner: True.
- Envelope `status`: **pass** (passed 2, failed 0, errored 0, inconclusive 0).
- Corner status counts: {'pass': 2}; error-severity diagnostics: 0.
- Graded measurements (`coverage.measurements_with_limits` = 6): 6 Iq figures, all tagged `dr0007-row7-iq`; all pass: True.

- Worst no-load Iq: 23.5024 uA (`iq_i0_v3v63_a`, `ss` / 125 C / `res_typ`); margin to the 30 uA target: 6.4976 uA.
- Worst full-load Iq: 25.1400 uA (`iq_i50m_v2v97_a`, `ss` / 125 C / `res_typ`); margin to the 30 uA target: 4.8600 uA.
- Definitive matrix claim permitted: **False** (requires the whole 45-coordinate matrix reported, every step ok, resolved, graded and clean).

## Solver convergence setting (not an error bound)

NOT an error bound. The request pins .options reltol/abstol of the 'standard' profile; ngspice's stopping test compares each iterate with the previous one and bounds nothing about the distance to the exact operating point. For the standard profile (reltol=1e-9 abstol=1e-15) the threshold at the largest current is ~5e-11 A (0.0002 % of the 30 uA limit). Full-load Iq is graded as a derived expr inside ngspice (klt sim analysis_steps, klayout-tools #2482), never as an offline subtraction. The observed change under tighter tolerances is a separate, measured quantity: see the paired record's row7-pair.json. The step supply currents are reported ungraded per corner in `report.json`, so every graded difference can be re-derived by hand.

## Exclusions this evidence must be read with

- ideal 0.90 V reference: no on-chip reference-generator current is included
- ideal 2 uA IBIAS sink: no on-chip bias-generator current is included (the sunk 2 uA itself flows through the core and IS included)
- evidence is for the core WITHOUT the #190 current limiter
- schematic level, corner grid only, no Monte Carlo (DR-0007 classifies the row deterministic)

The row stays Open under DR-0007; ratification is `spec/` + `ratification/` work (#318), never a `signoff/` edit. This envelope exists so a ratified row has a tagged, limited, tool-graded matrix to cite.

## Per-corner

| corner | status | iq_i0_v2v97_a (uA) | iq_i50m_v2v97_a (uA) | iq_i0_v3v30_a (uA) | iq_i50m_v3v30_a (uA) | iq_i0_v3v63_a (uA) | iq_i50m_v3v63_a (uA) |
|---|---|---|---|---|---|---|---|
| `mos_ss__res_typ__cap_typ/novdd/125C` | pass | 23.4923 | 25.1400 | 23.4979 | 25.0885 | 23.5024 | 25.0613 |
| `mos_tt__res_typ__cap_typ/novdd/27C` | pass | 22.8326 | 23.0110 | 22.8404 | 23.0152 | 22.8471 | 23.0197 |

## Provenance

- batch_job_ids: `["klt-sim-fa24fab8ca707c13790120bdbf8b"]`
- git_sha: 3baa5c70
- invocation: python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py submit --probe
- klt_sim_argv: klt sim request.json --backend batch --wait-for-capacity 600 -o /tmp/loom-st/7248fe33feafec72/row7-envelope-artifacts.8rykhtsz --format json
- klt_sim_exit: 0
- measurement_definition: Iq = |i(VIN)| - Iload per (Vin, Iload) operating point; graded as klt sim derived expr measurements over analysis_steps (klayout-tools #2482), never computed by repo Python
- pdk: ihp-sg13cmos5l
- pdk_pin: sim/pdk-cmos5l.json
- pdk_pin_projection_sha256: 751c9b6a3b1911c662127288528be290e63bb2b85c38e1e43007033bb27d2f37
- pdk_root: /home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk
- probe: True
- record_id: 20261231-172513-3baa5c70-probe
- solver_convergence_setting_a: 5.003100000000001e-11
- solver_options: `{"abstol": 1e-15, "reltol": 1e-09}`
- solver_profile: standard
- spec_row: DR-0007 row 7 (Iq excluding load < 30 uA at no load and at full load) -- Open; this envelope does not ratify it
- substitutions: `{"design_netlist_include": "../../../../design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", "osdi_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/osdi", "pdk_models_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/models"}`

Input sha256:

- `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`: `1b04150c289506a0ba9061fc98cded57879731bf6a4fc6b38264a8900b45afb3`
- `design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice`: `907cbb96f2cbe6d7a2918ee0af56bec83f9ae366be45f42949acd5007e31b804`
- `sim/ldo-cmos5l-pvt-sweep/testbench/tb_row7_envelope_cmos5l.spice.tmpl`: `d3d0a26c611e611ba6d94c413043c6fb34959a545dfe5ad855a55ec90244d651`
- `sim/tools/render_deck.py`: `1342231eb9d396774dfb3f838ec31f58a704b3f86e047d6f0188b61c8406a833`

Machine summary: `row7-envelope.json`; the graded envelope itself: `report.json`; the request that produced it: `request.json`, `tb.spice`, `corners.lib`.
