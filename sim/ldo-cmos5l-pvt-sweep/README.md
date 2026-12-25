# ldo-cmos5l-pvt-sweep

Per `CLAUDE.md`: **verification is the product, no claim without a
testbench**, PVT corners on every recorded result, and results here are
**append-only evidence** -- a re-run mints a new, timestamped record; nothing
under `records/`, `netlist-snapshots/` or `corners/` is ever edited or
deleted after it lands. This follows the same per-experiment shape
`sim/README.md` establishes and `sim/pass-device-screening/` already uses on
the SG13G2 branch.

## What this is

The **first circuit-level (closed-loop) PVT verification** in this repo, on
either PDK branch. `sim/pass-device-screening/` characterizes `sg13_hv_pmos`
as a bare device; this experiment instantiates the actual
`design/sg13cmos5l/ldo_core_cmos5l.sch` netlist (issue #20: pass device +
real two-stage Miller-compensated OTA error amp) and verifies it against a
spec table re-derived at SG13CMOS5L's rails -- phase 3/4 of the SG13CMOS5L
port tracked by #12 (issue #21).

**This block sits entirely on the Challenge #6 brief's 3.3V analog rail**
(`design/README.md` "Rails and the Challenge #6 slot budget" -- every
device is an HV, 3.3V-class flavour; there is no 1.2V node anywhere in this
hierarchy), so "re-derived at this PDK's 1.2V/3.3V rails" reduces to
re-deriving the SG13G2-branch DRAFT table (`README.md`) at the same 3.3V
input / 1.8V output pair, on this PDK's own devices -- not a rail
translation.

## Benches

Three testbenches, generated from templates by `run_sweep.sh`:

