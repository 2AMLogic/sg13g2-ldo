# Row-7 graded `klt sim` corner-matrix envelope `20270101-052217-97b44f81`

DR-0007 row 7, **Iq (excluding load) < 30 uA at no load and at full load** -- an Open row of the target spec. The verdict below is `klt sim`'s own: all six graded measurements carry `limits` in `request.json`, so each corner's pass/fail and the matrix verdict (`status`) are computed by the tool, not by this repo.

Measurement definition: |i(VIN)| - Iload per (Vin, Iload) operating point; the same quantity the legacy evidence base recorded as iq_a (includes the 2 uA mirror-reference leg and the divider standing current, excludes the load). Graded over the full Input-row supply window at both load states -- six `analysis_steps[]` operating points per corner (Vin 2.97 / 3.30 / 3.63 V x Iload 0 / 50 mA), the graded figures derived `expr` measurements over each step's raw supply current.

- Corners: 45/45 reported, every coordinate exactly once: True; all six steps ok at every reported corner: True.
- Envelope `status`: **fail** (passed 0, failed 45, errored 0, inconclusive 0).
- Corner status counts: {'fail': 45}; error-severity diagnostics: 0.
- Graded measurements (`coverage.measurements_with_limits` = 6): 6 Iq figures, all tagged `dr0007-row7-iq`; all pass: False.

