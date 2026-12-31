# SG13CMOS5L pass-gate clamp stress campaign (issue #529, DR-0022)

Schematic level. Ideal 0.90 V reference and 2 uA bias sink, no current
limiter, no mismatch. Every simulation ran on the batch fleet through
`clamp_campaign.py`; a case passes only if the unrounded peak
`|V(source) - V(gate)|` is at most 3.3 V, and a missing or errored corner
cannot pass.

Record: [`records/20261231-153636-437b2ea/`](records/20261231-153636-437b2ea/).
`*.manifest.json` holds the source and netlist sha256, PDK pin, tool versions,
job ids and per-group worst case; `*.csv` one row per case and device (stimulus,
corner, load, peak, peak time or DC state, `VOUT`); `reduced/` the samples that
re-derive every CSV row (see "Committed evidence"); `traces/` whole `VOUT`,
supply, enable and gate/source waveforms of some transient cases only: the worst
peak of each profile, residual and short group, and every residual and short
case. **No DC case has a trace**, including the DC hard short that sets the
overall 2.9552 V peak; its samples are in `reduced/`.

Stimuli:

- `profile`: startup bench profile (enable 1 ms, disable 7 ms, re-enable 9 ms,
  end 15 ms) on the 135-point PVT/VIN grid (1.8 kohm, 1 uF) and the 16-point
  load x Cout x ESR extension.
- `dc`: enabled and disabled at no load and 36 ohm, and enabled with `VOUT`
  forced to 0 V, on the 135-point grid.
- `residual`: at FF / res_wcs / 125 C / 3.63 V, 4.7 uF, a 50 us disable and
  re-enable with charge left on the output, at no load and 36 ohm.
- `short`: same corner, from 36 ohm regulation. The DR-0017 shunt (10 mohm,
  100 ns edges) is applied at 1 ms and released at 11 ms. The record
  above covers 1 uF. The current planner also requests 4.7 uF at zero ESR.
- Control: the unmodified core (`control_core_8a515b27.spice`) on the DC grid
  and at the worst recorded extension point.

## Pass-device peak `|VSG|` (V)

| Case | Repaired core | Cases | Unmodified control |
| --- | --- | --- | --- |
| startup / disable / re-enable | 2.9488 | 151 / 151 pass | 3.6288 (fail) |
| residual-charge re-enable | 2.4615 | 2 / 2 pass | 3.6252 (fail, 1 of 2) |
| switched output short | 2.4670 | 1 / 1 pass | 3.6242 (fail) |
| DC hard short | 2.9552 | 135 / 135 pass | 3.6274 (fail, 45 of 135) |
| DC enabled, 36 ohm | 1.4703 | 135 / 135 pass | 1.4704 |
| DC enabled, no load | 0.5899 | 135 / 135 pass | 0.5899 |
| DC disabled, both loads | < 1 uV | 270 / 270 pass | < 1 uV |

The repaired core's peaks are at SS / res_bcs / -40 C (startup and DC short)
and at the recorded corner for the two fault cases. The clamp devices
`XMc1`..`XMc3` peak at 0.99 V (`|V_GS| = |V_DS|`) over all the same cases.

With the maximum timestep divided by 4 the binding peaks are 2.9486 V
(startup, 250 ns), 2.4612 V (residual, 25 ns) and 2.4670 V (short, 250 ns):
the verdict holds.

**4.7 uF switched short (incomplete).** Record
[`records/20261231-195116-a0842a9/`](records/20261231-195116-a0842a9/), pinned PDK: the repaired core at a 1 us
maximum step peaks at 2.4672 V (application 2.1550, hold 2.4672, release
2.4670), pass. Both other cases are `missing` in this record. The
[control job](records/20261231-195116-a0842a9/requests/short-extension/g000_short_control/klt-sim.stderr)
launched before the waiting client was interrupted. The
[250 ns job](records/20261231-195116-a0842a9/requests/short-extension/g001_short_new/klt-sim.stderr)
encountered a capacity refusal and its final launch state is unknown.
Check the job IDs in those logs on the fleet before repeating the runs.
The table and timestep check above cover 1 uF for the switched short.

## Regulation

On the DC grid `VOUT` is 1.8002 to 1.8007 V at no load and 1.7996 to 1.8002 V
at 36 ohm, over all 135 points. Dropout and Iq before and after are in the
row-4 and row-7 envelopes under `../ldo-cmos5l-pvt-sweep/`.

## Committed evidence

`reduced/<set>.json.gz` holds, for each case, its rawfile sha256 and, at full
float precision, the first and last samples, each output's extremes and the
sample at each device's peak (also per phase for a switched short). This
re-derives each `<set>.csv` byte for byte and the manifest summary, offline:

```bash
python3 clamp_campaign.py check            # every record; or --rid <rid>
```

CI runs the same check through `test_clamp_campaign.py`. It shows that the
recorded values follow from the committed samples. It cannot show that an
omitted sample is no larger: that needs the full rawfiles (sha256 per case in
the CSV), which `collect` graded. With the full rawfiles available, run
`reduce --rid <rid> --set <set> --raw-dir <dir>` to compare a fresh
reduction with the published samples, CSV and manifest summary. A difference
returns a nonzero exit and preserves the published files. The rawfiles total
about 460 MB. Each record's `<rid>.md` beside its directory lists the stored files.

The `report.json` files of the two records above quote absolute paths of the
submitting worktree. They are kept as collected; later submissions use
`--portable-paths`.

## Reproducing

```bash
export PDK_ROOT=<pinned PDK with OSDI built>
python3 clamp_campaign.py plan    --rid <rid> --set main
python3 clamp_campaign.py submit  --rid <rid> --set main
python3 clamp_campaign.py collect --rid <rid> --set main
# then --set tight
# after each collect, check what was written
python3 clamp_campaign.py check   --rid <rid>
```

To append only the 4.7 uF extension, use a fresh run ID and run `plan`,
`submit` and `collect` with `--set short-extension`. This submits three
single-corner batch requests at FF / WCS / 125 °C / 3.63 V and 36 Ω.
Both cores run at a maximum step of 1 µs and the repaired core also runs
at 250 ns. The short-case CSV gives the unrounded peak for each device
during application (1–1.0001 ms), hold (1.0001–11 ms), and release through
recovery (11–16 ms). The overall peak includes pre-fault regulation.

Planning pins the deck, its includes and each group's `corners.lib`, which
maps process labels to model sections. Submission checks these files and
the request before dispatch. Collection checks the reported
`models_lib_sha256` against the plan and verifies the deck and its includes
against the reported closure and the worker's measured include digests.
Existing records can still be checked and replayed. Submitting or collecting
a new run requires a plan with the wrapper digest. Collection requires
a successful job and corner, finite probe values, time coverage at the
requested maximum step and samples at both ends and inside each stimulus
edge. Exit 1 indicates incomplete evidence. Exit 3 indicates a measured
limit violation on the repaired core. Control violations appear in the CSV.