1. **`testbench/tb_dcsweep_cmos5l.spice.tmpl`** -- closed-loop, whole
   `ldo_core_cmos5l` instantiated directly (no flattening). A single nested
   DC sweep (`Vin` 2.00V-3.63V step 10mV, fast/inner axis; `Iload`
   0/12.5m/25m/37.5m/50m A, 5 evenly-spaced points, slow/outer axis) gives:
   - **Iq**: `|i(vin)|` at the `Iload=0` block, `Vin=3.30V` row.
   - **Dropout @ 50mA**: scan the `Iload=0.05A` block from `Vin=3.63V`
     downward for the first point where `VOUT` falls below 99% of the
     1.8V target; `dropout = that Vin - 1.8V`. If regulation is never lost
     across the whole swept range, dropout is reported as
     `> 1.63V` (worse than the sweep's own floor, `dropout_v_50ma_floor`
     in the CSV) rather than fabricated.
   - **Line regulation**: `Iload=0` block, slope of `VOUT` vs `Vin` over
     the Input row's own `{2.97V, 3.63V}` window -- measured at no load,
     not the light-nonzero-load point an earlier draft of this bench
     planned (see the template header for why: Iq itself is only ~17uA and
     does not meaningfully load the divider/pass device differently).
   - **Load regulation**: `Vin=3.63V` (best-case headroom) rows across all
     five `Iload` points -- see "Why Vin=3.63V for load regulation" below.
   - **Feedback-divider standing current** (since issue #31):
     `|i(vdivsense)|` at the `Iload=0` block, `Vin=3.30V` row, plus the
     per-leg resistance it implies. Read off a non-invasive replica of the
     divider -- an ideal unity-gain VCVS copy of `VOUT` driving a
     byte-identical pair of `rhigh` legs through a 0V ammeter -- because
     ngspice cannot report a branch current inside a subcircuit instance
     whose device is an OSDI `r3_cmc`. The replica draws nothing from
     `VOUT` and sits on a disjoint node set, so `Iq` and every other
     measured quantity stay directly comparable to the #21/#25 records.
2. **`testbench/tb_loopgain_cmos5l.spice.tmpl`** -- loop broken at `FB`
   (the feedback-divider node driving the amp's `INP` pin, a MOSFET gate)
   for an AC phase/gain-margin sweep. See "Loop-gain measurement method"
   below for the full derivation of why a plain series voltage-source break
   is valid here (no inductor/capacitor blocking network needed).
3. **`testbench/tb_psrr_cmos5l.spice.tmpl`** -- closed-loop, whole
   `ldo_core_cmos5l`, 1V AC stimulus on `Vin` (`Vref`'s AC component held
   at 0), `PSRR_dB(f) = -20*log10(|v(vout)/v(vin)|)`.

All three share: `VREF=0.90V` DC (the schematic's own illustrative bias,
`design/README.md` "Reference voltage" -- `Rtop=Rbot` by construction gives
`FB=VOUT/2`, so `0.90V` servos `VOUT` to `1.80V`; since #28 both legs are
the same drawn PDK `rhigh`, so that ratio is exactly 1/2 independent of
sheet rho and therefore of the resistor corner), `IBIAS` externally sunk at
`2uA` (the bias point `design/README.md`'s "Judgement calls" section 1
assumes: tail=2x, second stage=4x that reference), `Cout=1uF` (a first-cut
point inside the DRAFT table's `0.33-4.7uF` output-cap window, `ESR=0`).

## Loop-gain measurement method

Breaking a feedback loop for a SPICE AC loop-gain measurement normally
needs an L/C blocking network (a large inductor across the break to
preserve the DC operating point, a large capacitor in series with the AC
injection source to avoid disturbing it) -- **not needed here**, because the
break point (`FB` -> the amp's `INP` pin) sits at a MOSFET gate: zero DC or
AC current flows across it, both before and after the break.

Insert an ideal series source `Vbreak` (`0V` DC, `AC=1`) between `FB` (the
real feedback-divider node, resistively determined by `VOUT`) and `FBAMP`
(the node that actually drives the amp's `INP` pin). Because:

- `FBAMP` carries zero current (its only two connections are `Vbreak` and
  a MOSFET gate), the current through `Vbreak`'s branch is zero at both
  ends, so `FB`'s value is unaffected by the break -- `FB = beta * VOUT(s)`
  exactly as in the unbroken circuit (`beta` = the divider ratio); and
- `VOUT(s) = G(s) * FBAMP(s)` for some forward transfer function `G(s)`
  encompassing the whole amp + pass-device path (`VREF`'s AC component is
  held at 0, so it does not contribute),

algebra gives `FB(s) = T(s) * FBAMP(s)` for the identical loop-gain
transfer function `T(s) = beta * G(s)` an unbroken loop would have --
independent of the injection detail. `T(s)` is therefore read directly off
one AC analysis as the ratio of two node voltages:

```
Loop Gain L(s) = -v(fb)/v(fbamp)
```

(sign flipped from the raw `T(s)` so a healthy negative-feedback loop shows
a large **positive** real `L(0)`, phase near 0 degrees at DC, rolling
toward -180 degrees at the unity-gain crossover -- the standard Bode-plot
convention `phase margin = 180 + phase(L)` at the frequency where `|L|=1`
(0dB) is stated against). Verified against a fully independent circuit
simulator run before committing to this method: the closed-loop DC
operating point (`tb_dcsweep_cmos5l`) and the flattened, loop-broken DC
operating point agree to 5 significant figures (`VOUT=1.800208V` both ways
at `tt/27C`, no load), confirming the break does not perturb the bias
point.

`XMpass`/`XRtop`/`XRbot`/`Xamp`'s instantiation lines in
`tb_loopgain_cmos5l.spice.tmpl` are a byte-for-byte mirror of
`ldo_core_cmos5l`'s subckt body in the generated design netlist (`FB` ->
`FBAMP` on `Xamp`'s first pin, plus the inserted `Vbreak`, excepted).
`run_sweep.sh`'s `assert_loopgain_topology_sync()` diffs the two every run
and aborts loudly if a future schematic edit changes that connectivity, so
this bench cannot silently go stale.

## Loop-gain measurement method -- two-injection (Middlebrook) reconstruction

The single-injection reading above is exact **only if `FBAMP` draws zero AC
current**. That holds at DC and low frequency (a MOSFET gate). At higher
frequency the input-pair gate capacitance, and any Cgd feed-through to the
amplifier output, is no longer negligible. Issue #135 measures the same
break a second way and lets the two answers agree or disagree as they will.

**Method and references.** We use Middlebrook's **general (bilateral)**
two-injection result: R. D. Middlebrook, "Measurement of loop gain in
feedback systems", Int. J. Electronics 38(4):485-512 (1975). Tian,
Visvanathan, Hantgan and Kundert, "Striving for small-signal stability",
IEEE Circuits & Devices 17(1):31-41 (2001), reach the same `T` from a
single test structure. We use the two-run form because the existing break
geometry (`FB -> FBAMP`, a MOSFET gate) already hosts the voltage
injection verbatim. We do not rely on either citation for correctness. The
formula is derived below from the break's two-port, and
`test_loopgain2.py` checks it against a small circuit solved directly by
nodal analysis.

**Two-port at the break.** Cut the `FB -> FBAMP` wire. Port A = `FB` (the
divider node, the *return* side) and port B = `FBAMP` (the amplifier input,
the *forward* side), both against ground. The rest of the circuit is a
linear two-port, with currents flowing *into* it:

```
i_A = y11 v_A + y12 v_B,        i_B = y21 v_A + y22 v_B
```

No assumption is made about `y21` (reverse transmission, e.g. Cgd
feed-through) or about `y22` (the gate loading).

- **Voltage experiment** (`tb_loopgain2v_cmos5l.spice.tmpl`). This is the
  `tb_loopgain_cmos5l` circuit, with `Vbreak FB FBAMP 0 ac 1`, so
  `v_A - v_B = 1` and `i_A + i_B = 0`. It exports the raw complex `v(fb)`
  and `v(fbamp)`. Middlebrook's `Tv = -v_y/v_x`:
  `Tv = -v(fb)/v(fbamp) = (y12 + y22)/(y11 + y21)`. **`Tv` is exactly the
  single-injection `L`.** The polarity of `Vbreak` cancels in the ratio.
- **Current experiment** (`tb_loopgain2i_cmos5l.spice.tmpl`). The loop is
  left **intact** behind a 0 V ammeter `Vmeas FB FBAMP 0 dc 0`, so the
  operating point and the AC loading are those of the unbroken circuit. A
  shunt source `Iinx 0 FBAMP dc 0 ac 1` pushes `ix = 1 A` (AC) into
  `FBAMP`. The ammeter reads the **bridge** current `i_m = i(vmeas)`,
  positive `FB -> FBAMP` (ngspice reports `n+ -> n-` through the source).
  KCL gives the amplifier-side (forward) current `i_x = i_B = 1 + i_m` and
  the forward-oriented return current `i_y = i_m` (`i_A = -i_m`).
  Middlebrook's `Ti = -i_y/i_x`:
  `Ti = -i_m/(1 + i_m) = (y11 + y12)/(y21 + y22)`. The exported vectors
  keep their historical `il_*` names, but the value is `i_m`.
- **Combination** (per frequency, complex):

  ```
  T = (Tv Ti - 1)/(Tv + Ti + 2) = (y12 - y21)/(y11 + y22 + 2 y21)
  1 + T = (y11 + y12 + y21 + y22)/(y11 + y22 + 2 y21)
  ```

  The numerator of `1 + T` is the driving-point admittance of the rejoined
  node, so **`1 + T` vanishes at the closed-loop natural frequencies**. `T`
  counts only the **non-reciprocal** part `y12 - y21` of the transmission
  across the cut. Reciprocal (passive) coupling, such as resistors or
  capacitors bridging the cut, contributes nothing to `T`.
- **Sign.** At DC, `Tv` is large and positive-real for this
  negative-feedback loop, and `Ti` is larger still. `T` therefore needs no
  flip: the repo's convention is `L = T`.
- **Unilateral special case.** Take `y21 = 0`, model the divider side as a
  Thevenin source `T' v_B` behind `Zt`, and the amplifier side as a load
  `Zl`, with `u = Zt/Zl`. Then `T = -T'/(1 + u)`, the **loaded** return
  ratio, and `Tv = u - T'`. The fixture checks that this `T` equals Bode's
  return ratio of the amplifier's controlled source.
- **Bilateral case.** At a bilateral break, `T` is *not* the return ratio of
  any single transistor's gm. The loop gain at such a break is not unique,
  and the fixture shows the difference. `T` is the break-point loop gain
  whose `1 + T` zeros are the closed-loop poles. DR-0014's open-loop
  stability premise applies to `T`'s poles (the zeros of
  `y11 + y22 + 2 y21`). That premise is stated, not verified, as for the
  single-injection traces.

**What the first revision of this PR got wrong (withdrawn).** It published
`L = -T' = -(1 + Hi/Hv)/(1 + Hi)` as "the true loop transfer". That is the
**unloaded** open-circuit transfer: `1 - T'` does not vanish at the
closed-loop poles (`1 - T' + u = 0` there). It also presented
"`L_single - L_two = u`" and a loading-explain bound `|L2 - L1| <= 3|u|` as
evidence. Both hold for any data, because `u` was computed from the same
pair and `u + L_two = -1/Hv = L_single` identically, so they could not
fail. Both are removed. In the fixture, the old formula misses Bode's
return ratio by more than 10 % and fails the closed-loop-pole test
(`test_loopgain2.py`).

**Resolution (export rounding).** The fleet exports carry 9 significant
digits (`%.8e`). Each exported complex value `z` in `{v(fb), v(fbamp),
i(vmeas)}` is therefore exact to `|dz| <= 5e-9 |z|`. Write
`T = (a m - b n)/(2bn - an - bm)`, with `a = v(fb)`, `b = v(fbamp)`,
`m = i_m` and `n = 1 + m`. Per frequency, `loopgain2.py` computes the
first-order bound `res = 5e-9 * sum |dT/dx| |x|`. A sample is **resolved**
iff `|T| >= 10 res` (error <= 10 %, i.e. <= 0.83 dB and <= 5.8 deg). The
fixture checks that the bound covers the actual `%.8e`-vs-`%.17g`
difference.

Above the loop's crossing, `T` is a near-exact cancellation: `Tv Ti -> 1`
wherever the cut network is reciprocal. Rounding dominates there. The
reconstructed trace that `loopgain2.py` writes for the classifier is
therefore the **resolved prefix only**: 1 Hz up to, not including, the
first unresolved sample. Nothing is clamped or invented.

Above the cut, each point reports two numbers:

- `n_resolved_above_cut`: any resolved sample there would be a real
  feature that the cut hides.
- `bound_db_above_cut = max 20 log10(|T| + res)`: an upper bound on `|T|`
  under the rounding model, not a measured level.

ngspice's own solve error is not exported and is assumed to be below the
9-digit rounding.

**Stated tolerances** (enforced per point by `loopgain2.py`, which raises
instead of writing a trace it could not validate):

| Check | Tolerance | What could make it fail |
|---|---|---|
| deck identity: `Tv` (2v deck) vs the control trace (separate deck) | 1e-6 relative, complex, below the control's first 0 dB crossing | a plumbing bug: the 2v circuit IS the control circuit |
| low-frequency agreement: `T` vs the control | `<= res + 1e-2` relative, below f_ugf/10 | `T - Tv = -(1 + Tv)^2/(Tv + Ti + 2)`: it holds only if the independent 2i deck sees `|Ti| >> |Tv|` (a high-Z gate). A wiring/polarity fault or a leaky input gives an O(1) miss (fixture: a resistive input fails it). This tolerance was set in this revision, after the first fleet data had been seen; the observed value is reported |
| orientation | `phase(T at 1 Hz)` within 45 deg of 0 | a reversed shunt source or ammeter lands near 180 deg (fixture) |
| resolution | `abs(T) >= 10 res` per sample | not a pass/fail check: it decides which samples are written |

**Independent fixture** (`test_loopgain2.py`, stdlib only). The circuit is
a gm stage with input capacitance (finite loading), an optional Cgd-like
feed-through capacitor (bilateral), an output pole, and a resistive divider
back to the input. It is solved by modified nodal analysis at any complex
`s`. Its exports are produced the way the fleet benches produce theirs, and
written in the fleet's `%.8e` format. Its truths involve no injection: the
cut network's y-parameters, the closed-loop poles (roots of the intact
nodal determinant), and Bode's return ratio of the gm source. The tests
assert:

- in the loaded unilateral case, reconstructed `T` = return ratio within
  `2 res` at every resolved sample, while `Tv` and the old `-T'` both miss
  it by more than 10 %;
- in the bilateral case, `T` = `(y12 - y21)/(y11 + y22 + 2 y21)`, and `T`
  differs from the return ratio;
- `1 + T` has a simple zero at each closed-loop pole (approached along a
  ray, since `T` is 0/0 exactly at the pole);
- with heavy loading, the fixture's own single injection shows a spurious
  second 0 dB crossing, which the return ratio and the reconstruction do
  not;
- a reversed shunt source or ammeter fails the orientation check; a
  reversed `Vbreak` is harmless; swapped voltage probes fail the deck
  identity; a leaky input fails the low-frequency agreement.

Replacing the formula with the previous revision's `-T'` fails the three
truth tests.

**Bench hygiene.** All three loop-gain templates (single-injection, 2v,
2i) are covered by `run_sweep.sh`'s topology-sync guard. That guard
includes negative controls specific to the two-injection benches:

- ammeter removed;
- ammeter given an AC injection;
- shunt source moved to the divider side;
- shunt polarity flipped;
- ammeter nodes swapped;
- a `Vbreak` smuggled into the intact-loop deck.

`batch_backend.py` accepts only the exact `let` blocks and wrdata vector
lists. It rebuilds the export columns from the rawfile's complex vectors,
and fails closed on any other `.control` shape. The campaign driver is
`run_loopgain2.sh`. It runs on the batch fleet only; `--validate` runs
exactly three tt/27C decks locally as a pre-flight debug probe.

### Result of the two-injection comparison (issue #135, record `20261011-165616-eabde108`)

Diagnostic, schematic-level evidence. Row 10 stays Open and DR-0014 is
unchanged.

**Coverage and provenance.** This is the full 45-point grid (not a
subset), with a 10 GHz ceiling: 135 klt corners in 3 batch requests.

| request | job id |
|---|---|
| control | `klt-sim-22027d34f9eb` |
| voltage injection | `klt-sim-9898ed9d25e0` |
| current injection | `klt-sim-e332268bdc00` |

The three jobs completed in an earlier invocation of the same campaign.
Its post-processing stopped on a `run_loopgain2.sh` bench-name bug, and the
byte-identical requests were re-imported via `--reuse-work`
(`corners/20261011-165616-eabde108/_batch/reused-reports.tsv`). No corner
was simulated locally.

The like-for-like control on today's design bytes matches the historical
single-injection traces of `20261011-070111-5391c68` to 0 dB at all 45
points (`evidence/20261011-165616-eabde108/ctl-vs-baseline.json`).

Artifacts:

- comparison: `records/20261011-165616-eabde108.loopgain2.csv`
- record: `records/20261011-165616-eabde108.loopgain2.md`
- classification: `evidence/20261011-165616-eabde108/row10-margins.{csv,json,md}`

**Supersession within this PR.** The raw fleet exports are unchanged. This
record's *derived* artifacts were regenerated with the corrected method
before merge: the reconstructed `corners/.../loopgain2_*_ac.csv` traces,
the comparison CSV and JSON, the record md and the row-10 classification.
The first revision's numbers came from the unloaded `-T'` with a -300 dB
clamp. They are withdrawn: two-injection PM 53.91 to 77.03 deg, GM 20.56
to 39.13 dB, and 31 pass / 14 ambiguous verdicts. The record never landed
on `main`.

The `netlist-snapshots/` decks the fleet ran were rendered before the
template header comments were corrected. Their circuit and `.control` lines
are byte-identical to today's templates.

| quantity (45 points) | single injection (control, `Tv`) | Middlebrook `T` |
|---|---|---|
| PM, first crossing [deg] | 53.87 .. 76.93 (worst ss/125C/res_bcs) | 53.87 .. 76.78 (same worst point) |
| GM [dB] | 13.84 .. 29.87 (worst ff/-40C/res_wcs) | 18.41 .. 38.26 (same worst point) |
| 0 dB crossings | 2 at every point | 1 at every point (resolved band) |
| second 0 dB crossing [Hz] | 5.94e7 .. 1.79e8 | none in the resolved band |
| last resolved frequency of `T` [Hz] | -- | 6.31e7 .. 7.94e7 |
| loop gain at that frequency [dB] | -2.26 .. +0.22 | -145.4 .. -140.8 |
| loop gain at 1 GHz / 10 GHz [dB] | +0.90 .. +1.65 / +0.40 .. +1.17 | unresolved; `abs(T) <= -144.6` dB (bound) above the cut |
| resolved samples above the cut | -- | 0 at every point |

**Reading.** Each statement below names the evidence that could have
contradicted it.

- **In band, the methods agree.** Below f_ugf/10, `T` and the control
  agree to 6.6e-5 .. 8.3e-4 relative (tolerance 1e-2). `Tv` matches the
  control deck to 5.3e-8 .. 6.1e-8. PM differs by -0.34 .. -0.01 deg.
- **GM is where the gate current matters.** Each method's GM is read at its
  own first -180 deg crossing: 0.78 .. 0.97 MHz for the control, 1.15 ..
  1.78 MHz for `T`. There, `T` is 4.6 .. 8.6 dB further below unity than
  the single injection. The single-injection GM is the conservative
  (smaller) one at every point. This is a measured difference (the 2i deck
  supplies it), not an attribution.
- **No plateau in `T` where it can be resolved.** Up to its cut (63 .. 79
  MHz), `T` falls to -141 .. -145 dB with one 0 dB crossing and no second
  crossing, while the control at the same frequency sits at -2.3 .. +0.2
  dB, heading into its plateau. Above the cut no sample of `T` is resolved
  at any point, and `abs(T) <= -144.6` dB there. A plateau near 0 dB in
  `T` would sit about 145 dB above that bound and would have been resolved.
  So the single-injection plateau and second crossing are absent from
  Middlebrook's loop gain at this break.
- **The fixture shows the same mechanism in a known circuit.** With heavy
  input loading, the single injection reads a spurious second crossing that
  the return ratio does not have.
- **Not claimed:**
  - which physical path makes the single injection read about +1 dB above
    100 MHz. The gate-loading hypothesis is consistent with the data but
    was not separately tested (e.g. against an op-point gate-capacitance
    estimate);
  - anything above 1 GHz (model range unvalidated);
  - `T` above the cut, which is a rounding bound, not a level.

**DR-0014 classification** (`row10_loopgain2.py`, rules unchanged). The
classifier sees only the resolved prefix, so it would judge the ceiling
premise at about 70 MHz rather than 10 GHz. The wrapper therefore reports
every point whose reconstruction is truncated below the sweep ceiling as
`ambiguous`, with reason `reconstruction_unresolved_above_cut`: a pass
becomes ambiguous, and a fail would stay a fail. It also withdraws the GM
above-ceiling bound and leaves the Nyquist bookkeeping `undetermined`.
Result: PM `ambiguous` 45 / 45 and GM `ambiguous` 45 / 45. Still ambiguous
is the honest outcome. No rule, threshold or floor was changed, and no
point was re-judged. Row 10 stays Open, the characterization selection is
untouched (this campaign is not a selection input), and exit 3 remains the
honest non-T1 result.

**Not a tool gap.** The klt client does not leave `report.json` missing: a
missing file cannot come from klt. `batch_backend.py`'s `submit_once`
creates `report.json` and `klt-sim.stderr` itself before klt starts. The
related refusal-wait gap is already filed upstream as klayout-tools #2917.
`cap_refused()` now treats a missing file as a refusal and re-submits to
the fleet. If the first submission had in fact reached the fleet, this can
double-submit. That cost is bounded by the retry budget, and nothing ever
falls back to a local run.

## Why Vin=3.63V for load regulation

The schematic's provisional `Mpass` sizing (`w=300u l=0.5u`,
`design/README.md`: "a DC-sanity first cut ... not sized against any
dropout ... target") does **not** hold regulation at 50mA at every `Vin` in
this sweep -- see "Results" below. `Vin=3.63V` (the best-case, max-headroom
supply point) is the *only* point in the grid where the design stays in or
near regulation across the full load range at most corners, so it is the
cleanest available load-regulation measurement; it is not the nominal
3.30V supply datasheets conventionally use, and that departure is
deliberate, not an oversight.

## PDK pin, corner naming, and the resistor/cap corner axes

Pinned SG13CMOS5L revision: [`sim/pdk-cmos5l.json`](../pdk-cmos5l.json)
(commit `f7bca326` of `IHP-GmbH/IHP-Open-PDK` `dev`, subtree
`ihp-sg13cmos5l/`, since issue #155). **Everything below this line that cites
commit `607e18d` is historical**: those records were generated against the
archived `IHP-GmbH/ihp-sg13cmos5l` repository at `607e18d` (issue #21's pin,
re-verified against that installed checkout at the time) and are listed with
their new-pin disposition in
[`../migration-inventory-155.md`](../migration-inventory-155.md). The
statements that follow describe that historical pin. `cornerMOShv.lib` at this pin is **byte-for-
byte identical** to `ihp-sg13g2`'s own copy (`diff` clean) -- confirming,
directly against the installed model library rather than by assumption,
that the five-corner naming scheme (`mos_tt`/`mos_ss`/`mos_ff`/`mos_sf`/
`mos_fs`) `spec/porting-plan.md` Sec 1.2 already bound for SG13G2 transfers
unchanged to SG13CMOS5L. This is expected, not coincidental:
`design/README.md` "Install shape is a dispatch hazard" already documents
that this PDK's HV device symbols and model cards are relative symlinks
into a sibling `ihp-sg13g2` checkout.

**`cornerRES.lib` and `cornerCAP.lib` do NOT share this five-corner scheme**
-- both use a three-point `{typ, bcs (best case), wcs (worst case)}` axis,
independent of the MOS process corner.

**Resistor corner: crossed in full since issue #31.** Every `(MOS corner,
temperature)` point is run against all three of `res_typ`/`res_bcs`/
`res_wcs`, giving a 45-point main grid. The axis is swept *independently* of
the MOS corner rather than correlated to it: **no established
MOS-corner/R-corner correlation convention exists in this repo** (an
`ss`-process-correlates-with-`res_wcs` mapping would need its own decision
record, argued on foundry data), and crossing the axes in full reports every
combination instead of inventing one. `DR-0004` ratifies this as the
experiment's standing policy -- a future record that holds the resistor axis
at nominal is a regression against it.

*Why it was not always so, and what that cost:* the `#21` and `#25` records
held the main grid at `res_typ` and characterised the resistor spread
separately at `tt/27C` only, via `loopgain_rzsens_{bcs,typ,wcs}`. That was
defensible when `Rz` was the loop's only `rhigh` and the feedback divider
was a corner-independent behavioural 300k pair -- but the separate
experiment ran at one temperature, and the loop's phase-margin failure needs
`res_bcs` *and* `125C` together. Crossing the axes surfaced it immediately.
The `tt/27C` sensitivity experiment is retained (renamed `res_corner`, since
since #28 it moves the divider as well as `Rz`) as a cross-check on the main
grid's new axis, not as the primary resistor evidence.

**Cap corner** is still held at `cap_typ`, for the different and stronger
reason below: selecting a cap corner on this PDK is a literal no-op.

## MoM-cap (Cc) sensitivity sweep

`cornerCAP.lib` at this pin maps **every** `cap_typ`/`cap_typ_mismatch`/
`cap_typ_stat`/`cap_bcs`/`cap_wcs`/`cap_wcs_mismatch` section to the exact
same nominal `cap_cmomi.lib` include (verified directly, not assumed --
see [`sim/pdk-cmos5l.json`](../pdk-cmos5l.json) `pdk_caveats_honoured`).
Per `cap_cmomi.lib`'s own header, this is because the model is **"NOT YET
VALIDATED ON ihp-sg13cmos5l SILICON"**: its coefficients are transferred
from the SG13G2 characterization by layer count, none measured on cmos5l
silicon. A *process-corner* sweep over `Cc` is therefore a no-op by
construction -- `design/README.md`'s own "PDK caveats honoured" table
already anticipated this and said the sweep this issue owes is a **value**
sensitivity sweep, not a corner sweep.

`run_sweep.sh` generates three frozen copies of the design netlist with
`Cc`'s width scaled `{0.5x, 1x (nominal), 2x}` (capacitance scales
~linearly with area for this device, `l` held fixed) and runs the loop-gain
bench against each, at `tt/27C` (`records/*.sensitivity.csv`,
`sweep=cc_value`). These three points are retained unchanged, and are
row-comparable back to the #21 record -- at #21 they showed phase margin
moving only from `0.35deg` (0.5x) to `0.19deg` (2x), i.e. that the
*near-zero* margin of the original compensation was not an artifact of the
uncharacterized `Cc` value.

**Since issue #35 they are no longer the load-bearing evidence for the
robustness claim, and the `Cc` value-tolerance sweep below is.** They run
at `tt/27C`, which was near this loop's worst case until #31 crossed the
resistor corner and found `res_bcs`/125C (DR-0004). At `tt/27C` every spec
row now passes with tens of degrees and dB to spare, so a `{0.5x,1x,2x}`
sweep there would report PASS at `0.5x` while `0.5x` in fact misses
`PM >= 45deg` at `res_bcs`/125C. Reporting that as evidence of robustness
would be a hollow claim.

### `Cc` value-tolerance window (issue #35)

What the uncharacterized-cap caveat actually needs is a measured answer to
"how wrong may the cap value be, in either direction, before a ratified row
fails" -- so `run_sweep.sh` measures exactly that. `Cc`'s width is swept
across `{85, 110, 130, 170, 220, 259, 340}e-6` at **`ss`/125C**, against
**both** resistor sections that hold a worst case (`res_bcs` for phase
margin, `res_wcs` for gain margin), with **both** the loop-gain and PSRR
benches run at every point. Output:
`records/*.cc-tolerance.csv`, plus a table in the record itself.

`Cc` is bounded on both sides by ratified spec rows, which is why both ends
have to be measured:

- **too small** and the `Rz*Cc` phase-lead zero lands above crossover at
  `res_bcs`/125C (where `Rz` has shrunk to `~0.60x`), failing `PM >= 45deg`;
- **too large** and the Miller-split dominant pole -- and with it the 1 kHz
  loop gain that sets PSRR there -- drops far enough to fail
  `PSRR@1kHz > 50dB`.

At the current `w=170e-6` nominal the measured window is
`110e-6`-`259e-6`, i.e. **x0.65 to x1.52** of nominal with every spec row
still met at both binding corners; `85e-6` (x0.50) fails on phase margin
and `340e-6` (x2.00) on PSRR. Both failing widths are kept in the sweep on
purpose -- a tolerance window with no measured ends is not a tolerance
window. `DR-0005` uses this measurement to place the nominal at the
*geometric centre* of the window rather than at the first value that
passed.

Every phase-margin/loop-gain number in `records/*.csv` is still marked
`insufficient-evidence` per issue #21 acceptance criterion 4 -- the
*absolute* numbers are not independently trustworthy pending real silicon
characterization -- but the qualitative verdict does not depend on that
caveat, and now has a measured tolerance band attached to it rather than an
assertion.

## Results (issue #128, loop-gain sweep to 10 GHz -- current)

Question: DR-0014 could not score any row-10 point because no committed
loop-gain trace bounded its 100 MHz sweep ceiling. Does a higher ceiling
change that? Answer: no. The 10 GHz traces are not bounded either, so all 45
points stay `ambiguous` (`ceiling_unbounded`). No rule, threshold or bound
was changed.

Command (batch only; the host runs no SPICE):

    sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --batch --loopgain-ac-max=10g

`--loopgain-ac-max=<f>` (or `SWEEP_LOOPGAIN_AC_MAX`) is the one input. It
defaults to `100meg`, which renders the historical `ac dec 20 1 100meg`
unchanged. It must be an exact power of ten between 1 kHz and 1 THz above the
fixed 1 Hz floor, with 20 points per decade (`ac_sweep.py`, tested by
`test_ac_sweep.py`). It is rendered into `tb_loopgain_cmos5l.spice.tmpl` as
`@@LG_AC_MAX@@`, and the loop-gain row count is derived from it (201 rows at
10 GHz, 161 at 100 MHz). Every loop-gain trace is also checked for its first
and last frequency, so a wrong-range sweep with the right row count fails
screening. The psrr bench keeps `ac dec 20 1 100meg`. The record md states
the ceiling and row count. `--doe-generate` refuses a non-default ceiling.

Record: [`records/20261011-070111-5391c68.md`](records/20261011-070111-5391c68.md)
and its siblings (same file set as the #89 record). It re-ran the full grid
on the same design netlists (core `08a7b857...bae57`, erramp `75ee39ce...56fb4`)
on the EDA batch fleet: 22 `klt sim` requests, all Spot, none reused, 214/214
points passed, completeness OK. Job ids are in
`corners/20261011-070111-5391c68/_batch/backend.json` (the 45-point main
loop-gain request is `g01_loopgain_tt_-40c_rtyp`, job `klt-sim-a559517f5a05`).
Only the loop-gain traces changed: every DC and PSRR column of the PVT csv is
identical to `20261011-051956-eda9285`, and the item-5 DC summary is
byte-identical. In the PVT csv only `n_0db_crossings` and
`phase_margin_worst_deg` differ, because the extended traces have more
crossings.

Measured, 45 of 45 points (`evidence/20261011-070111-5391c68/row10-margins.*`,
written by `row10_record.py`):

| Quantity | Value |
|---|---|
| Loop gain at 1 GHz | +0.90 to +1.65 dB |
| Loop gain at the 10 GHz ceiling | +0.40 to +1.17 dB |
| Change over the last decade | -0.56 to -0.43 dB |
| Phase at 10 GHz | -14.0 to -11.7 deg |
| 0 dB crossings | 2 at every point (first falling, second rising at 59 to 179 MHz) |
| In-band PM (first crossing) | 53.87 to 76.93 deg |
| In-band GM (one -180 deg crossing) | 13.84 to 29.87 dB |
| PM / GM verdicts | 45 ambiguous / 45 ambiguous, all `ceiling_unbounded` |
| Pass / fail / ambiguous | 0 / 0 / 45 for PM and for GM |

Reading. Above the in-band crossing the loop gain comes back up through 0 dB
at 59 to 179 MHz and then flattens near +1 dB with its phase near 0 deg. It
drifts down only about 0.5 dB per decade, so it would take on the order of 20
more decades to reach -10 dB. The ceiling premise cannot be met by raising
the ceiling further, and 10 GHz is already well beyond any frequency at which this repo
has validated the PSP103, `rhigh` or `cap_cmomi` models, so no higher ceiling
was attempted. The values above 1 GHz are numerically complete traces, not
validated physics, and they are not used for any pass.

What this does not show. The flat, phase-near-zero plateau is the signature
DR-0014 and `tb_loopgain_cmos5l` already name for a single-injection break
at a MOSFET gate, but it was not tested here and the cause is not
established. Only a measured two-injection (Middlebrook/Tian) comparison can
say whether it belongs to the circuit or to the measurement. That bench is
filed as separate work; it was not built here.

## Results (issue #89, G1 disable pull-down)

Record cited: [`records/20261011-051956-eda9285.md`](records/20261011-051956-eda9285.md),
with its [`.csv`](records/20261011-051956-eda9285.csv),
[`.sensitivity.csv`](records/20261011-051956-eda9285.sensitivity.csv),
[`.cc-tolerance.csv`](records/20261011-051956-eda9285.cc-tolerance.csv),
[`.delta.csv`](records/20261011-051956-eda9285.delta.csv) and
[`.divider-attribution.csv`](records/20261011-051956-eda9285.divider-attribution.csv).
`214/214` points passed and the completeness matrix is OK, all on the EDA
batch fleet. The design under test adds an `EN` pin to `ldo_erramp_cmos5l`
and an inverter plus a 1 x 1 um NMOS pull-down on `G1`, so `Mn3` is off
when disabled (DR-0008 addendum "G1 disable pull-down"). Core sha256
`08a7b857...bae57`, erramp `75ee39ce...56fb4`; both are stated in the record
md. `EN` is tied to `VIN`, so the pull-down is off in every bench.
`BASELINE_CSV` moved to the #67 record `20261010-025634-60a3e81`, so the
delta table isolates the three added devices.

The added devices change the enabled state by small amounts, all in the
expected direction. Phase margin, gain margin and PSRR @ 100 kHz fall at
every point and no-load Iq rises or stays the same. The largest change per
metric:

| Metric | Largest change vs 60a3e81 | Point |
|---|---|---|
| Phase margin | -0.0021 deg | `sf`/-40C/`res_wcs` |
| Gain margin | -0.0086 dB | `ss`/-40C/`res_wcs` |
| Unity-gain frequency | +8.0 Hz | `ff`/-40C/`res_wcs` |
| DC loop gain | -2.0e-5 dB | `ff`/125C/`res_wcs` |
| PSRR @ 1kHz | -1.1e-5 dB | `fs`/-40C/`res_typ` |
| PSRR @ 100kHz | -1.6e-4 dB | `sf`/125C/`res_wcs` |
| Iq, no load | +0.043 nA | `ff`/125C/`res_wcs` |
| VOUT, no load | -0.84 uV | `ff`/125C/`res_typ` |

Dropout is identical at every point. Line and load regulation move by at
most 1.5e-5 mV/V and 5.7e-7 %. All 45 points still meet every row in the
record's own spec comparison table. That table uses the legacy first-crossing
PM/GM scalars, and it is not the row-10 verdict. Under DR-0014 (proposed),
row 10 PM and GM are each 45 `ambiguous`, 0 pass and 0 fail (reason
`ceiling_unbounded`), the same as for `60a3e81`. The evidence is
`evidence/20261011-051956-eda9285/row10-margins.*`, written by
`row10_record.py`. Each row's worst case is at the same point as
before, the same 15 points have more than one 0 dB crossing, and the `Cc`
tolerance window is unchanged at `110e-6`-`259e-6`. The worst gain margin
is now 13.84 dB (was 13.85) and the worst phase margin 53.87 deg.

Four of the 22 fleet requests (`g00_dcsweep`, `g01_loopgain`,
`g02_loopgain_ressens_bcs`, `g21_loopgain_divattr`) reuse completed reports
from an interrupted first submission (`SWEEP_BATCH_REUSE_WORK`, listed in
`corners/20261011-051956-eda9285/_batch/reused-reports.tsv`). The other 18
were resubmitted.

**Reuse is now bound to input bytes, but these four are not.** The request
text names the design netlist, the model cards and the OSDI binaries by path,
so a byte-identical request alone does not show those files are unchanged.
`batch_backend.py` now writes `inputs.sha256.json` into every group dir when
the group is written: the sha256 of the transitive `.include` / `.lib`
closure of `tb.spice` and `corners.lib` (design netlist included) plus the
OSDI binaries. `--reuse-work` reuses a report only when the earlier group's
inventory equals the current one, and fails closed when the earlier work dir
has none. `test_batch_backend.py` has the negative controls: an in-place edit
of the design netlist, a nested include, a model card or an OSDI binary, with
all four compared text files left identical, is not reused. The earlier work
dir for this record predates the inventory, so the four reports above have no
committed proof of the input bytes they ran against. Indirect evidence
(PM, GM and Iq differ from `60a3e81` at the points of those groups) says they
are post-edit, but it does not prove it.

**Gap closed by appended evidence (issue #132).** Record
`20261011-060305-bcc60e2` re-ran the whole #89 grid on the EDA batch fleet
(`run_sweep.sh --batch`, `KLT_SIM_BACKEND=batch`, no `SWEEP_BATCH_REUSE_WORK`;
`corners/20261011-060305-bcc60e2/_batch/backend.json` has
`"reused_reports": {}`). It was imported unchanged, as new paths only
(`corners/`, `netlist-snapshots/` and `records/` `20261011-060305-bcc60e2*`);
`20261011-051956-eda9285` is untouched. The four groups are fresh jobs,
not the reused ones:

| Group | Reused job in `eda9285` | Fresh job in `bcc60e2` |
| --- | --- | --- |
| `g00_dcsweep` | `klt-sim-bed146f000fe` | `klt-sim-caf90ab0666c` |
| `g01_loopgain` | `klt-sim-31caae6411af` | `klt-sim-9d6f8be563eb` |
| `g02_loopgain_ressens_bcs` | `klt-sim-a6a272d2e5fb` | `klt-sim-8a3dc509fbf2` |
| `g21_loopgain_divattr` | `klt-sim-dbefbd8c9ba9` | `klt-sim-ea2a27022477` |

Comparison with `20261011-051956-eda9285` (done at import time): all 214
per-point `*_dc.csv` / `*_ac.csv` files are byte-identical; the five record
CSVs (`.csv`, `.sensitivity.csv`, `.cc-tolerance.csv`, `.delta.csv`,
`.divider-attribution.csv`) are byte-identical; the record `.md` differs only
in the record id, git sha and timestamp. The four groups' `request.json`
and `corners.lib` match (apart from the scratch work-dir path), all four
reports pass (45/45; g02 3/3), and `backend.json` records the same client
klt, runner klt, engine and staged OSDI sha256 values. The only `tb.spice`
difference is the `/tmp` scratch path of its `.include`. Each of the four
`inputs.sha256.json` records the design core netlist
`08a7b857...bae57`, which is the sha256 of
`design/sg13cmos5l/netlist/ldo_core_cmos5l.spice` on main, plus the model
cards and OSDI binaries the group ran against. So the four reused reports
did measure the current design. The 10 GHz record
`20261011-070111-5391c68` stays the selected characterization source; this
evidence validates the historical 100 MHz record and is not selected.

**Schema disclosure.** `bcc60e2` was produced by an earlier `batch_backend.py`
implementation (commit `bcc60e2` of the #89 rerun branch), not the one on
main. Its `inputs.sha256.json` is nested,
`{"schema": 1, "verified_after_report": true, "files": {path: sha256}}`, and
that implementation fails a group if an input changed while the job ran
(inventory re-hashed after the report returned). Main's implementation writes
a flat `{path: sha256}` dict. The imported bytes are kept as produced and are
not rewritten to look like main's output; migrating the backend to one schema
is out of scope here. Its inventory paths point at an `issue-89` worktree
whose design netlist hashes identically to main's. The derived
`evidence/20261011-060305-bcc60e2/` files from that branch were not imported,
as they were generated against an older base.

The disabled state is not part of this grid. It is in
`sim/ldo-cmos5l-enable/` (DC smoke, tt/27C) and in the off-state samples of
the startup record `20261011-031426-df3f802` (`startup_offstate.py`, all 135
points); see the DR-0008 addendum.

## Results (issue #67, `EN` interface -- superseded by #89 above)

Record cited: [`records/20261010-025634-60a3e81.md`](records/20261010-025634-60a3e81.md),
with its [`.csv`](records/20261010-025634-60a3e81.csv),
[`.sensitivity.csv`](records/20261010-025634-60a3e81.sensitivity.csv),
[`.cc-tolerance.csv`](records/20261010-025634-60a3e81.cc-tolerance.csv),
[`.delta.csv`](records/20261010-025634-60a3e81.delta.csv) and
[`.divider-attribution.csv`](records/20261010-025634-60a3e81.divider-attribution.csv).
`214/214` simulation points passed and the completeness matrix is OK. This is
the first record made with `run_sweep.sh --batch`: every point ran on the EDA
batch fleet, none on the dispatch host (see "Batch backend" below).

The design under test is the #67 core with the active-high `EN` port
(DR-0008), with `EN` tied to `VIN` in all three benches. The core netlist is
sha256 `7953b25b...222cc1` and the erramp is unchanged (`7982d728...c8e38c`).
The record md states both hashes. The before/after/delta table is now
against the last pre-`EN` record, `20260917-023832-7061e8f` (the #35 record
below), at the same `(MOS corner, temperature, resistor section)` point on
both sides.

**The enable devices change nothing measurable in the enabled state.** The
largest change at any of the 45 points is:

| Metric | Largest change vs 7061e8f | Point |
|---|---|---|
| Phase margin | -0.015 deg | `ff`/-40C/`res_wcs` |
| Gain margin | -0.023 dB | `ss`/27C/`res_typ` |
| Unity-gain frequency | -6.7 Hz | `ff`/125C/`res_wcs` |
| DC loop gain | -0.0015 dB | `ff`/125C/`res_typ` |
| PSRR @ 1kHz | -0.0010 dB | `ff`/125C/`res_bcs` |
| PSRR @ 100kHz | -0.0008 dB | `ff`/125C/`res_wcs` |
| Iq, no load | -0.43 nA | `ff`/125C/`res_bcs` |
| VOUT, no load | -0.46 uV | `ff`/125C/`res_wcs` |

Dropout, line regulation and load regulation are unchanged to the printed
precision. All 45 points meet every row in the spec comparison table, and
the same 15 points have more than one 0 dB crossing as before. The `Cc`
tolerance window is unchanged at `110e-6`-`259e-6` (x0.65-x1.52). The binding
points are the same as in the #35 worst-corner summary below. A few ranges
under #35 move in the last printed digit: phase margin is now
53.87-76.93 deg (was 76.94 at the top), gain margin 13.85-29.87 dB (was
13.87-29.89; the worst point, `ff`/-40C/`res_wcs`, keeps a 3.85 dB margin),
and PSRR @ 100kHz 33.23-36.99 dB (was 37.00 at the top). Every other figure
there is unchanged to the digits shown.

What this record does **not** cover: the disabled state (`EN` low), which is
the single-corner smoke evidence in `sim/ldo-cmos5l-enable/` (DR-0008); any
layout, DRC, LVS or extraction of the `EN`-bearing design (#68); and the
Monte Carlo bench, which still instantiates the five-port core (#88).

## Batch backend (`run_sweep.sh --batch`, PR #87)

Dispatch hosts do not run SPICE grids locally. `--batch` keeps every part of
the harness (decks, screening, post-processing, record) and changes one step:
the simulator runs on the EDA batch fleet. `batch_backend.py` turns each
generated per-point deck into a `klt sim --backend batch` request. Its
docstring has the full translation. Points with the same body share one
request (214 points in 22 requests).

- `.lib` cards go into a generated `corners.lib` section, staged with
  `options.stage_model_inputs` from the local PDK install. The
  `.options temp=` line becomes klt's temperature axis.
- **OSDI.** The six local OSDI binaries are staged with every job through
  `options.osdi_preload`, and the current runner image (klt 0.9.0) applies
  that option itself: it materialises the staged binaries on the worker and
  writes its own (absolute-path) `pre_osdi` lines into the per-corner deck
  it runs. The deck-side `.control pre_osdi` preamble this backend carried
  for the klt 0.5.0 image (which ignored the option, klayout-tools#2901)
  was removed in issue #313: on the current image it fails every corner
  with an error-severity `osdi_load_failed` diagnostic beside
  plausible-looking values (job `klt-sim-38b16c3f8b00`). `collect()`
  verifies from the report that the six staged binaries (sha256) are what
  the worker received and preloaded, refuses any corner carrying an
  error-severity diagnostic, and records the verified digests per job in
  `corners/<id>/_batch/backend.json`.
- **Data.** The deck's `wrdata` vectors are rebuilt from the corner's ASCII
  rawfile (`options.waveforms`). Loop gain and PSRR are recomputed from the
  complex node voltages with the templates' own `let` expressions, which must
  match the known text exactly. The output is written in `wrdata`'s
  `% .8e` layout, so `dc_metrics.py`, `item5_evidence.py` and the inline
  post-processing read it unchanged.
- **Validated byte-for-byte.** Six points (all three benches at `tt`/27C/
  `res_typ` and `ss`/125C/`res_bcs`) were run through the backend against
  the pre-#67 templates and netlist. They reproduced the local ngspice-46
  files of record `20260917-023832-7061e8f` exactly. See
  [`backend-validation/20261010-025044/`](backend-validation/20261010-025044/README.md).
- **Sparse corner sets and per-point lines (issue #64).** A request's
  (section, temperature) pairs no longer have to form a cross product. The
  pairs nobody asked for go into klt's `exclude` list, which the 0.5.0
  runner honours. `--variant-lines REGEX` moves matching body lines
  (the DoE's `Iload`/`Cout`/`Resr`) verbatim into each point's own
  `corners.lib` section, so decks that differ only in those lines share one
  request. Only the `--doe-generate --batch` path passes it. The main grid's
  plan is unchanged: 214 points in 22 requests, none of them excluded. The
  results were cross-checked byte for byte on the fleet; see
  [`backend-validation/20261010-variant-lines/`](backend-validation/20261010-variant-lines/README.md).
- A failed submission is reported, and its points are screened as FAILED.
  The backend never falls back to a local ngspice run.
- Provenance for each record is in `corners/<id>/_batch/`: one directory per
  request with `request.json`, `tb.spice`, `corners.lib`, the klt
  `report.json` (`environment.remote.job_id`) and the exact `*.corner.cir`
  each point ran. Rawfiles (~1 MB per corner) are not committed.
  `SWEEP_BATCH_PLAN_ONLY=1 run_sweep.sh --batch` prints the request plan
  without submitting anything.

## Results (issue #35, `Cc` re-compensation -- superseded by #67 above, numerically unchanged)

**Every ratified spec row is met at every one of the 45 grid points.** The
`res_bcs`/125C phase-margin gap #31 found is closed by a single-parameter
change to the error amplifier's Miller cap -- `Cc` `w` `100e-6` ->
`170e-6`, with `Rz`, both bias mirrors, `Mpass` and every other device
unchanged. Full lever study (including the two rejected levers, `Rz` and
the bias mirrors, both measured over the full grid), the derivation of the
value from the measured `Cc` pass window, and the one row that pays for it:
[`spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md`](../../spec/decision-records/DR-0005-sg13cmos5l-cc-recompensation.md).

Record cited: [`records/20260917-023832-7061e8f.md`](records/20260917-023832-7061e8f.md),
with [`.csv`](records/20260917-023832-7061e8f.csv) (45-point PVT x resistor
grid), [`.sensitivity.csv`](records/20260917-023832-7061e8f.sensitivity.csv),
[`.cc-tolerance.csv`](records/20260917-023832-7061e8f.cc-tolerance.csv) (new
-- see "`Cc` value-tolerance window" above),
[`.delta.csv`](records/20260917-023832-7061e8f.delta.csv) and
[`.divider-attribution.csv`](records/20260917-023832-7061e8f.divider-attribution.csv).
`214/214` simulation points passed; completeness matrix OK.

### Spec table at this record

Before/after is against the #31 record at the **same** `(MOS corner,
temperature, resistor section)` on both sides -- same benches, same PDK
pin, same ngspice build -- so the deltas isolate the `Cc` change and
nothing else.

| Parameter | Target | #31 (before) | #35 (this record) | Verdict |
|---|---|---|---|---|
| Output accuracy | 1.8V +/-2% | 1.80023V-1.80066V | 1.80023V-1.80066V | **PASS** (unchanged) |
| Dropout @ 50mA | < 300mV worst corner | 0.20V-0.24V | 0.20V-0.24V | **PASS** (unchanged) |
| Line regulation | < 5 mV/V | 0.162-0.246 mV/V | 0.162-0.246 mV/V | **PASS** (unchanged, no-load only -- see caveat) |
| Load regulation | < 1% over full load | 0.0076%-0.025% | 0.0076%-0.025% | **PASS** (unchanged) |
| Iq, no load | < 30uA | 21.72uA-24.72uA | 21.72uA-24.72uA | **PASS** (unchanged) |
| PSRR @ 1kHz | > 50dB | 58.20dB-61.87dB | 53.64dB-57.37dB | **PASS**, margin down 4.56dB -- the cost, see below |
| PSRR @ 100kHz | > 20dB | 32.58dB-36.81dB | 33.23dB-37.00dB | **PASS** (slightly improved) |
| Stability: phase margin | >= 45 deg worst corner | 43.35deg-73.25deg (**FAIL** 5/45) | 53.87deg-76.94deg | **PASS** (was FAIL) |
| Stability: gain margin | >= 10dB worst corner | 13.83dB-29.76dB | 13.87dB-29.89dB | **PASS** (unchanged) |
| Current limit | 65-80mA brickwall | n/a | n/a | **not implemented** |
| Startup | monotonic ramp, <2% within 3ms | n/a | n/a | **not implemented** |
| Enable/shutdown | -- | n/a | n/a | **not implemented** |

"Unchanged" on the first five rows is meant literally, and that is a result
rather than luck: `Cc` carries no DC current, so every DC-sweep metric (Iq,
dropout, line and load regulation, output accuracy) and the loop's DC gain
are analytically invariant under any change to it. Checked cell by cell
against the #31 CSV: `vout_no_load_v`, `dropout_v_50ma`,
`line_reg_mv_per_v`, `load_reg_pct`, `i_divider_a` and `r_divider_leg_ohm`
are byte-identical at all 45 points, while `iq_a` differs by at most
`1e-13 A` and DC loop gain by at most `0.0004 dB` -- the DC solve's own
numerical noise. Had any of them moved by a physically meaningful amount,
something other than `Cc` would have changed.

### The one row that pays

Worst-corner PSRR @ 1kHz falls `4.56dB`, from `58.20dB` to `53.64dB`
against a `50dB` row -- from `8.2dB` of margin to `3.6dB`. A larger Miller
cap lowers the dominant pole, and the loop gain at 1 kHz *is* what rejects
supply ripple there. This is not a late discovery: it is the bound that set
the value (`DR-0005` decision (b)), and it is why `Cc` is `170e-6` rather
than the `220e-6`-`259e-6` that would have bought another 5-8 degrees of
phase margin. **PSRR @ 1kHz is now the second-tightest row on this block**,
behind gain margin's `3.87dB`; anything that lowers the dominant pole
further has to be checked against it first.

### Worst-corner summary, all 45 points

| Row | Worst value | Binding point | Margin |
|---|---|---|---|
| Phase margin | 53.87deg | `ss`/125C/`res_bcs` | +8.87deg |
| Gain margin | 13.87dB | `ff`/-40C/`res_wcs` | +3.87dB |
| PSRR @ 1kHz | 53.64dB | `ss`/125C/`res_wcs` | +3.64dB |
| PSRR @ 100kHz | 33.23dB | `ff`/27C/`res_bcs` | +13.23dB |
| Iq, no load | 24.72uA | `ss`/125C/`res_bcs` | +5.28uA |
| Dropout @ 50mA | 0.24V | `ss` @ 125C | +60mV |

`res_wcs` was checked explicitly, because a fix that trades one resistor
corner for another is the obvious way to pass this gate dishonestly: phase
margin improves at `res_wcs` too (`tt`/125C: `62.87deg` -> `71.30deg`), and
gain margin -- the row `res_wcs`/cold holds the worst case on -- improves
marginally rather than degrading.

### What changed in the harness

- **New `Cc` value-tolerance experiment** (see above): 7 widths x
  `{res_bcs,res_wcs}` x `{loopgain,psrr}` = 28 points at `ss`/125C, written
  to `records/*.cc-tolerance.csv`. Point count per run goes `186` -> `214`.
- **Before/after/delta re-baselined** from the #25 record to the #31 one,
  and re-keyed on `(corner, temperature, res_section)`. The #25 record held
  the resistor axis at `res_typ`, so it has no `res_bcs`/`res_wcs` rows to
  compare against -- and `res_bcs`/125C is precisely the point at issue.
  The metric list also widened from five metrics to every spec row.
- **`Cc`'s nominal width is now a single `CC_NOMINAL_W` variable**, used by
  both the sensitivity substitution and its FATAL guard, so the two cannot
  drift apart when the value moves again.

## Results (issue #31, PDK `rhigh` divider + full resistor-corner cross -- superseded in part by #35 above)

> **Superseded in part.** This record's Finding 1 (the `rhigh` divider
> conversion is harmless) stands unchanged and is not re-litigated. Its
> Finding 2 -- `PM < 45deg` at `res_bcs`/125C -- is the gap issue #35
> closed; see "Results (issue #35)" above and `DR-0005`. The tables below
> are what this run measured and are not retro-edited.

**The `rhigh` divider conversion is harmless, as #28 predicted. Crossing the
resistor corner, which this run did for the first time, found something
else: phase margin misses the ratified `>= 45deg` row at `res_bcs`/125C, at
all five MOS corners.** Full argument, mechanism, options considered and the
decision not to relax the spec:
[`spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md`](../../spec/decision-records/DR-0004-sg13cmos5l-resistor-corner-stability.md).

Record cited: [`records/20260916-210331-9d3ace1.md`](records/20260916-210331-9d3ace1.md)
(run manifest, before/after/delta tables, the mechanical spec gate, and the
divider-attribution table), with
[`records/20260916-210331-9d3ace1.csv`](records/20260916-210331-9d3ace1.csv)
(45-point PVT x resistor grid),
[`.sensitivity.csv`](records/20260916-210331-9d3ace1.sensitivity.csv),
[`.delta.csv`](records/20260916-210331-9d3ace1.delta.csv) and
[`.divider-attribution.csv`](records/20260916-210331-9d3ace1.divider-attribution.csv).
`186/186` simulation points passed; completeness matrix OK.

### What changed in the harness

This is the first run against the post-#28 design netlist, and the first to
sweep `cornerRES.lib` across the whole grid rather than holding it at
`res_typ`:

- **Resistor corner crossed in full**: `{tt,ss,ff,sf,fs} x {-40,27,125}C x
  {res_typ,res_bcs,res_wcs}` = 45 points x 3 benches. Every point id, every
  snapshot filename and every CSV row names its own section, so no reader
  has to infer which corner produced a number. The axis is swept
  *independently* of the MOS corner, not correlated to it -- this repo still
  has no ratified correlation convention, and crossing in full reports every
  combination rather than inventing one.
- **Divider standing current measured per point**, from a non-invasive
  replica in `tb_dcsweep_cmos5l.spice.tmpl`: an ideal unity-gain VCVS copy
  of `VOUT` driving a byte-identical pair of `rhigh` legs through a 0V
  ammeter. It loads neither `VOUT` nor `i(vin)`, so `Iq` stays directly
  comparable to the #21/#25 records.
- **Divider attribution sweep**: the loop-gain bench re-run at all 45 points
  with the divider swapped *back* to the pre-#28 behavioural 300k pair and
  everything else held identical, so `Rz`'s corner spread cancels and what
  is left is the conversion's own contribution.
- **Mechanical spec gate**: the record now evaluates the root `README.md`
  spec table against its own CSV, so a record cannot claim a PASS its data
  contradicts.
- **`Warning: singular matrix` is no longer treated as a failure.** ngspice
  emits it while walking its own convergence-aid ladder and then reports
  `Dynamic gmin stepping completed` and a converged result; 9 of this grid's
  points do so (the #21/#25 runs never did -- the `rhigh` divider adds
  internal nodes to the DC solve). They are counted and named in the record
  rather than discarded. To keep this from being a net loosening, the pass
  criterion also gained a *positive* check it never had: every point must
  have written exactly the row count its own analysis statement implies.

### Finding 1: the divider conversion itself is harmless

Measured, not argued -- the attribution sweep above, across all 45 points:

| Metric | Worst contribution of the `rhigh` conversion |
|---|---|
| Phase margin | `-0.53deg` (at `ff`/-40C/`res_wcs`); `>= -0.31deg` at `res_typ` |
| Gain margin | `+/-1.16dB` |
| DC loop gain | `-0.19dB` |
| PSRR @ 1kHz | below display resolution at `res_typ` |

At the five points that miss the phase-margin spec, the conversion's
contribution is `+0.00deg` to `+0.01deg` -- it is not a contributor there.

What the conversion does change is the divider's own standing current: a
corner-independent `3.00uA` before (an ideal 600k across 1.8V) becomes
`1.97uA`-`4.82uA` across the PVT x resistor grid. Total no-load `Iq` moves
from `21.87-22.98uA` to `21.72-24.72uA` -- still inside the `30uA` spec at
every point.

### Finding 2: PM < 45deg at `res_bcs`/125C

| MOS corner @ 125C | `res_bcs` | `res_typ` | `res_wcs` |
|---|---|---|---|
| `tt` | **43.93deg** | 54.91deg | 62.87deg |
| `ss` | **43.35deg** | 54.35deg | 62.42deg |
| `ff` | **44.48deg** | 55.45deg | 63.31deg |
| `sf` | **44.19deg** | 55.18deg | 63.09deg |
| `fs` | **43.65deg** | 54.64deg | 62.65deg |

Five of 45 points, short by `0.5deg`-`1.7deg`. Every other spec row passes
at all 45 points. `Rz` -- not the divider -- is the mechanism: at
`res_bcs`/125C its sheet rho (`1020/1360` = `0.75x`) and its temperature
coefficient (`tc1=-2300e-6` over `98K` => `0.795x`) compound to `~0.60x`,
moving its nulling zero up in frequency so the phase boost arrives too late
at crossover. Gain margin is *best* at exactly that point (`29.76dB`),
which is the signature of a zero that moved rather than a loop that lost
gain; `res_wcs` moves the same knob the other way and improves phase margin.

No earlier record could have caught this: #21/#25 held the main grid at
`res_typ` and swept the resistor corner at `tt`/27C only, where `res_bcs`
costs `8.4deg` and still passes comfortably (`59.98deg`). The failure needs
the resistor corner *and* 125C together.

**The spec is not relaxed.** Per CLAUDE.md, the `PM >= 45deg` row stands as
ratified; DR-0004 records the narrowed verdict and defers re-compensation to
its own issue rather than changing `Cc`/`Rz` inside a verification run.

### Spec table at this record

| Parameter | Target | #25 (pre-conversion, `res_typ` only) | #31 (this record, 45-point grid) | Verdict |
|---|---|---|---|---|
| Output accuracy | 1.8V +/-2% | 1.80023V-1.80064V | 1.80023V-1.80066V | **PASS** |
| Dropout @ 50mA | < 300mV worst corner | 0.20V-0.24V | 0.20V-0.24V | **PASS** |
| Line regulation | < 5 mV/V | 0.162-0.245 mV/V | 0.162-0.246 mV/V | **PASS** (no-load only -- see caveat) |
| Load regulation | < 1% over full load | 0.0076%-0.025% | 0.0076%-0.025% | **PASS** |
| Iq, no load | < 30uA | 21.87uA-22.98uA | 21.72uA-24.72uA | **PASS** |
| Divider standing current | (not a spec row; part of Iq) | 3.00uA, corner-independent by construction | 1.97uA-4.82uA | n/a (newly measurable) |
| PSRR @ 1kHz | > 50dB | 58.21dB-61.85dB | 58.20dB-61.87dB | **PASS** |
| PSRR @ 100kHz | > 20dB | 33.82dB-35.28dB | 32.58dB-36.81dB | **PASS** |
| Stability: phase margin | >= 45 deg worst corner | 54.40deg-72.72deg | 43.35deg-73.25deg | **FAIL** at 5/45 points, all `res_bcs`/125C -- see DR-0004 |
| Stability: gain margin | >= 10dB worst corner | 17.07dB-25.87dB | 13.83dB-29.76dB | **PASS** |
| Current limit | 65-80mA brickwall | n/a | n/a | **not implemented** |
| Startup | monotonic ramp, <2% within 3ms | n/a | n/a | **not implemented** |
| Enable/shutdown | -- | n/a | n/a | **not implemented** |

The MoM-cap (`Cc`) `insufficient-evidence` caveat below still applies to
every loop-gain and margin number in this table, unchanged: `cornerCAP.lib`
maps every section to the same nominal `cap_cmomi` model at this PDK's pin.
The `Cc`-value sensitivity sweep was re-run at this record
(`sweep=cc_value`: phase margin `56.72deg`-`76.24deg` at `tt`/27C over the
`0.5x`-`2x` width range), and, as before, the qualitative verdict does not
depend on that caveat.

### PDK observation: `rhigh`'s symbol expression and its model disagree by 4.35%

This record's directly-measured per-leg divider resistance is **313.5 kOhm**
at `res_typ`/27C. `rhigh.sym`'s own `value` expression -- the source of the
`300.44 kOhm` figure `design/sg13cmos5l/ldo_core_cmos5l.sch`'s header and
`design/README.md` both quote -- gives `300.44 kOhm`. The difference is the
width offset applied twice: `resistors_mod.lib`'s `rhigh` subckt narrows the
width once (`weff = w - 0.04e-6`) and hands `W=weff` to the `r3_cmc` model
card, whose own `xw=-0.04` narrows it again. Every `rhigh` on this branch is
affected, `Rz` included (1.700 MOhm by the expression, `~1.774 MOhm` as
simulated). It is **not** a change introduced here -- the #21/#25 records
simulated the same model -- so no earlier result moves; see DR-0004's
"Separate observation" section.

## Results (issue #25, post-resize -- superseded in part by #31 above)

> **Superseded in part.** This section's evidence remains valid for what it
> measured -- the `res_typ` slice of the grid, against the pre-#28
> behavioural divider. Its "every spec row passes at every corner" headline
> does **not** survive the resistor-corner cross issue #31 ran: see
> "Results (issue #31)" above and DR-0004. The sizing and compensation
> topology DR-0003 ratified are unchanged and still correct everywhere
> except `res_bcs`/125C.

**Every spec row now passes at every corner.** Issue #25 resized `Mpass`
and re-derived the error-amp's `Cc`/`Rz` compensation network and bias
currents against the pre-resize evidence below (full derivation:
[`spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md`](../../spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md)),
then re-ran this same unmodified harness against the resized schematic.

Record cited: [`records/20260916-112842-c25ff53.csv`](records/20260916-112842-c25ff53.csv)
(main 15-point PVT grid) and
[`records/20260916-112842-c25ff53.sensitivity.csv`](records/20260916-112842-c25ff53.sensitivity.csv)
(Cc-value / Rz-corner sensitivity) -- see
[`records/20260916-112842-c25ff53.md`](records/20260916-112842-c25ff53.md)
for the full run manifest. `51/51` simulation points passed (ngspice exit
0, no convergence/model-load errors); completeness matrix OK.

| Parameter | Target | Before (#21, pre-resize) | After (#25, this record) | Verdict |
|---|---|---|---|---|
| Output accuracy | 1.8V +/-2% | 1.80022V-1.80040V | 1.80023V-1.80064V | **PASS** |
| Dropout @ 50mA | < 300mV worst corner | 1.29V-1.83V, 4/15 corners never regulate | 0.20V-0.24V (worst `ss/125C`), all corners regulate | **PASS** (was FAIL) |
| Line regulation | < 5 mV/V | 0.151-0.200 mV/V | 0.162-0.245 mV/V | **PASS** (no-load only -- see caveat below) |
| Load regulation | < 1% over full load | 0.021%-248%, 4/15 corners fail | 0.0076%-0.025% | **PASS** (was FAIL) |
| Iq, no load | < 30uA | 16.94uA-16.99uA | 21.87uA-22.98uA | **PASS** (higher due to raised bias currents, still well under target) |
| Iq, full load | < 30uA | not separable from the dropout failure | 23.05uA-23.08uA | **PASS** (newly measurable and passing) |
| PSRR @ 1kHz | > 50dB | 65.9dB-69.3dB | 58.21dB-61.85dB | **PASS** (reduced margin -- see DR-0003 "PSRR trade-off") |
| PSRR @ 100kHz | > 20dB | 35.8dB-40.6dB | 33.82dB-35.28dB | **PASS** |
| Stability: phase margin | >= 45 deg worst corner | 0.19deg-0.35deg | 54.40deg-72.72deg | **PASS** (was FAIL) |
| Stability: gain margin | >= 10dB worst corner | 4.0dB-5.4dB | 17.07dB-25.87dB | **PASS** (was FAIL) |
| Current limit | 65-80mA brickwall | n/a | n/a | **not implemented** (`design/README.md` "Known gaps": no current-limit circuit exists on this branch) |
| Startup | monotonic ramp, <2% within 3ms | n/a | n/a | **not implemented** (no soft-start circuit) |
| Enable/shutdown | -- | n/a | n/a | **not implemented** (no `EN` pin on this branch) |

Cc-value (`0.5x`-`2x` nominal) / Rz-corner (`res_bcs`/`res_typ`/`res_wcs`)
sensitivity, re-swept at the new nominal, `tt/27C`: phase margin
56.9deg-76.4deg, gain margin 18.6dB-23.5dB across both sweeps -- the PASS
verdict holds across the full sensitivity range tested, mirroring the
same "verdict does not depend on the uncharacterized `Cc` value" reasoning
the pre-resize FAIL verdict established (`cornerCAP.lib` still maps every
corner/mismatch/stat section to the same nominal `cap_cmomi` model at this
PDK's pin, so the *exact* numbers above remain `insufficient-evidence`
pending real CMOS5L MoM-cap silicon characterization, even though the
qualitative PASS verdict does not depend on that caveat).

**Line-regulation caveat**: measured at no load only (see "Benches" above
for why) -- unchanged from the pre-resize record.

No spec row required relaxation to reach this result, per CLAUDE.md's rule
that verification results are never relaxed to pass.

## Results (issue #21, pre-resize -- historical, kept for evidence provenance)

**This section is preserved unmodified as the append-only record of the
first verification pass** (`sim/` results are append-only evidence per
CLAUDE.md) -- the sizing it describes no longer matches the current
schematic; see "Results (issue #25, post-resize)" above for the current
state.

Record cited throughout: [`records/20260916-083154-7aa1d3f.csv`](records/20260916-083154-7aa1d3f.csv)
(main 15-point PVT grid) and
[`records/20260916-083154-7aa1d3f.sensitivity.csv`](records/20260916-083154-7aa1d3f.sensitivity.csv)
(Cc-value / Rz-corner sensitivity) -- see
[`records/20260916-083154-7aa1d3f.md`](records/20260916-083154-7aa1d3f.md)
for the full run manifest (PDK/ngspice versions, corner matrix, links).
`51/51` simulation points passed (ngspice exit 0, no convergence/model-load
errors); completeness matrix OK.

**Headline finding: the schematic's provisional sizing (both `Mpass` and
the error-amp's `Cc`/`Rz` compensation network, both explicitly flagged as
DC-sanity first cuts, never sized against a target, in `design/README.md`)
does not hold up under closed-loop PVT verification.** This is the expected
outcome of a first verification pass on unratified sizing, not a surprise
finding, and it is recorded here in full per CLAUDE.md's rule that
verification results are never relaxed to pass.

### Spec table, re-derived at this PDK's 3.3V analog rail

Verdict legend: **PASS** (met at every corner in the 15-point grid),
**FAIL** (missed at one or more corners, worst-corner value cited),
**insufficient-evidence** (the PDK caveat this row's own value depends on
has not been resolved yet), **not implemented** (no such circuitry exists
in this schematic increment -- `design/README.md` "Non-goals" / "Known
gaps").

| Parameter | Target (`README.md` DRAFT, port-parity baseline) | Result (this record) | Verdict |
|---|---|---|---|
| Output accuracy | 1.8V +/-2% | 1.80022V-1.80040V no-load, all corners (regulator-only, `VREF` ideal -- port-parity caveat, `spec/porting-plan.md` Sec 1.2) | **PASS** |
| Dropout @ 50mA | < 300mV worst corner | 1.29V-1.83V at 11/15 corners; **never reaches regulation** within the swept `Vin` range (> 1.63V) at `tt/125C`, `ss/27C`, `ss/125C`, `fs/125C` | **FAIL** (every corner; ~4-6x over target even at the best corner) |
| Line regulation | < 5 mV/V | 0.151-0.200 mV/V, no load, all corners | **PASS** (no-load only -- see caveat below) |
| Load regulation | < 1% over full load | 0.021%-248% at `Vin=3.63V` (best-case headroom); 11/15 corners stay under 1% (0.02%-0.63%) with comfortable margin, but the same 4 corners that never reach dropout regulation (`tt/125C`, `ss/27C`, `ss/125C`, `fs/125C`) also fail here (25%-248%) | **FAIL** (4/15 corners; worst-corner value governs the row verdict) |
| Iq, no load | < 30uA | 16.94uA-16.99uA, all corners | **PASS** |
| Iq, full load | < 30uA | not cleanly separable from the load-regulation failure above (several corners never reach a stable 50mA operating point to measure quiescent draw against) | **insufficient-evidence** |
| PSRR @ 1kHz | > 50dB | 65.9dB-69.3dB, all corners | **PASS** |
| PSRR @ 100kHz | > 20dB | 35.8dB-40.6dB, all corners | **PASS** |
| Stability: phase margin | >= 45 deg worst corner | 0.19deg-0.35deg (Cc-value and Rz-corner sensitivity range included), all corners/points tested | **FAIL** (every corner; essentially zero margin) -- **insufficient-evidence** on the exact number (MoM-cap `Cc` caveat), but the FAIL verdict itself does not depend on that caveat (see "MoM-cap sensitivity sweep" above) |
| Stability: gain margin | >= 10dB worst corner | 4.0dB-5.4dB, all corners/points tested | **FAIL** (every corner) -- same insufficient-evidence caveat on the exact number as phase margin |
| Current limit | 65-80mA brickwall | n/a | **not implemented** (`design/README.md` "Known gaps": no current-limit circuit exists on this branch) |
| Startup | monotonic ramp, <2% within 3ms | n/a | **not implemented** (no soft-start circuit) |
| Enable/shutdown | -- | n/a | **not implemented** (no `EN` pin on this branch) |

**Line-regulation caveat**: measured at no load only (see "Benches" above
for why); the DRAFT target does not itself specify a load point for this
row, but a load-dependent line-regulation number cannot be produced
honestly given the load-regulation failure already documented -- this is
noted rather than silently omitted.

### Binding corners

- **Dropout**: worst among the corners that do reach regulation is
  `sf/125C` (1.83V dropout), `fs/27C` (1.82V) close behind; four corners
  never reach regulation at all within the swept range and are strictly
  worse.
  Slow-and-hot corners (matching `sim/pass-device-screening`'s own binding-
  corner finding for the bare `sg13_hv_pmos` device) dominate, as expected.
- **Load regulation**: `ss/125C` is catastrophic (248% -- `VOUT` collapses
  to `-2.67V` at `Vin=3.63V`/`Iload=50mA`, a real consequence of driving an
  ideal current-sink load harder than the pass device can supply at this
  corner, not a simulation artifact -- independently reproduced in a
  standalone `.op` run outside the sweep).
- **Stability**: phase margin is essentially flat (~0.19-0.35 degrees)
  across every corner and every Cc/Rz sensitivity point tested -- this is
  not a corner-dependent marginal case, it is a compensation network with
  no margin budget at any point tested.

## Why this is still a useful record, not a wasted run

Per `spec/porting-plan.md` Sec 1.3's own framing (gf180-ldo's compensation
work took ten decision records of negative results before the loop was
actually stable across PVT), a first verification pass finding real gaps in
unratified, explicitly-provisional sizing is the expected, useful outcome
-- it is the concrete input the next sizing pass needs (implied pass-device
widths from `sim/pass-device-screening`'s own dropout data already
independently predicted this: `sim/pass-device-screening/records/20260909-220347-ed18110.csv`'s
`w1u_l0.5u` rows imply `1135um-2169um` for `300mV`/`50mA`, 4-7x the
schematic's drawn `300um` -- this experiment's closed-loop dropout failure
is consistent with, and adds circuit-level confirmation of, that earlier
bare-device finding).

#25 is the resizing pass this evidence motivated (`Mpass` width, and the
`Cc`/`Rz` compensation network) -- see "Results (issue #25, post-resize)"
above for the outcome; it was out of scope for this original
verification-only phase, and is captured in full in
[`DR-0003`](../../spec/decision-records/DR-0003-sg13cmos5l-mpass-resize-and-compensation.md).

## T1 item 5 evidence derivation and coverage inventory (issue #55)

`item5_evidence.py` re-derives, with no simulator and no PDK, from the
committed raw DC grids of record `20261010-025634-60a3e81`
(`corners/20261010-025634-60a3e81/dcsweep_*_dc.csv`, 45 independent MOS x
temperature x resistor points; the `EN` design, PR #87). Until #67 it read
record `20260917-023832-7061e8f`. That record's outputs under
`evidence/20260917-023832-7061e8f/` are kept unchanged as history.

- the record's own DC columns (it **fails** if they do not reproduce, so the
  raw grid and the committed record CSV cannot silently disagree);
- informational summaries the record never reported: full-load Iq (load
  current excluded: `|i(Vin)| - Iload`, Vin = 3.30 V), line regulation at each
  of the five swept loads, load regulation at 2.97 / 3.30 / 3.63 V. A value is
  *valid* only if both end points are within 1 % of 1.8 V; invalid, truncated
  or missing points stay in the counts;
- a ten-row coverage inventory against DR-0007.

```bash
python3 sim/ldo-cmos5l-pvt-sweep/item5_evidence.py           # write
python3 sim/ldo-cmos5l-pvt-sweep/item5_evidence.py --check   # byte-compare (CI)
python3 sim/ldo-cmos5l-pvt-sweep/item5_grid.py --check       # same, shared grid contract (CI)
python3 -m unittest discover -s sim/ldo-cmos5l-pvt-sweep -p 'test_*.py' -v
```

Grid completeness (#120): the live sweep and this analysis apply one
contract, `dc_grid.validate_file`. It checks for exactly five Iload blocks, each
with the full 2.00..3.63 V / 10 mV Vin sequence, and requires every value to be
finite. `item5_evidence.py` is pinned by sha256 in its own landed outputs, so
it is not edited. Instead, `item5_grid.py` rebinds its `split_blocks` to the
shared validator and runs it unchanged, which yields the same bytes. CI runs
both checks.

The one exception is the output location. When a hashed input changes without a
new sweep (DR-0007 on #318), the derivation is written to a new directory,
`evidence/<record-id>/<evidence-id>/` (`EVIDENCE_ID` in `item5_evidence.py`),
and `sim/characterization/selection.json` selects it. Current:
`evidence/20261011-070111-5391c68/20261225-151824-48200fb/`. Earlier outputs
are left unchanged.

Outputs: `evidence/20261010-025634-60a3e81/{coverage-inventory.json,
coverage-inventory.md,dc-informational-summary.csv}`; inputs and their sha256
are listed in the JSON. `dc_metrics.py` is the DC parser extracted from
`run_sweep.sh`'s inline Python so both read the grid identically.

What this is **not**:

- It is not a `klt sim` envelope. The raw grid comes from `klt sim` batch
  requests (`run_sweep.sh --batch`), but those requests declare no limits, and
  the metrics are reduced outside klt, so they are measurement runs, not a
  corner-matrix envelope graded against the ratified spec. **The graded
  envelope item 5 cites now lives beside this analysis, in
  `row4-envelope/` — see "Row-4 graded `klt sim` corner-matrix envelope"
  below.** This inventory stays the coverage statement; the envelope grades
  one row.
- It does not ratify any Open row. Only row 4 (dropout) is ratified, and its
  dropout is the **legacy** metric (lowest in-regulation grid Vin minus the
  fixed 1.8 V target); 36 of 45 points sit at the 0.20 V sweep floor and are
  upper bounds. The conventional `Vin - actual VOUT at 1 % loss` figure
  (informational column in the CSV; 0.2546 V at the worst resolved point) is
  not adopted: that definition is #70's. The SG13G2 branch has no closed-loop
  evidence (#71) and nothing here transfers to it.
- Full-load Iq resolution: the grid is printed to 9 significant digits, so
  Iq at 50 mA is quantized at 1e-10 A; ngspice's own convergence noise on a
  22 uA difference of two ~50 mA currents is not bounded beyond that floor
  by this data.
- Provenance: the record's git sha (`60a3e81`, a PR #87 branch commit) may
  not resolve after a squash merge. main's #64 changes were merged into the
  branch afterwards, and regenerating all 214 decks with the merged harness
  gives decks that are identical apart from comments. The snapshots `.include` the design by absolute worktree path. The record md does state both design netlist
  sha256 values, so netlist freshness is recorded for this record. (For the
  older `7061e8f` record it was inferred from the DR-0007 hash pins.)
  `run_sweep.sh`'s spec comparison table now labels every row's
  DR-0007 status (only dropout is a gate; the rest are informational); this
  affects future records only, existing records are unchanged.


## Row 2 output accuracy (`row2_envelope.py`, issue #509)

Run from the repository root on a batch-enabled worker with the pinned
SG13CMOS5L PDK and its six OSDI models. Only `submit` needs the fleet.

```sh
python3 sim/ldo-cmos5l-pvt-sweep/row2_envelope.py submit
python3 sim/ldo-cmos5l-pvt-sweep/row2_envelope.py check
```

The 45 corners each use the same eight operating points as row 5.
Vin is 2.97 and 3.63 V at 0, 25 and 50 mA, and 3.30 V at 0 and
50 mA. Each step declares `spec_row: dr0007-row2-output` and both
limits on `vout_v`. The tool grades the inclusive 1.764–1.836 V window.
The summary in `row2-envelope/<record-id>/` gives the lowest and highest
outputs, the corresponding biases and corners, and the two margins.
Keep the entire record append-only. A two-corner `submit --probe` run
cannot support a citation.

The enabled schematic core has no limiter. The ideal 0.90 V reference
excludes reference error from this measurement. This discrete grid leaves
accuracy between samples and mismatch untested. Item 6 covers Monte Carlo.
Row 2 stays Open. The offline check verifies every committed record and
enforces the shared citation checks if item 5 names one. A count of zero
records means the batch evidence is still outstanding.

## Row-4 graded `klt sim` corner-matrix envelope (`row4_envelope.py`, issue #55)

Everything else under this directory computes its verdict **outside** `klt`:
the requests `run_sweep.sh --batch` and `dropout_campaign.py` submit are real
`klt sim` corner matrices, but they declare no `limits`, so the pass/fail is
this repo's own Python afterwards. `klt signoff` cannot grade that, and
wrapping a reduced CSV in a sim-shaped envelope would be a synthesized
success. `row4_envelope.py` closes that gap the only honest way: it declares
the ratified row-4 requirement as `limits` **inside the request**, so the
per-corner and whole-matrix verdict in the report is `klt sim`'s own.

```bash
python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py submit --probe   # 2-corner probe
python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py submit           # the 45-point matrix
python3 sim/ldo-cmos5l-pvt-sweep/row4_envelope.py check            # offline (CI)
```

`submit` mints a new append-only record under
`row4-envelope/<record-id>/` holding the request it built (`tb.spice`,
`corners.lib`, `request.json`), the graded envelope (`report.json`), the
client's stderr, `provenance.json`, and the two derived summaries
(`row4-envelope.{json,md}`). It never runs SPICE locally: this is a 45-point
grid, which dispatch hosts submit to the EDA batch fleet
(`--backend batch`, `--wait-for-capacity 600`). Run the `--probe` first — it
is the same request over two coordinates, it is recorded as `probe: true`,
and `check` refuses to let it be cited.

**Pin semantics** ([DR-0021](../../spec/decision-records/DR-0021-row4-pdk-pin-projection.md)).
The template, both design netlists and `render_deck.py` are byte-pinned in
`provenance.json` `input_sha256`. The PDK fact sheet `sim/pdk-cmos5l.json` is
not: new records store `pdk_pin_projection_sha256`, the sha256 of the canonical
JSON of `pinned_commit`, `pinned_tarball_sha256`, `pinned_tarball_url` and
`subtree`, so a prose edit to the sheet no longer stales the citation while a
change to any of those four keys does. Records minted before DR-0021 keep the
whole-file byte pin.

**What is graded.** DR-0007 row 4, *Dropout @ 50 mA < 300 mV worst corner*,
measured with the **legacy** definition that row was ratified with
(`dc_metrics.dropout_v_50ma`: the lowest Vin whose VOUT is still within 1 % of
the fixed 1.800 V target, minus that target). Two measurements encode the
same requirement from the two axes, so a `.meas` quirk in one cannot pass
unnoticed in both, and both are tagged `spec_row` (klayout-tools#3778) so the
signoff grader *derives* the row coverage instead of trusting the manifest:

| measurement | card | gate | meaning |
|---|---|---|---|
| `vout_at_dropout_limit_v` | `.meas dc FIND v(vout) AT=2.100` | `min` 1.782 | the requirement read literally: at VIN = 1.800 + 0.300 V the output is still in regulation |
| `vin_1pct_loss_v` | `.meas dc WHEN v(vout)=1.782 RISE=1` | `max` 2.100 | the measured dropout edge; dropout = value − 1.800 V |
| `vout_nominal_v` | `.meas dc FIND v(vout) AT=3.300` | **none** | liveness and the regulated output; deliberately ungraded and untagged, because row 2 (output accuracy) is Open and must not acquire a gate here |

**What it is not.**

- Not DR-0012's dropout. DR-0012 references the 1 % loss to *the corner's own*
  regulated output (0.99 × VOUT at Vin = 3.30 V) rather than to the fixed
  1.800 V target, and it is **PROPOSED** — not released by either ratification
  key. It is also not expressible as a `klt sim` request: a `.meas WHEN`
  threshold must be a literal number and cannot name another measurement, and
  the declarative crossing forms that *can* take a measured level
  (`crossings.level`'s `sample_at`/`frac_of`) require `analysis.kind: "tran"`
  and grade the crossing count, not the swept abscissa. Filed upstream as
  [klayout-tools#5703](https://github.com/2AMLogic/klayout-tools/issues/5703).
  The two definitions agree on the physics: the DR-0012 campaign's worst
  coordinate is the same one this envelope finds, and the two numbers differ
  by exactly the reference (`1.800 V` versus `1.782 V`).
- Not coverage of the other nine rows. They are Open under DR-0007, declared
  in the manifest's `spec_rows` as `ratified: false`, and covered by nothing —
  which is why item 5 grades `unmet / partial_coverage` even though this
  envelope passes. See `signoff/README.md`.
- Not SG13G2 evidence, and not a post-layout result (DR-0018, #57).
- Not a 5 mV-resolution-free number: the Vin axis is 5 mV, so the worst
  dropout's grid upper bound is the reported value + 5 mV. Both are stated in
  `row4-envelope.md`; the verdict holds on either.

It does, however, remove the **floor limitation** DR-0007 ratified row 4
under. That record read the row off a Vin axis starting at 2.00 V, so 36 of 45
points sat at the 0.20 V sweep floor and were upper bounds. This bench sweeps
Vin from 1.700 V (below any possible crossing by construction: at a crossing
VOUT >= 1.782 V and VOUT <= VIN) and resolves all 45 coordinates:
123.96-237.06 mV, none floor-limited, none above the 300 mV target. Exactly 9
of 45 exceed 200 mV -- the same nine hot-corner points DR-0007 recorded -- so
the stretch target stays not ratified and is not proposed here.

**No `.control` block.** The fleet runner applies `options.osdi_preload`
itself, so a deck-side `.control pre_osdi` preamble loads every binary a
**second** time and every corner comes back `osdi_load_failed` with
plausible-looking measurement values beside it. That exact failure was
observed on this host (job `klt-sim-b7598358f812`) and is a negative control
in `test_row4_envelope.py`: a corner that reported values but errored is
never `definitive`. Since issue #313 (replayed again as job
`klt-sim-38b16c3f8b00`) `batch_backend.py` carries no preamble either -- it
now relies on the runner's preload and verifies it from the report, so all
of this sweep's benches share the same OSDI loading path this bench uses.

**Runtime and the job-bound warning.** The 45-corner job ran in 8 s of worker
time on one `m7i.4xlarge` spot instance (8 physical cores; runner `klt` 0.9.0,
ngspice-47 — all recorded in the report's `environment.remote`). `klt sim`
still warns at submit that `options.timeout_s` (1800 s, kept for parity with
`dropout_campaign.py`) times 45 units exceeds the fleet's 3600 s whole-job
ceiling. That bound is a fully-serial worst case, not an estimate; the runner
runs the corners in parallel, and the warning is informational.

**Reproducibility.** `tb.spice` carries only a repo-relative `.include` of the
design netlist, so its bytes — and therefore the envelope's
`provenance.input.content_hash`, which is the manifest's item-5 pin — are
host-independent and reproduce on any checkout. `corners.lib` and
`request.json` do name this host's PDK install; `check` re-derives them from
the template plus the record's own recorded substitutions, so they reproduce
byte-for-byte too, and the record states the paths it used.

## Row-7 graded `klt sim` corner-matrix envelope (`row7_envelope.py`, issue #317)

DR-0007 row 7 (*Iq excluding load < 30 uA at no load and at full load*) is
**Open**. Its no-load half measured inside target at every sampled corner of
the legacy evidence base (`iq_a` 21.72-24.72 uA over 45 points), but the
full-load half existed only as an *offline* subtraction of two ~50 mA
currents printed to 9 significant digits -- quantized at 1e-10 A with solver
noise unbounded beyond that -- and no `klt sim` envelope carried
`spec_row: dr0007-row7-iq`, so even a ratified row could not have been cited
for T1 item 5. `row7_envelope.py` closes both halves, on the same
limits-inside-the-request principle as the row-4 bench above, and shares its
row-agnostic machinery with it through `row_envelope.py` (issue #317): one
45-point grid, one request skeleton, one corners.lib renderer (whose header
still names the driver that generated it -- those bytes are pinned by the
fleet report), one submit flow, one offline check.

```bash
python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py submit --probe   # 2-corner probe
python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py submit           # 45 corners x 6 solves
python3 sim/ldo-cmos5l-pvt-sweep/row7_envelope.py check            # offline (CI)
```

**What is graded.** Six Iq figures per corner -- `iq_{i0,i50m}_{v2v97,v3v30,
v3v63}_a`, all `limits {max: 30e-6}`, all tagged `spec_row: dr0007-row7-iq` --
over Vin {2.97, 3.30, 3.63} V x Iload {0, 50 mA}, the row's whole supply
window at both load states. The request declares six `analysis_steps[]`
operating points (klayout-tools #2482); each `alter`s the deck's own
`Vin`/`Iload` sources and reports the raw supply current
`isup_a = abs(vin#branch)` (ungraded, untagged, inspectable per corner), and
the graded figures are **derived `expr` measurements** over those step
results -- `iq_i50m_v3v30_a = v3v30_i50m.isup_a - 0.05` -- so the
full-load difference is computed *inside ngspice at full double precision
from the step's own vector* and graded by `klt sim` itself. The row-4 `.meas
WHEN` literal-threshold gap does not apply here: no `.meas` card references
another measurement's result, and the derived-expr form is the documented
expression of a combination-of-solves quantity.

**Solver convergence setting vs. observed sensitivity** (the issue's item 3).
The request pins `.options reltol=1e-9 abstol=1e-15`
(`options.ngspice_options`, echoed by the report as
`environment.ngspice_options`) and `set numdgt=12`. These are a *convergence
setting*, **not an error bound**: ngspice's stopping test compares each new
branch-current iterate with the previous iterate, which says nothing about the
distance to the exact operating point. (`reltol*|i| + abstol ~= 5.1e-11 A` is
only that stopping threshold at the row's largest current; an earlier draft of
this record called it a guaranteed bound, which is withdrawn.) What the
evidence can say is measured instead: a paired record
(`row7_envelope.py submit --profile tight-1e-10 --pair-of <base>`) re-runs the
identical 45-corner grid at `reltol=1e-10 abstol=1e-15`, and its
`row7-pair.json` reports, over all 270 (corner, graded figure) pairs, the
largest observed change (8.4e-15 A), where it occurred and the coverage. The
tighter `tight-1e-12` / `tight-1e-11` runs stay committed as history only: they
did not resolve the whole grid (160/270 and 265/270 pairs compared, `complete`
false). That figure is an observation over those pairs -- not a bound -- and is
cited separately from the convergence setting in the record summary and in the
characterization report. A pair is `complete` only when each report echoes, as
`environment.ngspice_options`, the tolerances its own request asked for. It replaces
the legacy full-load figure's caveat ("solver noise not bounded beyond the
1e-10 A print quantization").

**What the measurement is, and is not.** Iq = |i(VIN)| - Iload, the same
quantity the legacy base recorded as `iq_a`: the core's quiescent current
including the 2 uA mirror-reference leg sunk through the ideal IBIAS source
and the feedback divider's standing current, excluding the load. Disclosures
carried in every record summary and re-verified by the characterization
loader: the ideal 0.90 V reference and the ideal 2 uA IBIAS sink mean **no
on-chip reference- or bias-generator current is included** (their blocks do
not exist in this bench; the sunk 2 uA itself flows through the core and
*is* included, conservatively), and the evidence is for the core **without
the #190 current limiter**. Schematic level, corner grid only, no Monte
Carlo (DR-0007 classifies the row deterministic). The row stays Open: this
envelope does not ratify anything -- it exists so ratification (#318), when
it happens, has a tagged, limited, tool-graded matrix to cite, and so
`sim/characterization/generate.py`'s row 7 reads tool-graded evidence
instead of an offline subtraction.

**Result** (record `20261121-001957-ed6b0587`, runner klt 0.9.0 /
ngspice-47, 14 s): envelope `pass`, 45/45 corners clean, every step ok, all
270 graded values under the limit. Worst no-load Iq 24.4980 uA
(`iq_i0_v3v63_a`, ss/125 C/res_bcs); worst full-load Iq 24.6675 uA
(`iq_i50m_v3v63_a`, ff/125 C/res_bcs); margins 5.50 / 5.33 uA to the 30 uA
target. The envelope agrees with the legacy benches at Vin = 3.30 V to within
0.37 uA (no-load, vs `iq_a`) and 0.26 uA (full-load, vs the offline DC
figure) -- a consistency cross-check with a 1.0 uA band, not a reproduction
claim: the two benches differ in solve path, engine build and tolerances.

**No `.control` block, `--wait-for-capacity 600`, append-only records, the
job-bound warning and host-independent `tb.spice` bytes**: exactly as the
row-4 section above states them; the same machinery and the same fleet
discipline apply unchanged.

## Row-5 graded `klt sim` corner-matrix envelope (`row5_envelope.py`, issue #319)

DR-0007 row 5 ("Line / load regulation < 5 mV/V; < 1 % over full load, inside
the accuracy window") was measured only as offline informational summaries
from discrete loads and supplies, with no `klt sim` envelope carrying
`spec_row`. `row5_envelope.py` grades it the way `row7_envelope.py` grades Iq,
on the shared `row_envelope.py` machinery:

```bash
python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py submit --probe   # 2-corner probe
python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py submit           # 45 corners x 8 solves
python3 sim/ldo-cmos5l-pvt-sweep/row5_envelope.py check            # offline (CI)
```

Eight named `analysis_steps[]` operating points per corner, each setting both
`Vin` and `Iload`: Vin 2.97 and 3.63 V at 0, 25 and 50 mA, and Vin 3.30 V at 0
and 50 mA (the four outer-supply, load-extreme points serve both
calculations). Each step reports the raw `vout_v` (ungraded, untagged). The six
graded figures are derived `expr` measurements over those step results with the
row limit declared inside the request and
`spec_row: dr0007-row5-line-load-regulation`:

- `line_<load>_mvpv` = `1000 * abs(Vout_3.63 - Vout_2.97) / 0.66` at 0, 25, 50
  mA, `limits {max: 5}` (mV/V);
- `load_<vin>_pct` = `100 * abs(Vout_0mA - Vout_50mA) / Vout_0mA` at 2.97,
  3.30, 3.63 V, `limits {max: 1}` (%).

The pinned `klt sim` expresses both quantities (cross-step references, `abs()`,
division, limits and tags), so there is no upstream gap and the verdict is the
tool's own; no repo Python computes one. The first probe (2 corners) confirmed
the arithmetic before the full grid was submitted.

Committed records (append-only, `row5-envelope/<record-id>/`):

- `20261123-213537-06bd6576-probe` -- 2-corner probe, never cited;
- `20261123-213711-06bd6576` -- the full matrix: 45/45 corners pass, 270/270
  graded figures pass strictly below target, every named step ok once. Worst
  line 0.2438 mV/V (`line_i0_mvpv`, `ff` / 125 C /
  `res_wcs`) against 5 mV/V; worst load 0.0241 %
  (`load_v3v63_pct`, same corner) against 1 %. Cited by
  `sim/characterization/selection.json` (`row5_envelope_evidence`).

Strictness: the target is a strict "<" and the pinned grader's `max` is
inclusive (the row-7 equality test shows it). The tool's status is kept
verbatim, but a figure exactly at 5 mV/V or 1 % withholds strict-target credit
(`all_graded_strictly_below_target`, hence `definitive`). Equality is exercised
in `test_row5_envelope.py` and, for the cited record, in the generator.

Negative control: `test_row5_envelope.py` pushes a known violation (1.5x each
limit) through klt's own `_grade_measurement_value` and requires `fail`
(CI requires these tests to execute, not skip), plus offline controls for a
dropped corner, repeated or failed step, unresolved or missing graded value,
relaxed limit and dropped tag. The production limits are unchanged.

Remaining qualifications (also stated in every record's summary): ideal 0.90 V
reference; discrete sampling only (three line loads and three load-regulation
supplies, not a continuous window; the legacy offline report sampled five
loads); the row's "inside the accuracy window" coupling to row 2 is NOT
demonstrated by this envelope; schematic level, no Monte Carlo, no #190
limiter. Solver tolerances are pinned at `reltol=1e-9 abstol=1e-15` -- a
convergence setting, not an error bound; no paired tight-tolerance record
exists for row 5, so observed solver sensitivity is not claimed. The row stays
Open; ratification is #318.

## CI

**No CI job runs `run_sweep.sh --check-env` for this experiment yet**, unlike
`sim/pass-device-screening-check` (SG13G2 branch). `.github/workflows/ci.yml`
fetches `ihp-sg13g2` via `klayout-tools`' pinned `fetch-ihp-sg13g2.sh` and, for
`netlist-check` only, `ihp-sg13cmos5l` via `fetch-ihp-sg13cmos5l.sh` (the
`ihp-sg13cmos5l/` subtree of `IHP-GmbH/IHP-Open-PDK` `dev` @ `f7bca326`,
checksum-verified, `.fetched-version` marker; the script is taken from an
immutable klayout-tools commit, see `.github/workflows/ci.yml`
`KLAYOUT_TOOLS_REF`). (Before issue #155 the script cloned the archived
`IHP-GmbH/ihp-sg13cmos5l` repository, tracked upstream as
`2AMLogic/klayout-tools#1929`/`#2720`.) No CI job installs the OSDI models or
runs `--check-env` for this experiment, so that step stays a local/manual one
(see "Reproducing" below).

The separate, offline loop-gain topology guard **is** a CI gate (issue #94):
the `characterization-report` job runs
`sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --check-topology-guard` on every
push/PR/manual run, with no `continue-on-error`. It exits before PDK and
ngspice setup, so it needs neither. It checks that the flattened core mirrored
in `testbench/tb_loopgain_cmos5l.spice.tmpl` (including `XMen`/`XMbdis`) still
matches the exported `ldo_core_cmos5l` netlist, then that each built-in
negative control mutation is rejected, so both connectivity drift and a
weakened guard fail CI. It writes no records, changes no signoff verdict, and
makes no PVT or spec-passing claim. It does not replace the missing PDK-backed
`--check-env` preflight described above, which remains local/manual.

## Re-run on the re-stamped PDK (issue #155)

The PDK moved to the `ihp-sg13cmos5l/` subtree of `IHP-Open-PDK` `dev` @
`f7bca326` (`sim/pdk-cmos5l.json`). Every record cited above that names
commit `607e18d` is a run on the **old** pin and stays labelled that way.
The campaigns that support current claims were re-run on the new install, as
new records: PVT `20261012-060932-c53f0177` (214/214; an earlier attempt
`20261012-042925-c53f0177` is INCOMPLETE, 124/214, because the shared fleet
refused two groups at its 8-instance cap), startup `20261012-063918-bb1d73c`,
dropout `20261012-065435-b53a442f`, two-injection loop gain
`20261012-071449-6a3c1475`, dynamic DoE `20261012-074813-c94873ba` plus
refinement `20261012-080951-142dac4a`. The PVT, loop-gain and enable result
files are identical to the old selected records; startup metrics agree to
1e-6 relative with the same 135 failures; the dropout and DoE records were
last run on the pre-#89 netlists, so their small differences mix the design
change with the PDK. Full per-record accounting, tool vintages and what was
not re-run: [`../migration-inventory-155.md`](../migration-inventory-155.md).
`run_sweep.sh` now records the installed PDK revision it reads from the
install's `.fetched-version` marker instead of a hard-coded commit string.

Second increment (issue #155, all on the batch fleet):

- **Startup `ext` and `halfstep`** were run on the new pin as stages of the
  same run, `20261012-063918-bb1d73c` (current design). The grid of that run
  selects **two** binding points (`ff` 125 C `res_wcs` 3.63 V and `ff` -40 C
  `res_wcs` 3.63 V), not the three of the pre-#89 run below, so `ext` is 16
  points and `halfstep` 2. `ext`: 2 pass, 14 fail (the passes are both at
  `ff` -40 C, Cout 4.7 uF, ESR 0.5 ohm); `ff` 125 C `res_wcs` again fails at
  every load/Cout/ESR combination. `halfstep`: verdict unchanged (fail) at
  both points, but halving the step cap moves start overshoot by **-0.313 V**
  at `ff` 125 C `res_wcs` (0.539 to 0.226 V) and -0.107 V at `ff` -40 C, larger
  than the -0.108/+0.043/+0.025 V of the pre-#89 run: the overshoot magnitudes
  are not step-converged (the verdict is, at these points). These are not
  like-for-like with the `20261010-104827-91e92aa` stages (pre-#89 design,
  different binding points).
- **PDK-only controls (design held constant).** Dropout: the pre-#89
  netlists (`7953b25b`/`7982d728`, from main commit `eab18e6f`) run on the
  NEW pin, record `20261012-094155-934dbd7c` (submitted from a scratch clone
  of `934dbd7c` with only those two netlists replaced; the record's
  `input_sha256` names them). Its CSV and all 45 raw DC grids are
  byte-identical to `20261010-111618-19e8e39` (same netlists, old pin).
  Dynamic DoE: the current netlists run on the OLD install
  (`~/share/pdk`, git checkout `607e18d`; the netlist snapshots and
  `_batch/*/inputs.sha256.json` name that path), base
  `20261012-100716-934dbd7c` and refinement `20261012-102846-934dbd7c`. Both
  CSVs (up to record ids), the refinement request file and all 384 + 688 raw
  AC traces are byte-identical to the new-pin `c94873ba` / `142dac4a`
  records, although the staged `cap_cmomi`/`cap_cmomf` OSDI binaries differ
  in sha256 between the two installs. So the PDK re-stamp moved nothing in
  either campaign, and the dropout (worst point <= 0.15 uV) and DoE (PM <= 0.157 deg,
  GM <= 0.101 dB) differences against the old records are the #89 design
  change. The two DoE control records are **old-pin runs**, kept only as
  controls; they are not evidence for the new pin.
- **Offline re-reductions** of the new grids (no simulation):
  `evidence/20261012-060932-c53f0177/row10-margins.*` (`row10_record.py`,
  checked in CI) classifies the new PVT record exactly as
  `20261011-070111-5391c68`'s; `sim/migration-155-rereduce.py --check` (CI)
  re-runs the item-5 DC reduction and the DoE row-10 classification on the
  new records in memory and byte-compares the controls above. Results:
  [`../migration-155-rereduce.json`](../migration-155-rereduce.json).

## Reproducing

```bash
export PDK_ROOT=/path/to/pdk/parent   # containing BOTH ihp-sg13g2/ and ihp-sg13cmos5l/
PDK=ihp-sg13cmos5l sim/tools/build-osdi.sh   # one-time OSDI build for this PDK
sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --batch   # dispatch hosts: every point on the batch fleet
sim/ldo-cmos5l-pvt-sweep/run_sweep.sh           # workstation with ngspice >= 46: local loop
sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --check-env   # syntax-check only, no records written
```

`--batch` needs `klt` (client 0.7.0 was used for record
`20261010-025634-60a3e81`) with batch-fleet credentials, plus the six OSDI
binaries built locally. They are staged, not loaded, on the submitting host,
so its own ngspice version does not matter.

Requires `ngspice >= 46` (OSDI ABI v0.4, see `sim/README.md`) and both
`ihp-sg13g2`/`ihp-sg13cmos5l` installed under the same `PDK_ROOT`
(`design/README.md` "Install shape is a dispatch hazard").

## Dynamic DoE: load x Cout x ESR (issue #64)

**Status: the 384-run matrix and one round of midpoint refinement (688
more runs) have been run on the EDA batch fleet. This is exploratory
evidence. It does not ratify or change DR-0007 rows 3, 6 or 10, and it makes
no monotonicity or continuous-window claim.** The records are
`20261010-091123-a31c626` (base matrix) and `20261010-101245-6df50fd`
(refinement, analysed together with the base). See "What was actually run
for #64" below for the results, the failures and the limits.

The runs go through `run_sweep.sh --doe-generate --batch`, which uses the
same staged-model-input batch path as the main grid (see "Batch backend"
above). `klt sim` still refuses `models.pdk: ihp-sg13cmos5l` on its batch
backend
([klayout-tools#2727](https://github.com/2AMLogic/klayout-tools/issues/2727)).
That route is not needed here.

### What this is (and is not)

DR-0007 leaves rows 3 (load), 6 (PSRR) and 10 (stability) Open because the
committed dynamic evidence is a single operating point: 1 mA, 1 uF, 0 ohm ESR.
The target window is 0-50 mA, 0.33-4.7 uF effective Cout, 0-500 mohm ESR.
This DoE is **exploratory**. It reports measured extrema and trends at sampled
discrete points only. It does not prove monotonicity, does not bound the
continuous window, does not cover unsampled PVT corners, and does not
interpolate between levels.

### Matrix

| axis | levels |
|---|---|
| load | 0, 1, 25, 50 mA |
| effective Cout | 0.33, 1.0, 2.2, 4.7 uF |
| ESR (series with Cout) | 0, 250, 500 mohm |

= 48 operating points, at each of four PVT/resistor corners taken from the
DR-0007 evidence at `4d45f5d` (2026-10-10; re-derive from the current record
before relying on them):

| corner | why |
|---|---|
| `ss` / 125 C / `res_bcs` | phase-margin binding |
| `ff` / -40 C / `res_wcs` | gain-margin binding |
| `ss` / 125 C / `res_wcs` | PSRR @ 1 kHz binding |
| `ff` / 27 C / `res_bcs` | PSRR @ 100 kHz binding |

Both benches (loop gain, PSRR) at every point: 4 x 48 x 2 = **384** AC
simulations before refinement. Failed or missing points stay in the
completeness accounting.

Targets (informational comparison only): PM >= 45 deg, GM >= 10 dB, PSRR @ 1 kHz
> 50 dB, PSRR @ 100 kHz > 20 dB.

### Parameterisation

`tb_loopgain_cmos5l` and `tb_psrr_cmos5l` take `@@LOAD_A@@`, `@@COUT_F@@`,
`@@COUT_BOTTOM@@` and `@@ESR_LINE@@` through `run_sweep.sh`'s `gen_netlist`
(optional args 9-11; the defaults 1 mA / 1u / 0 ohm render the legacy lines).
ESR is a series resistor `Resr` from a private node `COUT_ESR` to ground with
`Cout` between `VOUT` and that node. ESR = 0 wires `Cout` straight to ground and
emits a comment: no zero-valued resistor is ever written. Load 0 renders
`Iload VOUT 0 dc 0`.

Operating-point values are exact integers in base units (uA, nF, mohm) so
formatting cannot collide IDs. Point IDs:
`<bench>_dyn_<mos>_<temp>c_r<res>_i<uA>ua_c<nF>nf_e<mohm>mohm`, shared by the
snapshot netlist, the `corners/` AC CSV and log, and the record row.
`dynamic_doe.py` rejects negative load/Cout/ESR, zero Cout, non-numbers and
values that are not integral in base units; the plan fails on ID collisions.
The AC parsers were extracted verbatim from this script into `ac_metrics.py`
(one interpretation for the legacy post-processing and the DoE). The
`assert_loopgain_topology_sync` check is unchanged.

### Reproduction

```
# base matrix: 384 netlists, 2 klt sim batch requests (one per bench), then analyse + refine
sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --doe-generate --batch
# one refinement round: only the requested midpoints, analysed with the base record
SWEEP_BATCH_MAX_POINTS=115 SWEEP_BATCH_CONCURRENCY=3 \
  sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --doe-generate --batch \
    --doe-extra=$PWD/sim/ldo-cmos5l-pvt-sweep/records/<base>.dynamic-doe.refine.json \
    --doe-only-extra --doe-base=<base>
sim/ldo-cmos5l-pvt-sweep/run_sweep.sh --doe-generate  # generate-only: netlists + manifest, NO simulation
python3 sim/ldo-cmos5l-pvt-sweep/dynamic_doe.py plan  # bench, id, mos, res, temp, load, cout, esr
```

`--doe-generate` renders `netlist-snapshots/<record>/*.spice` through the
same `gen_netlist` as the main grid. It writes
`records/<record>.dynamic-doe.manifest.tsv`, with one row per point: netlist
path and sha256, the invocation, repo git sha, PDK and ngspice version. With
`--batch`, the invocation names the `klt sim` request that ran the point,
`corners/<record>/_batch/<group>/request.json`.
`corners/<record>/_batch/points.tsv` maps each point to its request and its
klt process/temperature corner, and `_batch/backend.json` holds the job ids.
Without `--batch` the command stops after generation and never launches
ngspice.

Under `--batch`, `batch_backend.py` gets `--variant-lines
'^(Iload|Cout|Resr) '`. The DoE decks differ only in those lines, so they
move into each point's own `corners.lib` section and every bench runs as
one request. The other route was one request per operating point, which on
the shared fleet cost about 12 min of instance overhead for about 25 s of
simulation. The cross-check is in
[`backend-validation/20261010-variant-lines/`](backend-validation/20261010-variant-lines/README.md).
`SWEEP_BATCH_MAX_POINTS` caps the points per request, and
`SWEEP_BATCH_CONCURRENCY` caps the requests in flight (default 2). A request
the fleet's concurrency cap refuses is re-submitted to the fleet for up to
an hour, because klt's own `capacity_wait_s` does not cover that refusal
(klayout-tools#2917). Nothing falls back to a local run.

After the batch run, `run_sweep.sh` runs:

```
python3 sim/ldo-cmos5l-pvt-sweep/dynamic_doe.py analyse corners/<record> [corners/<base>] \
  [--extra refine.json] \
  --legacy-record records/20260917-023832-7061e8f.csv \
  --legacy-record records/20261010-025634-60a3e81.csv \
  --out-prefix records/<record>.dynamic-doe
python3 sim/ldo-cmos5l-pvt-sweep/dynamic_doe.py refine corners/<record> [corners/<base>] \
  [--extra refine.json] --out records/<record>.dynamic-doe.refine.json
```

`analyse` writes two files and exits non-zero unless the matrix is complete:

- `<prefix>.csv`: one row per corner x load x Cout x ESR, with status,
  failure reasons, `origin` (base or refine, with the reason) and `source`
  (the corners directory the row was read from).
- `<prefix>.md`: completeness, extrema with full coordinates versus the
  targets, target misses per corner, the legacy comparison, refinement
  requests and the per-slice trigger table.

Failures are missing or truncated AC output (not 161 rows), no unity-gain
crossover, no -180 degree crossing (gain margin unmeasured) and non-finite
values. A failed row still contributes the metrics it did measure to the
extrema and to refinement. For example, a trace with no -180 degree crossing
keeps its phase margin and PSRR.

### Legacy regression

The 1 mA / 1 uF / 0 ohm point is compared on parsed metrics with the committed
record `20260917-023832-7061e8f.csv` (#35, pre-EN netlist) and with the
current main-grid record `20261010-025634-60a3e81.csv` (#67, EN design, batch
fleet). The tolerance is |delta| <= 0.10 deg for PM and <= 0.10 dB for GM,
PSRR @ 1 kHz and PSRR @ 100 kHz. A miss is reported and explained, never
overwritten.

**Result (record `20261010-091123-a31c626`): all four corners are within
tolerance against both records.** Against `7061e8f` the largest differences
are |dPM| 0.0149 deg (ff/-40C/res_wcs), |dGM| 0.0223 dB (ss/125C/res_bcs) and
|dPSRR| 0.0007 dB. These are the EN interface's own effect, which #67 reported
as "numerically unchanged". Against `60a3e81` every difference is 0.0000:
same design, same fleet ngspice-46, same reduction.

### Refinement rule

Add adjacent midpoints on the changing axis (other axes and the corner fixed)
when a selected point fails a target, or a metric is non-monotonic along a
one-dimensional slice, or the slice's worst point is interior (strictly below
both endpoints). `refine` emits those requests (intervals with no integral
midpoint are listed as unrefinable, not dropped); re-run `--doe-generate
--batch --doe-extra=FILE --doe-only-extra --doe-base=<base>` for them. A run
that fires no trigger must say so with the per-slice table; no endpoint-only
or monotonicity claim without that support.

The rule has no stopping condition. Every round adds levels, and those
levels can fire new triggers. One round was run for #64. The second-round
requests it produced are recorded, not run (see below).

### What was actually run for #64

Every simulation ran on the EDA batch fleet: `klt sim --backend batch`,
runner klt 0.5.0, ngspice-46, Spot `c6i`/`c7i`/`m7i` instances. Job ids are
in each record's `corners/<record>/_batch/backend.json`. No local ngspice
grid was run.

| record | what | sims | klt requests | screening |
|---|---|---|---|---|
| `20261010-091123-a31c626` | base matrix: 4 corners x 48 points x 2 benches | 384 | 2 (`klt-sim-90c2614832a7`, `klt-sim-4742f4a08f98`) | 384/384 passed |
| `20261010-101245-6df50fd` | refinement round 1: 344 midpoints x 2 benches | 688 | 6 | 688/688 passed |

The recorded run count is 384 + 688 = 1072. That equals the generated
matrix plus the documented refinement points (`expected_simulations` in
`20261010-101245-6df50fd.dynamic-doe.md`).

**Completeness: not a complete pass.** In the combined analysis (536
operating points) every simulation completed, but **46 rows are `failed`**:
their loop-gain trace has **no -180 degree phase crossing between 1 Hz and
100 MHz**, so gain margin is unmeasured. The base matrix had 14 of these
(`20261010-091123-a31c626.dynamic-doe.md` lists them). All 46 are at loads
of 1 mA or less (29 at 0 mA, 10 at 0.5 mA, 7 at 1 mA) and all have
ESR > 0. These rows keep their phase margin and PSRR in the extrema and in
refinement. They are not reported as passes.

**Extrema (combined, informational, discrete points only):**

| metric | worst sampled value | target | coordinate |
|---|---|---|---|
| PM | -52.70 deg | >= 45 deg | ff/-40C/res_wcs, 50 mA, 0.33 uF, 0 mohm |
| GM | -9.20 dB | >= 10 dB | ff/-40C/res_wcs, 50 mA, 0.33 uF, 0 mohm |
| PSRR @ 1 kHz | 43.55 dB | > 50 dB | ss/125C/res_wcs, 0 mA, 3.45 uF (refinement midpoint), 0 mohm |
| PSRR @ 100 kHz | 24.78 dB | > 20 dB | ss/125C/res_bcs, 50 mA, 1 uF, 0 mohm |

**Target misses (sampled points, combined)**, as misses / points measured:

| corner | PM | GM | PSRR @ 1 kHz | PSRR @ 100 kHz |
|---|---|---|---|---|
| ff/-40C/res_wcs | 77/148 | 63/139 | 0/148 | 0/148 |
| ff/27C/res_bcs | 41/129 | 10/117 | 0/129 | 0/129 |
| ss/125C/res_bcs | 49/130 | 2/116 | 8/130 | 0/130 |
| ss/125C/res_wcs | 43/129 | 15/118 | 16/129 | 0/129 |

Observations at the sampled points. None of these is a claim about the
points in between.

- **Zero load.** All 116 sampled 0 mA points have PM < 45 deg, at every
  corner and every Cout/ESR level (base matrix: 9.1 to 26.9 deg). GM there is
  large (45 dB or more where measured).
- **Heavy load, small Cout, ff/-40C/res_wcs.** At 25 and 50 mA with 0.33 uF
  or 1 uF, PM and GM go to or below zero (PM -52.7 deg, GM -9.2 dB at
  50 mA / 0.33 uF / 0 mohm). At these sampled points the loop has no
  margin. ESR moves PM a lot in this region (50 mA / 0.33 uF: -52.7, -7.5 and
  3.4 deg at 0, 250 and 500 mohm).
- **PSRR @ 1 kHz** misses only at ss/125C, 0 mA, Cout >= 1.6 uF. The worst
  sampled point (43.55 dB at 3.45 uF) is a refinement midpoint, worse than
  both neighbouring base levels (47.34 dB at 2.2 uF, 46.11 dB at 4.7 uF). The
  base matrix alone would have under-reported the miss.
- **PSRR @ 100 kHz** meets its target at every sampled point.
- At ff/-40C/res_wcs every trace has two 0 dB crossings. `phase_margin_deg`
  is the established parser's first-crossing value. The CSV's
  `phase_margin_worst_deg` also gives the worst crossing, and the legacy
  `tt`/-40C rows show the same two-crossing shape.

These are measured misses at a PVT corner that binds, not the result of
the parameterisation. The legacy point reproduces both records exactly or
within tolerance. Whether the window, the spec or the compensation should
change is a DR-0007 question for a separate ratification review. This PR
changes neither.

**Refinement.** The base matrix fired 286 slice-metric triggers across 640
one-dimensional slices (470 monotone). That produced 344 midpoint requests,
all of them run (record `20261010-101245-6df50fd`, `origin` column = the
trigger reasons). Re-deriving over base + refinement fires 644 triggers over
1527 slices. That gives **678 second-round midpoint requests, recorded as
PENDING and not run**
(`records/20261010-101245-6df50fd.dynamic-doe.refine.json`), plus 248
intervals with no integral midpoint, which are listed as unrefinable. With
no stopping condition the request count roughly doubles each round, so a
second round should wait for a stopping rule (for example a minimum interval
width, or refining only target-failure brackets). That rule is a scope
decision for the issue.

**Attempts that did not produce records** (no records, corners or snapshots
were committed for them):

1. One request per operating point (96 requests): stopped after 4 had
   returned, at about 12 min of fleet overhead per 25 s job. This led to
   `--variant-lines`. The 4 returned jobs are reference data in
   `backend-validation/20261010-variant-lines/per-deck/`.
2. Merged requests, first try: the loop-gain job `klt-sim-b6817c79a312` was
   Spot-reclaimed 47 s after it started. Its `status.json` read
   `"state": "interrupted", "detail": "spot reclamation notice received; job did not complete — re-run it"`.
   Nothing re-launched it in the next 80 minutes, and the client polled
   silently the whole time (klayout-tools#2992). The run was stopped and
   resubmitted as a whole.
3. Refinement, first try: 7 of 8 requests were refused at launch with
   `batch-fleet-provision.sh launch failed (exit 1): error: 8 instance(s) already running + 1 requested exceeds BATCH_MAX_CONCURRENT_INSTANCES=8`.
   That refusal is not covered by `capacity_wait_s` (klayout-tools#2917).
   The run was stopped and resubmitted with `batch_backend.py`'s cap retry.

**Earlier probe** (PR #90): record `20261010-032206-4d45f5d`, one local
debug probe of the legacy point at `ss`/125 C/`res_bcs`. It matched
`7061e8f` exactly.

Fixture tests (`test_dynamic_doe.py`, `test_batch_backend.py`) cover:

- generation, validation and parsing;
- completeness, extrema (including partial rows), tolerance and refinement;
- refinement-only plans and multi-record analysis;
- `exclude`/`--variant-lines` request grouping, request chunking and the cap
  retry.

They use synthetic data. Routine CI runs no campaign.

**Not established:** behaviour between sampled levels, at unsampled PVT
corners (only four were run), or below 1 Hz and above 100 MHz. Monotonicity
along any axis is not established. Transient load or line steps are not
covered either. DR-0007 rows 3, 6 and 10 stay Open.

## Startup campaign (issue #69)

Startup measurements for the EN-bearing core (`DR-0008`), child of #62.
**Proposed methodology, not ratified targets.** `DR-0007` row 9 stays
**Open**; the review keys that would close it are not supplied here. Evidence
is schematic-level: no layout, extraction or post-layout claim. The methodology
decisions are written up in
[`DR-0009`](../../spec/decision-records/DR-0009-sg13cmos5l-startup-measurement-methodology.md).

### Files

| File | Role |
|---|---|
| `testbench/tb_startup_cmos5l.spice.tmpl` | Startup bench (klt circuit body). |
| `startup_eval.py` | Deterministic evaluator (stdlib). Fails closed. |
| `test_startup_eval.py`, `test_startup_campaign.py` | Fixture tests (no simulator). |
| `startup_campaign.py` | `plan` / `submit` / `collect` / `recollect` / `binding`. Every simulation is a `klt sim --backend batch` request; nothing runs locally and nothing falls back to local. |
| `startup/<run>/<stage>/<request>/` | Request artifacts: `request.json`, `tb.spice`, `corners.lib`, klt `report.json` (per-corner artifacts, about 2 MB rawfiles each, are git-ignored; their sha256 is in the record CSV). |
| `records/<run>-startup-<stage>.{md,csv,manifest.json}` and `.traces/` | Append-only records: coverage, per-point metrics, trace files with sha256, source/tool/PDK hashes. |

Run `20261011-031426-df3f802` (grid stage only, issue #89) is the record
selected for the characterization report. It is the same campaign re-run on
the G1 disable pull-down design (DR-0008 addendum): 135/135 evaluated, all
fail on overshoot and monotonicity as before, every start settles in
28-441 us. Its `off_supply_current_a` column is sampled inside the `EN`
edge, so for this design it includes the amplifier inverter's crowbar
current. The true off-state supply current (last `EN = 0` sample before the
edge, 2.000-2.264 uA over the 135 points) is read from the committed traces
by `startup_offstate.py <run id>`. The evaluator fix is #130 (below): the
column of the re-collected record `20261011-070146-0c95530` carries that value. The numbers
and binding points in the subsections below are those of the earlier run.

Run `20261010-104827-91e92aa` is the record set the subsections below
describe (the six-pin amplifier). `startup/20261010-075612-91e92aa/`
and the `records/20261010-075612-91e92aa-startup-nominal.*` files are the
earlier diagnostic run (first nominal, two lost grid attempts, probe requests);
they are kept as evidence and are superseded by the later run.

Run `20261012-063918-bb1d73c` is the current design on the re-stamped PDK
(issue #155) with all four stages (`nominal`, `grid`, `ext`, `halfstep`);
its `ext`/`halfstep` results are summarised under "Re-run on the re-stamped
PDK (issue #155)" above. The subsections below still describe the pre-#89
run.

### Contract (as implemented)

- **Bench.** `EN = VIN * CTL` (B-source), so `EN` swings exactly `0 <-> VIN` at
  whatever supply value klt alters `Vin` to. `CTL` is a PWL: 0 until 1 ms,
  1 us edge up, high to 7 ms, 1 us edge down, low to 9 ms, 1 us edge up, high
  to 15 ms. One run therefore contains the cold start, a disable and a
  re-enable. The DC operating point is solved with `EN = 0`; **no UIC**, and
  `VOUT` is not forced to 0.
- **Time zero** of each case is the `EN = VIN/2` crossing (linear
  interpolation). Observation is at least 5 ms (6 ms provided) per case; a
  shorter window is `insufficient`.
- **Load.** Resistive, 1 mA at 1.8 V = 1.8 kohm (50 mA = 36 ohm; load 0 = no
  resistor, output open). A current sink would drag a disabled `VOUT` to an
  unphysical negative value, so none is used. Cout is `cap_typ`-corner ideal
  C, ESR a series resistor (never a 0 ohm element).
- **Band and settling.** Band 1.764-1.836 V. *First band entry* and
  *settling* are reported separately; settling is the last re-entry after
  which the trace stays in band to the end of the window. Unsettled is a
  failure. Row 9 timing: settle <= 3 ms.
- **Monotonic.** Largest downward excursion from the running maximum, from
  time zero until settling (whole window if unsettled). Proposed tolerance
  1 mV; the raw excursion and reversal counts at 0.1 / 1 / 10 mV are reported
  so the tolerance cannot hide a reversal. Overshoot recovering from a peak
  counts as a reversal by this definition; overshoot is also reported
  separately (peak above 1.836 V fails the +/-2 % reading, which is recorded
  for review, not asserted as the meaning of "controlled ramp").
- **Off state (cold start).** Max `|VOUT|` before the first edge must stay
  <= 50 mV (a proposed bound, not a spec); off-state `VOUT` and supply current
  are published. The disable/re-enable case publishes `VOUT` at the start and
  end of the disabled interval and gets the same startup metrics; **instant
  discharge is not required** (no discharge feature exists).
- **Stress.** Max Vsg, Vgd, Vds of `Mpass`, Vsg of `Men`, peak supply current;
  flagged informationally against the `DR-0002` 3.3 V VGS reference. They are
  not a verdict term.
- **Fail closed.** Missing columns, non-finite or non-increasing samples,
  a sample gap above the 1 us timestep cap, a window shorter than 5 ms, a
  missing EN edge, a missing corner/rawfile or a non-converged run all give
  `insufficient`, which is never a pass. Re-enable failures do not change
  `start_pass` but do make the overall verdict not pass. Since issue #330 a
  corner carrying an error-severity diagnostic, and every corner of a report
  that is errored or whose OSDI provenance is missing or mismatched, are
  `insufficient` as well (see "Runner-side OSDI load and collection gates").
- **Timestep.** Transient max step 1 us (the EN edge is 1 us); binding points
  rerun at 0.5 us.

### Grid and coverage

| Stage | Requested | Completed | Notes |
|---|---|---|---|
| nominal | 1 | 1 | tt / 27 C / res_typ / 3.30 V / 1 mA / 1 uF / 0 ohm |
| grid | 135 | 135 | MOS {tt,ff,ss,fs,sf} x T {-40,27,125} x res {typ,bcs,wcs} x Vin {2.97,3.30,3.63}; cap_typ; 15 requests (one per MOS/res section, 9 corners each) |
| halfstep | 3 | 3 | binding points at a 0.5 us step cap |
| ext | 24 | 24 | load {0, 50 mA} x Cout {0.33, 4.7 uF} x ESR {0, 0.5 ohm} at each of 3 binding points |

Binding points are chosen by `startup_campaign.py binding` from the grid CSV:
worst start overshoot / settle time / downward excursion / re-enable
overshoot (one point, `ff` 27 C `res_typ` 3.63 V), worst off-state `VOUT`
(`ff` 125 C `res_wcs` 3.63 V), worst pass-gate Vsg (`ss` -40 C `res_typ`
3.63 V). The rule is a heuristic for choosing where to extend, not a proof
that these bound the design.

### Results (all schematic-level; see the `.md` records for the numbers)

- **No point of the 135 passes.** Every point fails on **overshoot** (start
  peak 1.868-2.339 V, i.e. 0.068-0.539 V above 1.8 V, against a +36 mV band
  edge) and on the 1 mV monotonic check (the downward excursion is the
  recovery from that overshoot). Re-enable behaves the same way. The nominal
  point: peak 2.056 V, overshoot 0.256 V, 10-90 % rise 3.1 us.
- The row 9 **timing** part is met everywhere: every start and re-enable
  settles inside the band, in 37-440 us (limit 3 ms). The failure is the
  "controlled ramp" part: with no soft start (DR-0008), the amplifier drives
  `Mpass` fully on when `EN` rises and `VOUT` slams up in about 2-5 us with a
  supply inrush of 0.28-0.77 A.
- **Off state is clean at the 1 mA load:** max `|VOUT|` 0.12 nV - 0.56 mV
  (limit 50 mV); off supply current 1.6 uA - 354 uA across corners (the
  upper end is the floating amplifier node DR-0008 describes, not a
  characterized shutdown current).
- **Stress.** `Vsg(Men)` reaches `VIN` (3.63 V) with `EN = 0` and `Vsg(Mpass)`
  up to 3.627 V during the rise; 45 of 135 points exceed the 3.3 V VGS
  reference of DR-0002 (the 3.63 V supply). Recorded, not judged here.
- **Timestep sensitivity.** Overshoot magnitude is **not step-converged**: at
  the three binding points the 0.5 us run moves overshoot by -0.108, +0.043
  and +0.025 V and the settle time by tens of microseconds. The *verdict*
  (fail) is unchanged at all three and the smallest overshoot margin
  (0.032 V above the band edge) is of the same order as the shifts, so the
  grid's overshoot numbers are indicative magnitudes, not converged values,
  and a point near the band edge could flip with a finer step. A step well
  below the 1 us edge was not run.
- **Load / Cout / ESR extension (24 points):** only 4 pass, all Cout 4.7 uF
  with ESR 0.5 ohm (`ff` 27 C and `ss` -40 C, load 0 and 50 mA). The `ff`
  125 C `res_wcs` point fails at every load/Cout/ESR combination. Cout 0.33 uF
  fails everywhere with 0.41-0.94 V overshoot. At `ff` 27 C, 50 mA, 0.33 uF
  the output **does not settle**: it rings at about +/-32 mV around 1.8 V
  through the observation window. With
  **no load** the overshoot cannot discharge (no sink, high-resistance
  divider): VOUT stays above the band at the end of the window (for example
  2.66 V from a 2.74 V peak) and the point is `unsettled`. At the `ff` 125 C
  `res_wcs` binding point the no-load off-state `VOUT` is 0.19 V, above the
  proposed 50 mV bound (leakage into an open output).
- The bounded set does **not** prove every interior point.

### Limits and unresolved coverage

- **Resistive loads only** (see above); a constant-current load model is not
  measured. Cc tolerance is **unverified**; no Cc axis was added.
- Cap corner is `cap_typ` only; the `cap_typ` section controls the MoM Cc.
- Overshoot values are not step-converged (above); no finer step, no
  `reltol` sensitivity was run.
- The extension covers three binding points chosen from the 1 mA / 1 uF / 0
  ohm grid; other PVT/supply points at other loads were not run.
- The tolerance (1 mV), off-state bound (50 mV) and the +/-2 % overshoot
  reading are proposals for review. No row is ratified.
- Models: the OSDI binaries (including `cap_cmomi`, absent from the runner
  image) are staged from the local build; their sha256 and the PDK pin
  (`sim/pdk-cmos5l.json`, `607e18d4...`, matches the installed checkout) are in
  each manifest. Runner klt 0.5.0 vs client 0.7.0 (version mismatch warning).

### Tool friction found while doing this

- **Parallel transient corners stall** (the run was affected before the
  workaround): with several corners in one batch request every ngspice worker
  stalled to the per-corner timeout (8 of 9 corners; 15 of 15; one 45-corner
  request lost whole to the job timeout). Cause: OpenMP thread oversubscription
  between concurrent ngspice workers on the runner. `set num_threads=1` in the
  body `.control` block (the OSDI preamble) makes the same request run in
  about 2 s per corner. Reported with the evidence as a comment on
  `2AMLogic/klayout-tools#2970`.
- The fleet's concurrent-instance cap refuses submits immediately
  (`BATCH_MAX_CONCURRENT_INSTANCES`) instead of queueing; the driver retries
  on the batch backend after a wait (already tracked as
  `2AMLogic/klayout-tools#2917`).
- The runner's klt 0.5.0 ignores `options.osdi_preload` (known, #2901): the
  OSDI binaries are loaded by the preamble from the staged `inputs/`.
  Historical: that is how the run above was made. On the current image the
  runner applies the option itself and a deck-side preamble fails every
  corner, so since issue #330 the campaign emits none (see "Runner-side OSDI
  load and collection gates" below).

### Cold-start disabled plateau and re-collection (issue #130)

`startup_eval.py` used to take the off-state window and `off_supply_current_a`
from the samples before the `EN = VIN/2` crossing. That crossing is half way up
the 1 us `EN` edge, so the last such sample lay inside the edge (for the #89
design: the crowbar current of the amplifier's `EN` inverter, 6.0-28.3 uA
instead of 2.000-2.264 uA). Time zero of each enable case is unchanged (the
interpolated `EN = VIN/2` crossing). The cold-start disabled window is now the
contiguous run of samples from the start of the trace with `EN <=
off_en_tol_v` (1 mV, a documented numerical tolerance; the bench holds `EN` at
exactly 0 V), cut at the first sample above it (the start of the first rising
ramp, read from the trace: no 1 ms assumption), keeping `t >=
off_window_skip_s`. Off-state `VOUT` max/min/end and `-ivin` at the last
sample use exactly that window. If `EN` does not start disabled or the window
is empty after the skip, the verdict is `insufficient` and no edge sample is
substituted. A missing `ivin` column is still supported (no current column).

Record `20261011-070146-0c95530-startup-grid.*` is the re-collection of
`20261011-031426-df3f802-startup-grid.*` with the new evaluator, made with
`startup_campaign.py recollect --stage grid --rid 20261011-070146-0c95530 --source-rid
20261011-031426-df3f802`: no simulation, the source traces are verified against
their `trace_sha256` and referenced in place (not copied), the manifest carries
the source job/engine/OSDI/PDK provenance and a `recollected_from` block with
the source files' sha256 and both evaluator hashes. All earlier records are
byte-identical. Result: 135 of 135 still `fail` with the same reasons;
`off_supply_current_a` is 2.00000305-2.26401144 uA and equals, point by point,
`-ivin` at the last `EN = 0` sample of each committed trace. The other
metric columns differ from the source record only by the 9-significant-digit
rounding of the reduced traces (relative <= 5e-5, mostly far smaller), not by the window. The off-state `VOUT` columns move because the
window no longer includes ramp samples (up to 11 % of values that stay below
0.48 mV; bound 50 mV; no verdict change).

### Runner-side OSDI load and collection gates (issue #330)

Until issue #330 the startup campaign loaded the six staged OSDI binaries
twice: six deck-side `pre_osdi inputs/<name>.osdi` lines (plus a `sha256sum`
shell command) in the `osdi-preamble.cir` every deck includes, AND
`options.osdi_preload`, which the current runner applies itself. That is the
shape `batch_backend.py` retired in issue #313. The ramp planner then
replaced the shared preamble with a comment after `write_requests()`, which
also removed `set num_threads=1` from every deck already planned under the
same run ID. `collect` copied each report's own OSDI digests into the
manifest without verifying them, evaluated the rawfile of an errored report,
and had no per-corner diagnostic gate.

Now:

- **Request.** The shared preamble is control-only: `.control` /
  `set num_threads=1` / `.endc`, no `pre_osdi`, no shell command. Its text is
  a constant, and a preamble with other content under an existing run ID is
  refused rather than overwritten, so planning a later stage (the ramp, for
  instance) cannot change a deck that was already generated. The ramp planner
  no longer touches it.
- **Binding.** Each request directory gets `osdi-inventory.json`: the request
  document's sha256 and the digest of each of the six binaries the request
  stages, read at plan time. It follows a `--batch-set` rename of the request
  (`<group>.request.json`); a request edited after planning, a second request
  document or a missing inventory cannot be verified.
- **Collection** (`collect`) checks each report against that inventory with
  `batch_backend.osdi_provenance_problems()`: `environment.osdi_preload` and
  `environment.remote.worker_environment.model_inputs` must carry the six
  digests. A missing or mismatched digest, a job-level `error`, an
  error-severity diagnostic of the report itself, or an `error` status no
  errored corner accounts for makes every point of that request
  `insufficient`. A corner with an error-severity diagnostic or an `error`
  status is `insufficient` on its own (`corner carries error-severity
  diagnostics (<codes>)`), without a trace; klt rolls a report's status up to
  `error` as soon as one corner errored, and that case belongs to the
  corner, so the other corners of a mixed report stay evaluable. Only
  verified digests reach the manifest (`osdi_sha256`); `osdi_provenance`
  records the verdict per request.

**Live verification on runner klt 0.10.0** (ngspice 47, `m6i.4xlarge` spot,
run `20261219-185625-de38f42f` from commit `de38f42f`; requests, reports and
the pre-#330 control are committed under `startup/20261219-185625-de38f42f/`,
the collected record under `records/`):

| request | job | result |
|---|---|---|
| nominal, through `plan`/`submit`/`collect` | `klt-sim-339ba359354d` | report `pass`, no diagnostics, 2.2 s; `liveness_vout` 1.80026 V; collected: 1 of 1 evaluated, OSDI provenance verified 1 of 1 (verdict `fail`: start peak 1.8906 V, re-enable overshoot 0.2245 V) |
| the grid's first request, 9 corners (tt / res_typ x 3 T x 3 Vin) | `klt-sim-3467019162e1` | 9 of 9 `pass`, 2.0-2.3 s per corner, job 18 s, no diagnostics |
| control: the pre-#330 request, built by the previous `write_requests()` | `klt-sim-62e5d6715a6f` | `klt sim` exit 4, report `error`, corner `osdi_load_failed`, `liveness_vout` 1.80026 V beside it |

- The six digests in both `environment.osdi_preload` and the worker's
  `model_inputs` equal the nominal run's plan-time inventory for all three jobs
  (`psp103` `dba873bc…`, `psp103_nqs` `ad99ea64…`, `mosvar` `cded61b1…`,
  `r3_cmc` `746f86fd…`, `cap_cmomi` `972ff31c…`, `cap_cmomf` `d44927b3…`).
- **The thread setting reaches the deck:** each report's
  `environment.netlist_closure` and `remote.runner_netlist_closure` of the
  nominal and the nine-corner job carry `osdi-preamble.cir` with sha256
  `6627571140b9…`, the committed preamble's, and
  `netlist_closure_verified_by` is `worker`. The control, built by the
  previous `write_requests()`, carries preamble `5e033a3e11ab…` and has no
  per-request inventory; its six digests do match the nominal inventory.
- **The original shape fails, and why.** The control is the first retained
  report of what run `20261123-212200-433395a5` could only infer: the
  diagnostic reads `osdi_load_failed ... ngspice said: Error: Library
  inputs/psp103.osdi couldn't be loaded!`. The runner's own absolute-path
  `pre_osdi` lines had loaded the binaries (the corner simulated and
  reported the nominal run's value), but the deck-side relative
  `pre_osdi inputs/<name>.osdi` lines find no file on the worker. The new
  collector, given that report, returns `insufficient` with no trace.
- **Limit of the thread-limit evidence.** Both successful jobs report
  `concurrency: 1`, but only the nine-corner job reports
  `threads_per_worker: 1` (the nominal's value is `null`): this image ran
  the nine corners one at a
  time, so the parallel-worker OpenMP stall recorded under "Tool friction"
  was not exercised. `set num_threads=1` is kept for an image that does run
  corners concurrently; a same-request A/B without the setting was not run.
- Capacity: the nominal waited 130 s over 3 attempts on the request's
  `capacity_wait_s`, the 9-corner probe 359 s over 4 attempts on
  `--wait-for-capacity 600`; neither was refused.

The evaluator's verdicts are unchanged: `startup_eval.py` is not touched and
the nominal point fails the same criteria as before (start peak above the
band, re-enable overshoot, downward excursions).

**Re-verified with the final collector** (issue #476). Run
`20261219-185625-de38f42f` records the collector as it stood at `de38f42f`
(`4d1499de…`); the review rounds after it and a merge of `main` changed
`startup_campaign.py`. Run `20261224-015606-b9d73a95` was planned and
collected at `b9d73a95`, whose collector hashes to `ee09e47baa7d…`
(requests and report under `startup/20261224-015606-b9d73a95/`, record
under `records/`):

- Nominal stage, `plan` then `klt sim --backend batch --wait-for-capacity
  600` then `collect`: job `klt-sim-a1b88e31fdf3`, runner klt 0.10.0,
  ngspice 47, `c7i.4xlarge` spot. Report `pass`, no diagnostics, corner
  1.7 s; collected 1 of 1 evaluated, OSDI provenance verified 1 of 1.
  Verdict `fail` (start peak 1.8906 V, re-enable overshoot 0.2245 V).
- `plan --stage nominal` at `b9d73a95` renders `tb.spice`, `corners.lib`,
  `request.json`, the preamble and the inventory byte-identical to run
  `20261219-185625-de38f42f`, and the reduced trace is identical too
  (15081 samples, sha256 `4218d1be80eb…`): every metric equals that
  record's.
- The six digests agree across the plan-time inventory,
  `environment.osdi_preload`, `remote.runner_osdi_preload`, the worker's
  `model_inputs` and the manifest. The worker-verified closures
  (`netlist_closure_verified_by: worker`) carry the control-only preamble
  at `6627571140b9…`; the corner deck's only `pre_osdi` lines are the
  runner's six absolute-path ones; `ngspice.log` has no error line.
- Capacity: two earlier submissions of the same request
  (`klt-sim-090716385af1`, six polls; `klt-sim-bd57b02ddc0b`, four) met
  `batch_no_capacity` at every poll of their 600 s wait and launched no
  instance (both still `pending` by `klt sim --job-status`; 160 of 224
  vCPU were held by launch reservations, 2AMLogic/2am#10101). This job
  waited 408 s over 4 attempts. `concurrency: 1`,
  `threads_per_worker: null`: the same limit as above.

### Reproducing

```bash
PDK=ihp-sg13cmos5l source sim/env.sh
cd sim/ldo-cmos5l-pvt-sweep
python3 -m unittest test_startup_eval test_startup_campaign test_startup_ramp_wrapper
RID=$(date +%Y%m%d-%H%M%S)-$(git rev-parse --short HEAD)
for s in nominal grid; do
  python3 startup_campaign.py plan --stage $s --rid $RID
  python3 startup_campaign.py submit --stage $s --rid $RID --concurrency 3
  python3 startup_campaign.py collect --stage $s --rid $RID
done
python3 startup_campaign.py plan --stage ext --rid $RID --binding records/$RID-startup-grid.csv
python3 startup_campaign.py plan --stage halfstep --rid $RID --binding records/$RID-startup-grid.csv
# then submit + collect ext and halfstep
```

## Row-4 dropout under DR-0012 (issue #70, PROPOSED)

[`DR-0012`](../../spec/decision-records/DR-0012-row4-dropout-measurement.md)
(`proposed`, not ratified; the `< 300 mV` target is unchanged) defines a second,
distinctly named quantity, `dropout_1pct_vin_minus_vout_v`: the interpolated
`Vin*` at which `VOUT` falls to 0.99 x `VOUT(Vin = 3.30 V, 50 mA)`, minus that
threshold (so `VIN - VOUT(actual)`, not `VIN - 1.8 V`), scanning down from
3.30 V on a 5 mV grid from 1.700 V. Each value carries its grid bracket
(`_lower_v`/`_upper_v`); the worst corner is taken on the upper bound.

The legacy `dropout_v_50ma` (lowest regulating 10 mV-grid Vin minus 1.8 V,
floor 2.00 V) and the item-5 `dropout_vin_minus_vout_candidate_v` column are
unchanged historical quantities and are never called "dropout" without the
qualifier. `dropout_metrics.py` holds the new reducer next to `dc_metrics.py`
(not inside it: `item5_evidence.py` pins both files' sha256 in the committed
evidence inventories, which must stay byte-identical).

Reproduce (45-point SPICE grid, so it goes to the EDA batch fleet through
`batch_backend.py` / `klt sim --backend batch`; there is no local fallback):

    python3 sim/ldo-cmos5l-pvt-sweep/dropout_campaign.py run
    python3 sim/ldo-cmos5l-pvt-sweep/dropout_campaign.py reduce <record-id> [--check]

`run` mints a new `<id>` and writes `corners/<id>/`, `netlist-snapshots/<id>/`
and `records/<id>.dropout.{csv,json,md}` (input hashes, klt/ngspice versions,
fleet job ids, completeness accounting). Any failed, truncated, floor-limited
or out-of-regulation point blocks a definitive worst-corner claim. Tests:
`python3 -m unittest sim/ldo-cmos5l-pvt-sweep/test_dropout_dr0009.py`.

Naming: this record was drafted as "DR-0009" and renumbered to DR-0012. The
dropout artifacts in this directory that say `DR-0009` keep that legacy label:
`testbench/tb_dropout_cmos5l.spice.tmpl`, `netlist-snapshots/20261010-111618-19e8e39/`,
`records/20261010-111618-19e8e39.dropout.*`, `test_dropout_dr0009.py`,
`dropout_metrics.py` and `dropout_campaign.py`. They are append-only evidence or
hash-pinned. They belong to DR-0012, not to DR-0009 (the startup measurement
methodology, see "Startup campaign" above).

## Row-10 margins under DR-0014 (issue #126, PROPOSED)

[`DR-0014`](../../spec/decision-records/DR-0014-row10-stability-margin-classification.md)
(`proposed`, not ratified; the `PM >= 45 deg` / `GM >= 10 dB` targets are
unchanged) defines how the phase and gain margins are read from a loop-gain
trace when it has more than one 0 dB crossing or no -180 deg crossing. In
short: every crossing in the sweep counts, and the scored margin is the
minimum. A PM crossing's margin is its angular distance from the critical
point, made negative after an in-band encirclement. A miss inside the sweep
is a fail. A pass also needs the loop gain at the 100 MHz ceiling to be at
least 10 dB below unity and non-increasing over the last decade. Everything
else is `ambiguous`, with a reason.

`ac_metrics.classify_margins` implements it. `loopgain_metrics`, which minted
every record here, is unchanged. The recorded `phase_margin_worst_deg` is
`180 + unwrapped phase`, not a margin; DR-0014 explains the difference.

Offline reclassification of the committed traces (no simulator, no PDK, no
new record):

    python3 sim/ldo-cmos5l-pvt-sweep/row10_margins.py           # (re)write
    python3 sim/ldo-cmos5l-pvt-sweep/row10_margins.py --check   # CI: byte-compare

It writes `evidence/<record-id>/row10-margins.{csv,json,md}` for the
45-point record `20261010-025634-60a3e81` and for the #64 combined record
`20261010-101245-6df50fd` (536 rows). Before it writes anything, every trace
must reproduce the record minted from it, and every recorded PM or GM miss
must classify as `fail`. Result: no committed trace bounds the 100 MHz
ceiling (the loop gain there is -1.17 to +0.53 dB and rising), so no PM or
GM pass can be scored. The 15 legacy two-crossing points and the 46 `failed`
#64 rows are `ambiguous` on GM. On PM, the 15 legacy points are `ambiguous`,
39 of the 46 rows `fail` and 7 are `ambiguous`. The #64 PM and GM misses (210,
90) are unchanged. Tests: `test_ac_metrics.py`, `test_row10_margins.py`.

Later 45-point records (#89). `row10_margins.py` is pinned by sha256 inside
its own landed outputs and names its two datasets in code, so it is not
edited to add a record. `row10_record.py` (the same thin-wrapper pattern as
`item5_grid.py`) runs its unchanged `legacy` logic, with the same trace
layout, cross-checks, no-loosening guard and output format, on another
45-point record. It also pins itself in the output's `classifier` block:

    python3 sim/ldo-cmos5l-pvt-sweep/row10_record.py --record 20261011-051956-eda9285
    python3 sim/ldo-cmos5l-pvt-sweep/row10_record.py --check   # CI: every output it wrote

Issue #128 re-ran the same grid with the loop-gain sweep extended to 10 GHz
(`run_sweep.sh --loopgain-ac-max=10g`, see "Results (issue #128 ...)" above)
and selected `20261011-070111-5391c68`. The result is still 45 `ambiguous`.

For record `20261011-051956-eda9285` (the G1 pull-down design) the result is
the same as for `20261010-025634-60a3e81`. PM and GM are `ambiguous` at all
45 points, all with reason `ceiling_unbounded`. 30 points have one 0 dB
crossing and 15 have two, and those 15 are the same points as before. The
in-band GM is 13.84 to 29.87 dB, and no committed trace bounds the 100 MHz
ceiling (-1.164 to +0.528 dB there, and rising). Tests: `test_row10_record.py`.

## E1 DC operating points (issue #158, DR-0015 experiment E1)

[`DR-0015`](../../spec/decision-records/DR-0015-sg13cmos5l-dynamic-window-stability-diagnosis.md)
(stays **Proposed**) explains the zero-load stability misses with an
inferred pass-device output resistance and inferred amplifier pole
locations; its follow-up brief prices experiment E1 as four DC
operating-point extractions at P1/P2/P5/P6 to replace those assumptions
with measurements. This campaign is exactly that, and nothing more: no
spec row, threshold or verdict changes, and no compensation change is
made or proposed.

**Bench** (`testbench/tb_e1op_cmos5l.spice.tmpl`): the flattened
loop-gain bench's circuit -- whose FB/FBAMP break draws zero current, so
its DC operating point IS the closed loop's -- plus the non-invasive
divider replica the dcsweep bench introduced, plus a `.save` card naming
the exported device operating-point parameters (per-MOS `ids/gm/gds` for
all fourteen MOS wrappers, pass-device `cgs/cgd/cdd/vth`, `XMn3`
`cgs/cgd`). The analysis is a three-point DC sweep bracketing
`Vin = 3.30 V`; the middle row of the export is the operating point.
`run_sweep.sh --check-topology` extends to this template (the generated
deck must mirror `ldo_core_cmos5l`), and `batch_backend.py` resolves the
template's full wrdata token list (device-parameter and source-current
tokens included) against the rawfile, failing closed on any token it
cannot find.

**Campaign** (`run_e1op.sh`): one batch-fleet request, the four corners

    P1  ss/125C/res_bcs  0 mA  1.00 uF    P2  ff/-40C/res_wcs  0 mA  1.00 uF
    P5  ss/125C/res_wcs  0 mA  3.45 uF    P6  ss/125C/res_bcs  1 mA  1.00 uF

i.e. DR-0015's four selected points verbatim (its "six points" table).
No local grid: `--validate` runs ONE tt/27C deck locally as a debug
probe; `--plan-only` prints the request. Environment conventions are
`run_loopgain2.sh`'s (`SWEEP_BATCH_PLAN_ONLY`, `SWEEP_BATCH_REUSE_WORK`).

**Reduction** (`e1_oppoints.py`): offline, stdlib-only; per point it
checks the export (all declared quantities present, finite,
sign-consistent; break current ~ 0; KCL at VOUT; VOUT in regulation;
fleet liveness agreement), then derives `r_o = 1/gds`, the VA
equivalent, the divider standing current and per-leg resistance, and
pole ESTIMATES (`1/(2*pi*R*C)` on measured terms, labelled estimates in
every output -- never presented as measured poles). Negative controls
in `test_e1_oppoints.py`: missing quantity, nonfinite value, sign and
unit mistakes must all fail the checks.

    python3 sim/ldo-cmos5l-pvt-sweep/e1_oppoints.py reduce  --record <id> ...
    python3 sim/ldo-cmos5l-pvt-sweep/e1_oppoints.py record-md --record <id>
    python3 sim/ldo-cmos5l-pvt-sweep/e1_oppoints.py check   --record <id>   # byte-compare

**Result** (record `20261012-115531-cfa681f9`, PDK pin `f7bca326...`
-- the #155 re-stamp, read from the install and fail-closed-checked by
`run_e1op.sh`): every point converged with all
declared quantities; all checks pass. Headline numbers (full table in
the record): measured pass-device `r_o` is 3.215/4.461/5.324 MOhm at the
three zero-load points versus 23.79 kOhm at the 1 mA reference P6 -- the
~135-224x collapse DR-0015's class-1 analysis had inferred; the derived
VOUT-node pole estimates move 0.475/0.210/0.083 Hz (zero load) vs
7.11 Hz (1 mA). The measured P6 `r_o` is 2.4x the value DR-0015 assumed
("VA ~ 10 V"), superseding that paragraph's arithmetic while keeping its
directional claim. What is supported, contradicted and unresolved is
stated in the DR-0015 addendum and the record; amplifier node impedances
by small-signal probing remain an unresolved follow-up (out of E1's
four-run scope).

Vintage note: DR-0015's AC evidence predates #155/#89 (old PDK pin, pre-#89
design); comparisons between this record and that diagnosis are
cross-vintage and labelled as such in the addendum. The same-vintage AC
reference is the #155 re-run `20261012-080951-142dac4a`. Tests:
`test_e1_oppoints.py`; the record's `check` subcommand byte-compares the
committed reduction and record markdown against the raw exports.

## E3 Cc-width probe (issue #219, DR-0015 experiment E3)

[`DR-0015`](../../spec/decision-records/DR-0015-sg13cmos5l-dynamic-window-stability-diagnosis.md)
(stays **Proposed**) leaves its class-2 pole attribution unquantified:
whether the third pole inside the loop bandwidth at heavy load is set by
the compensation network or by the `EAOUT` gate node ("E3 separates the
two"). This campaign is exactly its discriminator E3, and nothing more:
no spec row, threshold or verdict changes, and no compensation change is
made or proposed.

**Bench**: the committed `testbench/tb_loopgain_cmos5l.spice.tmpl`
unchanged (its `@@CC_W@@` line documents the width-substituted copy); the
override is a testbench-local substituted copy of the design netlist with
only `XCc`'s `w=` token changed (`ccprobe.py subst`, the unit-tested
Python mirror of `run_sweep.sh`'s `subst_cc_width`, exit 4 = substitution
did not reach the deck). The committed netlists under
`design/sg13cmos5l/netlist/` are byte-unchanged; the 1x copy is
byte-identical to them. `cap_cmomi` has no corner or mismatch model, so
the probe scales the drawn width (DR-0005's own sensitivity levels
{0.5x, 1x, 2x}) rather than sweeping a corner.

**Campaign** (entry point `run_ccprobe.sh`): three batch-fleet runs at
DR-0015's P3 (ff/-40C/res_wcs, 50 mA, 0.33 uF, 0 mohm), Cc at 0.5x/1x/2x.
The AC ceiling is fixed at `run_sweep.sh`'s default (`ac dec 20 1 100meg`)
because the like-for-like gate compares the 1x trace against the
committed same-vintage baseline `20261012-074813-c94873ba` at that
analysis line. The three decks differ in their `.include`d design-netlist
copy, so they cannot share one request body: expect THREE fleet jobs. No
local grid: `--validate` runs ONE P3 deck (Cc 0.5x) locally as a debug
probe; `--plan-only` prints the request plan. Environment conventions are
`run_loopgain2.sh`'s (`SWEEP_BATCH_PLAN_ONLY`, `SWEEP_BATCH_REUSE_WORK`).

**Reduction** (`ccprobe.py`): offline, stdlib-only; reuses
`ac_metrics.py`'s `loopgain_metrics` + `classify_margins` (the committed
records' own reading, never hand-classified), computes the log-log
`f_ug`-vs-`Cc` slope with its single-branch premise (all three runs must
share their 0 dB crossing count), and gates the 1x run against BOTH
committed P3 baselines (the same-vintage hard like-for-like gate with
pre-registered bounds; the DR-0015 row with its vintage cause). Negative
controls in `test_ccprobe.py`: drifted nominal width, renamed node,
absent line, second occurrence, unknown label, and record-naming drift
between driver and module.

    python3 sim/ldo-cmos5l-pvt-sweep/ccprobe.py reduce    --record <id> ...
    python3 sim/ldo-cmos5l-pvt-sweep/ccprobe.py record-md --record <id>
    python3 sim/ldo-cmos5l-pvt-sweep/ccprobe.py check     --record <id>   # byte-compare

**Result** (record `20261123-102238-0b610697`, PDK pin `f7bca326...`,
fleet runner klt 0.9.0 / ngspice-47): all three runs converged, 2 0 dB
crossings each, DR-0014 PM/GM fail at every Cc value (P3 is a known
miss; a wider Cc is not a remedy). `f_ug` = 1.934020 / 1.935574 /
1.940839 MHz at 0.5x/1x/2x -- log-log slope **0.0025** (single-branch):
over a 4x Cc range `f_ug` moves 0.36% total. Per DR-0015's own framing
that is the fixed-gate-side reading -- the crossover is set by
capacitance the probe did not move (the w=2800 um pass gate), not the
compensation capacitor. What is supported, excluded and merely
corroborated is stated in the DR-0015 E3 addendum and the record.

Vintage note: the pre-registered like-for-like gate vs the October 12
same-vintage reference FAILED (dPM +6.74 deg, dGM +1.18 dB, df_ug -2.24%
of the same-vintage baseline f_ug, the gate's denominator, against
1 deg / 1 dB / 2% bounds) with an identified cause outside the
bench -- the batch worker resolves several corner/model `.lib` files to
its own PDK vintage (issue #313's committed replay,
`backend-validation/20261120-224044-osdi-replay/`; this campaign's 1x
trace reproduces the replay's fixed-driver run numerically, 3 of 161
rows differing in the 9th digit). The bounds are not relaxed; the slope
is internally like-for-like (all three runs share the worker vintage).
The record is marked INCOMPLETE on that gate, honestly. Tests:
`test_ccprobe.py`; the record's `check` subcommand byte-compares the
committed reduction and record markdown against the raw exports.

## E4 divider/Cc probe at DR-0015 point P5 (issue #315, DR-0015 experiment E4)

[`DR-0015`](../../spec/decision-records/DR-0015-sg13cmos5l-dynamic-window-stability-diagnosis.md)
(stays **Proposed**) derives a tension between ratified rows 3+6+7+10 at
0 mA and `Cout` >= 1.6 uF and defers it to "probe E4": at point P5
(ss/125C/res_wcs, 0 mA, 3.45 uF, 0 mohm) cross the feedback divider's
length (`R_div` in {1x, 0.5x}) with the Miller cap's width (`Cc` in
{1x, 0.65x}) and read the loop gain, the PSRR curve and the DC operating
point at each of the four points. This campaign is exactly that, and
nothing more: no spec row, threshold or verdict changes, and no
compensation change is made or proposed.

**Override contract** (`e4_divider_cc.py`): both knobs are testbench-local
substitutions on a COPY of `design/sg13cmos5l/netlist/ldo_core_cmos5l.spice`
(the committed netlists are never written). `Cc` is the `w=` token of the
`XCc OUT MZ cap_cmomi` line with `l` held at `30e-6` -- the token
`run_sweep.sh`'s `subst_cc_width()` sed replaces; `R_div` is the `l=` token
of BOTH `XRtop` and `XRbot`, scaled by the same factor so the divider ratio
is unchanged. Each substitution fails unless it changes exactly the lines it
owns (a drifted line is caught at 1x too). One site is not enough: the PSRR
bench instantiates `ldo_core_cmos5l` whole and reads the copy through its
`.include`, but the loop-gain and E1 benches FLATTEN the core and carry
their own verbatim `XRtop`/`XRbot` lines (the E1 bench also a divider
replica), so `patch-deck` applies the same substitution to the rendered
deck's own lines and then asserts -- per deck, before anything is submitted
-- that the `.include` target holds the overridden lines, that the bench's
own legs are at the point's `l=`, and that no nominal-valued line survives.
Negative controls in `test_e4_divider_cc.py`: an override that does not
reach the deck (a loop-gain deck whose flattened legs stayed nominal; an E1
deck whose replica stayed nominal), an `R_div` override that would move
only one of `XRtop`/`XRbot`, a deck whose `.include` names the committed
netlist, and a stale nominal line are each refused.

**Campaign** (`run_e4.sh`): twelve batch-fleet requests, one per deck --
three benches (the `loopgain` and `psrr` benches DR-0015 names, plus the
E1 operating-point bench because the brief asks for the MEASURED divider
current, DC `VOUT` and `Iq`, and the fleet path drops the AC templates'
informational `op` echo) at the four points. No local grid: `--validate`
runs ONE deck locally (the E1 bench at P5 with `R_div` 0.5x -- its KCL check
ties the real divider to the replica ammeter, so a deck whose legs and
replica were not both scaled cannot pass it); `--plan-only` prints the
requests. `--probe` submits exactly ONE deck to the fleet into a scratch
dir (the 1x/1x loop-gain deck) to confirm, before the campaign, that the
batch path loads its models -- the gate issue #315 carries over from the
2026-11-20 OSDI replay (#313). Its results are not a record. Environment
conventions are `run_e1op.sh`'s.

**Reduction** (`e4_divider_cc.py`): offline, stdlib-only; per point
`f_ug`, PM and GM with the DR-0014 classification (`ac_metrics.py`,
unchanged bounds), PSRR at 1 kHz / 100 kHz and the notch bottom, the DC
operating point through `e1_oppoints.reduce_point` (E1's checks
unchanged), the divider current two ways, and two provenance gates:
`deck_provenance` (each group's `report.json` lists the design-netlist
copy in its `netlist_closure` with the sha256 of a fresh re-derivation of
the override; the submitted `tb.spice` carries the bench's own legs) and
`models_loaded` (the job's verified preload names all six staged OSDI
binaries with the staged sha256, and the log carries no model-load
failure) -- a run against unloaded models is a failure, never a result.

    python3 sim/ldo-cmos5l-pvt-sweep/e4_divider_cc.py reduce  --record <id> ...
    python3 sim/ldo-cmos5l-pvt-sweep/e4_divider_cc.py record-md --record <id>
    python3 sim/ldo-cmos5l-pvt-sweep/e4_divider_cc.py check   --record <id>   # byte-compare

**Result** (record `20261123-104938-7e756eb7`, PDK pin `f7bca326...`,
runner klt 0.9.0 / ngspice-47, 12/12 decks with models verified loaded,
all checks pass): at P5 `f_ug` scales as `1/sqrt(R_div*Cc)` to within 2%
(0.5x `R_div` -> x1.41, 0.65x `Cc` -> x1.23, both -> x1.75). The divider
lever costs +2.95 uA of `Iq`, LOWERS the PSRR notch bottom by 6 dB and
still misses row 6 (49.21 dB at 1 559 Hz -- the committed row DR-0015
cites, reproduced to 0.2 dB); the `Cc` lever at x0.65 raises the notch
bottom 3 dB and clears row 6 at P5 (51.80 dB with `Iq` 23.02 uA, `VOUT`
unchanged); PM fails at all four points as at the committed design. DC
`VOUT` moved -15 uV between the 1x and 0.5x `R_div` points (`V(FB)/VOUT`
0.4999993 everywhere). The reading against DR-0015's own falsifier, and
the candidate it points to, are in the DR-0015 addendum.

Vintage note: the 1x/1x point reads `f_ug` 1 104 Hz / PM 16.04 deg /
PSRR@1 kHz 43.72 dB against the committed P5 1 052 Hz / 17.61 deg /
43.55 dB -- a model-input vintage effect (5 of 21 model inputs the worker
loaded differ from the submitting host's staged copies, identified in the
record from the run's own provenance), not a circuit difference; the four
points share one fleet vintage. Tests: `test_e4_divider_cc.py`; the
record's `check` subcommand byte-compares the committed reduction and
record markdown against the raw exports.

## E2 two-injection bench at DR-0015 point P3 (issue #218, DR-0015 experiment E2)

[`DR-0015`](../../spec/decision-records/DR-0015-sg13cmos5l-dynamic-window-stability-diagnosis.md)
(stays **Proposed**) prices experiment E2 as the two-injection
(Middlebrook) loop-gain bench at its points P3 and P6, "because every
stability verdict ... is `ambiguous` until the ceiling premise can be met".
The bench existed (`run_loopgain2.sh`, issue #135) but hardcoded the legacy
operating point, so P3 (ff/-40C/res_wcs, 50 mA, 0.33 uF, 0 mohm) had never
been measured this way. This campaign is exactly E2's P3 half; the P6 half
is DR-0015's legacy reference point itself and is CITED from the committed
45-point two-injection record `20261012-071449-6a3c1475`, never re-run.

**Campaign** (`run_loopgain2.sh`, unchanged benches): the driver takes the
operating point as arguments -- `--load-ma`/`--cout-uf`/`--esr-ohm`
(defaults: the legacy 1 mA / 1 uF / 0 ohm point, canonicalised and
validated through `dynamic_doe.py`, the #64 DoE's own validator; a bad
value exits 2) -- and a `--only-point=<corner>_<temp>c_r<rlabel>`
restriction that narrows the 45-point grid to one PVT point, so E2's P3 run
is 3 decks (ctl + 2v + 2i), exactly what DR-0015 priced, instead of 135. A
run with NO new arguments renders byte-identical decks to the pre-#218
driver: the legacy literals live in `loopgain2.py DEFAULT_DECK_LITERALS`,
the driver sources them from `loopgain2.py op`, and
`test_loopgain2.py` pins them. `--experiment=e2` frames the record as E2
and refuses any point/operating point other than DR-0015's P3. The
ctl-vs-baseline gate (vs `20261011-070111-5391c68`) applies only to the
legacy 45-point campaign at the legacy operating point; otherwise it is
SKIPPED -- visibly, into `evidence/<rid>/ctl-vs-baseline.json`, with an
informational same-point cross-vintage comparison against the newest
committed single-injection trace at the same corner AND operating point --
never silently passed and never relaxed. No local grid: `--validate` runs
exactly three tt/27C decks locally as a debug probe (also at the overridden
operating point).

**Record shape** (`evidence/<rid>/campaign.json`): a campaign's operating
point, point count, grid description and producer pins are committed next
to its raw exports, and the record md + `row10_loopgain2.py` read them from
there. Records without one (the pre-#218 45-point campaigns) keep their
byte-exact legacy strings, so `loopgain2.py check` and
`row10_loopgain2.py --check` still reproduce the append-only records
unchanged. A point that fails a stated tolerance is recorded (valid=False)
with its measured margins, the verbatim error and a quantitative cause
analysis -- see the result below for why that path matters here.

    SWEEP_BATCH_PLAN_ONLY=1 run_loopgain2.sh --only-point=ff_-40c_rwcs \
      --load-ma=50 --cout-uf=0.33 --esr-ohm=0 --experiment=e2   # 3-deck plan
    python3 sim/ldo-cmos5l-pvt-sweep/loopgain2.py check --ceiling 1e10
    python3 sim/ldo-cmos5l-pvt-sweep/row10_loopgain2.py --check

**Result** (record `20261124-002001-3a6eccf3`, PDK pin `f7bca326...`,
runner klt 0.9.0 / ngspice-47, 3/3 decks screened clean): at P3 the
single-injection control reads PM -46.04 deg / GM -8.05 dB (DR-0014
fail/fail; reproducing E3's committed 1x numbers to the digit), while
Middlebrook's T reads PM -38.33 deg / GM -9.19 dB with ONE 0 dB crossing
(the control has two) and DR-0014 fail/fail on its own trace: P3's
+1 dB plateau and second 0 dB crossing are artefacts of the single
voltage injection, but the above-unity critical crossing (+9.19 dB at
1.121 MHz) is NOT: it is in the loop, and the instability with it.
**The P3 two-injection point is INVALID under the bench's unchanged
tolerances**: the low-frequency agreement reached 1.015e-02 against the
legacy-calibrated 1e-02, and the record's cause analysis shows the
deviation IS the analytic single-injection loading term |T - Tv| to six
digits (the control agrees with Tv to 5.9e-08, deck identity) -- at P3
f_ugf/10 reaches 194 kHz, where |Tv| has fallen to 27.9 dB and
|Ti|/|Tv| = 97, so the term the tolerance absorbed at the legacy point
(< 8.3e-04) grows past 1%. The tolerance is NOT widened, skipped or
re-derived in this record; re-deriving it for non-legacy operating points
is left to a separately reviewed change. The reading against DR-0015's own
falsifier is in the DR-0015 addendum.
