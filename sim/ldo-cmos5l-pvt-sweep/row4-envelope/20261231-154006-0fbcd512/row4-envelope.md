# Row-4 graded `klt sim` corner-matrix envelope `20261231-154006-0fbcd512`

DR-0007 row 4, **Dropout @ 50 mA < 300 mV worst corner** -- the one ratified
row of the target spec. The verdict below is `klt sim`'s own: both graded
measurements carry `limits` in `request.json`, so each corner's pass/fail and
the matrix verdict (`status`) are computed by the tool, not by this repo.

Measurement definition: the LEGACY row-4 quantity DR-0007 ratified --
the lowest Vin whose VOUT is still within 1 % of the fixed
1.800 V target, minus that target. DR-0012's own-regulated-output
reference is PROPOSED and is not expressible as a `klt sim` request (a `.meas`
`WHEN` threshold must be a literal); see `signoff/README.md`.

- Corners: 45/45 reported, every coordinate exactly once: True.
- Envelope `status`: **pass** (passed 45, failed 0, errored 0, inconclusive 0).
- Corner status counts: {'pass': 45}; error-severity diagnostics: 0.
- Graded measurements (`coverage.measurements_with_limits` = 2): vout_at_dropout_limit_v, vin_1pct_loss_v; all pass: True.
- Definitive worst-corner claim permitted: **True** (requires the whole 45-coordinate matrix reported, resolved, graded and clean).

- Worst corner: `ss` / 125 C / `res_wcs` (`mos_ss__res_wcs__cap_typ/novdd/125C`): dropout 273.44 mV (`vin_1pct_loss_v` 2.07344 V - 1.800 V), VOUT at the 2.100 V limit 1.79773 V.
- Margin to the 300 mV target: 26.56 mV = 26.56 mV / 50 mA = 0.531 ohm series resistance, before any parasitic extraction.
- Conservative read: the Vin axis is 5 mV, so the worst dropout's grid upper bound is 278.44 mV, still under 300 mV.

## Per-corner