- Worst no-load Iq: 26.6868 uA (`iq_i0_v3v63_a`, `ss` / 125 C / `res_bcs`); margin to the 30 uA target: 3.3132 uA.
- Worst full-load Iq: 520.3427 uA (`iq_i50m_v3v63_a`, `fs` / 125 C / `res_bcs`); margin to the 30 uA target: -490.3427 uA.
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
| `mos_ff__res_bcs__cap_typ/novdd/-40C` | fail | 23.7528 | 298.7808 | 24.1665 | 338.4643 | 24.5924 | 378.1102 |
| `mos_ff__res_bcs__cap_typ/novdd/125C` | fail | 24.9507 | 415.3186 | 25.5074 | 464.9586 | 26.0848 | 514.0003 |
| `mos_ff__res_bcs__cap_typ/novdd/27C` | fail | 24.4489 | 342.5471 | 24.9211 | 387.5745 | 25.4087 | 432.4777 |
| `mos_ff__res_typ__cap_typ/novdd/-40C` | fail | 23.0783 | 249.7200 | 23.4202 | -11448.8026 | 23.7717 | 315.3651 |
| `mos_ff__res_typ__cap_typ/novdd/125C` | fail | 23.5910 | 354.8435 | 24.0384 | 399.8232 | 24.5024 | 441.2085 |
| `mos_ff__res_typ__cap_typ/novdd/27C` | fail | 23.6470 | 287.5488 | 24.0369 | 325.0333 | 24.4389 | 362.4564 |
| `mos_ff__res_wcs__cap_typ/novdd/-40C` | fail | 22.5747 | 212.3132 | 22.8628 | 239.9540 | 23.1589 | 23.1127 |
| `mos_ff__res_wcs__cap_typ/novdd/125C` | fail | 22.4225 | 305.7021 | 22.7857 | 343.4262 | 23.1624 | 380.8398 |
| `mos_ff__res_wcs__cap_typ/novdd/27C` | fail | 23.0477 | 245.1468 | 23.3761 | 276.8277 | 23.7143 | 308.4744 |
| `mos_fs__res_bcs__cap_typ/novdd/-40C` | fail | 23.6538 | -4360.7294 | 24.0573 | 344.9921 | 24.4743 | 384.5319 |
| `mos_fs__res_bcs__cap_typ/novdd/125C` | fail | 25.5381 | 420.1241 | 26.1000 | 470.9528 | 26.6841 | 520.3427 |
| `mos_fs__res_bcs__cap_typ/novdd/27C` | fail | 24.3424 | 349.3262 | 24.8027 | 394.2797 | 25.2797 | 439.1284 |
| `mos_fs__res_typ__cap_typ/novdd/-40C` | fail | 22.9972 | 255.3047 | 23.3309 | 288.0604 | 23.6752 | 320.7949 |
| `mos_fs__res_typ__cap_typ/novdd/125C` | fail | 24.4731 | 358.1555 | 24.9345 | 402.0848 | 25.4137 | 445.4906 |
| `mos_fs__res_typ__cap_typ/novdd/27C` | fail | 23.5619 | 293.2383 | 23.9422 | 330.6523 | 24.3357 | 368.0121 |
| `mos_fs__res_wcs__cap_typ/novdd/-40C` | fail | 22.5071 | 217.0810 | 22.7885 | 244.6650 | 23.0786 | 272.2354 |
| `mos_fs__res_wcs__cap_typ/novdd/125C` | fail | 23.6477 | 308.3013 | 24.0332 | 346.1515 | 24.4332 | 383.7687 |
| `mos_fs__res_wcs__cap_typ/novdd/27C` | fail | 22.9791 | 250.0069 | 23.2996 | 281.6295 | 23.6309 | 313.2207 |
| `mos_sf__res_bcs__cap_typ/novdd/-40C` | fail | 23.7195 | 299.6042 | 24.1299 | 339.0465 | 24.5529 | 378.4380 |
| `mos_sf__res_bcs__cap_typ/novdd/125C` | fail | 25.3075 | 402.9373 | 25.8698 | 446.7439 | 26.4534 | 484.3919 |
| `mos_sf__res_bcs__cap_typ/novdd/27C` | fail | 24.4138 | 341.7620 | 24.8821 | 386.2020 | 25.3662 | 430.4369 |
| `mos_sf__res_typ__cap_typ/novdd/-40C` | fail | 23.0511 | 250.6858 | 23.3903 | 283.3670 | 23.7395 | 316.0206 |
| `mos_sf__res_typ__cap_typ/novdd/125C` | fail | 24.0923 | 348.3933 | 24.5486 | 389.7206 | 25.0219 | 429.2937 |
| `mos_sf__res_typ__cap_typ/novdd/27C` | fail | 23.6193 | 287.5191 | 24.0060 | 324.6634 | 24.4053 | 361.7142 |
| `mos_sf__res_wcs__cap_typ/novdd/-40C` | fail | 22.5521 | 213.2985 | 22.8380 | 240.8373 | 23.1321 | 268.3596 |
| `mos_sf__res_wcs__cap_typ/novdd/125C` | fail | 23.0840 | 301.9269 | 23.4588 | 338.5756 | 23.8476 | 374.5961 |
| `mos_sf__res_wcs__cap_typ/novdd/27C` | fail | 23.0258 | 245.4775 | 23.3516 | 276.9427 | 23.6876 | 308.3588 |
| `mos_ss__res_bcs__cap_typ/novdd/-40C` | fail | 23.6212 | 305.3112 | 24.0212 | 344.5224 | 24.4351 | 383.6696 |
| `mos_ss__res_bcs__cap_typ/novdd/125C` | fail | 25.5477 | 409.8687 | 26.1059 | 456.7999 | 26.6868 | 500.3517 |
| `mos_ss__res_bcs__cap_typ/novdd/27C` | fail | 24.3066 | 347.6334 | 24.7626 | 391.8917 | 25.2360 | 435.9665 |
| `mos_ss__res_typ__cap_typ/novdd/-40C` | fail | 22.9705 | 255.5389 | 23.3013 | 288.0544 | 23.6431 | 320.5314 |
| `mos_ss__res_typ__cap_typ/novdd/125C` | fail | 24.5141 | 217.2396 | 24.9737 | 394.5290 | 25.4515 | 435.6179 |
| `mos_ss__res_typ__cap_typ/novdd/27C` | fail | 23.5328 | 292.4538 | 23.9097 | 329.4321 | 24.3003 | 366.3163 |
| `mos_ss__res_wcs__cap_typ/novdd/-40C` | fail | 22.4847 | 217.4767 | 22.7638 | 244.8947 | 23.0518 | 272.2877 |
| `mos_ss__res_wcs__cap_typ/novdd/125C` | fail | 23.7274 | 304.7348 | 24.1128 | 341.6145 | 24.5131 | 378.0577 |
| `mos_ss__res_wcs__cap_typ/novdd/27C` | fail | 22.9551 | 249.7144 | 23.2728 | 281.0450 | 23.6017 | 312.3211 |
| `mos_tt__res_bcs__cap_typ/novdd/-40C` | fail | 23.6865 | 302.7201 | 24.0935 | 342.2580 | 24.5135 | 381.7561 |
| `mos_tt__res_bcs__cap_typ/novdd/125C` | fail | 25.4765 | 412.9284 | 26.0402 | 461.3434 | 26.6256 | 506.9231 |
| `mos_tt__res_bcs__cap_typ/novdd/27C` | fail | 24.3781 | 345.8623 | 24.8425 | 390.6257 | 25.3231 | 435.2497 |
| `mos_tt__res_typ__cap_typ/novdd/-40C` | fail | 23.0241 | 253.1490 | 23.3605 | 285.8857 | 23.7073 | 318.5999 |
| `mos_tt__res_typ__cap_typ/novdd/125C` | fail | 24.3566 | 353.8720 | 24.8175 | 396.8417 | 25.2957 | 438.9088 |
| `mos_tt__res_typ__cap_typ/novdd/27C` | fail | 23.5908 | 290.5942 | 23.9743 | 327.9100 | 24.3708 | 365.1583 |
| `mos_tt__res_wcs__cap_typ/novdd/-40C` | fail | 22.5295 | 215.3077 | 22.8132 | 242.8814 | 23.1053 | 270.4412 |
| `mos_tt__res_wcs__cap_typ/novdd/125C` | fail | 23.4626 | 305.4238 | 23.8449 | 342.8113 | 24.2415 | 379.8340 |
| `mos_tt__res_wcs__cap_typ/novdd/27C` | fail | 23.0027 | 247.8991 | 23.3259 | 279.4657 | 23.6596 | 310.9951 |

