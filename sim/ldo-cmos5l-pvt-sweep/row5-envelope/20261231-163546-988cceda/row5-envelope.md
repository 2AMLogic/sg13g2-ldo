# Row-5 graded `klt sim` corner-matrix envelope `20261231-163546-988cceda`

DR-0007 row 5, **Line / load regulation < 5 mV/V; < 1 % over full load** -- an Open row of the target spec. The verdict below is `klt sim`'s own: all six graded measurements carry `limits` in `request.json`.

Line: 1000 * |Vout(3.63 V) - Vout(2.97 V)| / 0.66 at Iload 0, 25 and 50 mA, graded as a klt sim derived expr over analysis_steps.

Load: 100 * |Vout(0 mA) - Vout(50 mA)| / Vout(0 mA) at Vin 2.97, 3.30 and 3.63 V, graded as a klt sim derived expr over analysis_steps.

- Corners: 45/45 reported, every coordinate exactly once: True; all eight steps ok at every reported corner: True.
- Envelope `status`: **pass** (passed 45, failed 0, errored 0, inconclusive 0).
- Corner status counts: {'pass': 45}; error-severity diagnostics: 0.
- Graded measurements (`coverage.measurements_with_limits` = 6), all tagged `dr0007-row5-line-load-regulation`; all pass: True; all strictly below target: True.
- Worst line: 0.234926 mV/V (`line_i0_mvpv`, `ff` / 125 C / `res_wcs`) against 5 mV/V.
- Worst load: 0.0564066 % (`load_v3v63_pct`, `ff` / 125 C / `res_wcs`) against 1 %.
- Definitive matrix claim permitted: **True**.

## Solver convergence setting (not an error bound)

NOT an error bound. The request pins .options reltol=1e-09 abstol=1e-15; ngspice's stopping test compares each iterate with the previous one and bounds nothing about the distance to the exact operating point. No paired tight-tolerance record exists for row 5: observed solver sensitivity is not claimed.

## Remaining qualifications

- ideal 0.90 V reference: reference error is excluded
- discrete sampling only: three line loads (0, 25, 50 mA) and three load-regulation supplies (2.97, 3.30, 3.63 V), not a continuous-window claim
- the row's 'inside the accuracy window' coupling to row 2 is NOT demonstrated by this envelope
- schematic level, corner grid only, no Monte Carlo; core WITHOUT the #190 limiter

