# DC-root probe, 2027-01-01 — settling DR-0017 Finding 1

**Not a graded record.** Two single-corner `ngspice -b` operating points, run
locally as a debug probe (the host's simulation rules allow one corner /
one operating point locally; everything graded in this repo goes to the batch
fleet). They exist to answer the one question
[`DR-0017`](../../../spec/decision-records/DR-0017-sg13cmos5l-current-limiter-plan.md)
smoke-record **Finding 1** left open — recorded in [the smoke record's own
README](../README.md#findings-not-fixed-here), which stated it as:

> Whether the bad state is only a solver artefact of an ideal sink at a node
> that can go below `VSS`, or a real latch to be defended against, is not
> determined.

## What the two decks are

Both are byte-identical except for one card. Both `.include` the #190 core
testbench verbatim
(`sim/ldo-cmos5l-pvt-sweep/corners/20270101-051037-b0823ec0/_batch/g00_dcsweep_tt_-40c_rtyp/tb.spice`,
the deck the PVT sweep itself ran), at `mos_tt` / `res_typ` / `cap_typ`, 27 °C,
`Vin = 3.30 V`, with the same ideal `Iload` current sink, and take a
from-scratch `.op` at 1 mA and then at 50 mA.

- `probe_cold.cir` — no initial guess, exactly as every graded DC bench starts.
- `probe_warm.cir` — adds one card:
  `.nodeset v(vout)=1.8 v(xtop.eaout)=2.40 v(xtop.fb)=0.90`.

`$REPO` and `$PDK_ROOT` in the committed decks and logs stand in for this
worktree and the PDK install; substitute both to re-run.

## Result

| start | `Iload` | `VOUT` | `EAOUT` | `FB` |
|---|---|---|---|---|
| cold | 1 mA | **−18.1661 V** | 3.246344 | −9.08319 |
| cold | 50 mA | **−27.7921 V** | 3.246344 | −13.8964 |
| warm | 1 mA | **1.800241 V** | 2.617243 | 0.9001190 |
| warm | 50 mA | **1.800118 V** | 1.929867 | 0.9000577 |

The cold run prints `Note: Starting dynamic gmin stepping`; the warm run needs
no continuation at all.

## What it settles

**The network has two DC solutions at the same operating point, and a
from-scratch Newton solve lands on the non-physical one.** A three-node initial
guess — nothing altered in the circuit, no element changed, no gate moved — is
enough to reach the regulating root, where `FB` sits on `VREF` to within 119 µV
and the output is within 241 µV of 1.8 V at both loads.

Finding 1's first branch is therefore the correct one: it is a **solver
artefact of the from-scratch operating point, not a latch the circuit enters
from power-up**. Two independent results agree:

- `sim/ldo-cmos5l-pvt-sweep/records/20270101-051836-b0823ec0-startup-grid.csv`
  — all 134 evaluated EN-ramp transients settle, `start_final_vout_v`
  1.799911–1.800151 V and `reen_final_vout_v` 1.800121–1.800421 V, under a
  1 mA load. Reached by a transient from EN-low, the circuit regulates.
- the 2026-10-24 smoke record's resistive-load sweep, which regulates at
  1 / 50 / 72 mA — which is why `load-sweep` uses a swept conductance.

## What it does *not* settle

It does not make the graded DC records reproducible. Rows 2, 4, 5 and the
full-load half of row 7 all take a from-scratch `.op` into an ideal current
sink, so they all now report the spurious root (see the #190 campaign
findings). Giving those benches an initial guess, or a conductance load, is a
change to how a **ratified** row is measured, and goes through `spec/` with a
decision record — not through this probe.