## Provenance

- batch_job_ids: `["klt-sim-a32e8d023f027574af106c6c5a36"]`
- git_sha: 97b44f81
- invocation: python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py submit
- klt_sim_argv: klt sim request.json --backend batch --wait-for-capacity 600 -o /tmp/loom-st/f2d3e379efa9a282/row7-envelope-artifacts.550p80xf --format json
- klt_sim_exit: 3
- measurement_definition: Iq = |i(VIN)| - Iload per (Vin, Iload) operating point; graded as klt sim derived expr measurements over analysis_steps (klayout-tools #2482), never computed by repo Python
- pdk: ihp-sg13cmos5l
- pdk_pin: sim/pdk-cmos5l.json
- pdk_pin_projection_sha256: 751c9b6a3b1911c662127288528be290e63bb2b85c38e1e43007033bb27d2f37
- pdk_root: /home/ubuntu/share/pdk
- probe: False
- record_id: 20270101-052217-97b44f81
- solver_convergence_setting_a: 5.003100000000001e-11
- solver_options: `{"abstol": 1e-15, "reltol": 1e-09}`
- solver_profile: standard
- spec_row: DR-0007 row 7 (Iq excluding load < 30 uA at no load and at full load) -- Open; this envelope does not ratify it
- substitutions: `{"design_netlist_include": "../../../../design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", "osdi_dir": "/home/ubuntu/share/pdk/ihp-sg13cmos5l/libs.tech/ngspice/osdi", "pdk_models_dir": "/home/ubuntu/share/pdk/ihp-sg13cmos5l/libs.tech/ngspice/models"}`

Input sha256:

- `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`: `ebeb87f64380b945a8d2d3f94abb59a6e4a574f968b853e42549b8533bbcbf7c`
- `design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice`: `907cbb96f2cbe6d7a2918ee0af56bec83f9ae366be45f42949acd5007e31b804`
- `sim/ldo-cmos5l-pvt-sweep/testbench/tb_row7_envelope_cmos5l.spice.tmpl`: `d3d0a26c611e611ba6d94c413043c6fb34959a545dfe5ad855a55ec90244d651`
- `sim/tools/render_deck.py`: `1342231eb9d396774dfb3f838ec31f58a704b3f86e047d6f0188b61c8406a833`

Machine summary: `row7-envelope.json`; the graded envelope itself: `report.json`; the request that produced it: `request.json`, `tb.spice`, `corners.lib`.