The row stays Open under DR-0007; ratification is `spec/` + `ratification/` work (#318), never a `signoff/` edit.

## Per-corner

| corner | status | line_i0_mvpv | line_i25m_mvpv | line_i50m_mvpv | load_v2v97_pct | load_v3v30_pct | load_v3v63_pct |
|---|---|---|---|---|---|---|---|
| `mos_ff__res_bcs__cap_typ/novdd/-40C` | pass | 0.168508 | 0.159324 | 0.161468 | 0.00749132 | 0.00746035 | 0.00774895 |
| `mos_ff__res_bcs__cap_typ/novdd/125C` | pass | 0.228324 | 0.18217 | 0.2143 | 0.0499648 | 0.0496773 | 0.0504747 |
| `mos_ff__res_bcs__cap_typ/novdd/27C` | pass | 0.180606 | 0.162798 | 0.166829 | 0.0102507 | 0.0102765 | 0.0107551 |
| `mos_ff__res_typ__cap_typ/novdd/-40C` | pass | 0.167652 | 0.159459 | 0.161863 | 0.00758596 | 0.00753485 | 0.00779773 |
| `mos_ff__res_typ__cap_typ/novdd/125C` | pass | 0.231803 | 0.182053 | 0.214685 | 0.0527892 | 0.052556 | 0.0534122 |
| `mos_ff__res_typ__cap_typ/novdd/27C` | pass | 0.179718 | 0.162816 | 0.167131 | 0.0103817 | 0.0103878 | 0.0108424 |
| `mos_ff__res_wcs__cap_typ/novdd/-40C` | pass | 0.166774 | 0.159638 | 0.162294 | 0.00766448 | 0.00759263 | 0.00782826 |
| `mos_ff__res_wcs__cap_typ/novdd/125C` | pass | 0.234926 | 0.181971 | 0.215108 | 0.0556851 | 0.0555003 | 0.0564066 |
| `mos_ff__res_wcs__cap_typ/novdd/27C` | pass | 0.178717 | 0.162873 | 0.167462 | 0.0104886 | 0.0104732 | 0.0109005 |
| `mos_fs__res_bcs__cap_typ/novdd/-40C` | pass | 0.166594 | 0.161178 | 0.164485 | 0.00780055 | 0.00768738 | 0.00787738 |
| `mos_fs__res_bcs__cap_typ/novdd/125C` | pass | 0.211254 | 0.178257 | 0.204343 | 0.0297118 | 0.0293632 | 0.0299629 |
| `mos_fs__res_bcs__cap_typ/novdd/27C` | pass | 0.176845 | 0.163896 | 0.167983 | 0.00953343 | 0.00948687 | 0.00985768 |
| `mos_fs__res_typ__cap_typ/novdd/-40C` | pass | 0.165906 | 0.161466 | 0.165025 | 0.00790151 | 0.00776841 | 0.00793331 |
| `mos_fs__res_typ__cap_typ/novdd/125C` | pass | 0.21136 | 0.178288 | 0.204773 | 0.0302726 | 0.029917 | 0.0305117 |
| `mos_fs__res_typ__cap_typ/novdd/27C` | pass | 0.176094 | 0.16406 | 0.168406 | 0.00966175 | 0.00959577 | 0.00994296 |
| `mos_fs__res_wcs__cap_typ/novdd/-40C` | pass | 0.165207 | 0.161793 | 0.1656 | 0.00798645 | 0.00783294 | 0.00797153 |
| `mos_fs__res_wcs__cap_typ/novdd/125C` | pass | 0.211235 | 0.178346 | 0.205231 | 0.0308302 | 0.0304647 | 0.031048 |
| `mos_fs__res_wcs__cap_typ/novdd/27C` | pass | 0.175249 | 0.164257 | 0.168856 | 0.00976667 | 0.00967984 | 0.0100004 |
| `mos_sf__res_bcs__cap_typ/novdd/-40C` | pass | 0.160501 | 0.152781 | 0.155215 | 0.00725066 | 0.00719457 | 0.00744403 |
| `mos_sf__res_bcs__cap_typ/novdd/125C` | pass | 0.209405 | 0.171333 | 0.201199 | 0.0395768 | 0.0392245 | 0.0398746 |
| `mos_sf__res_bcs__cap_typ/novdd/27C` | pass | 0.171661 | 0.155966 | 0.15976 | 0.00945887 | 0.00946283 | 0.00989456 |
| `mos_sf__res_typ__cap_typ/novdd/-40C` | pass | 0.159722 | 0.152963 | 0.155646 | 0.00734332 | 0.00726775 | 0.00749233 |
| `mos_sf__res_typ__cap_typ/novdd/125C` | pass | 0.211121 | 0.171277 | 0.201591 | 0.0411121 | 0.0407826 | 0.0414583 |
| `mos_sf__res_typ__cap_typ/novdd/27C` | pass | 0.170841 | 0.156036 | 0.160094 | 0.00958252 | 0.00956738 | 0.00997589 |
| `mos_sf__res_wcs__cap_typ/novdd/-40C` | pass | 0.158925 | 0.153187 | 0.156112 | 0.00742063 | 0.00732506 | 0.00752335 |
| `mos_sf__res_wcs__cap_typ/novdd/125C` | pass | 0.212644 | 0.171253 | 0.202016 | 0.0427253 | 0.0424158 | 0.0431115 |
| `mos_sf__res_wcs__cap_typ/novdd/27C` | pass | 0.169918 | 0.15614 | 0.160457 | 0.00968339 | 0.00964758 | 0.0100296 |
| `mos_ss__res_bcs__cap_typ/novdd/-40C` | pass | 0.159182 | 0.155102 | 0.158736 | 0.0075986 | 0.00746107 | 0.00761451 |
| `mos_ss__res_bcs__cap_typ/novdd/125C` | pass | 0.198119 | 0.169101 | 0.1928 | 0.0250227 | 0.0246811 | 0.0252159 |
| `mos_ss__res_bcs__cap_typ/novdd/27C` | pass | 0.168656 | 0.157663 | 0.161948 | 0.00913541 | 0.00905909 | 0.00938077 |
| `mos_ss__res_typ__cap_typ/novdd/-40C` | pass | 0.158562 | 0.15543 | 0.159309 | 0.00769805 | 0.00754107 | 0.00767025 |
| `mos_ss__res_typ__cap_typ/novdd/125C` | pass | 0.197947 | 0.169178 | 0.193242 | 0.0253996 | 0.025046 | 0.0255702 |
| `mos_ss__res_typ__cap_typ/novdd/27C` | pass | 0.167968 | 0.157869 | 0.162402 | 0.00925997 | 0.0091647 | 0.00946345 |
| `mos_ss__res_wcs__cap_typ/novdd/-40C` | pass | 0.157936 | 0.155794 | 0.159917 | 0.0077822 | 0.00760532 | 0.00770913 |
| `mos_ss__res_wcs__cap_typ/novdd/125C` | pass | 0.197517 | 0.169281 | 0.193708 | 0.0257541 | 0.0253848 | 0.0258918 |
| `mos_ss__res_wcs__cap_typ/novdd/27C` | pass | 0.167196 | 0.158105 | 0.162883 | 0.00936223 | 0.0092467 | 0.00951976 |
| `mos_tt__res_bcs__cap_typ/novdd/-40C` | pass | 0.163304 | 0.156736 | 0.159589 | 0.00750704 | 0.007423 | 0.00764281 |
| `mos_tt__res_bcs__cap_typ/novdd/125C` | pass | 0.209353 | 0.17431 | 0.202258 | 0.033842 | 0.0334837 | 0.0340994 |
| `mos_tt__res_bcs__cap_typ/novdd/27C` | pass | 0.173989 | 0.159671 | 0.163532 | 0.00942378 | 0.00940439 | 0.0098065 |
| `mos_tt__res_typ__cap_typ/novdd/-40C` | pass | 0.162572 | 0.156971 | 0.160073 | 0.00760362 | 0.00749992 | 0.00769477 |
| `mos_tt__res_typ__cap_typ/novdd/125C` | pass | 0.210034 | 0.174298 | 0.202668 | 0.0347274 | 0.0343729 | 0.0349947 |
| `mos_tt__res_typ__cap_typ/novdd/27C` | pass | 0.173203 | 0.159788 | 0.163909 | 0.00954909 | 0.0095105 | 0.00988921 |
| `mos_tt__res_wcs__cap_typ/novdd/-40C` | pass | 0.161825 | 0.157246 | 0.160592 | 0.00768453 | 0.00756069 | 0.00772926 |
| `mos_tt__res_wcs__cap_typ/novdd/125C` | pass | 0.210538 | 0.174316 | 0.203107 | 0.0356482 | 0.0352953 | 0.0359179 |
| `mos_tt__res_wcs__cap_typ/novdd/27C` | pass | 0.17232 | 0.159939 | 0.164314 | 0.00965136 | 0.00959207 | 0.00994426 |

## Provenance

- batch_job_ids: `["klt-sim-ca0f8b49c3c7617d6d6276077eed"]`
- git_sha: 988cceda
- invocation: python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py submit
- klt_sim_argv: klt sim request.json --backend batch --wait-for-capacity 600 -o /tmp/loom-st/7248fe33feafec72/row5-envelope-artifacts.4lkv4op8 --format json
- klt_sim_exit: 0
- measurement_definition: line and load regulation graded as klt sim derived expr measurements over analysis_steps, never computed by repo Python
- pdk: ihp-sg13cmos5l
- pdk_pin: sim/pdk-cmos5l.json
- pdk_pin_projection_sha256: 751c9b6a3b1911c662127288528be290e63bb2b85c38e1e43007033bb27d2f37
- pdk_root: /home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk
- probe: False
- record_id: 20261231-163546-988cceda
- solver_options: `{"abstol": 1e-15, "reltol": 1e-09}`
- spec_row: DR-0007 row 5 (line / load regulation) -- Open; this envelope does not ratify it
- substitutions: `{"design_netlist_include": "../../../../design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", "osdi_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/osdi", "pdk_models_dir": "/home/ubuntu/.cache/loom/session-scratch/0d8f39f2-4777-4378-a856-612ec2489bc8/scratch/pdk/ihp-sg13cmos5l/libs.tech/ngspice/models"}`

Input sha256:

- `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`: `1b04150c289506a0ba9061fc98cded57879731bf6a4fc6b38264a8900b45afb3`
- `design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice`: `907cbb96f2cbe6d7a2918ee0af56bec83f9ae366be45f42949acd5007e31b804`
- `sim/ldo-cmos5l-pvt-sweep/testbench/tb_row5_envelope_cmos5l.spice.tmpl`: `1aba8f6aab26c919efa3f72b589c98d88742ee49f27db620b4dabf9439d32ba0`
- `sim/tools/render_deck.py`: `1342231eb9d396774dfb3f838ec31f58a704b3f86e047d6f0188b61c8406a833`

Machine summary: `row5-envelope.json`; graded envelope: `report.json`; request: `request.json`, `tb.spice`, `corners.lib`.
