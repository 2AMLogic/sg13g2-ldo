# design/ — xschem sources and netlist export

Schematic entry for the LDO core, in xschem. This directory is the source of
truth for the block's electrical interface — a future `sim/` harness and
`layout/` LVS flow will both consume the netlists exported from here.

**There are two PDK branches, in two directories, with no shared cells:**

| Branch | Directory | PDK variant | Top cell | Issue |
| ------ | --------- | ----------- | -------- | ----- |
| SG13G2 | `design/` | `ihp-sg13g2` | `ldo_core` | #6 |
| SG13CMOS5L | `design/sg13cmos5l/` | `ihp-sg13cmos5l` | `ldo_core_cmos5l` | #20 |

Everything from here down to ["SG13CMOS5L branch"](#sg13cmos5l-branch-designsg13cmos5l)
describes the **SG13G2** branch. `design/netlist.py --design sg13cmos5l`
selects the other one; `--design sg13g2` is the default, so every command in
this file that omits the flag means the SG13G2 branch.

> **Status (issue #6, T1 item 1 of the bronze evidence ladder — #5): sources
> exist and are reproducible, nothing is corner-verified.** This is a
> forward-designed, clean-room schematic for SG13G2's own device menu — not
> a copy or mechanical translation of `2AMLogic/gf180-ldo`'s or
> `2AMLogic/sky130-ldo`'s `design/*.sch` (see "Clean-room provenance"
> below). Two sub-blocks are explicitly provisional stand-ins, not final
> answers: `Mpass`'s sizing (see "Pass device") and the error amplifier
> (see "Error amplifier" — a behavioral placeholder, not a real amp). No
> `sim/` evidence exists yet for any spec row; nothing here is claimed to be
> corner-verified, PVT-swept, or even DC-operating-point-simulated —
> `xschem netlist -erc`'s own connectivity check is the only verification
> this issue performs.

## Cells

```
ldo_core                          top level — issue #6
└── ldo_erramp_placeholder        behavioral placeholder error amp — issue #6
```

## `ldo_core` pinout (established by issue #6, in netlist port order)

| Pin    | Dir   | Meaning |
| ------ | ----- | ------- |
| `VIN`  | inout | Supply, 3.3 V nominal (`README.md`'s DRAFT target row) |
| `VOUT` | inout | Regulated output, 1.8 V nominal (`README.md`'s DRAFT target row) |
| `VSS`  | inout | Ground |
| `VREF` | in    | External reference input — see "Reference voltage" below |

`python3 design/netlist.py --check` asserts this exact port list (and that
each cell's `.sym` pin order matches its `.sch` port order) so a schematic
edit that drifts from this interface fails loudly instead of quietly
shipping.

No `EN`, no current-limit or soft-start ports, no loop-break points. Those
are real gaps against where the block eventually needs to land (mirroring
`gf180-ldo`'s own decomposition of pass-device/divider, error amp, current
limit, and soft start across separate issues) — this issue's acceptance
criteria scope it to the core regulation loop plus a placeholder amp only;
everything else is explicit future-issue territory, not a silent omission.

## Clean-room provenance

`ldo_core.sch` was authored without opening `gf180-ldo/design/ldo_core.sch`
or `sky130-ldo/design/ldo_3v3in_1v8out.sch` in this session — only each
sibling's *decision records* and `spec/porting-plan.md`'s synthesis of them
were read. Every device instance in this schematic is an `ihp-sg13g2`
symbol (`sg13g2_pr/sg13_hv_pmos.sym`) or a generic xschem device
(`devices/res.sym`, `devices/vcvs.sym`), sized and wired independently for
this PDK. The one deliberate exception is *naming*, not circuit content:
this issue's own acceptance criteria ask the placeholder amplifier to
"mirror gf180-ldo's `ldo_erramp_placeholder` pattern", so this repo's
placeholder cell reuses that name — there is no gain stage, bias network,
or compensation in either placeholder to have copied.

## Pass device

`Mpass` is `sg13_hv_pmos` (thick-oxide, 3.3 V-class), common-source, source
tied to `VIN`, drain tied to `VOUT`, body tied to `VIN` (the source) — the
standard PMOS body-to-highest-potential practice for a device whose source
rides at the supply rail. This confirms `spec/porting-plan.md` §2.1's
starting hypothesis on device-menu grounds (SG13G2 has a native 3.3 V-class
PMOS, unlike sky130, which forced its own `DR-001` into a 5 V-flavor
device): the hypothesis was **not rejected** by this issue's inspection, so
no departure record is needed here.

**Sizing is a DC-sanity stand-in, not a final answer**: `L=0.5 µm`,
`W=300 µm`, `ng=1`, `m=1` (300 µm total width) — a modest first-cut size
chosen to close the loop for connectivity/ERC purposes, not sized against
any dropout, current-limit, or area target. Do not read this width as a
dropout- or area-sized value; it mirrors how `gf180-ldo`'s own first
design-source issue (#8) flagged its pass-device width as "2 mm, #8's
DC-sanity simplification of the ratified ~4 mm sizing" rather than
presenting it as final.

The confirming screening deck `spec/porting-plan.md` §4 item 1 calls for
has now been run: [`sim/pass-device-screening/`](../sim/pass-device-screening/README.md)
(issue #13) measures `Ron·W`, `Vth` and `Cgate` at the `Vin = 2.10 V` /
`Vout = 1.80 V` dropout point, and terminal voltage/current stress at the
`Vout = 0 V` / `Vin = 3.63 V` continuous-short condition, across the full
`{tt,ss,ff,sf,fs} × {-40,27,125}°C` grid. **Verdict: the `sg13_hv_pmos`
hypothesis is not rejected** — `Ron·W` and the dropout/drain-rating checks
clear with margin — **with one quantified caveat**: at the bare-device,
gate-fully-on worst case (no current-limit loop exists yet to relieve it),
`|Vsg|` reaches `3.63 V` during the continuous-short condition, 10% past the
PDK's stated `3.3 V` maximum `VGS` rating (`libs.doc/doc/SG13G2_os_process_spec.pdf`
p.9) — see that experiment's README for the full finding, the conservative-
bound argument for why this is a bound on the eventual current-limit design
rather than a verdict on a finished circuit, and the implied pass-device
width data (`records/*.csv`) the eventual `Mpass` resizing decision record
will need. Ratifying a decision record (DR-0001) from this finding, and
resizing `Mpass` itself, are both out of scope for issue #13 and are left to
a follow-up.

## Error amplifier

`Xamp` (`ldo_erramp_placeholder.sch`/`.sym`) is a single ideal
voltage-controlled voltage source (`E1`, xschem's generic
`devices/vcvs.sym` — a native SPICE `E` element, not a PDK device),
`OUT = 100000 * (INP - INN)`, referenced to an explicit `VSS` pin (not an
implicit global-ground alias). `INP` is wired to `FB` (non-inverting) and
`INN` to `VREF` (inverting) — the polarity a PMOS common-source pass
device's negative-feedback loop requires: as `Mpass`'s gate (`EAOUT`) rises,
its `Vsg` shrinks and `VOUT` falls, so when `FB` rises above `VREF`, `EAOUT`
must rise to correct `VOUT` back down. This polarity was re-derived directly
from `Mpass`'s own device physics in this schematic, not read off either
sibling's amplifier.

A full amplifier topology decision — bipolar vs. CMOS input stage, on-chip
bandgap vs. external `VREF` — is explicitly out of scope for this issue
(`spec/porting-plan.md` §2.2, §4 item 5). The placeholder's 4-pin interface
(`INP INN OUT VSS`, no `VDD`: an ideal VCVS has no supply/bias dependence to
model) is not a ratified contract — a real amplifier will very likely need a
`VDD` pin (and possibly `EN`), and that pin-list change will be made and
documented when the real amp lands, not assumed here.

That prediction has since been borne out on the *other* branch: the
SG13CMOS5L amplifier's pin list is `INP INN OUT VDD VSS IBIAS` — see
["Error amplifier"](#error-amplifier-1) under "SG13CMOS5L branch". It does
**not** settle anything for SG13G2: DR-0002 binds the SG13CMOS5L branch
only, and `spec/porting-plan.md` §4 item 5 remains open here.

## Reference voltage

`VREF` is a top-level port of `ldo_core` — an external, ideal input, not an
on-chip bandgap (`spec/porting-plan.md` §1.2/§2.2's port-parity default: no
sibling designs or assumes an on-chip reference either). No value is fixed
inside this schematic; a future testbench supplies it.

The feedback divider (`Rtop`=300 kΩ, `VOUT`→`FB`; `Rbot`=300 kΩ, `FB`→`VSS`,
both plain behavioral `res.sym`, not a PDK resistor flavor — deferred to
whichever future issue needs a layout-matched divider, the same allowance
`gf180-ldo` issue #8 made for its own first-cut divider) gives `FB =
VOUT/2`. Assuming an illustrative `VREF = 0.9 V` (chosen only to exercise
the loop; not a spec commitment — `spec/target-spec.md` does not exist yet
in this repo, see "Non-goals" below), this divider ratio would servo `VOUT`
to `1.8 V`, matching `README.md`'s DRAFT output target. The divider's
600 kΩ total (300k + 300k per `design/netlist/ldo_core.spice` lines 7–8;
earlier documentation incorrectly stated 900 kΩ / 2 µA, an arithmetic error
corrected in issue #37) holds its own standing current at `1.8 V / 600 kΩ = 3.0 µA`,
inside the DRAFT `< 30 µA` Iq row. Both the ratio and the assumed `VREF`
value are provisional first-cut choices, not derived from any measurement.

## Non-goals (explicitly out of scope for this issue)

- **Verification.** No `sim/` testbench exists yet; no spec row is
  corner-verified, PVT-swept, or even DC-operating-point-simulated by this
  issue. `xschem netlist -erc`'s connectivity check is the only
  verification performed here.
- **`spec/target-spec.md`.** Drafting a ratified target spec is not this
  issue's job (per this issue's own curator note) — the `README.md` DRAFT
  table is the only spec surface referenced above, and only as an
  illustrative target, not a ratified one.
- **Enable/shutdown, current limit, soft start, compensation network,
  loop-break test points.** None of these exist in `ldo_core` yet. This
  mirrors how `gf180-ldo` decomposed the same pieces across separate issues
  (#9 error amp, #11 current limit + enable, #38 soft start) rather than a
  single all-in-one schematic.
- **Layout, DRC, LVS, PVT corners, Monte Carlo, PEX.** T1 items 2–10 per the
  gap tracker (#5); this issue is item 1 only.
- **The pass-device and error-amp decision records** `spec/porting-plan.md`
  §4 lists as future work (items 1 and 5) — this issue's schematic marks
  both choices as provisional per the sections above, but does not file or
  resolve either record.

## SG13CMOS5L branch (`design/sg13cmos5l/`)

Schematic capture for the SG13CMOS5L port, against the `ihp-sg13cmos5l` PDK
(issue #20, phase 2/4 of the port tracked by #12, Epic `2AMLogic/2am#542`
Phase 5A).

> **PDK re-stamp (issue #155).** The `ihp-sg13cmos5l` PDK is now the
> `IHP-Open-PDK` `dev` subtree at `f7bca326` (was the archived
> `IHP-GmbH/ihp-sg13cmos5l` repository at `607e18d`). All figures quoted below
> were measured against the old pin; which have been re-run on the new pin,
> and how they moved, is in
> [`sim/migration-inventory-155.md`](../sim/migration-inventory-155.md).
> The upstream `rfnmos_minW`/`rfpmos_minW` change (0.15 um to 0.39 um) does not
> touch this design: it instantiates only `sg13_hv_nmos`/`sg13_hv_pmos`,
> `rhigh`/`rsil`/`rppd` and `cap_cmomi`, none of them an RF MOS (`sg13_lv_*`
> RF flavour); no device was resized.

> **Status: PVT-verified and re-compensated (issues #21, #25, #31, #35,
> phases 3–4c) — every ratified spec row passes at all 45 grid points.**
> #35 closed the `res_bcs`/125 °C phase-margin gap #31 found, with a
> single-parameter change: the error amp's Miller cap `Cc` goes
> `w=100u` → `w=170u` (≈3.2 pF → ≈5.5 pF), `Rz`, both bias mirrors and
> `Mpass` all unchanged. Worst corner over
> `{tt,ss,ff,sf,fs} × {−40,27,125}°C × {res_typ,res_bcs,res_wcs}`: phase
> margin 53.87°, gain margin 13.87 dB, PSRR 53.64 dB @ 1 kHz / 33.23 dB @
> 100 kHz, Iq 24.72 µA, dropout 0.24 V — every DC row unchanged from #31
> (byte-identical at all 45 points bar numerical noise), because `Cc`
> carries no DC current. The cost is 4.56 dB of PSRR @ 1 kHz
> margin, which is the bound that set `Cc`'s value rather than a late
> discovery; `Cc` is placed at the geometric centre of its own measured
> pass window (×0.65–×1.52), because `cornerCAP.lib` offers no MoM-cap
> corner spread to sweep and tolerance to a wrong cap value is the only
> robustness that caveat can be given. Both alternative levers — a larger
> `Rz`, and more bias current — were measured over the full grid and
> rejected on evidence:
> [`DR-0005`](../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md).
>
> The pre-#35 status follows, kept because it is what the earlier records
> measured.
>
> **#31 (superseded in part by #35):** #31 crossed the resistor corner with
> the full MOS × temperature grid for the first time (45 points, against
> the post-#28 PDK `rhigh` divider) and found phase margin at
> `43.35°`–`44.48°` at `res_bcs`/125 °C, short of the ratified `≥ 45°` at
> all five MOS corners; every other spec row still passed at all 45 points.
> The cause is `Rz`'s corner spread compounding with its temperature
> coefficient, not the divider conversion (measured directly: that
> contributes `+0.00°`–`+0.01°` at those points). Not relaxed, recorded:
> [`DR-0004`](../spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md).
>
> #21's first closed-loop PVT sweep (the full
> `{tt,ss,ff,sf,fs} × {-40,27,125}°C` grid) found the phase-2 provisional
> sizing this section originally documented missed dropout by 4–7× and
> never reached regulation at all at 4/15 corners, with phase margin
> ≈0.2–0.35° (target 45°) essentially independent of `Cc`/`Rz` sensitivity.
> #25 resized `Mpass` (`300u`→`2800u`) and re-derived the error amp's
> `Cc`/`Rz` compensation and bias currents against that evidence; the
> re-run sweep now **passes every spec row at every corner** — dropout
> 0.20–0.24V (worst `ss/125°C`), load regulation ≤0.025%, phase margin
> 54.4–72.7° worst-case, gain margin 17.1–25.9dB worst-case, PSRR
> 58.2–61.9dB @ 1kHz / 33.8–35.3dB @ 100kHz, Iq 21.9–23.1µA (no load and
> full load both), output accuracy 1.80023–1.80064V. Full spec table,
> before/after evidence, and the pole/zero re-derivation:
> [`sim/ldo-cmos5l-pvt-sweep/README.md`](../sim/ldo-cmos5l-pvt-sweep/README.md),
> [`spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md`](../spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md).
> Layout/DRC/LVS is phase 4 (#22).

### Cells

```
ldo_core_cmos5l                   top level — issue #20
├── ldo_erramp_cmos5l             two-stage Miller-compensated OTA — issue #20
└── ldo_ilimit_cmos5l             current limiter (candidate sizing) — issues #165, #190
```

Cell names are suffixed `_cmos5l` rather than reusing `ldo_core` /
`ldo_erramp_placeholder`. That is deliberate and load-bearing, not
cosmetic: `design/xschemrc` puts **both** `design/` and
`design/sg13cmos5l/` on `XSCHEM_LIBRARY_PATH`, and xschem takes a
`.subckt`'s port list from the *symbol* it resolves by bare name. Shadowed
names would let a bare `ldo_core.sym` reference resolve to the other
branch's symbol depending on search order — silently miswiring or dropping
ports instead of erroring.

### What ratifies this topology

[`spec/decision-records/DR-0002-sg13cmos5l-device-topology.md`](../spec/decision-records/DR-0002-sg13cmos5l-device-topology.md)
(PR #23, closing #19). Both schematics cite it by path in their own header
comments. DR-0002 ratifies device flavours and structure only; it
explicitly leaves sizing, the bias scheme, and the nulling resistor to this
phase, and those choices are flagged as provisional everywhere they appear
below.

### `ldo_core_cmos5l` pinout (in netlist port order)

| Pin     | Dir   | Meaning |
| ------- | ----- | ------- |
| `VIN`   | inout | Supply — the **3.3 V analog rail** |
| `VOUT`  | inout | Regulated output |
| `VSS`   | inout | Ground |
| `VREF`  | in    | External reference input — no on-chip bandgap (DR-0002) |
| `IBIAS` | inout | External bias-current input — **new on this branch**, see below |
| `EN`    | in    | Active-high enable, **added by issue #67** (DR-0008): `EN` = `VIN` regulates, `EN` low holds the pass device off |

`EN` drives `Men`, an `sg13_hv_pmos` pull-up from `EAOUT` to `VIN`, and
`Mbdis`, a 5 µm pull-up on `IBIAS` (DR-0008). The list is now six wide; the
SG13G2 branch keeps its four-port invariant. #68 drew both devices and the
`EN` port in the SG13CMOS5L layout and refreshed its DRC/LVS/ERC reports
against the six-port design; the pre-EN five-port layout reports are
superseded. Post-layout (PEX) performance is still unclaimed.

`ldo_erramp_cmos5l` pinout: `INP INN OUT VDD VSS IBIAS EN`. `VDD` and `IBIAS`
are the two pins the SG13G2 branch's ideal-VCVS placeholder did not need
and which ["Error amplifier"](#error-amplifier) above predicted a real
amplifier would; DR-0002's Consequences section anticipated the same. `EN`
(appended by #89, DR-0008 addendum) is the core's enable, which the
amplifier uses to hold its second-stage gate `G1` at `VSS` while disabled;
the core's own six-port list is unchanged.

`python3 design/netlist.py --design sg13cmos5l --check` asserts both port
lists (and that each cell's `.sym` pin order matches its `.sch` port order),
so a schematic edit that drifts from this interface fails loudly.

### Rails and the Challenge #6 slot budget

The Challenge #6 brief pairs a **1.2 V digital** rail with a **3.3 V
analog** rail. Per DR-0002, this block sits entirely on the analog rail:
`VIN` is that rail, the amplifier's `VDD` is tied to `VIN`, and every
transistor in the hierarchy is an HV (3.3 V-class) flavour —
`sg13_hv_pmos` / `sg13_hv_nmos`, never an LV device. **There is no 1.2 V
node anywhere in this hierarchy.** LV devices are disqualified on ratings,
not on preference: DR-0002's table quotes `BVDSSP013` = −2.2 V worst case
against a 3.3–3.63 V rail and a 1.65 V `VGS` limit.

Against the brief's slot budget, this block claims **no digital control
inputs and no digital test outputs**. It presents `VIN`/`VOUT`/`VSS` plus
two analog lines (`VREF`, `IBIAS`) — so adding the real amplifier cost one
additional analog line versus the SG13G2 placeholder, and nothing else.

### Clean-room provenance

`ldo_core_cmos5l.sch` and `ldo_erramp_cmos5l.sch` were authored from
DR-0002 and this PDK's own device menu — not by copying or mechanically
translating this repo's `design/ldo_core.sch` /
`design/ldo_erramp_placeholder.sch`, and not from either sibling repo's
sources. This is the same discipline ["Clean-room provenance"](#clean-room-provenance)
above records for the SG13G2 schematic, applied here relative to the SG13G2
files in *this* repo.

What is deliberately carried across is **interface convention, not circuit
content**: the `VIN`/`VOUT`/`VSS`/`VREF` port names and order, the
`FB`/`EAOUT` node names, the two-resistor feedback-divider approach, and the
`INP=FB` / `INN=VREF` polarity convention. The polarity itself is re-derived
in each new schematic's header from that schematic's own devices. There is
also nothing to have copied from the placeholder amplifier: it is a single
ideal VCVS with no gain stage, bias network, or compensation.

### Pass device

`Mpass` is `sg13_hv_pmos`, common-source, source at `VIN`, drain at `VOUT`,
body at `VIN` (the source) — DR-0002 Decision (a), the same flavour and
topology `DR-0001` ratified for SG13G2.

**Sizing was resized by #25 from the phase-2 DC-sanity first cut.**
`w=2800u l=0.5u ng=1 m=1` replaces the original `w=300u`, which #21's
closed-loop PVT sweep found missed the 300mV dropout target by 4–7× and
never reached regulation at all at 4/15 corners. `w=2800u` is derived from
`sim/pass-device-screening`'s bare-device implied-width data (worst corner
~2169–2350µm for 300mV/50mA) plus ~20–30% headroom for this closed-loop
bench's discretized dropout-scan step and for interaction with the
re-derived compensation network below; the re-run sweep confirms dropout
0.20–0.24V (worst `ss/125°C`) against the 300mV target. `l=0.5u` is
unchanged and still not arbitrary: the process spec rates HV
`VGS ≤ 3.3 V` only at `LG ≥ 0.5 µm`. Full derivation:
[`spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md`](../spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md).

`DR-0001`'s carried-forward `|Vsg| ≤ 3.3 V` constraint is inherited by this
branch and binds the current-limit loop ([`ldo_ilimit_cmos5l`](#current-limiter-ldo_ilimit_cmos5l),
issue #165), which this constraint is the main open question for.

### Error amplifier

`Xamp` (`ldo_erramp_cmos5l.sch`/`.sym`) is a real two-stage,
Miller-compensated, single-ended-output OTA built entirely from HV devices,
replacing the SG13G2 branch's ideal-VCVS placeholder. Structure, per
DR-0002 Decision (b):

- **Tail** `Mtail` — `sg13_hv_pmos` current source from the rail.
- **Input pair** `Minp`/`Minn` — `sg13_hv_pmos`, `INP=FB` (non-inverting),
  `INN=VREF` (inverting). PMOS because at `VICM ≈ 0.9 V` an HV-NMOS pair is
  at or below its lower ICMR limit *nominally* (DR-0002's hand calculation).
  Issue #21's closed-loop DC sweep converges around this bias point at
  every one of the 15 PVT corners without an input-pair headroom failure,
  but does not include a dedicated ICMR-margin sweep — that remains open.
- **First-stage load** `Mn1`/`Mn2` — `sg13_hv_nmos` mirror, diode-connected
  on the `VREF`-side leg (`Mn1`), first-stage output `G1` taken at the
  `FB`-side leg (`Mn2`).
- **Second stage** `Mn3` — single `sg13_hv_nmos` common-source device,
  source at `VSS`, drain at `OUT`, loaded by the `Mload2` `sg13_hv_pmos`
  current source from the rail.
- **Compensation** — `Cc` (MoM) in series with `Rz` from `OUT` back to `G1`.
- **Pass-gate clamp** (#529, DR-0022) — `Rg` (`rhigh` w=1u l=6u) between
  `Mn3`'s drain and `OUT`, plus three diode-connected `sg13_hv_pmos`
  `Mc1`..`Mc3` (w=30u l=0.5u, body on own source) from the rail to `OUT`, so
  the amplifier cannot pull the pass gate more than 3.3 V below `VIN`.
- **Disable pull-down** (#89) — `Mpd` (`sg13_hv_nmos` w=1u l=1u) from `G1`
  to `VSS`, gated by `ENB` from a local `Minvp`/`Minvn` inverter on `EN`.
  Off when enabled; holds `Mn3` off when `EN` is low, so the disabled supply
  current no longer depends on a floating node (DR-0008 addendum).
- **`VREF` stays an external port.** No on-chip bandgap.

Polarity check, re-derived in the schematic header: `FB` rises → `Minp`
conducts less → the `VREF` leg takes more tail current → `N1` rises → `Mn2`
sinks harder → `G1` falls → `Mn3` conducts less → `Mload2` pulls `OUT` up →
`Mpass`'s `|Vsg|` shrinks → `VOUT` falls. Negative feedback.

#### Judgement calls this phase made that DR-0002 did not

The bias-mirror ratios and the `Cc`/`Rz` compensation network were
re-derived by #25 against #21's closed-loop PVT evidence; see
[`DR-0003`](../spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md)
for the full pole/zero reasoning. These remain first-cut engineering
choices — what the current PVT record supports, not a claim of
optimality:

1. **Bias scheme: an external `IBIAS` current input, mirrored on-block.**
   `Mb0` is a diode-connected `sg13_hv_pmos` from `VDD` whose gate/drain
   node *is* the `IBIAS` pin; `Mtail` (`m=3`, raised from #20's `m=2` by
   #25) and `Mload2` (`m=6`, raised from `m=4`) mirror from it, so an
   external sink of `Iref` sets tail = `3·Iref` and second stage =
   `6·Iref`. Chosen over a `VBIAS` *voltage* port (would not track the
   mirror's `Vsg` over PVT) and over an on-block resistor self-bias
   (current becomes a direct function of the supply — bad PSRR in a
   regulator). An external current input is also the consistent interface
   for a block DR-0002 keeps bandgap-free: the reference is off-block, so
   the bias should be too, and a testbench can sweep it. The higher
   mirror ratios speed up the first/second stage's own `gm` (see item 2)
   while keeping Iq inside budget — confirmed at 21.9–23.1µA (no load and
   full load) against the 30µA target.
2. **Nulling resistor `Rz`: included, and substantially enlarged by #25**
   (`l`: `5.3µm`→`1200µm`, `w` unchanged at the PDK's `rhigh` minimum,
   `1µm`) from the phase-2 textbook `Rz≈1/gm2` first cut. **Issue #21
   found that first cut alone left phase margin essentially zero
   (≈0.2–0.35°, vs. a 45° target) regardless of `Rz`'s corner**
   (`res_bcs`/`res_typ`/`res_wcs`) or `Cc`'s value (`0.5×`–`2×` nominal).
   #25's re-derivation instead uses the enlarged `Rz` (in series with the
   enlarged `Cc` below) to place a deliberate left-half-plane phase-lead
   zero near the loop's unity-gain crossover (empirically ~50–140kHz
   across the PVT grid at this sizing) — a standard technique for
   reclaiming margin when a bare RHP-zero-cancellation estimate is
   insufficient, at the cost of a much larger resistor (implied ~1.2–1.7
   MΩ at `rhigh`'s corner spread, a schematic-level-only 1200:1 aspect
   ratio deferred to phase 4's meandered layout). Re-run: phase margin
   54.4–72.7° worst-case, gain margin 17.1–25.9dB worst-case, both across
   the full 15-corner grid and the Cc-value/Rz-corner sensitivity sweeps
   (`sim/ldo-cmos5l-pvt-sweep/README.md` "Results", tracked as #25).
   **#31 found the cost of that technique**: because the zero's position
   goes as `1/(Rz·Cc)`, it is only as stable as `Rz` is, and `Rz` is an
   `rhigh`. At `res_bcs`/125 °C its sheet rho (`1020/1360` = `0.75×`) and
   its temperature coefficient (`tc1 = −2300e-6` over `98 K` ⇒ `0.795×`)
   compound to `≈0.60×`, moving the zero up out of the crossover region and
   dropping phase margin to `43.35°`–`44.48°` — below the ratified `≥ 45°`.
   #25's sensitivity sweep could not have seen this: it ran the resistor
   corner at `tt/27°C` only, where `res_bcs` costs 8.4° and still passes at
   `59.98°`. Gain margin is *best* at exactly the failing point
   (`29.76 dB`), the signature of a zero that moved rather than a loop that
   lost gain. See
   [`DR-0004`](../spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md);
   re-compensation was deliberately deferred to its own issue rather than
   done inside a verification run.
   **#35 closed that gap without touching `Rz`, and the reason is worth
   keeping**: enlarging `Rz` *does* recover phase margin, but `Rz` also
   sets the loop's high-frequency gain floor — above the zero it passes
   `Cc`'s current straight through — so gain margin falls at the *opposite*
   resistor corner. Measured over the full 45-point grid: `leff`
   1200 µm → 1400 µm costs 1.6 dB of worst-corner gain margin, 1600 µm
   costs 3.1 dB (leaving 0.73 dB of margin), and 1800 µm breaks the
   ratified `GM ≥ 10 dB` row outright. `Cc` moves the same zero with no
   gain-margin cost at all (13.83 → 13.87 dB across a 3.2× `Cc` range), so
   `Cc` is the knob #35 moved and `Rz` keeps #25's value — which also
   leaves #28's drawn forty-stripe meander valid, a consequence of the
   decision rather than its reason
   ([`DR-0005`](../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md)).
3. **`Rz` and the feedback divider are both PDK `rhigh`, and the resistor
   corner is swept, not held.** `cornerRES.lib` gives `rhigh` a real corner
   spread (unlike `cornerCAP.lib`'s `Cc`, which has none at this PDK's pin —
   see the MoM-cap caveat row below). The history of how this was handled is
   worth keeping, because the shortcut is what hid `DR-0004`'s finding:
   issues #21/#25 held the main 15-point grid at `res_typ` and checked the
   resistor spread separately at `tt/27°C` only, on the reasoning that `Rz`
   was the loop's only `rhigh` and the divider — then behavioral `res.sym` —
   was relied on for its *ratio*, not its absolute value. #28 made the
   divider a real `rhigh`; #31 then crossed `cornerRES.lib`'s three sections
   with the whole MOS × temperature grid, and the `res_bcs`/125 °C
   phase-margin miss above appeared immediately. The resistor corner is a
   first-class axis of that experiment from `DR-0004` onward — a future
   record that holds it at nominal is a regression
   (`sim/ldo-cmos5l-pvt-sweep/README.md` "PDK pin, corner naming, and the
   resistor/cap corner axes"). It is still swept *independently* of the MOS
   corner rather than correlated to it: no MOS-corner/R-corner correlation
   convention exists in this repo, and inventing one whose effect would be
   to delete the failing points is not a convention, it is a relaxation.
4. **`Rz`'s body terminal is tied to `VSS`, not the PDK's global `sub!`.**
   These cells are `.subckt`s with an explicit `VSS` pin and no `.global`
   declaration, so `sub!` would netlist as an undeclared, floating local
   node. This is the same "`VSS` is an explicit pin, never an implicit
   global-ground alias" rule the SG13G2 branch already follows.
5. **More bias current is not a usable lever here — a measured negative
   result.** `DR-0003` found that doubling both mirrors (`m=2`/`m=4` →
   `m=4`/`m=8`) bought back the 1 kHz loop gain, and therefore the PSRR,
   that a large `Rz`/`Cc` pair costs. #35 needed exactly that headroom (a
   larger `Cc` is bounded above by `PSRR@1kHz > 50 dB`) and re-tested the
   lever at the only notch sizes the Iq budget admits: `m=4`/`m=8` would
   put worst-corner Iq at ≈30.7 µA, over the ratified `< 30 µA` row, so
   only single notches are available. `Mload2 m=6→7` moves worst-corner
   PSRR @ 1 kHz by **+0.01 dB** for +2 µA of Iq; `Mtail m=3→4` buys
   +1.7 dB but costs 1.4 dB of gain margin, +2 µA of Iq, and nearly
   doubles the number of grid points whose loop gain crosses 0 dB a second
   time near the top of the swept band. Both rejected in favour of `Cc`
   alone
   ([`DR-0005`](../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md)).
6. **Sizing generally** is a DC-sanity first cut for every device #25/#35
   did not touch — `Mb0`/`Minp`/`Minn`/`Mn1`/`Mn2`/`Mn3` keep #20's
   original widths; `Mtail`/`Mload2`'s mirror ratios and `Rz` changed in
   #25, and only `Cc` changed in #35 (see items 1–2 and 5 above, and
   `Mpass` above). `L ≥ 1 µm` on every amplifier device (the HV `VGS ≤ 3.3 V`
   rating needs `LG ≥ 0.5 µm`, and longer channels buy the matching and
   output resistance a micro-power amplifier needs). `ng=1` throughout —
   fingering is a phase-4 layout concern.

| Device | Flavour | Size | Role |
| ------ | ------- | ---- | ---- |
| `Mpass` | `sg13_hv_pmos` | `w=2800u l=0.5u m=1` | pass device |
| `Mb0` | `sg13_hv_pmos` | `w=5u l=2u m=1` | bias mirror reference (gate/drain = `IBIAS`) |
| `Mtail` | `sg13_hv_pmos` | `w=5u l=2u m=3` | tail current source |
| `Minp` / `Minn` | `sg13_hv_pmos` | `w=20u l=1u m=1` | input pair (`FB` / `VREF`) |
| `Mn1` / `Mn2` | `sg13_hv_nmos` | `w=5u l=1u m=1` | first-stage mirror (diode / output leg) |
| `Mn3` | `sg13_hv_nmos` | `w=20u l=1u m=1` | second-stage common source |
| `Mload2` | `sg13_hv_pmos` | `w=5u l=2u m=6` | second-stage current-source load |
| `Cc` | `cap_cmomi` | `w=170u l=30u`, M1–M4 | Miller cap, **≈5.5 pF** (#35; was `w=100u`, ≈3.2 pF) |
| `Rz` | `rhigh` | `w=1u l=28.81u b=39` | nulling/phase-lead resistor, forty stripes, `leff` ≈1200 µm, **≈1.70 MΩ** by the symbol expression (≈1.77 MΩ as simulated — see "Known gaps") |
| `Rtop` / `Rbot` | `rhigh` | `w=1u l=25.43u b=7` each | feedback divider, `FB = VOUT/2` (#28; was a behavioural `res.sym` 300k pair) |

The operating point implied by the sizes above, at `Iref = 2 µA`: 2 µA
mirror reference + 6 µA tail + 12 µA second stage = 20 µA in the
amplifier, plus 2 µA in the divider = **22 µA** nominal, confirmed by
#25's closed-loop sweep at 21.9–23.0µA (no load) and 23.05–23.08µA (full
load, 50mA) across the full PVT grid — comfortably inside
`spec/porting-plan.md`'s 16–26 µA allocation and the ratified <30µA Iq
target at both load points.

`Cc`'s ≈5.5 pF and `Rz`'s ≈1.70 MΩ are computed the same way the
phase-2 values were: `Cc` by the PDK's own display helper
(`libs.tech/xschem/sg13cmos5l_pr/cap_cmomi.tcl`, which reproduces
`cap_cmomi.va`'s low-frequency capacitance, ≈1.09 fF/µm² over an M1–M4
stack, scaled from the original 30µm-square ≈0.95pF figure by area — 3.21 pF
at `w=100 µm`, 5.47 pF at #35's `w=170 µm`); `Rz` by that symbol's own
`value` expression evaluated at `w=1 µm` and the `leff` its `l`/`b` imply
(`rhigh.sym`'s `value=expr_eng(...)`, using `res_typ`'s ≈1360 Ω/sq — the
corner sweep in `sim/ldo-cmos5l-pvt-sweep/records/` shows the real
`res_bcs`/`res_wcs` spread, roughly ≈1.2–1.7 MΩ). Two corrections from
#31's evidence, neither of which changes a drawn value: the *simulated*
`Rz` is ≈1.774 MΩ, not 1.700 MΩ, for the width-offset double-count
described under "Known gaps" below — **confirmed a PDK bug, not an
intentional convention, by issue #36** (`rsil`/`rhigh`/`rppd` all apply the
identical construction, and the foundry's own process spec gives exactly
one Line Width Delta target per device, matched by either application
alone, never their sum); filed upstream as
[`IHP-GmbH/IHP-Open-PDK#1235`](https://github.com/IHP-GmbH/IHP-Open-PDK/issues/1235),
verdict recorded in
[`DR-0006`](../spec/decision-records/DR-0006-rhigh-family-width-offset-double-count.md) —
and that corner spread is not benign —
it is what pushed phase margin below the ratified `≥ 45°` at
`res_bcs`/125 °C
([`DR-0004`](../spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md)),
which #35's wider `Cc` is what closes
([`DR-0005`](../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md)).

### Current limiter (`ldo_ilimit_cmos5l`)

Issue #165, child of #164. Plan:
[`DR-0017`](../spec/decision-records/DR-0017-sg13cmos5l-current-limiter-plan.md)
§1–§3, §5–§6. Pins `VIN VOUT EAOUT IBIAS EN VSS`.

**Instantiated in the core since #190** (operator ruling of 2027-01-01, which
authorised the integration with a compute cap and superseded the #165 ruling
of 2026-10-24 that had landed the cell standalone):

```
Xilim VIN VOUT EAOUT IBIAS EN VSS ldo_ilimit_cmos5l
```

on six nets that already existed in the core, so the core's own six-port
interface is unchanged. `EAOUT` is the one of them that is not a core port —
it is `Mpass`'s gate, which the limiter's clamp pulls towards `VIN` — and that
is why the pre-#190 smoke decks had to wrap the core and the limiter in a
testbench-local subckt derived textually from the core netlist
(`sim/ldo-cmos5l-ilimit/gen_core_with_ilimit.sh`). The integrated
`.subckt ldo_core_cmos5l` body is **byte-identical** to that retired wrapper,
so the three committed smoke records describe exactly this netlist.

`design/netlist.py` no longer carries a `pending_integration` entry for the
cell, which is what turns the cross-cell "is it wired in, with the right
number of nets" invariant on for it.

**Status.** Row 8 (65–80 mA brickwall over PVT, short-survivable) is still
**Open** and nothing here ratifies it. Every size is a DR-0017 §3 *candidate*;
the 72.32 mA figure is the plan's calculation (113 × 1.000 µA × 640), not a
measurement. DR-0017 is accepted for **bounded development** only, by the
operator ruling on issue #165 of 2026-10-19; the 135-point grid, transients,
statistics (#56), terminal stress and thermal survival are all still to do.

**What the #190 campaign measured.** The loop and the unloaded DC state carry
the limiter with no meaningful cost: worst phase-margin change −2.30°, output
accuracy 1.80029 V (Δ ≤ 0.07 mV), no-load Iq +1.49 µA
(`sim/ldo-cmos5l-pvt-sweep/records/20270101-051037-b0823ec0.md`). Startup
*improves* — 30 of 135 points pass, the first passing startup points this
repo has had, and worst-case overshoot falls from 244.9 mV to 63.7 mV
(`…/records/20270101-051836-b0823ec0-startup-grid.csv`). But every graded DC
bench that takes a from-scratch `.op` into an ideal current sink now reports a
second, non-physical DC solution at roughly `VOUT` ≈ −18 V. That is DR-0017
smoke-record **Finding 1**, which
[`dc-root-probe-20270101`](../sim/ldo-cmos5l-ilimit/dc-root-probe-20270101/README.md)
settles: one `.nodeset` card, nothing else changed, and the same deck at the
same corner and load regulates at 1.800241 V. It is a solver artefact of the
cold operating point, not a latch. Re-pinning rows 2/4/5/7 nonetheless needs
those benches to find the regulating root — an initial guess or a conductance
load — which is a change to how a **ratified** row is measured and is parked
for a `spec/` decision record rather than taken here.

How it works, in one paragraph. `Msense` is one more 25 µm finger of the
`Mpass` array (N = 112) and returns its current to `VOUT` through `Rsns`
(20 identical `rhigh` units in parallel). `Mref1/2`, a gate-shared
series-stacked pair of the amplifier's bias-diode geometry, mirror
`IBIAS/2` into `Rref` (32 of the same `rhigh` units in series) to build a
threshold `V(VTH) = VOUT + Iref·Rref`. Because `Rref/Rsns = 32·20` is an
integer at every global resistor corner and temperature, the trip current is
`(N+1)·(IBIAS/2)·640` and the one absolute quantity left is the external
`IBIAS` (excluded at block level, like `VREF` for row 2). A PMOS comparator
with a resistor tail drives a gain stage and `Mclamp`, which pulls `EAOUT`
toward `VIN` until the output current is the limit. With `IBIAS` absent the
threshold is zero and the clamp holds `Mpass` off (the fail-safe direction).
`EN` low parks the limiter (`Men_t`, `Men_co`, `Mcoff`); `Iref` and the
`CLG` load switch off through the core's existing `Mbdis`.

**What was run** (nominal tt / 27 °C / 3.30 V only, local single units;
[`sim/ldo-cmos5l-ilimit/`](../sim/ldo-cmos5l-ilimit/README.md)): a forced-`VOUT`
DC sweep, a closed-loop resistive load sweep and an `EN`-low point. The record
and its caveats, including a failure to converge to the regulating solution
with an ideal current-sink load, are in that README. No corner, Monte Carlo,
transient or stability result exists for the limiter.

**Unresolved by this cell** (DR-0017 §4–§5): sense `Vds` offset and `Iref`
stack ratio, plateau tilt, limiter-loop stability and clamp delay, amplifier
sink contention at `EAOUT`, `|Vsg|` and `|Vds|` stress during a short,
and the `Rsns`/`Rref` thermal-gradient layout requirement (common-centroid,
interdigitated). The unit resistor `l = 7.09 µm` was chosen so the *simulated*
value is 5.0 kΩ at `res_typ`/27 °C (DR-0006: the symbol expression
double-counts the width offset), not DR-0017's `≈ 7.4 µm`. `Ccl` is a
`cap_cmomi` at 22 µm × 22 µm (≈ 0.5 pF at the PDK's nominal, unvalidated
model) and the DC smoke decks replace it with an open circuit.

**Netlisting.** `python3 design/netlist.py --design sg13cmos5l` (needs
xschem ≥ 3.4.7, `klt`, and the PDK the committed netlists were made with;
see "Exporting and checking this branch").

### PDK caveats honoured (evidence rules carried in)

| Caveat | How this branch honours it |
| ------ | -------------------------- |
| **No MIM caps** — `cmim`/`rfcmim` need a layer this PDK forbids | The only capacitor in the hierarchy is `cap_cmomi`, a MoM cap. No MIM symbol is instantiated anywhere. |
| **MoM caps are not validated on CMOS5L silicon** — `cornerCAP.lib` maps every corner/mismatch/stat section to the same nominal model | **Every result that depends on `Cc`'s value is `insufficient-evidence`** — confirmed by issue #21's own reading of `cornerCAP.lib` at this PDK's pin (every section maps to the identical nominal `cap_cmomi` model). That includes every phase- and gain-margin claim about this loop. Selecting a cap corner is a no-op on this PDK, so #21 ran a *value* sensitivity sweep instead (`Cc` width `0.5×`/`1×`/`2×` nominal, at `tt/27°C`): with the phase-2 sizing, phase margin moved between `0.19°` and `0.35°` across that whole range — the near-zero-margin verdict itself did not depend on the uncharacterized `Cc` value. #25 re-ran the same sensitivity sweep at the resized `Cc`/`Rz` and found the PASS verdict holds the same way: phase margin `56.9°`–`76.4°` and gain margin `18.6dB`–`23.5dB` across both the `0.5×`–`2×` nominal `Cc` value sweep and the `res_bcs`/`res_typ`/`res_wcs` `Rz` corner sweep — the qualitative verdict still does not depend on the uncharacterized `Cc` value, even though the exact numbers remain `insufficient-evidence` pending real silicon characterization (`sim/ldo-cmos5l-pvt-sweep/README.md` "MoM-cap (Cc) sensitivity sweep"). **#31 narrowed that PASS**: #25's resistor-corner sensitivity ran at `tt/27°C` only, and crossing the resistor corner with the full MOS × temperature grid shows phase margin falling to `43.35°`–`44.48°` at `res_bcs`/125 °C, below the ratified `≥ 45°` — see [`DR-0004`](../spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md). **#35 restored the PASS and, in the process, gave this caveat a measured number instead of an assertion.** A `{0.5×,1×,2×}` sweep at `tt/27°C` stopped being a meaningful robustness test once `tt/27°C` stopped being near the worst case: at the post-#35 sizing it would report PASS at `0.5×` while `0.5×` in fact misses `PM ≥ 45°` at `res_bcs`/125 °C. So `run_sweep.sh` now also sweeps `Cc`'s width at `ss/125°C` against both binding resistor sections, with the loop-gain *and* PSRR benches at every point, and reports the resulting pass window: **`Cc` may be anywhere from ×0.65 to ×1.52 of its nominal value with every ratified row still met at every point** (bounded below by `PM ≥ 45°`, above by `PSRR@1kHz > 50 dB`). `Cc`'s nominal is placed at the geometric centre of that window precisely because the cap value is the uncharacterized quantity — see [`DR-0005`](../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md) and `sim/ldo-cmos5l-pvt-sweep/README.md` "`Cc` value-tolerance window". The exact numbers remain `insufficient-evidence` pending real silicon characterization; what is no longer assumed is how far wrong the model may be before the verdict changes. |
| **No isolated NMOS** in this PDK's design kit | Honoured by construction: the only NMOS flavour used is `sg13_hv_nmos`. |
| **M1–M4 + TM1 metal stack only** | `Cc` is declared `mmin=1 mmax=4` — an M1–M4 MoM stack. Nothing in this branch's sources or documentation references a second thick top metal. |
| **Bipolar input stage is structurally ruled out** (no HBT; `pnpMPA`'s collector is the substrate and β ≈ 1.1) | No bipolar device is instantiated. DR-0002 §"The installed PDK tree, read directly" is the evidence. |

### Known gaps on this branch

- ~~**The feedback divider is behavioral `res.sym`, not a PDK resistor
  flavour.**~~ **Closed in phase 4a (#28).** `Rtop`/`Rbot` are now real
  `sg13cmos5l_pr/rhigh` instances (`w=1u l=25.43u b=7`, 300.44 kΩ per leg by
  the PDK symbol's own value expression — +0.15 % on the 300 kΩ they replace,
  with the divider ratio exactly 1/2 by construction since both legs are the
  same drawn device). The divider is LVS-visible; see
  `layout/README.md`. ~~**One consequence to carry forward:** the divider now
  carries `rhigh`'s real corner spread, which #21/#25's PVT evidence — taken
  against the behavioural 300 kΩ — predates.~~ **Verified in phase 4b (#31),
  record `20260916-210331-9d3ace1`:** the sweep was re-run against this
  netlist across the full `{tt,ss,ff,sf,fs} × {−40,27,125}°C ×
  {res_typ,res_bcs,res_wcs}` grid, plus a 45-point attribution sweep that
  re-runs the loop-gain bench against a behavioural-300 kΩ divider so the
  conversion's own contribution is *measured* rather than inferred. The
  conversion is harmless, as predicted: its worst contribution anywhere is
  −0.53° of phase margin, −0.19 dB of loop gain and ±1.16 dB of gain margin,
  and at the grid's worst stability points it contributes +0.00°–+0.01°. The
  divider's standing current does become corner-dependent — 1.97 µA–4.82 µA
  against a corner-independent 3.00 µA before — moving no-load `Iq` from
  21.87–22.98 µA to 21.72–24.72 µA, still inside the 30 µA spec everywhere.
  **Two things that run found which this divider is not responsible for**,
  both recorded in
  [`DR-0004`](../spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md):
  phase margin misses the ratified `≥ 45°` row at `res_bcs`/125 °C at all
  five MOS corners (43.35°–44.48°, driven by `Rz`'s corner spread compounding
  with its temperature coefficient — present with the behavioural divider
  too, and invisible to #21/#25 because they swept the resistor corner at
  27 °C only; **closed in phase 4c (#35)** by widening `Cc` to `w=170u`,
  worst-corner phase margin now 53.87°, see
  [`DR-0005`](../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md));
  and the PDK's `rhigh` **symbol value expression and simulation
  model disagree by 4.35 %** (the `w − 0.04 µm` width offset is applied twice
  — once in `resistors_mod.lib`'s subckt, again via the `r3_cmc` card's
  `xw=-0.04`), so the 300.44 kΩ per leg quoted above is the symbol's number
  and 313.5 kΩ is what every simulation has actually used, on this branch's
  `Rz` as much as on this divider. **Chased to a verdict in phase 4d (#36):
  confirmed a PDK bug**, not an intentional convention — `rsil` and `rppd`
  apply the identical construction (own `weff` offset in the subckt, the
  same delta repeated via their own `r3_cmc` card's `xw`), and
  `SG13G2_os_process_spec.pdf` gives exactly one Line Width Delta target
  per device, matched by either application alone, never their sum. Both
  PDK branches share the one bug (`ihp-sg13cmos5l`'s copy of
  `resistors_mod.lib` is a symlink into this same `ihp-sg13g2` file). Filed
  upstream:
  [`IHP-GmbH/IHP-Open-PDK#1235`](https://github.com/IHP-GmbH/IHP-Open-PDK/issues/1235).
  See
  [`DR-0006`](../spec/decision-records/DR-0006-rhigh-family-width-offset-double-count.md).
- ~~**`Mpass` (`w=2800u`) and `Rz` (`l=1200u`) have no floorplanned
  layout.**~~ **Closed in phase 4a (#28).** `Rz` is now declared
  `l=28.81u b=39` (forty stripes; a geometry change, not a resize — `leff`
  moves 1200.000 µm → 1199.896 µm, 0.009 % low, and the simulated device is
  unchanged at 1.700 MΩ), and `Mpass` is drawn as 4 rows × 28 fingers × 25 µm
  = 2800 µm. `ng`/`m` stay `1` in the *schematic* on purpose: the
  row/finger split is a layout decision recorded in
  `layout/sg13cmos5l-ldo_core_cmos5l/generate.py`, and the schematic
  continues to state only the electrical total. DR-0003 records the original
  deferral.
- **No soft start, output capacitor, load, or start-up circuit.** (The
  current limiter exists since issue #165 -- see
  [Current limiter](#current-limiter-ldo_ilimit_cmos5l) -- but is a
  candidate, not a ratified row 8.) `EN` has existed since issue #67 (DR-0008), and a
  committed startup campaign (issue #69; record `20261011-031426-df3f802`,
  re-run for #89's G1 disable pull-down) measures it; its proposed-methodology failures are reported in row 9 of
  [`sim/characterization/characterization-report.md`](../sim/characterization/characterization-report.md).
  Row 9 stays Open. The rest is the same scope boundary as the SG13G2 branch. Note that a
  self-biased mirror needs no start-up circuit only because `IBIAS` is
  externally driven — if the bias is ever moved on-block, start-up becomes a
  real requirement.
- **Install it with the upstream fetcher, not by cloning.**
  `ihp-sg13cmos5l` is the `ihp-sg13cmos5l/` subtree of `IHP-GmbH/IHP-Open-PDK`
  `dev` (commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, tarball sha256
  `5eb6f8a9b0b2ecc4fa08cc30627668406f85b1a97834f278036c43f0c0dbc70b`;
  `sim/pdk-cmos5l.json`). Run klayout-tools' `scripts/fetch-ihp-sg13g2.sh`
  and then `scripts/fetch-ihp-sg13cmos5l.sh` (the second refuses to run
  without the first's sibling and verifies the checksum). The install
  carries a `.fetched-version` marker, not a `.git`; read it to confirm what
  is installed. `.github/workflows/ci.yml` runs `--design sg13cmos5l --check`
  against exactly that install, taking the scripts from an immutable
  klayout-tools commit. (Until issue #155 the PDK was the archived separate
  repository `IHP-GmbH/ihp-sg13cmos5l`; klayout-tools#1929/#2720.)
- **Install shape is a dispatch hazard.** `ihp-sg13cmos5l`'s device symbols
  and HV model cards are *relative* symlinks into a sibling `ihp-sg13g2`
  checkout (`../../../../ihp-sg13g2/...`). Install **both** variants under
  the same `PDK_ROOT` or every device symbol dangles, and the failure looks
  like a missing device rather than a missing sibling PDK. DR-0002 carries
  this forward for phases 2–4; `2AMLogic/klayout-tools#1406` is the upstream
  report.

### Exporting and checking this branch

```bash
python3 design/netlist.py --design sg13cmos5l            # regenerate
python3 design/netlist.py --design sg13cmos5l --check -v # verify + ERC
python3 design/netlist.py --design sg13cmos5l --cell ldo_erramp_cmos5l -v
```

Requirements are the same as the SG13G2 branch (**`xschem` >= 3.4.7**,
**`klt`**), plus an `ihp-sg13cmos5l` install *next to* an `ihp-sg13g2`
install under the same
`PDK_ROOT`. `--design` selects the source directory, the top cell, the
expected port list, and the PDK variant together (see `DESIGNS` in
`design/netlist.py`), so neither branch can be netlisted against the other's
PDK by accident.

In the GUI:

```bash
PDK=ihp-sg13cmos5l xschem --rcfile design/xschemrc \
  design/sg13cmos5l/ldo_core_cmos5l.sch
```

PDK devices on this branch are referenced as `sg13cmos5l_pr/<device>.sym`
(never `sg13g2_pr/`), resolved against `$PDK_ROOT/$PDK/libs.tech/xschem`.
Everything else in ["Working in the GUI"](#working-in-the-gui) below applies
unchanged.

## Exporting the netlist

> SG13G2 branch. For `design/sg13cmos5l/`, see
> ["Exporting and checking this branch"](#exporting-and-checking-this-branch)
> above.

```bash
python3 design/netlist.py            # regenerate design/netlist/*.spice
python3 design/netlist.py --check    # verify committed netlists are current
python3 design/netlist.py --cell ldo_erramp_placeholder -v
```

Requirements: **`xschem` >= 3.4.7** and **`klt`** (klayout-tools; CI
installs the pinned `KLAYOUT_TOOLS_VERSION` release) on `PATH`, plus the
`ihp-sg13g2` PDK installed. `design/netlist.py` resolves the PDK itself
(`PDK_ROOT`/`PDK` env vars, falling back to the usual open_pdks-shaped
search roots: `/usr/share/pdk`, `/usr/local/share/pdk`, `~/share/pdk`,
`~/.ciel`, `~/.volare`) — PDK resolution stays local to the thin wrapper
on purpose (issue #176's ruling: the design, not the caller's
environment, owns which variant each branch netlists against, and the
provenance/`PdkNotFound` handling is this repo's); see
`design/netlist.py`'s own module docstring for the full resolution order
and its relationship to this fleet's `sg13g2-bandgap`/`sg13g2-pll`
`sim/env.sh` convention.

> **Why the version floor:** Ubuntu 24.04's apt package (xschem 3.4.4-1) has
> a `top_is_subckt` regression — it fails to wrap the top-of-invocation cell
> as an active `.subckt`, instead emitting a double-comment-prefixed
> `**.subckt`/`**.ends` pair, even though this file's `xschemrc` sets
> `top_is_subckt 1`. `netlist.py` netlists every cell individually (each
> cell is the "top of invocation" for its own xschem run), so every cell
> hits this — not just `ldo_core` — which is why `--check` fails on an
> otherwise-unmodified worktree with `.subckt <cell> not found in its own
> netlist`. This is the identical regression `2AMLogic/gf180-temp-por` hit
> and fixed (its own issue #89 / PR #95). xschem 3.4.7 does not have this
> defect and reproduces `design/netlist/*.spice` byte-for-byte; there is no
> known-good newer apt/PPA package as of this writing, so CI
> (`.github/workflows/ci.yml`) builds 3.4.7 from source rather than relying
> on the distro package. If your local `xschem --version` is older than
> 3.4.7, do the same: download a
> [3.4.7+ release tarball](https://github.com/StefanSchippers/xschem/releases),
> then `./configure && make && sudo make install`.

Under the hood, per cell, with xschem's electrical rule check enabled,
the export is delegated to klayout-tools' `klt netlist` (issue #176):

```bash
klt netlist design/<cell>.sch -o <tmpdir>/<cell>.spice \
  --rcfile design/xschemrc --pdk <variant> --pdk-root <root> \
  --erc --no-provenance-header
```

`klt` owns the headless xschem invocation (`-n -s -q -x -r`, always):
a real exit status, a wall-clock timeout that escalates SIGTERM ->
SIGKILL across the whole process group (a raw `xschem` call has neither,
and a hung xschem is a known hazard on shared fleet workers), `--erc`
(xschem's `netlist -erc` electrical rule check, surfaced as a non-zero
exit), `--no-provenance-header` (no machine-dependent provenance comment
in the netlist body), and the PDK cross-check against the rcfile.
`design/xschemrc` sets the library path (xschem generic devices → PDK
symbols → `design/`) and, critically, `top_is_subckt 1`: **every** cell —
including the top — netlists as a `.subckt`, never as a flat simulation
deck. Cells here are blocks a future testbench instantiates; the deck
belongs to the testbench.

`netlist.py` then prepends its two-line provenance header, rewrites the
absolute paths xschem records in its `sch_path`/`sym_path` comments to
repo-relative form, and treats any of xschem's undriven-node / open-net /
shorted-node / shorted-pin / missing-symbol messages in klt's captured
diagnostics as a hard failure (`--erc`'s exit-1 behavior is proven by
controls for the undriven-node, overlapped-instance and missing-symbol
classes; the message regex stays as a backstop so no known diagnostic is
dropped). That is what makes the export **deterministic and
ERC-checked**: the same sources produce byte-identical netlists on any
machine, and a broken wire never silently ships.

### What `--check` verifies

1. **Committed netlists are current** — regenerating into a temp directory
   reproduces `design/netlist/*.spice` byte-for-byte. This is simultaneously
   the staleness check and the reproducibility check.
2. **ERC is clean** — see above.
3. **The top-level pinout matches the interface table above** — exact port
   list and order.
4. **Symbol pins match schematic ports**, per cell, in order. xschem takes
   the `.subckt` port list from the *symbol* when one exists, so a symbol
   that has drifted from its schematic silently drops or miswires a port on
   every instantiation.
5. **Every sub-circuit is instantiated in the top level** with the right
   number of nets.

`--check` exits non-zero on any failure and prints the offending diff.

## Using the netlist from a future testbench

`design/netlist/` holds one file per cell:

- `ldo_core.spice` — the whole hierarchy: `ldo_core` plus every sub-circuit
  it instantiates (currently just `ldo_erramp_placeholder`). Include this to
  simulate the block.
- `ldo_erramp_placeholder.spice` — that sub-circuit alone.

```spice
.include design/netlist/ldo_core.spice
Xdut VIN VOUT VSS VREF ldo_core
```

> **Include exactly one of these files per deck.** `ldo_core.spice` already
> contains the sub-circuit definition; including it *and*
> `ldo_erramp_placeholder.spice` redefines the same `.subckt` twice.

Port order is positional in SPICE — take it from the `.subckt` line of the
file you include, or from the symbol pin list, which the check above keeps
in sync.

The SG13CMOS5L branch has its own `design/sg13cmos5l/netlist/` with the same
one-file-per-cell shape — `ldo_core_cmos5l.spice` (whole hierarchy) and
`ldo_erramp_cmos5l.spice` (the amplifier alone). Its top-level port list is
five wide, not four:

```spice
.include design/sg13cmos5l/netlist/ldo_core_cmos5l.spice
Xdut VIN VOUT VSS VREF IBIAS EN ldo_core_cmos5l
```

(six ports since issue #67; tie `EN` to `VIN` for normal regulation.)

A testbench for that branch must also sink a bias current out of `IBIAS`
(see ["Error amplifier"](#error-amplifier-1) under "SG13CMOS5L branch") —
leaving it open starves the amplifier.

## Working in the GUI

```bash
export PDK_ROOT=/path/to/pdk-root PDK=ihp-sg13g2   # or rely on the search roots below
xschem --rcfile design/xschemrc design/ldo_core.sch
```

Conventions:

- **PDK devices are referenced as `sg13g2_pr/<device>.sym`** (e.g.
  `sg13g2_pr/sg13_hv_pmos.sym`), resolved against
  `$PDK_ROOT/$PDK/libs.tech/xschem`. Never write an absolute PDK path into a
  schematic.
- **Generic xschem devices are referenced by bare name** (e.g. `res.sym`,
  `vcvs.sym`, `ipin.sym`, `opin.sym`, `iopin.sym`, `lab_pin.sym`) —
  `design/xschemrc` puts the xschem-install `devices/` directory itself on
  the library path, not just its parent, so the unqualified form resolves.
- **Project cells are referenced by bare name** (`ldo_erramp_placeholder.sym`),
  resolved against `design/`.
- **Connectivity is expressed with net labels** (`lab_pin.sym` placed near a
  device pin, or the `lab=` attribute on an `ipin`/`opin`/`iopin` instance),
  not by relying on wires happening to touch across the schematic.
- **Do not hand-edit `design/netlist/*.spice`.** Edit the schematic and
  re-run the export; `--check` will catch it if you forget.
- **Keep symbol pins and schematic ports in the same order.** When you add a
  port, add it to both the `.sch` and the `.sym`.
- Re-run `python3 design/netlist.py` and commit the regenerated netlists
  with the schematic change, so the netlist in the tree always matches the
  sources.