| corner | status | dropout (mV) | `vin_1pct_loss_v` (V) | `vout_at_dropout_limit_v` (V) | `vout_nominal_v` (V) |
|---|---|---|---|---|---|
| `mos_ff__res_bcs__cap_typ/novdd/-40C` | pass | 136.35 | 1.93635 | 1.79988 | 1.80013 |
| `mos_ff__res_bcs__cap_typ/novdd/125C` | pass | 210.27 | 2.01027 | 1.79837 | 1.79964 |
| `mos_ff__res_bcs__cap_typ/novdd/27C` | pass | 162.76 | 1.96276 | 1.7998 | 1.80013 |
| `mos_ff__res_typ__cap_typ/novdd/-40C` | pass | 140.32 | 1.94032 | 1.79988 | 1.80012 |
| `mos_ff__res_typ__cap_typ/novdd/125C` | pass | 218.57 | 2.01857 | 1.79835 | 1.79964 |
| `mos_ff__res_typ__cap_typ/novdd/27C` | pass | 167.69 | 1.96769 | 1.79979 | 1.80013 |
| `mos_ff__res_wcs__cap_typ/novdd/-40C` | pass | 144.41 | 1.94441 | 1.79987 | 1.80012 |
| `mos_ff__res_wcs__cap_typ/novdd/125C` | pass | 226.66 | 2.02666 | 1.79833 | 1.79963 |
| `mos_ff__res_wcs__cap_typ/novdd/27C` | pass | 172.55 | 1.97255 | 1.79979 | 1.80012 |
| `mos_fs__res_bcs__cap_typ/novdd/-40C` | pass | 169.71 | 1.96971 | 1.79984 | 1.8001 |
| `mos_fs__res_bcs__cap_typ/novdd/125C` | pass | 244.53 | 2.04453 | 1.79856 | 1.79989 |
| `mos_fs__res_bcs__cap_typ/novdd/27C` | pass | 196.09 | 1.99609 | 1.79981 | 1.80013 |
| `mos_fs__res_typ__cap_typ/novdd/-40C` | pass | 174.36 | 1.97436 | 1.79983 | 1.8001 |
| `mos_fs__res_typ__cap_typ/novdd/125C` | pass | 251.61 | 2.05161 | 1.79851 | 1.79989 |
| `mos_fs__res_typ__cap_typ/novdd/27C` | pass | 200.78 | 2.00078 | 1.7998 | 1.80012 |
| `mos_fs__res_wcs__cap_typ/novdd/-40C` | pass | 179.35 | 1.97935 | 1.79982 | 1.80009 |
| `mos_fs__res_wcs__cap_typ/novdd/125C` | pass | 258.54 | 2.05854 | 1.79841 | 1.79989 |
| `mos_fs__res_wcs__cap_typ/novdd/27C` | pass | 205.59 | 2.00559 | 1.79979 | 1.80012 |
| `mos_sf__res_bcs__cap_typ/novdd/-40C` | pass | 145.96 | 1.94596 | 1.79986 | 1.8001 |
| `mos_sf__res_bcs__cap_typ/novdd/125C` | pass | 220.39 | 2.02039 | 1.7985 | 1.79974 |
| `mos_sf__res_bcs__cap_typ/novdd/27C` | pass | 172.30 | 1.9723 | 1.7998 | 1.80011 |
| `mos_sf__res_typ__cap_typ/novdd/-40C` | pass | 150.10 | 1.9501 | 1.79986 | 1.8001 |
| `mos_sf__res_typ__cap_typ/novdd/125C` | pass | 228.24 | 2.02824 | 1.79848 | 1.79973 |
| `mos_sf__res_typ__cap_typ/novdd/27C` | pass | 177.08 | 1.97708 | 1.7998 | 1.80011 |
| `mos_sf__res_wcs__cap_typ/novdd/-40C` | pass | 154.44 | 1.95444 | 1.79985 | 1.80009 |
| `mos_sf__res_wcs__cap_typ/novdd/125C` | pass | 235.89 | 2.03589 | 1.79845 | 1.79973 |
| `mos_sf__res_wcs__cap_typ/novdd/27C` | pass | 181.86 | 1.98186 | 1.79979 | 1.80011 |
| `mos_ss__res_bcs__cap_typ/novdd/-40C` | pass | 184.06 | 1.98406 | 1.79982 | 1.80008 |
| `mos_ss__res_bcs__cap_typ/novdd/125C` | pass | 260.15 | 2.06015 | 1.79845 | 1.79993 |
| `mos_ss__res_bcs__cap_typ/novdd/27C` | pass | 210.96 | 2.01096 | 1.79979 | 1.8001 |
| `mos_ss__res_typ__cap_typ/novdd/-40C` | pass | 189.00 | 1.989 | 1.79981 | 1.80007 |
| `mos_ss__res_typ__cap_typ/novdd/125C` | pass | 266.83 | 2.06683 | 1.79823 | 1.79993 |
| `mos_ss__res_typ__cap_typ/novdd/27C` | pass | 215.70 | 2.0157 | 1.79978 | 1.8001 |
| `mos_ss__res_wcs__cap_typ/novdd/-40C` | pass | 194.33 | 1.99433 | 1.7998 | 1.80007 |
| `mos_ss__res_wcs__cap_typ/novdd/125C` | pass | 273.44 | 2.07344 | 1.79773 | 1.79993 |
| `mos_ss__res_wcs__cap_typ/novdd/27C` | pass | 220.64 | 2.02064 | 1.79977 | 1.8001 |
| `mos_tt__res_bcs__cap_typ/novdd/-40C` | pass | 157.30 | 1.9573 | 1.79985 | 1.8001 |
| `mos_tt__res_bcs__cap_typ/novdd/125C` | pass | 231.86 | 2.03186 | 1.79856 | 1.79982 |
| `mos_tt__res_bcs__cap_typ/novdd/27C` | pass | 183.57 | 1.98357 | 1.79981 | 1.80012 |
| `mos_tt__res_typ__cap_typ/novdd/-40C` | pass | 161.68 | 1.96168 | 1.79984 | 1.8001 |
| `mos_tt__res_typ__cap_typ/novdd/125C` | pass | 239.25 | 2.03925 | 1.79853 | 1.79982 |
| `mos_tt__res_typ__cap_typ/novdd/27C` | pass | 188.27 | 1.98827 | 1.7998 | 1.80012 |
| `mos_tt__res_wcs__cap_typ/novdd/-40C` | pass | 166.32 | 1.96632 | 1.79984 | 1.80009 |
| `mos_tt__res_wcs__cap_typ/novdd/125C` | pass | 246.56 | 2.04656 | 1.79849 | 1.79981 |
| `mos_tt__res_wcs__cap_typ/novdd/27C` | pass | 193.03 | 1.99303 | 1.79979 | 1.80011 |

## Provenance

- batch_job_ids: `["klt-sim-998734b2ffc194e641ca4f320598"]`
- git_sha: 0fbcd512
- invocation: python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py submit
- klt_sim_argv: klt sim request.json --backend batch --wait-for-capacity 600 -o /tmp/loom-st/7248fe33feafec72/row4-envelope-artifacts.bmpwm3t3 --format json
- klt_sim_exit: 0
- measurement_definition: legacy dropout_v_50ma (1 % loss vs the fixed 1.800 V target); DR-0012's own-V_reg reference is PROPOSED and not expressible as a klt sim request
- pdk: ihp-sg13cmos5l
- pdk_pin: sim/pdk-cmos5l.json
- pdk_pin_projection_sha256: 751c9b6a3b1911c662127288528be290e63bb2b85c38e1e43007033bb27d2f37
- pdk_root: /home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk
- probe: False
- ratified_row: DR-0007 row 4 (Dropout @ 50 mA < 300 mV worst corner)
- record_id: 20261231-154006-0fbcd512
- substitutions: `{"design_netlist_include": "../../../../design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", "osdi_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/osdi", "pdk_models_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/models"}`

Input sha256:

- `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`: `1b04150c289506a0ba9061fc98cded57879731bf6a4fc6b38264a8900b45afb3`
- `design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice`: `907cbb96f2cbe6d7a2918ee0af56bec83f9ae366be45f42949acd5007e31b804`
- `sim/ldo-cmos5l-pvt-sweep/testbench/tb_row4_envelope_cmos5l.spice.tmpl`: `e354514b13c448553d85f813637a5f27ca1136f5a5c27846723ab3dac0740cad`
- `sim/tools/render_deck.py`: `1342231eb9d396774dfb3f838ec31f58a704b3f86e047d6f0188b61c8406a833`

Machine summary: `row4-envelope.json`; the graded envelope itself: `report.json`; the request that produced it: `request.json`, `tb.spice`, `corners.lib`.
