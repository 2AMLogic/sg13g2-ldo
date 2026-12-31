# DR-0022 — SG13CMOS5L pass-gate clamp

**Status:** Proposed (issue #529). **Branch:** SG13CMOS5L.

## Context

DR-0002 carries the HV `|V_GS| <= 3.3 V` rating into this branch and DR-0017
counts transient excursions as failures. The pass PMOS has its source and body
at `VIN` and its gate on the error-amplifier output, which `XMn3` could pull to
`VSS`: the startup records show `VIN - EAOUT` of 3.6288 V at `VIN = 3.63 V`.

## Decision

Two additions inside `ldo_erramp_cmos5l` (the six-port core is unchanged):

| Device | Model | Size | Connection |
| --- | --- | --- | --- |
| `XRg` | `rhigh` | w 1 um, l 6 um, b 0 | `XMn3` drain (`ND`) to `OUT` |
| `XMc1`..`XMc3` | `sg13_hv_pmos` | w 30 um, l 0.5 um | diode string `VDD` to `OUT`, each body on its own source |

The string conducts as `VDD - OUT` approaches the limit and `XRg` turns that
current into gate voltage, so the amplifier can no longer drive the gate to
`VSS`. This adopts for this core the candidate reported for the sibling
1.2 V-reference core (2AMLogic/sg13cmos5l-ldo#31); it was not re-optimised.
`l = 0.5 um` is below the amplifier's own `l >= 1 um` habit and is the minimum
length the 3.3 V `V_GS` rating covers.

## Evidence

Campaign `sim/ldo-cmos5l-gate-clamp/` (`README.md` there has the tables). The
record holds the peak absolute source-gate voltage of the pass device and of
each clamp device for every case.

## Costs

- Dropout at 50 mA rises (row-4 worst corner 237.06 mV to 273.44 mV; limit
  300 mV).
- Full-load Iq rises when hot and near dropout (row-7 worst 24.67 uA to
  28.70 uA; target 30 uA). No-load Iq is essentially unchanged.
- The diode string adds two nodes that carry almost no current. At cold and no
  load ngspice needs more than its default 100 DC iterations to converge;
  record `row2-envelope/20261231-154006-0fbcd512` kept that failure (a
  reported `VOUT` of 1.96 V that no device current can support). The row 2, 5
  and 7 benches set `.options itl1=1000`. No tolerance or limit changed.
  Earlier records reproduce against the template revision they recorded, kept
  under `sim/ldo-cmos5l-pvt-sweep/testbench/history/`.

- Stability and PSRR are essentially unchanged on the 45-point sweep
  (`20261231-163603-988cceda` against `20261011-070111-5391c68`: worst phase
  margin 53.86 from 53.87 deg, worst gain margin 13.58 from 13.84 dB, worst
  PSRR at 1 kHz 53.65 from 53.64 dB). Row 9 startup stays failing as before
  (0 of 135 pass, on both cores).

## Not covered

The switched short at the worst extension point (4.7 uF) has a fleet record
for the repaired core at a 1 us maximum step only (2.4672 V, record
`20261231-195116-a0842a9`). Its unmodified-control and 250 ns cases are
`missing` there. Collection lacks a final report for either case. The control
job launched, and the 250 ns job encountered a capacity refusal before the
submitting client was interrupted.

`XMn3`'s drain and the enable devices keep their earlier stress posture
(DR-0008 addendum). Row 8 (current limit, short survival) and row 9 (startup)
keep their own evidence requirements; #190 remains the limiter integration.
The body diodes and the MOS `V_DS` rating were not newly assessed. The mismatch Monte Carlo record is historical evidence for the unclamped
core. The active item-6 signoff declaration leaves row 2 uncovered until
a mismatch campaign exercises the clamped design.
