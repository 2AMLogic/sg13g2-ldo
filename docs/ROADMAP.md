# sg13g2-ldo roadmap

A 3.3 V in, 1.8 V out, 0–50 mA low-dropout regulator ported to IHP SG13G2 / SG13CMOS5L to exercise the open flow (xschem, ngspice, klayout-tools) and surface its gaps upstream. The deliverable it is driving toward is T1 sim-validated on the klayout-tools design-evidence ladder (#5): all 11 graded evidence items met against a spec ratified row by row under [DR-0007](../spec/decision-records/DR-0007-target-spec-row-ratification.md). Today the committed grade is 9 of 11 with 1 of 10 rows ratified, and no gate, target or verdict is loosened to close the rest ([`CLAUDE.md`](../CLAUDE.md)).

**Status as of 2026-12-21, `main` @ `2b9de773`.**

This file is the reasoned plan. [`WORK_PLAN.md`](../WORK_PLAN.md) is the generated view of issue labels and [`WORK_LOG.md`](../WORK_LOG.md) is the merge history; neither is restated here. The graded state lives in [`signoff/`](../signoff/README.md), and that directory wins over anything below if they disagree.

## Where it stands

**T1 evidence: 9 of 11 items met, no tier awarded** ([`signoff/sg13g2-ldo.t1-report.json`](../signoff/sg13g2-ldo.t1-report.json), graded with klayout-tools 0.9.2 and re-graded in CI). All of it is the SG13CMOS5L implementation.

| Item | State | Evidence or gap |
|---|---|---|
| 1 Design sources, 9 Testbenches, 10 Repo hygiene | met | Produced by `klt signoff --attest` at the pinned build (#199, closed 2026-11-17); see `signoff/README.md` |
| 2 Layout | met | Hand-rolled inventory envelope under `signoff/evidence/`; the tool does not attest item 2 (`signoff/README.md`) |
| 3 DRC clean, 4 LVS clean | met | `layout/sg13cmos5l-ldo_core_cmos5l/{drc,lvs}_report.json`; deck coverage limits are disclosed in `signoff/README.md` |
| 5 Corner verification vs a ratified spec | unmet, `partial_coverage` | Only the ratified row 4 counts; the other nine rows are unratified and uncovered. Graded `klt sim` envelopes now exist for row 5 (#319), row 7 (#317) and row 2 (#509, uncited) but cite Open rows |
| 6 Monte Carlo for statistical rows | unmet, `partial_coverage` | Row 2's campaign (`sim/ldo-cmos5l-monte-carlo/`) is cited against a still-Open window; row 8 is a declared gap (no limiter in the core; #164, #190) |
| 7 Post-layout verification | met | `layout/sg13cmos5l-ldo_core_cmos5l/pex_row4_report.json`: the row-4 bench re-simulated on the extracted netlist over the 45-corner grid (#312). Row 4 only; the grader does not check which rows a pex report covers (`signoff/README.md`) |
| 8 Characterization report | met | `sim/characterization/`; "met" means complete and fresh, not that the circuit meets spec |
| 11 Power delivery (structural) | met | `erc_supply_report.json`, three asserted ties |

**Spec: 1 of 10 rows ratified** (row 4, dropout @ 50 mA; DR-0007). The other nine are Open. What the committed evidence says about them on SG13CMOS5L:

- **Rows 2, 5 and 7 are proposed to the two review keys and not ratified.** The amendment is PR #360 (#318, parent #316). On 2026-11-29 the market key found the three rows adequate; the engineering key requested changes because row 5's "inside the accuracy window" condition is evidenced only at sampled operating points without mismatch (summarised on #5).
- **Row 10 stability and row 6 PSRR miss inside the dynamic window.** The load x Cout x ESR campaign (536 operating points, `sim/ldo-cmos5l-pvt-sweep/README.md`) samples phase margin down to -52.70 deg and PSRR @ 1 kHz down to 43.55 dB. [DR-0015](../spec/decision-records/DR-0015-sg13cmos5l-dynamic-window-stability-diagnosis.md) stays Proposed; all four of its experiments are now recorded as addenda (E1 #158, E2 #218, E3 #219, E4 #315). E3 attributes the class-2 pole to the fixed gate node. E4 confirms the zero-load PSRR floor and reads rows 3, 6 and 7 as jointly satisfiable at point P5 with `Cc` x0.65, with row 10 still failing there; it names that trim as a candidate to carry into the family-B screen, not a decision.
- **Row 9 startup fails 135 of 135 grid points** on overshoot and monotonicity under the proposed methodology ([DR-0009](../spec/decision-records/DR-0009-sg13cmos5l-startup-measurement-methodology.md)). The reference-ramp soft start that [DR-0020](../spec/decision-records/DR-0020-sg13cmos5l-startup-remedy-plan.md) ranked first was run as its bounded experiment and **rejected** (#314, addendum 2026-11-23). DR-0020 stays Proposed; no remedy is integrated, and the successor record it calls for is not written.
- **Row 8 current limit: a standalone cell exists, not integrated.** `ldo_ilimit_cmos5l` and a one-point nominal smoke record landed in PR #179 per [DR-0017](../spec/decision-records/DR-0017-sg13cmos5l-current-limiter-plan.md) (accepted for bounded development only); the core netlist does not instantiate it.

**The SG13G2 branch is a placeholder.** `design/netlist/ldo_core.spice` has a `w=300u` pass device behind a behavioural amplifier, no layout, and no closed-loop evidence ([DR-0018](../spec/decision-records/DR-0018-row4-branch-status-clarification.md)). HBT pass-device screening and an HBT extraction/LVS probe are recorded (DR-0001a, `layout/hbt-probe/`).

## Now

In progress on the tracker; neither is drawable without a hand.

1. **Rows 2, 5 and 7 ratification packet** (#318, PR #360). The PR is on an operator hold, and three things stand between it and merge. First, an operator decision: the amendment moves the DR-0007 hash that the committed item-5 coverage inventory pins, so the `sim/characterization generate.py --check` job is red at the packet head `96d969ea` on its item-5 coverage-inventory step, and the one-line inventory refresh that would clear it is refused by the append-only check on `sim/` evidence. The [operator handoff of 2026-11-24](https://github.com/2AMLogic/sg13g2-ldo/pull/360#issuecomment-7129638042) records three ways to resolve it and none is chosen (question 6). Second, the engineering key's request on row 5 is unanswered. Third, the branch conflicts with `main` in six signoff and characterization files. Done when the inventory decision is applied and that job is green, both keys post releasing verdicts on one head, and the operator ratifies; #359 then records the verdicts and regenerates signoff. A ratified row 5 or 7 lets its existing envelope count toward item 5. Row 2 has no item-5 envelope, so ratifying it leaves it in item 5's `uncovered_rows` (see "Later").
2. **Startup campaign OSDI double-load fix** (#330, PR #475). Review asked for one fresh nominal startup corner on the batch fleet with the final collector (#476); the submitting session lacked batch access, so #476 waits for a batch-enabled worker.

## Next

The first two have no issue; each needs its question under "Open direction questions" answered before it is filed. The third is already tracked on #64 and needs no new issue; its question unblocks that issue.

- **Compensation prototype screen (DR-0015 family B)**, at most 72 AC runs, with `Cc` in {1x, 0.65x} as an axis per the E4 addendum. Done when each candidate has a verdict at the six recorded points; a candidate that does not clear every recorded `fail` stops there. DR-0015 prices this for "a separately approved issue".
- **Startup successor record.** DR-0020's addendum says the recommendation "falls to a successor record re-ranking Candidates 3 and 4" on the rejection evidence. Done when that record exists with its own bounded confirm/reject experiment.
- **Dynamic-coverage close-out** (#64). The parameterised benches and one refinement round are on `main`; the issue stays blocked on an approved refinement stopping rule and a measurement policy for missing -180 deg crossings. Done when the rule is written into `sim/ldo-cmos5l-pvt-sweep/README.md` and the issue is closed or re-scoped against it.

## Later

Direction; each depends on an answer above.

- **Item-5 corner envelope for row 2.** The packet under "Now" does not close item 5 for row 2. Its only cited evidence is the item-6 Monte Carlo campaign, #316 scoped `klt sim` envelopes for rows 5 and 7 only, and the report at the packet head `96d969ea` still lists `dr0007-row2-output` under item 5's `uncovered_rows`. The row needs a `klt sim` corner envelope tagged with that row and cited under item 5 (the rows 4, 5 and 7 shape); the envelope now exists under `sim/ldo-cmos5l-pvt-sweep/row2-envelope/` (#509) but is not cited, and the row-4 envelope reports VOUT at Vin = 3.30 V ungraded and untagged today (`signoff/README.md`). It counts toward item 5 only once the row is ratified and cited.
- **Ratify the remaining rows** (1, 3, 6, 8, 9, 10). Each needs evidence over its full window and two independent review keys (`ratification/`), then an item-5 envelope cited against it (the row-4 shape). Rows 3, 6 and 10 wait on the compensation outcome, row 9 on a startup remedy, row 8 on the limiter.
- **Layout for whatever the compensation, startup and limiter work changes**, then the full [`signoff/README.md#regenerating`](../signoff/README.md#regenerating) order, including a refreshed post-layout delta.
- **SG13G2 (BiCMOS) implementation.** Resized pass device, transistor-level amplifier, closed-loop dropout bench (README, row 4 branch note). Not scheduled.
- **Shuttle seat and measured silicon**, the last two rungs of the README's maturity ladder. `measurements/` holds only its README.

## Blocked and waiting

- **Limiter integration is parked by operator ruling** (#190, 2026-12-06: "keep it parked until a spend cap and scope are authorized"). Instantiating `ldo_ilimit_cmos5l` in the core makes the PVT, startup and loop-gain records stale and moves the LVS reference. #164, #166, #167, #168 and the row-8 half of #56 all wait behind it.
- **#56** (item 6): what remains is row 2's ratification (PR #360) and the row-8 campaign (behind #190).
- **#359** waits on both keys and the operator's ratification of PR #360.
- **#476** waits on a worker configured for batch submission.
- **The T1 tracker (#5)** rests until #56 closes.

## Not planned

- An on-chip reference: `VREF` is an external port ([`spec/porting-plan.md`](../spec/porting-plan.md)).
- A capless or programmable-output variant: recorded as stretch or a separate fork in the README's target table.
- Relaxing a target, gate or verdict to turn an item green, or hand-wrapping committed CSVs into a passing envelope (`CLAUDE.md`, `signoff/README.md`).
- Routing around a deck or tool gap instead of filing it upstream (`CLAUDE.md`, friction protocol).
- Adopting a sibling error amplifier: [DR-0016](../spec/decision-records/DR-0016-error-amplifier-sibling-reuse-verdict.md) (Proposed) records the verdict to keep it in tree (`reuse.lock.json`).
- The strict row-7 Iq evidence pair of #343: closed as not planned on 2026-12-21.

## Open direction questions

1. DR-0015's four experiments are all recorded. Is the family-B compensation prototype screen (at most 72 AC runs on the batch fleet) approved to be filed as an issue, or does the operator want a different remedy route for rows 3, 6 and 10?
2. DR-0020's soft-start experiment was rejected. Should the successor startup record be written now, or does row 9 wait until the limiter decision on #190, given that one of the two remaining candidates is the limiter?
3. What spend cap and scope does #190 get, and does that authorization also cover #166's 135-point row-8 grid?
4. What is the refinement stopping rule, and the measurement policy for a missing -180 deg crossing, that #64 is waiting on?
5. Is the SG13G2 (BiCMOS) branch to be carried to parity with SG13CMOS5L, and with which pass device given DR-0001 and the HBT screen in DR-0001a, or is T1 sought on SG13CMOS5L alone?
6. PR #360 amends DR-0007, whose hash the committed item-5 coverage inventory pins, and that inventory is append-only evidence. Which of the three options in the [operator handoff on PR #360](https://github.com/2AMLogic/sg13g2-ldo/pull/360#issuecomment-7129638042) applies: (A) allowlist the one-line inventory refresh in the append-only check and re-pin the characterization selection, (B) mint a fresh inventory record and re-select it, or (C) leave DR-0007 unchanged and carry the rows 2, 5 and 7 proposals in a new file?
