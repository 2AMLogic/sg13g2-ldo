# Row-7 graded `klt sim` corner-matrix envelope `20261231-164806-988cceda`

DR-0007 row 7, **Iq (excluding load) < 30 uA at no load and at full load** -- an Open row of the target spec. The verdict below is `klt sim`'s own: all six graded measurements carry `limits` in `request.json`, so each corner's pass/fail and the matrix verdict (`status`) are computed by the tool, not by this repo.

Measurement definition: |i(VIN)| - Iload per (Vin, Iload) operating point; the same quantity the legacy evidence base recorded as iq_a (includes the 2 uA mirror-reference leg and the divider standing current, excludes the load). Graded over the full Input-row supply window at both load states -- six `analysis_steps[]` operating points per corner (Vin 2.97 / 3.30 / 3.63 V x Iload 0 / 50 mA), the graded figures derived `expr` measurements over each step's raw supply current.

- Corners: 45/45 reported, every coordinate exactly once: True; all six steps ok at every reported corner: True.
- Envelope `status`: **pass** (passed 45, failed 0, errored 0, inconclusive 0).
- Corner status counts: {'pass': 45}; error-severity diagnostics: 0.
- Graded measurements (`coverage.measurements_with_limits` = 6): 6 Iq figures, all tagged `dr0007-row7-iq`; all pass: True.

- Worst no-load Iq: 24.7284 uA (`iq_i0_v3v63_a`, `ss` / 125 C / `res_bcs`); margin to the 30 uA target: 5.2716 uA.
- Worst full-load Iq: 28.6986 uA (`iq_i50m_v2v97_a`, `ff` / 125 C / `res_bcs`); margin to the 30 uA target: 1.3014 uA.
- Definitive matrix claim permitted: **True** (requires the whole 45-coordinate matrix reported, every step ok, resolved, graded and clean).

## Solver convergence setting (not an error bound)

NOT an error bound. The request pins .options reltol/abstol of the 'tight-1e-10' profile; ngspice's stopping test compares each iterate with the previous one and bounds nothing about the distance to the exact operating point. For the standard profile (reltol=1e-9 abstol=1e-15) the threshold at the largest current is ~5e-11 A (0.0002 % of the 30 uA limit). Full-load Iq is graded as a derived expr inside ngspice (klt sim analysis_steps, klayout-tools #2482), never as an offline subtraction. The observed change under tighter tolerances is a separate, measured quantity: see the paired record's row7-pair.json. The step supply currents are reported ungraded per corner in `report.json`, so every graded difference can be re-derived by hand.

## Exclusions this evidence must be read with

- ideal 0.90 V reference: no on-chip reference-generator current is included
- ideal 2 uA IBIAS sink: no on-chip bias-generator current is included (the sunk 2 uA itself flows through the core and IS included)
- evidence is for the core WITHOUT the #190 current limiter
- schematic level, corner grid only, no Monte Carlo (DR-0007 classifies the row deterministic)

