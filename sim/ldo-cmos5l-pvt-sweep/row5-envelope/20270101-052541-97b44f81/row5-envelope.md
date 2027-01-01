# Row-5 graded `klt sim` corner-matrix envelope `20270101-052541-97b44f81`

DR-0007 row 5, **Line / load regulation < 5 mV/V; < 1 % over full load** -- an Open row of the target spec. The verdict below is `klt sim`'s own: all six graded measurements carry `limits` in `request.json`.

Line: 1000 * |Vout(3.63 V) - Vout(2.97 V)| / 0.66 at Iload 0, 25 and 50 mA, graded as a klt sim derived expr over analysis_steps.

Load: 100 * |Vout(0 mA) - Vout(50 mA)| / Vout(0 mA) at Vin 2.97, 3.30 and 3.63 V, graded as a klt sim derived expr over analysis_steps.

- Corners: 45/45 reported, every coordinate exactly once: True; all eight steps ok at every reported corner: True.
- Envelope `status`: **fail** (passed 0, failed 45, errored 0, inconclusive 0).
- Corner status counts: {'fail': 45}; error-severity diagnostics: 0.
- Graded measurements (`coverage.measurements_with_limits` = 6), all tagged `dr0007-row5-line-load-regulation`; all pass: False; all strictly below target: False.
- Worst line: 54136.6 mV/V (`line_i50m_mvpv`, `ff` / -40 C / `res_wcs`) against 5 mV/V.
- Worst load: 1984.78 % (`load_v2v97_pct`, `ff` / -40 C / `res_wcs`) against 1 %.
- Definitive matrix claim permitted: **False**.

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
| `mos_ff__res_bcs__cap_typ/novdd/-40C` | fail | 0.168865 | 999.769 | 999.872 | 1984.57 | 1966.18 | 1947.8 |
| `mos_ff__res_bcs__cap_typ/novdd/125C` | fail | 0.234127 | 1003.59 | 2002.81 | 1350.86 | 1332.4 | 1277.34 |
| `mos_ff__res_bcs__cap_typ/novdd/27C` | fail | 0.181289 | 999.831 | 999.931 | 1817.74 | 1799.36 | 1780.97 |
| `mos_ff__res_typ__cap_typ/novdd/-40C` | fail | 0.168378 | 999.811 | 999.895 | 1984.69 | 1913.27 | 1947.91 |
| `mos_ff__res_typ__cap_typ/novdd/125C` | fail | 0.23895 | 1003.89 | 1004.14 | 1352.07 | 1295.8 | 1315.16 |
| `mos_ff__res_typ__cap_typ/novdd/27C` | fail | 0.180863 | 999.849 | 999.932 | 1817.86 | 1799.48 | 1781.09 |
| `mos_ff__res_wcs__cap_typ/novdd/-40C` | fail | 0.167842 | 999.842 | 54136.6 | 1984.78 | 1966.4 | 0.00799302 |
| `mos_ff__res_wcs__cap_typ/novdd/125C` | fail | 0.244628 | 1003.14 | 1003.34 | 1352.86 | 1334.43 | 1315.98 |
| `mos_ff__res_wcs__cap_typ/novdd/27C` | fail | 0.180347 | 999.866 | 999.937 | 1817.95 | 1799.57 | 1781.18 |
| `mos_fs__res_bcs__cap_typ/novdd/-40C` | fail | 0.166889 | 999.794 | 520.485 | 1717.69 | 1716.89 | 1698.51 |
| `mos_fs__res_bcs__cap_typ/novdd/125C` | fail | 0.213252 | 1003.02 | 1002.79 | 1251.15 | 1232.73 | 1214.31 |
| `mos_fs__res_bcs__cap_typ/novdd/27C` | fail | 0.177427 | 999.795 | 999.891 | 1593.52 | 1575.14 | 1556.76 |
| `mos_fs__res_typ__cap_typ/novdd/-40C` | fail | 0.166497 | 999.831 | 999.906 | 1735.36 | 1716.98 | 1698.6 |
| `mos_fs__res_typ__cap_typ/novdd/125C` | fail | 0.2141 | 1002.09 | 1001.95 | 1251.49 | 1233.08 | 1214.67 |
| `mos_fs__res_typ__cap_typ/novdd/27C` | fail | 0.177064 | 999.828 | 999.907 | 1593.6 | 1575.23 | 1556.85 |
| `mos_fs__res_wcs__cap_typ/novdd/-40C` | fail | 0.166068 | 999.859 | 999.921 | 1735.43 | 1717.05 | 1698.67 |
| `mos_fs__res_wcs__cap_typ/novdd/125C` | fail | 0.215145 | 1001.43 | 1001.36 | 1251.7 | 1233.31 | 1214.91 |
| `mos_fs__res_wcs__cap_typ/novdd/27C` | fail | 0.176623 | 999.854 | 999.921 | 1593.67 | 1575.29 | 1556.91 |
| `mos_sf__res_bcs__cap_typ/novdd/-40C` | fail | 0.160828 | 43228.6 | 999.876 | 1894.22 | 1875.84 | 1857.46 |
| `mos_sf__res_bcs__cap_typ/novdd/125C` | fail | 0.213192 | 999.272 | 999.597 | 1319.33 | 1300.95 | 1282.59 |
| `mos_sf__res_bcs__cap_typ/novdd/27C` | fail | 0.17229 | 999.8 | 999.901 | 1736.54 | 1718.16 | 1699.78 |
| `mos_sf__res_typ__cap_typ/novdd/-40C` | fail | 0.160385 | 999.818 | 999.899 | 1894.33 | 1875.95 | 1857.57 |
| `mos_sf__res_typ__cap_typ/novdd/125C` | fail | 0.216058 | 1001.74 | 1001.84 | 1319.99 | 1301.58 | 1283.17 |
| `mos_sf__res_typ__cap_typ/novdd/27C` | fail | 0.171894 | 999.829 | 999.913 | 1736.64 | 1718.27 | 1699.88 |
| `mos_sf__res_wcs__cap_typ/novdd/-40C` | fail | 0.159898 | 999.848 | 999.915 | 1894.42 | 1876.04 | 1857.65 |
| `mos_sf__res_wcs__cap_typ/novdd/125C` | fail | 0.219526 | 1001.76 | 1001.81 | 1320.44 | 1302.04 | 1283.62 |
| `mos_sf__res_wcs__cap_typ/novdd/27C` | fail | 0.171414 | 999.853 | 999.924 | 1736.72 | 1718.35 | 1699.96 |
| `mos_ss__res_bcs__cap_typ/novdd/-40C` | fail | 0.15945 | 999.801 | 999.889 | 1665.08 | 1646.71 | 1628.33 |
| `mos_ss__res_bcs__cap_typ/novdd/125C` | fail | 0.199669 | 1002.79 | 1002.52 | 1217.06 | 1198.64 | 1180.23 |
| `mos_ss__res_bcs__cap_typ/novdd/27C` | fail | 0.169192 | 999.8 | 999.893 | 1530.31 | 1511.94 | 1493.57 |
| `mos_ss__res_typ__cap_typ/novdd/-40C` | fail | 0.159097 | 999.837 | 999.909 | 1665.16 | 1646.79 | 1628.41 |
| `mos_ss__res_typ__cap_typ/novdd/125C` | fail | 0.200062 | 1002.1 | 28272.1 | 144.1 | 1198.89 | 1180.48 |
| `mos_ss__res_typ__cap_typ/novdd/27C` | fail | 0.16886 | 999.832 | 999.909 | 1530.39 | 1512.02 | 1493.64 |
| `mos_ss__res_wcs__cap_typ/novdd/-40C` | fail | 0.158711 | 999.864 | 999.924 | 1665.23 | 1646.86 | 1628.48 |
| `mos_ss__res_wcs__cap_typ/novdd/125C` | fail | 0.200475 | 1001.45 | 1001.33 | 1217.44 | 1199.05 | 1180.65 |
| `mos_ss__res_wcs__cap_typ/novdd/27C` | fail | 0.168455 | 999.858 | 999.922 | 1530.45 | 1512.08 | 1493.7 |
| `mos_tt__res_bcs__cap_typ/novdd/-40C` | fail | 0.163615 | 999.787 | 999.881 | 1811.4 | 1793.02 | 1774.64 |
| `mos_tt__res_bcs__cap_typ/novdd/125C` | fail | 0.212002 | 1002.12 | 1002.1 | 1285.52 | 1267.1 | 1248.69 |
| `mos_tt__res_bcs__cap_typ/novdd/27C` | fail | 0.174593 | 999.794 | 999.893 | 1662.04 | 1643.67 | 1625.29 |
| `mos_tt__res_typ__cap_typ/novdd/-40C` | fail | 0.163198 | 999.825 | 999.902 | 1811.5 | 1793.12 | 1774.74 |
| `mos_tt__res_typ__cap_typ/novdd/125C` | fail | 0.213636 | 1002.05 | 1002 | 1285.98 | 1267.57 | 1249.16 |
| `mos_tt__res_typ__cap_typ/novdd/27C` | fail | 0.174214 | 999.826 | 999.908 | 1662.13 | 1643.76 | 1625.38 |
| `mos_tt__res_wcs__cap_typ/novdd/-40C` | fail | 0.16274 | 999.854 | 999.918 | 1811.58 | 1793.2 | 1774.82 |
| `mos_tt__res_wcs__cap_typ/novdd/125C` | fail | 0.215694 | 1001.56 | 1001.53 | 1286.28 | 1267.88 | 1249.48 |
| `mos_tt__res_wcs__cap_typ/novdd/27C` | fail | 0.173753 | 999.852 | 999.921 | 1662.21 | 1643.83 | 1625.45 |

