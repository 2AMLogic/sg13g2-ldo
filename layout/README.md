# layout/ — GDS, DRC and LVS

Physical verification for this repo. Today it holds **one real layout**: the
full 22-device SG13CMOS5L LDO core (the pass-gate clamp
`XRg`/`XMc1`..`XMc3` of #529 / DR-0022 included) (six ports: `VIN VOUT VSS VREF IBIAS EN`, including the
`XMen`/`XMbdis` enable devices added by #67 and drawn by #68, and the error amplifier's
`XMinvp`/`XMinvn`/`XMpd` G1 disable pull-down added and drawn by #89), `sg13cmos5l_ldo_core_cmos5l`, drawn from
`design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`, DRC-clean against both the
curated `klt` deck and the PDK's own deck, and LVS-matching against a reference
netlist mechanically derived from the schematic export.

```bash
layout/run_flow.sh            # regenerate, verify, refresh the committed reports
layout/run_flow.sh --check    # verify the committed artifacts reproduce, byte for byte
```

A full run takes about 15 seconds and prints one block per stage:

```
=== 1. generate            12399 shapes, 212.98 x 281.18 um
=== 2. DRC -- klt's curated sg13cmos5l deck      clean, 0 violations
=== 3. DRC -- the PDK's own ihp-sg13cmos5l deck  222 rules, 0 violations
=== 4. DRC negative control                      both decks flag a planted defect
=== 5. extract                                   pfet 134, nfet 5, rhigh 4, cap_cmomi 1
=== 5b. HV-flavour control                       130 bind sg13_hv_*, 130 bind sg13_lv_* without ThickGateOx
=== 6. LVS                                       match
=== 7. LVS negative controls                     8 mutations, 8 mismatches
```

Exit status is 0 only if every stage passed, including every control.

## What is here

```
layout/
  common_sg13cmos5l.py                      CMOS5L drawing primitives (layer table,
                                            MOS row, well/substrate ties, meandered
                                            rhigh, cap_cmomi, routing helpers)
  lvs_reference.py                          schematic export -> LVS reference netlist
  run_flow.sh                               the one command (see "The seven stages"; stage 8 is the ERC supply check)
  sg13cmos5l-ldo_core_cmos5l/
    generate.py                             the floorplan: this cell's layout, as code
    sg13cmos5l-ldo_core_cmos5l.gds          the committed stream
    sg13cmos5l-ldo_core_cmos5l.lvs_reference.spice   schematic side of LVS (generated)
    sg13cmos5l-ldo_core_cmos5l.extracted.spice       layout side of LVS (extracted)
    drc_report.json                         curated `klt drc --deck sg13cmos5l`
    drc_pdk_deck_report.json                the PDK's own deck, both invocations
    extract_report.json                     `klt extract --deck sg13cmos5l`
    lvs_request.json / lvs_report.json      `klt lvs`
    erc-supply-spec.json                    T1 item 11 supply spec (`klt erc`, #43, ties #59)
    erc-supply-spec.md                      its rationale (strict JSON allows no _comment)
    erc-tap-boxes.json                      the generator's tap bars (source of ties[].tap_boxes)
    erc_supply_report.json                  the `klt erc` run against the committed GDS
    pex_report.json                         `klt pex --extract-only` (T1 item 7, slice 1, #172)
    sg13cmos5l-ldo_core_cmos5l.pex.spice    its lumped-RC parasitic netlist
    pex_row4_report.json                    `klt pex` testbench mode, row-4 delta (T1 item 7, slice 2, #312)
  pex_check.py                              binds both pex reports to their inputs; the pex negative controls
```

The directory is named `sg13cmos5l-<cell>` to match `sim/`'s own per-PDK prefix
convention, and holds a `<dirname>.gds`.

Everything in it is **generated**. Nothing here is hand-drawn geometry or a
hand-written netlist: `generate.py` draws the layout, `lvs_reference.py`
derives the schematic side from `design/`'s own committed export, and
`run_flow.sh --check` re-runs both and demands the committed artifacts
reproduce byte for byte before it will re-verify the reports.

> **Reproducibility detail worth knowing.** GDSII stores a modification and an
> access timestamp in its `BGNLIB`/`BGNSTR` records, and KLayout fills them
> from the wall clock. `Builder.write` therefore writes with
> `gds2_write_timestamps = False`; without it, two runs of the identical
> generator produce two different files and the committed `.gds` could never be
> checked against the code that claims to draw it.

> **Pass-gate clamp (#529).** `Rg` and the diode-connected `Mc1`..`Mc3` sit in
> the passive band below the tracks, under `Cc`. Each diode has its own NWell
> and tap bar (body = own source: `VIN`, `C1`, `C2`), so the ERC spec now
> carries five ties. Because the tracks are above these three devices, their
> source leaves sideways in Metal1 to the well tie before rising: a riser over
> the row would short onto the row's own Metal2 drain bus. Device counts and
> per-rule narrative further down that predate #529 describe the 18-device cell.

## Getting the tools

| Tool | Version used here | Why |
| --- | --- | --- |
| `klt` | 0.9.2 (PyPI release; was 0.8.0 through #196, 0.5.0+gb15edf5e3a2e before that, 0.4.0 before #44, 0.5.0 through #28) | curated DRC deck, device extraction, LVS compare |
| KLayout Python module | 0.30.12 (this table row wrongly read 0.30.10 until #210 corrected it; every committed report stamps 0.30.12, and ci.yml pins it) | pulled in by `klt`; also what `generate.py` draws with |
| standalone `klayout` | 0.28.16 | runs the PDK's **own** DRC-DSL deck (stage 3) |
| `ihp-sg13cmos5l` | pin `f7bca326` (`sim/pdk-cmos5l.json`, `IHP-Open-PDK` `dev` subtree, since #155; the committed reports below predate the re-stamp and were produced against the superseded `607e18d4` unless `layout/` says otherwise) | the deck, the layer table, the PCell sources every constant is cited from |

`PDK_ROOT` defaults to `~/share/pdk`; override it in the environment. Install
`ihp-sg13cmos5l` **next to** an `ihp-sg13g2` checkout under the same
`PDK_ROOT` — see `design/README.md`, "Install shape is a dispatch hazard".

> **The `klt`/KLayout versions moved *down* between #28 and #35, and the
> committed reports say so.** #28's reports were produced on `klt` 0.5.0 /
> KLayout 0.30.12; the host #35 re-ran the flow on carries `klt` 0.4.0 /
> KLayout 0.30.10. Every report's `provenance` block records the versions
> that actually produced it, so this shows up as a `[DRIFT]` line in
> `run_flow.sh --check` rather than being silently normalised. It is not a
> deliberate downgrade and nothing in the *results* depends on it: DRC is
> 0 violations on both decks either way, LVS matches either way, and all
> five negative controls mismatch either way. Two cosmetic differences to
> expect in a diff of the artifacts: 0.4.0 writes a `metrics` block into
> the DRC/extract reports that 0.5.0 did not, and it emits `L=`/`W=` on
> extracted `rhigh` cards. Re-running on a 0.5.0 host will move them back.
>
> **#68 (sixth port `EN`, devices `XMen`/`XMbdis`) regenerated every artifact
> in this directory.** The old five-port reports are superseded, not retained:
> no claim in this repository rests on the previous layout. The flow was run
> with `klt` pinned per stage family, because the host `klt` (0.7.0
> `g8eec069c757`) extracts `rhigh`/`cap_cmomi` cards in a different form the
> reference cannot match: `drc`/`extract`/`lvs` on `klt 0.5.0+gb15edf5e3a2e`
> (as #44 above) and `erc` on `0.7.0+gb82427b30c96` (the signoff pin; the
> older build does not parse `ties[].well_layer: null`). **Enable-device
> supply audit:** `XMen` and `XMbdis` bodies are VIN (as is `Mpass`); they sit
> in their own NWell with a VIN tap bar (`nwell_tie_VIN` gained a third tap
> box, derived from the generator's tap bars). The ERC report still has three
> checked ties, all resting on caller assertions as before -- no new check
> kind is claimed; ERC antenna remains `not_checked`. `EN` is a control
> input, not a declared supply.
>
> **#89 (G1 disable pull-down inside `ldo_erramp_cmos5l`, DR-0008 addendum)
> regenerated every artifact here again**, with the same per-stage pins as
> #68 (`drc`/`extract`/`lvs` on `klt 0.5.0+gb15edf5e3a2e`, `erc` on
> `0.7.0+gb82427b30c96`; both clean clone-and-path installs, so the version
> stamps no longer carry #68's `.dirty` suffix). Three 1 x 1 µm devices are
> drawn right of the enable devices: `XMinvp` inside the enable NWell (body
> VIN), `XMinvn` and `XMpd` outside it with a second substrate tie bar, so
> `substrate_tie_VSS` gained a second tap box (derived from the generator,
> as before; still three checked ties). New internal net `ENB` has its own
> Metal3 track. Both DRC decks clean, LVS `match`, every negative control
> mismatches (one more: `Mpd` deleted), ERC `clean`.
>
> **#196 then moved every stage to the released `klt 0.8.0`** (PyPI
> `klayout-tools==0.8.0`), so all of `drc`/`extract`/`lvs`/`erc`/`pex` and the
> signoff grader now carry one bare `0.8.0` stamp. The 0.8.0 deck hash
> changed, so every report was regenerated by a full `run_flow.sh` run
> (the DRC, extract, LVS, ERC and PEX verdicts are unchanged: DRC clean/0,
> LVS `match`, ERC clean, both decks clean). Three tool changes needed
> flow-side adaptation, none a loosened check: (1) `klt extract` now writes
> `rhigh`/`cap_cmomi` as `X` cards, which `klt lvs` reads only with
> `layout.deck`/`reference.deck` (klayout-tools#3078), so the LVS request
> names `sg13cmos5l` on both sides and the reference states the cap as
> `X ... cap_cmomi W=..U L=..U`; (2) the 0.8.0 deck's `rhigh` model is
> `rzspec/W + L/(W-0.04u)*rho` (the PDK's width delta and contact term, which
> 0.5.0 lacked), so `lvs_reference.py` states that figure, and the PDK-model
> gap shrinks from ~7% to ~3.6%; (3) with `layout.deck` plus
> `combine_devices` the deck's fixed resistor offset is applied once at
> compare time, so the extract stage passes `--defer-resistor-fixed-offset`.
> The cap is now compared as a device, so the stage-7 negative controls fail
> on `device.unmatched`/`device.property` rather than on a mangled circuit
> name, and `run_flow.sh` rejects any control that mismatches only through
> `reference.unresolved_subckt_call`.
>
> **#210 moved every stage to the released `klt 0.9.2`** (PyPI
> `klayout-tools==0.9.2`), the first release whose `klt erc` evaluates
> `erc.supply_short` through a substrate-continuity model
> (klayout-tools#5334) -- discharging the 2026-11-11 operator ruling that
> held the pin bump until the check actually ran instead of being disclosed
> `inapplicable`. The curated deck's content hash moved with the release,
> so every report here was regenerated by a full `run_flow.sh` run. The
> verdicts are unchanged (DRC clean/0 on both decks with the same 12 rule
> categories, the same device census and nets, LVS `match` 13/13/18/18/6/6,
> ERC clean with three checked ties). Two flow-side changes, neither a
> loosened check: (1) stage 8/8b now pass `--deck sg13cmos5l` -- the one
> load-bearing edit, without which the substrate check is disclosed
> `substrate_isolation_undecidable` and the stage-8 assertion fails
> (see "T1 item 11" below); (2) the pex stage's throwaway `uvx`
> environment now pins the engine (`klayout==0.30.12`) alongside
> `klayout-tools==0.9.2`, because an unpinned `uvx` resolved
> `klayout 0.30.13` and would have stamped a second engine into the
> evidence set. `klt extract`'s `.SUBCKT` pin order changed to the
> `--pins` declaration order (0.8.0 wrote it alphabetically), which
> converges the extracted netlist with the LVS reference that already
> used that order -- one line of byte drift, no electrical change. The
> hbt-probe's `klayout_tested_version` pin moves to `0.30.12`: 0.9.2 is
> tested against the engine CI pins, so the permanent engine-mismatch
> warning the 0.8.0 build emitted is gone and the disclosure that
> preserved it is removed with it.
>
> **#44 then moved the three signoff-cited envelopes (`drc`,
> `extract`(`.spice`), `lvs`) forward to one uniform pinned build** --
> `klt 0.5.0+gb15edf5e3a2e` / KLayout 0.30.10, the same post-release commit
> signoff/ pins as its grading build and that #43's ERC report already
> recorded -- so every citation the manifest grades carries the
> post-#1969 `provenance.input` content hash under one current deck
> vintage. The refreshed under-commit deck (content hash `1912f174...`)
> post-dates the last `klt` *release*, so its `released` flag reads
> `false` and a host running release `klt` 0.4.0/0.5.0 will show
> `[DRIFT] provenance.deck.content_hash` in `run_flow.sh --check` -- the
> documented, expected drift line, not a failure. Nothing in the *results*
> moved: the extracted netlist is byte-identical, LVS is `match` with
> identical counts and `net_correspondence`, DRC is `clean` with 0
> violations, and `run_flow.sh --check` passes green under the pinned
> build itself.

**CI runs `run_flow.sh --check`** (the `layout-check` job, #101) on every
push and PR. Check mode needs no PDK: it re-runs `generate.py` and
`lvs_reference.py` (KLayout Python module only), compares the committed GDS,
LVS reference and `erc-tap-boxes.json` byte for byte (each mismatch fails and
names the file), runs `erc_ties.py --check`, then `klt drc|extract|lvs
--check` on the committed reports. Those three are cheap-mode hash checks
(input and curated-deck hashes), not re-runs, and the deck hash is the one
inside the `klt` build doing the check -- so the job installs the build that
produced the drc/extract/lvs reports, `klt 0.9.2`
(`KLAYOUT_TOOLS_VERSION` in `ci.yml`, shared with the signoff grader), with
KLayout Python `0.30.12`. Under any other klt build an untouched tree reports
`[DRIFTED] provenance.deck.content_hash` (exit 3). Moving the layout reports
to another build means a full `run_flow.sh` re-run on it and a bump of
`KLAYOUT_TOOLS_VERSION` in the same PR. The full flow
(stages 1-8, including the PDK's own deck on the standalone `klayout`) is
not run in CI; only its check mode is.

## SG13CMOS5L layer numbers

Read off the resolved technology's own
`libs.tech/klayout/tech/sg13cmos5l.lyp` by matching its `<name>` / `<source>`
element pairs — not inherited from SG13G2 by analogy, and not copied from
another repo's module. `common_sg13cmos5l.py` carries the same table as
constants.

| Layer | GDS | Role in this layout |
| --- | --- | --- |
| `Activ.drawing` | 1/0 | MOS source/drain/channel diffusion, well and substrate ties |
| `GatPoly.drawing` | 5/0 | MOS gates; the `rhigh` conductor (body **and** heads) |
| `GatPoly.pin` | 5/2 | deck's `poly_label` (unused by this cell) |
| `Cont.drawing` | 6/0 | contacts, 0.16 µm fixed by `Cnt.a` (min **and** max) |
| `nSD.drawing` | 7/0 | n+ implant: n-taps, and (with `pSD`) what makes a poly resistor `rhigh` rather than `rppd` |
| `Metal1.drawing` | 8/0 | device-local buses, resistor/cap terminal pads |
| `Metal1.pin` | 8/2 | deck's `metal_labels[0]` — net naming |
| `Metal2.drawing` | 10/0 | drain escape; every vertical riser to the routing channel |
| `Metal2.pin` | 10/2 | deck's `metal_labels[1]` |
| `pSD.drawing` | 14/0 | p+ implant (PMOS, p-taps, resistor heads) |
| `Via1.drawing` | 19/0 | Metal1 ↔ Metal2 |
| `SalBlock.drawing` | 28/0 | silicide block over the resistor body |
| `Via2.drawing` | 29/0 | Metal2 ↔ Metal3 |
| `Metal3.drawing` | 30/0 | the horizontal per-net trunks in the routing channel |
| `Metal3.pin` | 30/2 | deck's `metal_labels[2]` — where each net gets its name |
| `NWell.drawing` | 31/0 | PMOS wells (three: pass array on `VIN`, bias group on `VIN`, diff pair on `TAIL`) |
| `NWell.pin` | 31/2 | deck's `well_label` — gives a PMOS body terminal a real net |
| `ThickGateOx.drawing` | 44/0 | the HV flavour marker; every MOS here is inside one |
| `TEXT.drawing` | 63/0 | human-readable annotation; read by nothing in the flow |
| `Recog.mom` | 99/39 | `cap_cmomi` recognition marker |
| `EXTBlock.drawing` | 111/0 | poly-resistor marker (shared by `rhigh`/`rppd`) |
| `PolyRes.drawing` | 128/0 | poly-resistor body marker |

Net names are carried by **texts** on the `.pin` layers, not boxes: the PDK's
own `Pin.*` rules check that every *polygon* on a `.pin` layer is covered by
its drawing layer, and a text carries no polygon. The single exception is
`draw_cap_cmomi`, whose extractor requires two real `Metal1.pin` port polygons;
those are drawn strictly inside a `Metal1.drawing` pad, so `Pin.e` holds by
construction.

## The layout

`sg13cmos5l_ldo_core_cmos5l`, one flat cell, **461.07 × 388.06 µm**
(≈ 178.9 × 10³ µm²), 15 944 axis-aligned boxes, on the PDK's own 5 nm grid
(`techParams['grid']`) at `dbu = 0.001` (`sg13cmos5l.lyt`'s own `<dbu>`).

Three horizontal bands with a routing channel between them, plus the current
limiter's own region to the right of all three (#190):

```
x < 230                                     x >= 230
y >= 0        active band                   limiter devices + Ccl + Rtail,
              Mpass | error amp | Cc | EN   Rsns array, the Rref stack
-70 < y < -50 routing channel (16 trunks)   the same 16 trunks, extended
-81 < y < -71 (nothing: x < 230)            the limiter's own 9 local trunks
y <= -80      passive band                  (nothing: x >= 230)
              Rz, Rtop, Rbot, the clamp
```

That split is what makes the routing checkable by inspection: a riser is
vertical Metal2, a trunk is horizontal Metal3, and the only place the two meet
is a deliberate `Via2`. Everything else that crosses is on different levels
with no via — a real crossing in this deck's connectivity, not a drawing
convention. (The curated deck models the full `Metal1..TopMetal1` stack with
its vias only as of `klayout-tools#1417`; before that this PDK's curated deck
had one metal and no via at all, and a two-level layout like this one could not
have been verified against it.)

**The two devices that set the floorplan** — the two the issue that ordered
this work called out as "not a defensible layout" if drawn literally:

- **`Mpass`, `sg13_hv_pmos w=2800u l=0.5u`.** A single 2800 µm finger is not a
  layout. Drawn as **4 rows × 28 fingers × 25 µm**, interdigitated with shared
  source/drain diffusions inside one common NWell on a 31 µm row pitch.
  4 × 28 × 25 = 2800 µm exactly: the row/finger split is a layout decision, the
  total is the schematic's, and `run_flow.sh`'s parameter control (below) is
  what proves a mis-counted row would be caught.
- **`Rz`, `rhigh`.** A 1.2 mm straight bar is not a layout either. The
  schematic now declares `w=1u l=28.81u b=39` — 40 stripes — and the layout
  draws exactly 40. `b` is **not** a free layout choice: it is the PDK PCell's
  own bend count and it is electrically real (the PDK model computes
  `leff = (b+1)·l + (2/kappa·weff + ps)·b`), so the drawn stripe count must
  equal the declared one. Same for the divider's `b=7` eight-stripe legs.

The divider legs (`Rtop`/`Rbot`) were behavioural `res.sym` 300 kΩ primitives
until this phase — SPICE `R` cards that extraction cannot see as devices at
all. They are now real `rhigh` instances, which is what makes the divider
LVS-visible; `design/README.md` had that gap flagged as blocking this phase.

**A third device now shares that billing: `Cc`.** Issue #35 widened the
Miller cap from `w=100u` to `w=170u` (the compensation change that closes
the `res_bcs`/125 °C phase-margin gap — see
`spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md`). It is
drawn on the same origin, so it grows upward only and no riser corridor,
well or trunk moved; but at 170 µm it is now the **tallest object in the
active band** — the `Mpass` array tops out at 118 µm — and it is what sets
this cell's bounding box in Y. That is a 22 % area increase (37.7 → 45.9 ×
10³ µm²) bought deliberately, for the cap-value tolerance `DR-0005`
decision (b) argues for; a future area-constrained phase that wants it back
should re-open that decision knowingly rather than shrink the cap here.

**The current limiter (#190) is a region, not a slot.** `Xilim =
ldo_ilimit_cmos5l` adds 68 drawn primitives — 14 MOS fingers, 53 `rhigh`
bodies and one 22 × 22 µm MoM cap — which is more than the whole pre-#190
cell had, so it is drawn in its own x range (`LIM_X0 = 240`) with its own
local trunks rather than threaded through the bands above. Its nine local
nets that need a global wire sit on tracks *below* the existing sixteen;
since every tap they carry is at x ≥ 240 and nothing in the passive band
reaches that far right, the two groups never share a y row over the same x.
The three resistor groups are each drawn the way their schematic
connectivity actually is, which is what keeps the routing inspectable:

- **`Rsns` (`m=20`)** is twenty parallel unit bodies between `ilim_ISNS` and
  `VOUT`, strapped by one Metal1 bar across every bottom head and one across
  every top head, so the array presents two terminals and two risers rather
  than forty.
- **`Rref1..32`** is a *series* chain, so it is drawn as a vertical stack one
  body wide: cell *k*'s top head sits directly under cell *k+1*'s bottom head
  and the two are joined by a single Metal1 box. Each of the 31 midpoints is a
  local abutment — no trunk, no riser. Drawing it as a row instead would have
  cost 31 trunks carrying nothing.
- **`Rtail`** is one ordinary 15-stripe meander, like `Rz`.

All ten limiter PMOS declare `VIN` as their bulk (including `Mref2`, whose
source is `ilim_REFM`, and `Mca`/`Mcb`, whose source is `ilim_TAIL`), so they
share one NWell and one tie; the five NMOS sit on the substrate with a tie at
each end of the row, inside `LU.b`'s 20 µm reach.

**Area is not optimised.** The bands are laid out for verifiability, not
density: the routing channel is mostly air, and a real block would fold the
passive band under the pass array and tighten the OTA row. Nothing in this
phase claims a competitive area number.

## The seven stages

**1. Generate.** `generate.py` draws the cell and asserts two properties
directly from the database before writing: every shape is an axis-aligned box
(`assert_manhattan`), and no two riser corridors are closer than
`RISER_MIN_DX`. The second is not decoration — the first run of this floorplan
put a resistor-terminal riser 0.25 µm from an NMOS source riser and merged
`VOUT` into `VSS`.

**2. DRC — `klt drc --deck sg13cmos5l`.** The agent-facing, JSON-contracted
inner-loop check. **Clean, 0 violations.** See "Coverage, honestly" below for
what that does and does not cover.

**3. DRC — the PDK's own `ihp-sg13cmos5l.drc`.** **222 rules executed, 0
violations**, across two invocations. This is the DRC number worth quoting.

**4. DRC negative control.** A copy of the GDS with two planted defects — a
0.10 µm Metal1 stub (min width is 0.16) and a 0.30 µm contact (`Cnt.a` fixes
contacts at 0.16 µm, min *and* max). Both decks must flag them, and do. A deck
that registers no rules against a layout's actual layers produces an empty
report indistinguishable from a clean one; this is what rules that out.

**5. Extract — `klt extract --deck sg13cmos5l`.** 137 raw devices: `pfet` 128,
`nfet` 5, `rhigh` 3, `cap_cmomi` 1. The 128 is the finger count, not the
schematic count — 112 pass-array fingers, 12 error-amp PMOS fingers, 3
enable fingers (`XMen` 2 x 20 µm, `XMbdis` 1 x 5 µm) and the pull-down
inverter's PMOS (`XMinvp`, 1 x 1 µm, #89). The five `nfet` are `XMn1`,
`XMn2`, `XMn3` and #89's `XMinvn`/`XMpd` (1 x 1 µm each, with their own
substrate tie bar, since they sit more than 20 µm from the first one). The extracted port list
is now six wide (`EN` included); the extraction pin list in `run_flow.sh` is
`VIN,VOUT,VSS,VREF,IBIAS,EN` and the confirmed counts were read from the
regenerated `extract_report.json`, not inferred from the schematic.

**5b. HV-flavour control.** Every MOS in this design is the thick-oxide HV
flavour (DR-0002), and the thing that makes it so is the drawn `ThickGateOx`
(44/0). Extracting the same layout twice — once as drawn, once with that layer
cleared — flips all 133 MOS bindings from `sg13_hv_*` to `sg13_lv_*`. That is
direct evidence the HV flavour is *drawn and recognised*, not assumed. (The
curated deck grew HV MOS recognition in `klayout-tools#1416`; before that a
thick-oxide device silently extracted as its LV counterpart.)

**6. LVS — `klt lvs`.** **Match.** 17 compared devices, 13 nets (`ENB` is new in #89), 6 pins (`EN` mapped in both the
reference and the extraction).

**7. LVS negative controls.** Six mutations of the reference, every one of
which must mismatch:

| Control | Mutation | What a match would mean |
| --- | --- | --- |
| topology | `Mn3` gate moved from `G1` to `N1` | connectivity is not being compared |
| parameter | `Mpass` W 2800 → 2772 µm (1 %, deliberately *less* than one 25 µm row) | device parameters are not compared, or are compared with a tolerance |
| pull-down presence (#89) | `Mpd` deleted from the reference | the G1 disable pull-down is not compared |
| cap presence | `Cc` deleted from the reference | the MoM cap is not compared at all |
| cap topology | `Cc` moved from `MZ` to `G1` | ditto, for connectivity |
| cap parameter | `Cc` W 170 → 85 µm | ditto, for parameters |

The three cap controls exist because the cap is the one device that does *not*
appear in the LVS report's device census — see the next section. Without them,
"12 devices matched" would be silently saying nothing about the 13th.

## T1 item 11 — the ERC supply check (#43)

The T1 checklist grew an eleventh item on 2026-09-17
([`klayout-tools`#2025](https://github.com/2AMLogic/klayout-tools/issues/2025)):
**power delivery, structural** — "is the supply actually connected to what it
powers" — graded, per block kind, from a [`klt
erc`](https://github.com/2AMLogic/klayout-tools/blob/main/docs/cli/erc.md)
supply-spec run. This is the fleet's first ERC supply spec for an IHP
SG13-family PDK. Two artifacts in this directory:

- `erc-supply-spec.json` — the declaration. Every GDS layer/datatype is
  SG13CMOS5L's own, read from the PDK's `sg13cmos5l.lyp` and cross-checked
  against the curated `sg13cmos5l` extraction deck (`EXTRACTION_DECK`'s
  `poly`/`active`/`contact`/`metals`/`vias`/`metal_labels`) — transcribed from
  neither gf180mcu's nor sky130's spec. The three power rails `VIN`, `VOUT`,
  `VSS` are declared `kind: "supply"` and checked on the routing stack they
  actually use: GatPoly → Metal1 → Metal2 → Metal3 bridged by `Cont`, `Via1`,
  `Via2`, with text labels on the `.pin` layers of all three metals.
  `VREF`/`IBIAS` are control inputs by DR-0002, not power rails, so they are
  not declared.
- `erc-supply-spec.md` — the spec's rationale (formerly its `_comment`).
- `erc-tap-boxes.json` — the generator's tap bars, the source of `ties[].tap_boxes`.
- `erc_supply_report.json` — the committed run. Its `provenance.input.
  content_hash` is the committed GDS's own sha256
  (`7fdbe0e9ab0e812d348b432a72c18b31f5ecef592bfac5d7a93658c69827ee27`,
  byte-verified), and its `provenance.spec.content_hash` pins the spec the
  verdict was graded against.

Read the three verdicts precisely in that report:

- **One island per supply, and no supply shorts.** `erc_status: "clean"`:
  zero `erc.unconnected_net` (each of VIN, VOUT, VSS resolves to exactly one
  electrical island) and zero `erc.supply_short` (every declared-supply pair
  resolves to *distinct* islands — VIN↔VOUT separated by the pass device,
  VOUT↔VSS by the feedback divider's resistors, VIN↔VSS by everything else).
  This is the item-11 question answered on the rails' real routing stack.
- **The supply-short check is *evaluated*, not just asserted (#210).** Since
  klt 0.9.2 (klayout-tools#5334), `klt erc` models substrate continuity — but
  only when it can resolve the isolation layers, which on this PDK means the
  invocation must pass `--deck sg13cmos5l` (the curated deck ships the layer
  roles; stage 8 of `run_flow.sh` does). Under that run the report records
  `erc.supply_short` *and* its `erc.supply_short.substrate` half in
  `erc_coverage.checked`, plus `provenance.substrate_bodies` (the `vsubs`
  body the substrate ties share, plus the four wells — the three
  `nwell_tie_VIN` islands and the diff-pair tail well, whose tie rests on
  `checked_by_well_assertion`) — the check tied the declared supplies'
  substrate bodies through real tie geometry and found them distinct, not
  merely disclosed. Without the deck the tool cannot
  measure isolation and lists `erc.supply_short` as `inapplicable`
  (`substrate_isolation_undecidable`), which trips stage 8's assertion that
  `inapplicable` is empty — deliberately: a deckless run attests less than
  item 11 claims, so it must fail loudly, not pass silently.
- **Why `devices[]` is declared.** `klt erc`'s connectivity model traces
  declared conductor layers as wires with no device recognition, so the three
  `rhigh` meanders — drawn on GatPoly like everything else in this PDK's poly
  — would chain the divider string `VOUT—Rtop—FB—Rbot—VSS` into one island
  and report a **false `erc.supply_short`** against an LVS-matched layout:
  exactly the gap [`klayout-tools`#2183](https://github.com/2AMLogic/klayout-tools/issues/2183)
  filed for supply-sensing analog blocks. The spec declares the carve-out that
  closes it — this deck's own `rhigh` recognition marker, PolyRes (128/0),
  subtracted from the GatPoly role — and the report's
  `provenance.devices[].body_area_um2` (1568.82 µm²) is the cross-check that
  the carve-out actually removed geometry. `Cc` needs no declaration: its
  interdigitated plates never touch, and bridging `EAOUT`↔`MZ` would not be a
  declared-supply pair anyway.
- **`erc.missing_tie` is computed, from three checked ties (#59).** The spec
  declares `nwell_tie_VIN` (the pass array's NWell strap and the error-amp's
  VIN well tie), `nwell_tie_TAIL` (the diff pair's well) and
  `substrate_tie_VSS` (the NMOS group, native substrate). The report has zero
  `erc.missing_tie`, `erc_coverage.skipped` and `inapplicable` empty, and all
  three ties under `checked` (not `degenerate_tap_declaration`). The tap boxes
  are the generator's own `draw_tap_bar` boxes (`erc-tap-boxes.json`, derived
  into `ties[]` by `layout/erc_ties.py` and checked by `run_flow.sh`), not
  hand-typed. **Read the strength precisely**: every tie rests on a caller
  assertion (`checked_by_assertion`, `checked_by_well_assertion`); the n-ties
  are also layer-narrowed by nSD; and the substrate tie's asserted region is
  the tap bar plus 20 µm (LU.b reach), leaving ~97.7 % of the drawn Activ area
  outside it unexamined by that tie (`well_assertion_coverage`). A mutation
  control (a tap box moved off its tap) is flagged `erc.missing_tie`
  (`run_flow.sh` stage 8b). Rationale for every spec choice:
  `erc-supply-spec.md` (the spec itself is strict JSON; a klt that rejects
  unknown keys no longer allows a `_comment`). The corroborating evidence is
  unchanged: `klt lvs` `match` with VIN/VOUT/VSS (and `EN`) as pins, and LU.b clean.

Two contract notes for anyone re-running it:

- The command exits **4** with `status: "not_checked"` — that is the
  *antenna* half of the report, which cannot be graded on this PDK (`klt`
  has a real antenna-ratio table only for sky130), and antenna is not item
  11's subject ([`klayout-tools`#1994](https://github.com/2AMLogic/klayout-tools/issues/1994)).
  The structural verdict item 11 grades is the separate `erc_status` field:
  `clean`. Gate on that, not on the exit code.
- Released `klayout-tools` 0.5.0 — what pip/uv installs — predates the
  `status`/`provenance` envelope (#1968), `devices[]` (#2183) and the tie
  forms this spec uses (#2255, #2540). This report was made with an
  upstream-main build (`0.7.0+gb82427b30c96`, recorded in
  `provenance.klt_version` when this report was made; regenerated under
  `klt 0.9.2` by #210, the CI pin — it was `klt 0.8.0` through #196);
  run from the repo root:

```
klt erc layout/sg13cmos5l-ldo_core_cmos5l/sg13cmos5l-ldo_core_cmos5l.gds \
  layout/sg13cmos5l-ldo_core_cmos5l/erc-supply-spec.json --deck sg13cmos5l --format json
```

## T1 item 7 — post-layout parasitic extraction, slice 1 (#172)

`layout/run_flow.sh pex` extracts the lumped-RC parasitic netlist from the
committed GDS and commits the `klt pex` report beside it. It is a separate
mode, not part of the default run and not wired into `--check` or CI's
`layout-check`: the build below is not the one `layout-check` pins, and a
check under a pin that cannot reproduce it would fail for the wrong reason.
Wiring it in belongs with the regeneration contract of slice 4.

**This slice measures nothing.** It is extraction only (`klt pex
--extract-only`, `measurement.mode: "extract-only"`, `status: "not_checked"`,
exit 4, which the stage expects). There is no re-simulation, so there is no
pre- versus post-layout delta, and the report is not evidence for any T1
performance row. Those legs are later slices. `signoff/sg13g2-ldo.json` is
unchanged here; the citation is slice 4.

- **Pin.** The mode was added by klayout-tools#3739 (merged as #3758) and is
  in the released klayout-tools 0.9.2 (v0.7.0 refused extraction-only: it
  demanded a testbench or a `--measure-command` measurement list). The stage
  runs `uvx --from klayout-tools==0.9.2 --with klayout==0.30.12`, never the
  host `klt` — the extra `--with` pins the engine (klayout-tools floors it at
  `klayout>=0.30`; unpinned, uvx resolved `0.30.13` while the whole evidence
  set stamps `0.30.12`). The report records the build as
  `provenance.klt_version` `0.9.2` (it was `0.8.0` through #196, and a
  dev-commit git pin, `0.7.1.dev1786+g97b6a54977d4`, before that).
- **Result.** 137 devices, 13 nets; `parasitic_integrity` reports no open
  nets, islands, orphan nodes, suspicious resistors or capacitance mismatches.
  Re-running reproduces both files byte for byte.
- **`body_bias.status` is `biased`** (`unbiased_device_count: 0`, no unbiased
  nets, no unbiased PMOS body nets): every device body reaches a tie. An
  `unbiased` result would have to be called out here, and `pex_check.py`
  prints a NOTE to stderr if it ever sees one.
- **What the model does and does not account for** (`extraction.model`,
  quoted from the report): capacitance is net-to-ground from each net's own
  area/perimeter plus net-to-net for vertical-overlap coupling. Lateral
  same-layer coupling is modelled only for nets named `--critical-net`; none
  are named, so none is modelled, and fringe shielding is not modelled.
  Resistance is a single lumped series resistance per net, a star across the
  net's device terminals, not a distributed RC ladder (`distributed_rc:
  false`). The model is quasi-static: one frequency-independent R and C per
  net, no skin effect, no transmission-line behaviour.
- **Negative control.** `klt pex` has no `--check` mode of its own, so
  `pex_check.py` re-hashes the netlist against the report's
  `extraction.netlist_sha256` and requires `measurement.mode` to be
  `extract-only`. Stage 9b scales one extracted parasitic resistor by 1.5 in a
  temporary copy; the check must fail, naming `extraction.netlist_sha256`,
  and the stage fails if it does not. The perturbed copy lives in the
  stage's temp directory and is never committed. The control shows the
  report is bound to the netlist; it does not show the extraction is right.
- **Deferred: measurement legs.** A re-simulation leg must go through `klt
  sim` and the batch backend. Whether the batch backend accepts
  `ihp-sg13cmos5l` is klayout-tools#2727 — closed completed 2026-11-11, and
  the measured legs have since run (next section, #312). Recorded here, not
  worked around with a local grid.

## T1 item 7 — post-layout measurement, slice 2 (#312)

`layout/run_flow.sh pex-row4` re-simulates the row-4 bench on both sides of
the extraction and commits the per-corner delta beside the slice-1 report.
Like stage 9 it is a separate mode, not part of the default run (it submits
to the batch fleet); unlike stage 9, its committed report **is** re-verified
offline by `layout/run_flow.sh --check` (and so by CI's `layout-check`):
`klt pex` has no `--check` of its own, so `pex_check.py --row4` re-hashes the
committed GDS, the extracted netlist and the design netlist against the
report's own pins (`provenance.input.content_hash`,
`extraction.netlist_sha256`, `reference_netlist_sha256`) and validates the
delta coverage against the row-4 envelope's 45-corner grid — a stdlib check
that needs no klt build and no PDK, which is why the pin that produced the
report does not gate the pin that checks it.

- **What runs.** The stage mints the request with the row-4 envelope's own
  renderer (`sim/ldo-cmos5l-pvt-sweep/row4_envelope.py`, `request_files` —
  never a hand-edited copy of a committed `sim/` record) into a scratch
  directory inside the repo, deleted again before the stage exits; only the
  report and the extracted netlist are committed. The request embeds this
  host's absolute PDK model paths, which is why the request itself is not
  evidence: the report pins sha256s of what actually ran (request, tb.spice,
  design netlist) instead. `klt pex` then runs the schematic leg exactly as
  the committed row-4 record ran it, and the extracted leg as a copy whose
  single DUT `.include` is swapped for this run's extraction — everything
  else byte-identical. Both legs go through `--backend batch
  --wait-for-capacity 600`; the run recorded here is fleet jobs
  `klt-sim-0fc651964767` (schematic) and `klt-sim-b4aa69507a7c` (extracted).
- **Binding.** The testbench instantiates `ldo_core_cmos5l` while the
  extraction wraps `sg13cmos5l_ldo_core_cmos5l` (same six pins, same order).
  The stage passes `--schematic-top ldo_core_cmos5l`, added by
  klayout-tools#6971 (PR #7207) after the 0.9.2 release refused the binding
  (`unknown subckt: xtop ... ldo_core_cmos5l` on the extracted leg; the gap
  was parked on the upstream issue, never worked around locally). The design
  subckt is not renamed and no wrapper is written.
- **Pin.** No PyPI release carries `--schematic-top` yet (v0.9.2 predates
  the merge), so the stage pins the exact upstream commit
  `e71a053f452173134e6dd9e311b42f7f022ae3db` — the merge of klayout-tools
  #7207 — via `uvx --from 'klayout-tools @ git+…@<sha>'`, with the same
  `klayout==0.30.12` engine pin as stage 9. The report stamps it as
  `provenance.klt_version 0.9.3.dev4946+ge71a053f4521`. The extraction at
  this commit is byte-identical to stage 9's 0.9.2 extraction (same
  `extraction.netlist_sha256`, `2d2a32fc…`), so both stages write the same
  `sg13cmos5l-ldo_core_cmos5l.pex.spice` and the slice-1 binding still
  holds after a slice-2 run (the stage re-verifies it). When a release ships
  the fix, move the pin to the release and regenerate in the same PR.
- **Result (45 corners, measured 2026-11-24).** `status: pass`, 135 delta
  rows = 45 corners × 3 measurements, each `(corner_id, measurement)` exactly
  once: 90 graded comparisons (`vout_at_dropout_limit_v`,
  `vin_1pct_loss_v`, both against their DR-0007 row-4 limits) all pass, plus
  the 45 ungraded `vout_nominal_v` diagnostics retained. 0 failed, 0
  errored, `schematic_failed: 0`, no `nothing_simulated` corners. Worst
  extracted dropout **237.76 mV** at `ss` / 125 °C / `res_bcs` — the same
  binding corner as the schematic record (237.06 mV there), i.e. the
  lumped parasitics add **0.70 mV** (~1.1 % of the 62.24 mV margin to the
  300 mV target). `delta_pct` on the graded measurements spans
  0.002–0.067 %.
- **`body_bias.status` is `biased`** (`unbiased_device_count: 0`): every
  device body reaches a tie in the netlist the extracted leg re-simulated,
  the condition item 7's claim disclosure asks for (signoff/README.md).
- **What the model does and does not account for** (`extraction.model`,
  quoted from this report, identical to slice 1's): resistance is a "single
  lumped series resistance per net, distributed as a star across that net's
  device terminals — not a per-segment, distributed RC ladder"
  (`distributed_rc: false`, no `--critical-net` named); capacitance is
  net-to-ground plus vertical-overlap net-to-net coupling, with lateral
  same-layer coupling only for `--critical-net` pairs (none named) and "no
  fringe shielding"; frequency is "quasi-static — one
  frequency-independent R and C per net; no skin effect, no distributed
  transmission-line behavior". The 0.70 mV parasitic shift is a statement
  about *this* lumped model, not about the physical layout.
- **`model_mismatch` is non-null and `flatten_schematic` is `false`** (#366).
  The report records `model_mismatch.kind = "model_set"`, `reference_only =
  ["ldo_erramp_cmos5l"]`, `extracted_only = []`, with `counts.reference`
  `{cap_cmomi: 1, ldo_erramp_cmos5l: 1, rhigh: 3, sg13_hv_nmos: 5,
  sg13_hv_pmos: 9}` vs `counts.extracted` `{cap_cmomi: 1, rhigh: 3,
  sg13_hv_nmos: 5, sg13_hv_pmos: 128}`. `klt signoff` reports but does not
  grade it. The two halves of the mismatch have different causes.
  `reference_only = ["ldo_erramp_cmos5l"]` is a hierarchy artifact: the
  hierarchical schematic DUT declares the local `.subckt` as a model, and
  the flat extraction has no such model (the report's `detail` calls it
  possibly "a hierarchy-representation artifact"). That half is *not*
  measured: the check that would settle it, `klt pex --flatten-schematic`,
  is not runnable on this DUT — at the 0.9.2 probe it failed with
  `schematic_flatten_wrapper_pin_unconnected` (no net named VIN, VOUT, VSS,
  VREF, IBIAS, EN for the `.subckt sg13cmos5l_ldo_core_cmos5l` wrapper
  pins), and klayout-tools#6971 was closed upstream by adding
  `--schematic-top` rather than fixing the flatten path. The
  `sg13_hv_pmos` 9 vs 128 gap is *not* hierarchy and is measured: it is
  the card-vs-finger count recorded in stage 5 above (112 pass-array +
  12 error-amp + 3 enable + 1 inverter fingers = 128; the committed
  `*.pex.spice` has 128 `sg13_hv_pmos` cards), the same folding
  `combine_devices` handles on the LVS path (`lvs_request.json`,
  `lvs_reference.py`); `klt pex`'s `model_mismatch` does not fold. Every
  class nested inside the erramp matches exactly (`sg13_hv_nmos` 5/5,
  `rhigh` 3/3, `cap_cmomi` 1/1), so nothing else diverges, and flattening
  the schematic would not change the pmos gap. Independent support: all
  135 schematic-side values match the committed 2026-11-16 record at 1e-9,
  and the extracted leg differs by 0.002–0.067 %. If a release makes the
  flatten path usable, re-run to confirm the `ldo_erramp_cmos5l` half only.
- **Negative controls (stage 10b).** A copy of the extracted netlist with
  one parasitic resistor scaled 1.5× must fail `--row4` (and does, on
  `extraction.netlist_sha256`); a copy of the GDS with one byte appended
  must fail (on `provenance.input.content_hash`). A design-netlist edit
  fails the same way, on `reference_netlist_sha256` — that pin is what makes
  the citation go stale loudly when the schematic changes instead of
  silently describing a different circuit. The controls prove the report is
  bound to its inputs; they do not prove the extraction is right.
- **Scope.** Row 4 only. This report is post-layout evidence for the one
  ratified DR-0007 row; the nine Open rows have no post-layout evidence
  (see signoff/README.md's item-7 disclosure). PSRR / phase-margin /
  gain-margin on the extracted netlist are a later slice.

## Coverage, honestly

Two DRC numbers, never conflated:

| | Rules | Result |
| --- | --- | --- |
| `klt drc --deck sg13cmos5l` (curated) | **16 executed** of the deck's 27 | clean, 0 violations |
| `ihp-sg13cmos5l.drc` (the PDK's own) | **222 executed** | 0 violations |

**The curated deck is a 27-rule starter subset** — width, space and enclosure
on `Activ`, `GatPoly`, `Metal1..Metal4`, `Via1..Via3`, `TopVia1`, `TopMetal1`,
covering 8 rule-category sections of the design rule manual (5.5, 5.8, 5.16,
5.17, 5.19, 5.20, 5.21, 5.22). 11 of its 27 rules do not run here because this
layout draws nothing above Metal3 — that is a property of the layout, not a
gap. What the curated deck has **no rules for at all** is the larger fact: no
implant rules, no well rules, no contact rules, no latch-up, no density, no
antenna, no thick-oxide rules. `klt drc: clean` and "DRC clean" are different
claims and this repo will not conflate them.

The report also records, for this layout, 14 layers present in the stream that
the curated deck has no rules for, and a voltage-domain warning for `44/0`: the
deck models `ThickGateOx` for *extraction* (it is what binds the HV flavour)
but still applies general-case thresholds for DRC regardless of it — the
channel-length-specific `Gat.a1`/`Gat.a2` rules that do read it are not
transcribed there.

### DRC: what actually ran (the PDK deck, and why it takes two invocations)

The PDK's own deck **cannot run end to end** against KLayout 0.28.16: several
of its rules use `with_angle(45, absolute)`, a DRC-DSL construct this build
does not provide, and the deck aborts at the first one it reaches. A naive
`main` run therefore executes **183 rules and then dies** — and, because the
deck has already written its report file by then, the surviving report is short
but valid.

`run_flow.sh` runs the deck in two invocations instead: every table that
contains no such rule at full strength (183 rules), then the three that do
(`gatpoly`, `metal1`, `metaln`) in the deck's **own** reduced `precheck_drc`
mode, which skips exactly those sub-blocks and keeps each table's width and
space rules (39 more). **222 rules, 0 violations.** The split recovers 39 rules
a naive run silently drops.

What stays unrun, and why each is not load-bearing here:

| Skipped | Why it is skipped | Why that is acceptable |
| --- | --- | --- |
| `Gat.g`, `M1.g`, `M1.i`, `Mn.g`, `Mn.i`, `Seal.k`, the whole `3_2_angle` table | `with_angle(45, absolute)` is unavailable on this KLayout build | all are 45°-geometry rules, and `generate.py` asserts from the database that every shape is an axis-aligned box |
| `Gat.a1`, `Gat.a2` | 1.2 V (LV) FET channel-length rules | this design has no LV FET (DR-0002) |
| `Seal.k`/`l`/`m`/`n` | seal-ring rules | no `EdgeSeal` is drawn |
| `density.drc` | not in the deck's own `main` table selection | matches what the PDK's own runner does |

> **This is exactly the shape of failure `klt` cannot currently see.** Hand the
> aborting `main` run to `klt drc --engine klayout` and it reports
> `status: "clean", violation_count: 0` and exits 0 — it never inspects
> klayout's exit status (1) or the two `ERROR:` lines on its stdout; its only
> failure check is "no report file was produced at all". Filed upstream as
> [klayout-tools#1941](https://github.com/2AMLogic/klayout-tools/issues/1941)
> with a 10-line generic repro. Stage 3 therefore shells out to `klayout`
> directly and checks both signals itself.

### LVS: what is compared at device level, and what is not

The report says **41 devices on each side, all 41 matched**, against 217 drawn
primitives (148 `pfet` fingers, 10 `nfet`, 57 `rhigh` bodies, 2 `cap_cmomi`)
and 72 schematic instances. Three different reductions sit between those
numbers, and each one is a real, documented transformation rather than
slack — see "Resistor groups the combiner folds" below for the two that
issue #190 introduced, and the paragraphs here for the MoM cap.

The one schematic device that never reaches device-level compare at all is
`Cc` (and, since #190, `Ccl`), for a tooling reason, not a drawing one.

`klt extract` recognises `cap_cmomi` as its own device class
(`MomCapacitorDevice`, `klayout-tools#1466`) — `extract_report.json` counts it.
But KLayout has no SPICE element letter for a custom `GenericDeviceExtractor`
class, so the writer emits it as a subcircuit call:

```
XD_$128 EAOUT MZ cap_cmomi PARAMS: W=170 L=30
```

and `klt lvs`'s plain `NetlistSpiceReader` reads that back as an abstract
circuit whose parameters are mangled into its **name**:
`CAP_CMOMI(L=30,W=0.1K)`. So the cap is compared by circuit-name string
equality, on both sides, and never reaches device-level compare.

Measured consequences (all three are standing controls in stage 7, not
assumptions):

- presence, connectivity **and** parameters *are* compared — every mutation
  mismatches;
- but `options.parameter_tolerance` never reaches it: a 0.001 % width
  difference hard-fails under a 10 % tolerance, while every other device in the
  same run honours it;
- and every failure degrades to the same unattributed
  `topology: circuit could not be matched to a counterpart`, three times, with
  no device, parameter or net named.

Filed upstream as
[klayout-tools#1942](https://github.com/2AMLogic/klayout-tools/issues/1942).
Until it lands, `lvs_reference.py` must emit the identical `X ... PARAMS:` card
and rely on the two sides mangling identically — which is why that special case
is written down in its docstring rather than left as a quirk of the generator.

#### Resistor groups the combiner folds (#190)

`options.combine_devices` is what folds a drawn MOS row back into the single
wide device the schematic declares, and `lvs_reference.py` has always stated
the folded width for those (`Mtail`'s `m=3` → one `W=15u` card). Issue #190
brought the resistor cases of the same mechanism, and they are *not*
arithmetically the same as the MOS one:

| Group | Drawn | Folded into | Reference states |
| --- | --- | --- | --- |
| `Rsns`, `m=20` | 20 parallel `w=2u` bodies | one body of `W = 40u` | `W=40U`, `R = 245.30 Ω` |
| `Rref1..32` | 32 series `l=7.09u` units | one body of `L = 226.88u` | `L=226.88U`, `R = 157 506.94 Ω` |

Both are `klt lvs`'s documented contract — "a chain of N separately contacted
primitives folded into one device compares clean against a one-element
reference" (`docs/cli/lvs.md`, `device.series_fold_offset_absorbed`) — so the
reference has to state the *combined* geometry or the compare cannot close.
What that costs is written into the artifact, next to each card, rather than
absorbed by a tolerance:

- The parallel fold sums the widths and re-derives `R` at the combined width,
  so the `rhigh` width offset (`dW = 0.04 µm`) is charged once over 40 µm
  instead of once per 2 µm unit: **245.30 Ω instead of the 250.0 Ω twenty
  genuine parallel units have, 1.9 % low.**
- The series fold charges the deck row's head term once for all 32 units, so
  **2 480 Ω (31 × 80 Ω) of contact resistance the drawn chain physically
  carries is not charged to the compare** — `klt lvs` raises its own
  `device.series_fold_offset_absorbed` warning saying exactly that, and the
  committed report carries it.

Neither number is the device's identity: that is its drawn `w`/`l`/`b` and
the *count* of units, and both stay checked. `run_flow.sh`'s two new controls
(`limiter-sense-control`, `limiter-divider-control`) mutate each card to the
one a layout with **one fewer drawn unit** would need — 19 bodies instead of
20, 31 units instead of 32 — and both must, and do, mismatch. Writing those
controls is also how the width-only version of them was found to be **void**:
KLayout declares a resistor's `L`/`W` *secondary* and compares `R` alone (the
report's own `device.geometry_not_compared` warning), so a control that
changes only the width reports `match`. Both controls therefore carry the
resistance as well.

### Three more things LVS here does not establish

**Pin order.** Verified, not assumed: swapping `VREF` and `IBIAS` in the
reference's `.SUBCKT` port list still reports a **match**. The compare is
structural, and the two nets are already distinguishable by connectivity, so
reordering the declaration changes no graph. **"LVS match" therefore says
nothing about whether the block's pinout is right.** In this repo the thing
that checks that is `design/netlist.py --design sg13cmos5l --check`, which
asserts the ratified port list and order and that every symbol's pins match its
schematic's ports.

**Resistance.** The reference states each `rhigh`'s resistance in the *curated
deck's own* first-order model (`R = L/W · 1360 Ω/□` over the drawn meander),
not the PDK ngspice model's value, and prints both in a comment on the line:

| Device | Deck model | PDK ngspice model | Δ |
| --- | --- | --- | --- |
| `Rtop`, `Rbot` | 278 392 Ω | 300 444 Ω | +7.9 % |
| `Rz` | 1 576 811 Ω | 1 700 012 Ω | +7.8 % |

The gap is real physics the curated deck's single-coefficient model does not
carry — the line-width delta (`weff = w − 0.04 µm`, +4.2 %) and a measured
corner-crowding term per bend (+2.9 %). Stating the deck figure keeps the LVS
compare geometry-against-geometry rather than one resistance model against a
different one. Neither number is "the" resistance; the device's identity on
both sides is its drawn `w`/`l`/`b`. The *simulation* evidence in `sim/` uses
the PDK model, as it must.

**Capacitance.** `draw_cap_cmomi` draws the recognition marker and the two port
polygons exactly — those three shapes are the entire input to device
recognition, and the extractor computes no capacitance at all (the real
device's `C` comes from its Verilog-A model). The *interior* is a coarse
interdigitated comb on a 2 µm row pitch rather than the PCell's own 0.89 µm
lattice of 0.21 µm bars, which at 30 × 170 µm would be ~107 000 rectangles this
phase has no way to verify. So the footprint occupies the right area and
extracts as the right device with the right `W`/`L`, but its **drawn** fringe
capacitance is not the PCell's ≈ 5.5 pF. It is a placeholder for a real
`cap_cmomi` PCell instance, not a substitute for one.

## What this layout is, and is not

Every device here is a **simplified representative footprint**: correct layer
stack, correct device-defining dimensions, correct terminal and contact
structure, drawn to the PDK's own DRC rule values — but not a
re-implementation of each PCell's full geometry. Concretely, not drawn:

- each PCell's contact-packing loops, dogbone and asymmetric-contact special
  cases, and thermal pseudo-layers;
- `cap_cmomi`'s unit-cell lattice (above);
- dummy/filler devices, guard rings beyond the ties extraction needs, and any
  deliberate matching structure (common-centroid, edge dummies) for the
  differential pair or the mirror;
- a seal ring, pads, or anything above Metal3.

The right end state is instantiating the PDK's own PCells, which is what makes
the geometry correct by construction; that is a larger piece of work than this
phase and is not claimed here.

## Friction filed upstream

Per `CLAUDE.md`'s friction protocol, gaps this phase hit are filed generically
against [klayout-tools](https://github.com/2AMLogic/klayout-tools):

- [#1941](https://github.com/2AMLogic/klayout-tools/issues/1941) — `klt drc
  --engine klayout` reports a partially-executed deck as clean: the klayout
  exit status and its `ERROR:` output are both ignored when a report file
  exists. **A false clean.** Stage 3 works around it by driving `klayout`
  directly.
- [#1942](https://github.com/2AMLogic/klayout-tools/issues/1942) — a
  custom-extractor device class round-trips through `klt extract` → `klt lvs`
  as a name-mangled abstract subcircuit, so it never reaches device-level
  compare. This is why the MoM cap needs three negative controls of its own.
- [#12413](https://github.com/2AMLogic/klayout-tools/issues/12413) — a
  **parallel** resistor fold re-derives `R` at the combined width, charging the
  deck row's width offset once over `N·w` instead of once per unit, with no
  disclosure in the report. The **series** fold has one
  (`device.series_fold_offset_absorbed`); the parallel one is silent, and at
  this layout's `N = 20` over a 2 µm unit width the difference is 1.9 % — the
  same order as a real one-unit drawing error. Filed asking for the symmetric
  warning, not for different arithmetic. Nothing here routes around it: the
  reference states the folded geometry (which is what makes the compare close
  at all), and the two new negative controls are what keep the drawn unit count
  checked.
- [#12416](https://github.com/2AMLogic/klayout-tools/issues/12416) — `klt
  signoff --manifest` grades a citation by comparing the manifest pin against
  the envelope's own `provenance.input.content_hash` and never checks either
  against the tree, so an item can grade `met` on evidence produced against a
  superseded design. A `klt pex` report already carries the dependency list
  that would close it (`pex_inputs[]` with per-entry `status`, including
  `"unverifiable"`); the grader reads the list without acting on it. Filed
  asking for citation-level freshness, or at minimum for
  `input_verified: false` to reach the item's `reason`. Nothing here routes
  around it: item 7's pin is repointed at the current GDS so the staleness is
  reported, and `run_flow.sh --check` flags the same thing as pex_row4 DRIFT.

Closed gaps this layout depends on, recorded because it would not have been
verifiable without them:
[#1415](https://github.com/2AMLogic/klayout-tools/issues/1415) (poly
resistors), [#1416](https://github.com/2AMLogic/klayout-tools/issues/1416) (HV
MOS flavour), [#1417](https://github.com/2AMLogic/klayout-tools/issues/1417)
(the metal stack and its vias),
[#1466](https://github.com/2AMLogic/klayout-tools/issues/1466) (`cap_cmomi`
recognition) — and, for the ERC supply check above,
[#2183](https://github.com/2AMLogic/klayout-tools/issues/2183) (the `devices[]`
carve-out, without which the divider string false-shorts VOUT to VSS) and
[#1968](https://github.com/2AMLogic/klayout-tools/issues/1968) (`klt erc`'s
`status`/`provenance`, without which the report could not pin its input). Still open and still shaping this flow:
[#1927](https://github.com/2AMLogic/klayout-tools/issues/1927) (`klt extract`
drops a drawn resistor's `L`/`W`, which is why the reference states `R` rather
than geometry), [#1928](https://github.com/2AMLogic/klayout-tools/issues/1928)
(no request-level parameter scoping),
[#1929](https://github.com/2AMLogic/klayout-tools/issues/1929) (no pinned fetch
script for this PDK, which is why there is no CI job).