The row stays Open under DR-0007; ratification is `spec/` + `ratification/` work (#318), never a `signoff/` edit. This envelope exists so a ratified row has a tagged, limited, tool-graded matrix to cite.

## Per-corner

| corner | status | iq_i0_v2v97_a (uA) | iq_i50m_v2v97_a (uA) | iq_i0_v3v30_a (uA) | iq_i50m_v3v30_a (uA) | iq_i0_v3v63_a (uA) | iq_i50m_v3v63_a (uA) |
|---|---|---|---|---|---|---|---|
| `mos_ff__res_bcs__cap_typ/novdd/-40C` | pass | 23.2632 | 23.3419 | 23.2715 | 23.3498 | 23.2786 | 23.3568 |
| `mos_ff__res_bcs__cap_typ/novdd/125C` | pass | 24.1877 | 28.6986 | 24.1781 | 28.5953 | 24.1675 | 28.5351 |
| `mos_ff__res_bcs__cap_typ/novdd/27C` | pass | 23.7869 | 24.0857 | 23.7945 | 24.0861 | 23.8010 | 24.0880 |
| `mos_ff__res_typ__cap_typ/novdd/-40C` | pass | 22.4399 | 22.5200 | 22.4481 | 22.5279 | 22.4552 | 22.5348 |
| `mos_ff__res_typ__cap_typ/novdd/125C` | pass | 22.7259 | 27.4954 | 22.7097 | 27.3921 | 22.6926 | 27.3318 |
| `mos_ff__res_typ__cap_typ/novdd/27C` | pass | 22.8274 | 23.1294 | 22.8350 | 23.1297 | 22.8415 | 23.1316 |
| `mos_ff__res_wcs__cap_typ/novdd/-40C` | pass | 21.9456 | 22.0267 | 21.9537 | 22.0346 | 21.9608 | 22.0415 |
| `mos_ff__res_wcs__cap_typ/novdd/125C` | pass | 21.7406 | 26.7733 | 21.7184 | 26.6700 | 21.6951 | 26.6097 |
| `mos_ff__res_wcs__cap_typ/novdd/27C` | pass | 22.2509 | 22.5554 | 22.2584 | 22.5557 | 22.2649 | 22.5576 |
| `mos_fs__res_bcs__cap_typ/novdd/-40C` | pass | 23.2635 | 23.3301 | 23.2720 | 23.3386 | 23.2793 | 23.3458 |
| `mos_fs__res_bcs__cap_typ/novdd/125C` | pass | 24.6802 | 26.7495 | 24.6852 | 26.6877 | 24.6892 | 26.6540 |
| `mos_fs__res_bcs__cap_typ/novdd/27C` | pass | 23.7925 | 23.9355 | 23.8004 | 23.9408 | 23.8072 | 23.9461 |
| `mos_fs__res_typ__cap_typ/novdd/-40C` | pass | 22.4404 | 22.5082 | 22.4489 | 22.5166 | 22.4562 | 22.5239 |
| `mos_fs__res_typ__cap_typ/novdd/125C` | pass | 23.4384 | 25.5463 | 23.4423 | 25.4844 | 23.4451 | 25.4506 |
| `mos_fs__res_typ__cap_typ/novdd/27C` | pass | 22.8341 | 22.9791 | 22.8420 | 22.9845 | 22.8487 | 22.9897 |
| `mos_fs__res_wcs__cap_typ/novdd/-40C` | pass | 21.9462 | 22.0149 | 21.9547 | 22.0233 | 21.9620 | 22.0305 |
| `mos_fs__res_wcs__cap_typ/novdd/125C` | pass | 22.6750 | 24.8241 | 22.6776 | 24.7623 | 22.6792 | 24.7285 |
| `mos_fs__res_wcs__cap_typ/novdd/27C` | pass | 22.2585 | 22.4052 | 22.2664 | 22.4105 | 22.2731 | 22.4157 |
| `mos_sf__res_bcs__cap_typ/novdd/-40C` | pass | 23.2635 | 23.3367 | 23.2718 | 23.3449 | 23.2790 | 23.3519 |
| `mos_sf__res_bcs__cap_typ/novdd/125C` | pass | 24.4665 | 27.9030 | 24.4648 | 27.8153 | 24.4622 | 27.7651 |
| `mos_sf__res_bcs__cap_typ/novdd/27C` | pass | 23.7894 | 24.0151 | 23.7971 | 24.0177 | 23.8038 | 24.0212 |
| `mos_sf__res_typ__cap_typ/novdd/-40C` | pass | 22.4403 | 22.5148 | 22.4486 | 22.5229 | 22.4557 | 22.5300 |
| `mos_sf__res_typ__cap_typ/novdd/125C` | pass | 23.1224 | 26.6998 | 23.1167 | 26.6121 | 23.1099 | 26.5619 |
| `mos_sf__res_typ__cap_typ/novdd/27C` | pass | 22.8305 | 23.0588 | 22.8381 | 23.0614 | 22.8447 | 23.0648 |
| `mos_sf__res_wcs__cap_typ/novdd/-40C` | pass | 21.9460 | 22.0215 | 21.9543 | 22.0296 | 21.9614 | 22.0366 |
| `mos_sf__res_wcs__cap_typ/novdd/125C` | pass | 22.2499 | 25.9777 | 22.2400 | 25.8900 | 22.2292 | 25.8397 |
| `mos_sf__res_wcs__cap_typ/novdd/27C` | pass | 22.2544 | 22.4848 | 22.2620 | 22.4874 | 22.2686 | 22.4908 |
| `mos_ss__res_bcs__cap_typ/novdd/-40C` | pass | 23.2632 | 23.3276 | 23.2718 | 23.3362 | 23.2792 | 23.3435 |
| `mos_ss__res_bcs__cap_typ/novdd/125C` | pass | 24.7172 | 26.3432 | 24.7234 | 26.2918 | 24.7284 | 26.2646 |
| `mos_ss__res_bcs__cap_typ/novdd/27C` | pass | 23.7932 | 23.9134 | 23.8013 | 23.9196 | 23.8082 | 23.9254 |
| `mos_ss__res_typ__cap_typ/novdd/-40C` | pass | 22.4402 | 22.5057 | 22.4488 | 22.5143 | 22.4562 | 22.5216 |
| `mos_ss__res_typ__cap_typ/novdd/125C` | pass | 23.4923 | 25.1400 | 23.4979 | 25.0885 | 23.5024 | 25.0613 |
| `mos_ss__res_typ__cap_typ/novdd/27C` | pass | 22.8350 | 22.9571 | 22.8431 | 22.9632 | 22.8499 | 22.9690 |
| `mos_ss__res_wcs__cap_typ/novdd/-40C` | pass | 21.9460 | 22.0125 | 21.9547 | 22.0210 | 21.9620 | 22.0283 |
| `mos_ss__res_wcs__cap_typ/novdd/125C` | pass | 22.7478 | 24.4178 | 22.7527 | 24.3664 | 22.7566 | 24.3391 |
| `mos_ss__res_wcs__cap_typ/novdd/27C` | pass | 22.2596 | 22.3831 | 22.2676 | 22.3893 | 22.2744 | 22.3950 |
| `mos_tt__res_bcs__cap_typ/novdd/-40C` | pass | 23.2636 | 23.3330 | 23.2720 | 23.3413 | 23.2793 | 23.3485 |
| `mos_tt__res_bcs__cap_typ/novdd/125C` | pass | 24.6094 | 27.2585 | 24.6122 | 27.1846 | 24.6140 | 27.1432 |
| `mos_tt__res_bcs__cap_typ/novdd/27C` | pass | 23.7912 | 23.9674 | 23.7991 | 23.9716 | 23.8058 | 23.9761 |
| `mos_tt__res_typ__cap_typ/novdd/-40C` | pass | 22.4404 | 22.5111 | 22.4489 | 22.5194 | 22.4561 | 22.5265 |
| `mos_tt__res_typ__cap_typ/novdd/125C` | pass | 23.3334 | 26.0553 | 23.3339 | 25.9814 | 23.3335 | 25.9400 |
| `mos_tt__res_typ__cap_typ/novdd/27C` | pass | 22.8326 | 23.0110 | 22.8404 | 23.0152 | 22.8471 | 23.0197 |
| `mos_tt__res_wcs__cap_typ/novdd/-40C` | pass | 21.9462 | 22.0178 | 21.9546 | 22.0261 | 21.9618 | 22.0332 |
| `mos_tt__res_wcs__cap_typ/novdd/125C` | pass | 22.5321 | 25.3332 | 22.5303 | 25.2592 | 22.5275 | 25.2178 |
| `mos_tt__res_wcs__cap_typ/novdd/27C` | pass | 22.2568 | 22.4371 | 22.2646 | 22.4413 | 22.2712 | 22.4457 |

## Provenance

- batch_job_ids: `["klt-sim-8defd27f9d2f6bdaa88ce483a435"]`
- git_sha: 988cceda
- invocation: python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py submit --profile tight-1e-10 --pair-of 20261231-163546-988cceda
- klt_sim_argv: klt sim request.json --backend batch --wait-for-capacity 600 -o /tmp/loom-st/7248fe33feafec72/row7-envelope-artifacts.2f440l7u --format json
- klt_sim_exit: 0
- measurement_definition: Iq = |i(VIN)| - Iload per (Vin, Iload) operating point; graded as klt sim derived expr measurements over analysis_steps (klayout-tools #2482), never computed by repo Python
- pair_of: 20261231-163546-988cceda
- pdk: ihp-sg13cmos5l
- pdk_pin: sim/pdk-cmos5l.json
- pdk_pin_projection_sha256: 751c9b6a3b1911c662127288528be290e63bb2b85c38e1e43007033bb27d2f37
- pdk_root: /home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk
- probe: False
- record_id: 20261231-164806-988cceda
- solver_convergence_setting_a: 5.003100000000001e-11
- solver_options: `{"abstol": 1e-15, "reltol": 1e-10}`
- solver_profile: tight-1e-10
- spec_row: DR-0007 row 7 (Iq excluding load < 30 uA at no load and at full load) -- Open; this envelope does not ratify it
- substitutions: `{"design_netlist_include": "../../../../design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", "osdi_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/osdi", "pdk_models_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/models"}`

Input sha256:

- `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`: `1b04150c289506a0ba9061fc98cded57879731bf6a4fc6b38264a8900b45afb3`
- `design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice`: `907cbb96f2cbe6d7a2918ee0af56bec83f9ae366be45f42949acd5007e31b804`
- `sim/ldo-cmos5l-pvt-sweep/testbench/tb_row7_envelope_cmos5l.spice.tmpl`: `d3d0a26c611e611ba6d94c413043c6fb34959a545dfe5ad855a55ec90244d651`
- `sim/tools/render_deck.py`: `1342231eb9d396774dfb3f838ec31f58a704b3f86e047d6f0188b61c8406a833`

Machine summary: `row7-envelope.json`; the graded envelope itself: `report.json`; the request that produced it: `request.json`, `tb.spice`, `corners.lib`.