## Provenance

- batch_job_ids: `["klt-sim-8092fc0c3de2ee329a18614230aa"]`
- git_sha: 97b44f81
- invocation: python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py submit
- klt_sim_argv: klt sim request.json --backend batch --wait-for-capacity 600 -o /tmp/loom-st/f2d3e379efa9a282/row5-envelope-artifacts.57kf8vvz --format json
- klt_sim_exit: 3
- measurement_definition: line and load regulation graded as klt sim derived expr measurements over analysis_steps, never computed by repo Python
- pdk: ihp-sg13cmos5l
- pdk_pin: sim/pdk-cmos5l.json
- pdk_pin_projection_sha256: 751c9b6a3b1911c662127288528be290e63bb2b85c38e1e43007033bb27d2f37
- pdk_root: /home/ubuntu/share/pdk
- probe: False
- record_id: 20270101-052541-97b44f81
- solver_options: `{"abstol": 1e-15, "reltol": 1e-09}`
- spec_row: DR-0007 row 5 (line / load regulation) -- Open; this envelope does not ratify it
- substitutions: `{"design_netlist_include": "../../../../design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", "osdi_dir": "/home/ubuntu/share/pdk/ihp-sg13cmos5l/libs.tech/ngspice/osdi", "pdk_models_dir": "/home/ubuntu/share/pdk/ihp-sg13cmos5l/libs.tech/ngspice/models"}`

Input sha256:

- `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`: `ebeb87f64380b945a8d2d3f94abb59a6e4a574f968b853e42549b8533bbcbf7c`
- `design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice`: `907cbb96f2cbe6d7a2918ee0af56bec83f9ae366be45f42949acd5007e31b804`
- `sim/ldo-cmos5l-pvt-sweep/testbench/tb_row5_envelope_cmos5l.spice.tmpl`: `1aba8f6aab26c919efa3f72b589c98d88742ee49f27db620b4dabf9439d32ba0`
- `sim/tools/render_deck.py`: `1342231eb9d396774dfb3f838ec31f58a704b3f86e047d6f0188b61c8406a833`

Machine summary: `row5-envelope.json`; graded envelope: `report.json`; request: `request.json`, `tb.spice`, `corners.lib`.
