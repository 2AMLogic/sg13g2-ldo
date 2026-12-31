"""Offline tests for clamp_campaign.py: no simulator, no PDK."""
import contextlib
import csv
import gzip
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import clamp_campaign as cc


class Verdict(unittest.TestCase):
    def test_peak_is_absolute_and_reports_its_time(self):
        self.assertEqual(cc.peaks([0, 1, 2], [3.63, 3.63, 0.0], [3.0, 0.3, 3.4]), (3.4, 2))

    def test_limit_is_not_rounded(self):
        peak, _ = cc.peaks([0], [3.63], [0.3299])
        self.assertGreater(peak, cc.LIMIT_V)

    def test_main_set_covers_the_grid_extension_and_controls(self):
        cases = cc.main_cases()
        kinds = {}
        for c in cases:
            kinds[(c["kind"], c["variant"])] = kinds.get((c["kind"], c["variant"]), 0) + 1
        self.assertEqual(kinds[("profile", "new")], 151)
        self.assertEqual(kinds[("dc", "new")], 135)
        self.assertEqual(kinds[("dc", "control")], 135)
        for variant in ("new", "control"):
            shorts = [c for c in cases if c["kind"] == "short" and c["variant"] == variant]
            self.assertEqual({c["cout_nf"] for c in shorts}, {1000})

    def test_short_extension_is_the_worst_extension_point_on_both_cores(self):
        cases = cc.short_extension_cases()
        self.assertEqual([(c["variant"], c["tmax_ns"]) for c in cases],
                         [("control", 1000), ("new", 1000), ("new", 250)])
        for c in cases:
            self.assertEqual({k: c[k] for k in cc.WORST}, cc.WORST)
            self.assertEqual((c["kind"], c["load_ohm"], c["cout_nf"], c["esr_mohm"]),
                             ("short", 36, 4700, 0))

    def test_committed_records_list_exactly_what_the_planner_plans(self):
        for name, planned in (("main", cc.main_cases()),
                              ("short-extension", cc.short_extension_cases())):
            found = sorted(Path(cc.HERE, "records").glob(f"*/{name}.csv"))
            self.assertTrue(found, f"no committed {name} record")
            with open(found[-1], newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual({r["case"] for r in rows}, {c["id"] for c in planned}, name)

    def test_every_request_is_a_full_cross_product(self):
        for g in cc.groups(cc.main_cases()):
            n = 1
            for axis in ({cc.section(c) for c in g}, {c["temp"] for c in g}, {c["vin"] for c in g}):
                n *= len(axis)
            self.assertEqual(n, len(g))


class CommittedEvidence(unittest.TestCase):
    """Every recorded value re-derives from committed bytes (no rawfiles)."""
    rid = "20261231-153636-437b2ea"

    def test_unknown_record_is_an_error(self):
        with self.assertRaisesRegex(cc.Error, "record not found"):
            cc.cmd_check(SimpleNamespace(rid="nonexistent-judge-531"))

    def test_every_committed_csv_and_manifest_re_derives(self):
        sets = list(cc.record_sets())
        collected = list(Path(cc.HERE, "records").glob("*/*.csv"))
        self.assertEqual(len(sets), len(collected))
        for rec, name in sets:
            with self.subTest(rec=Path(rec).name, set=name):
                cc.check_set(rec, name)

    def test_committed_traces_agree_with_the_csv_peaks(self):
        rec = Path(cc.HERE, "records", self.rid)
        rows = {r["case"]: r for r in cc.sc.read_csv(str(rec / "main.csv"))
                if r["device"] == "mpass" and r["state"] == "top"}
        traces = [p for p in (rec / "traces").glob("*.csv.gz") if p.name[:-7] in rows]
        self.assertTrue(traces)
        for path in traces:
            t = cc.sc.read_trace(path)
            gate = t["v(xtop.eaout)"]
            peak, _ = cc.peaks(t["t"], t["v(vin)"], gate)
            # traces are written to 9 significant digits
            self.assertAlmostEqual(peak, float(rows[path.name[:-7]]["peak_v"]), delta=2e-8)

    def test_altered_evidence_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = Path(tmp) / self.rid
            shutil.copytree(Path(cc.HERE, "records", self.rid), rec)
            cc.check_set(str(rec), "main")
            target = rec / "main.csv"
            original = target.read_bytes()
            target.write_bytes(original.replace(b",2.955", b",2.855", 1))
            self.assertNotEqual(target.read_bytes(), original)
            with self.assertRaisesRegex(cc.Error, "does not re-derive"):
                cc.check_set(str(rec), "main")
            target.write_bytes(original)
            path = Path(cc.reduced_path(str(rec), "main"))
            reduced = json.loads(gzip.decompress(path.read_bytes()))
            entry = next(e for k, e in reduced.items() if k.startswith("dc_new"))
            gate = entry["names"].index("v(xshort.eaout)")
            for sample in entry["samples"]:
                sample[gate] -= 0.1
            path.write_bytes(gzip.compress(json.dumps(reduced).encode()))
            with self.assertRaisesRegex(cc.Error, "does not re-derive"):
                cc.check_set(str(rec), "main")
            path.unlink()
            with self.assertRaises(cc.Error):
                cc.check_set(str(rec), "main")


class Planning(unittest.TestCase):
    def test_short_extension_pins_each_generated_model_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            staged = {f"{name}.osdi": "0" * 64 for name in cc.bb.OSDI_ORDER}
            with mock.patch.object(cc, "HERE", tmp), mock.patch.dict(os.environ, PDK_ROOT=tmp), \
                    mock.patch.object(cc, "verify_pdk_pin", return_value="test-pdk"), \
                    mock.patch.object(cc.sc, "staged_osdi", return_value=staged), \
                    contextlib.redirect_stdout(io.StringIO()):
                cc.cmd_plan(SimpleNamespace(rid="test", set="short-extension"))
            requests = Path(tmp, "records/test/requests/short-extension")
            plan = json.loads((requests / "plan.json").read_text())
            self.assertEqual(len(plan["groups"]), 3)
            for group in plan["groups"]:
                wrapper = requests / group["group"] / "corners.lib"
                self.assertEqual(group["models_lib_sha256"], cc.sha256_file(wrapper))


class ArtifactPaths(unittest.TestCase):
    def test_portable_and_absolute_rawfile_paths_both_resolve(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "corner" / "waveform.raw"
            raw.parent.mkdir()
            raw.write_bytes(b"not a rawfile")
            for name in ("corner/waveform.raw", str(raw)):
                corner = {"status": "pass", "artifacts": {"raw": name}}
                # found, then refused for its content rather than its path
                with self.assertRaisesRegex(cc.Error, "invalid rawfile"):
                    cc.read_case({}, corner, tmp)


class Collector(unittest.TestCase):
    """Replay a real report and its saved waveform through the CSV writer."""
    rid = "20261231-153636-437b2ea"
    group = "g017_short_new"
    bench = Path("sim/ldo-cmos5l-gate-clamp")

    @classmethod
    def setUpClass(cls):
        cls.record = Path(cc.HERE) / "records" / cls.rid
        cls.request = cls.record / "requests/main" / cls.group
        original = json.loads((cls.record / "requests/main/plan.json").read_text())
        cls.case = next(g for g in original["groups"] if g["group"] == cls.group)["cases"][0]
        cls.trace = cc.sc.read_trace(cls.record / "traces" / (cls.case["id"] + ".csv.gz"))
        cls.trace = {"time": cls.trace.pop("t"), **cls.trace}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.rec = root / self.bench / "records" / self.rid
        self.gd = self.rec / "requests/main" / self.group
        self.gd.mkdir(parents=True)
        self.args = SimpleNamespace(rid=self.rid, set="main", concurrency=1)
        for filename in ("tb.spice", "corners.lib", "request.json", "osdi-inventory.json"):
            shutil.copyfile(self.request / filename, self.gd / filename)
        shutil.copyfile(self.record / cc.sc.PREAMBLE_NAME, self.rec / cc.sc.PREAMBLE_NAME)
        manifest = json.loads((self.record / "main.manifest.json").read_text())
        plan = {k: manifest[k] for k in ("rid", "set", "source_sha256", "git_sha", "pdk_pinned_commit")}
        plan.update(requested=1, groups=[{"group": self.group, "cases": [self.case],
                                         "tb_sha256": cc.sha256_file(self.gd / "tb.spice"),
                                         "models_lib_sha256": cc.sha256_file(self.gd / "corners.lib")}],
                    preamble_sha256=cc.sha256_file(self.rec / cc.sc.PREAMBLE_NAME))
        (self.gd.parent / "plan.json").write_text(json.dumps(plan))
        self.report = json.loads((self.request / "report.json").read_text())
        self.raw = root / "waveform.raw"
        self.raw.touch()
        self.report["corners"][0]["artifacts"]["raw"] = str(self.raw)
        self.data = {k: list(v) for k, v in self.trace.items()}
        # The design checkout changes between plan and collect.
        target = Path(cc.NETLISTS["new"]).relative_to(cc.REPO)
        self.design = root / target
        self.design.parent.mkdir(parents=True)
        self.planned_design = Path(cc.NETLISTS["new"])
        shutil.copyfile(cc.NETLISTS["control"], self.design)
        patch = mock.patch.multiple(cc, REPO=str(root), HERE=str(root / self.bench),
                                    NETLISTS={"new": str(self.design)})
        patch.start()
        self.addCleanup(patch.stop)

    def collect(self):
        (self.gd / "report.json").write_text(json.dumps(self.report))
        with mock.patch.object(cc.bb, "read_raw", return_value=(list(self.data), self.data, False, "")), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = cc.cmd_collect(self.args)
        with (self.rec / "main.csv").open() as f:
            return rc, list(csv.DictReader(f))

    def assert_missing(self, why):
        rc, rows = self.collect()
        self.assertEqual(rc, 1)
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row["verdict"], "missing")
            self.assertIn(why, row["why"])
            self.assertEqual(row["peak_v"], "")

    def test_replay_records_submitted_core_after_checkout_changes(self):
        rc, rows = self.collect()
        self.assertEqual(rc, 0)
        self.assertEqual([r["verdict"] for r in rows], ["pass"] * 4)
        mp = next(r for r in rows if r["device"] == "mpass")
        self.assertAlmostEqual(float(mp["peak_v"]), 2.4670, places=4)
        self.assertEqual(float(mp["peak_v"]), max(float(mp[k + "_peak_v"])
                                                  for k in ("apply", "hold", "release")))
        m = json.loads((self.rec / "main.manifest.json").read_text())
        path = self.design.relative_to(cc.REPO).as_posix()
        measured = [e["sha256"] for e in self.report["environment"]["netlist_closure"] if e["path"] == path]
        self.assertEqual(measured, [m["source_sha256"][path]])
        self.assertNotEqual(cc.sha256_file(self.design), measured[0])

    def test_pre_submit_design_edit_stops_before_dispatch(self):
        with mock.patch.object(cc.subprocess, "call") as call:
            with self.assertRaisesRegex(cc.Error, "changed after planning"):
                cc.cmd_submit(self.args)
            call.assert_not_called()

    def test_relabelled_model_section_stops_before_dispatch(self):
        shutil.copyfile(self.planned_design, self.design)
        wrapper = self.gd / "corners.lib"
        wrapper.write_text(wrapper.read_text().replace('" mos_ff', '" mos_tt'))
        with mock.patch.object(cc.subprocess, "call") as dispatch:
            with self.assertRaisesRegex(cc.Error, "corners.lib changed after planning"):
                cc.cmd_submit(self.args)
            dispatch.assert_not_called()

    def test_report_with_relabelled_model_section_is_missing(self):
        wrapper = self.gd / "corners.lib"
        wrapper.write_text(wrapper.read_text().replace('" mos_ff', '" mos_tt'))
        self.report["environment"]["models_lib_sha256"] = cc.sha256_file(wrapper)
        self.assert_missing("submitted corners.lib digest differs")

    def test_collected_rawfile_replay_is_read_only_and_detects_drift(self):
        # Encode the saved trace as an ASCII transient rawfile so both the
        # collector and the replayer read and hash exactly the same bytes.
        with self.raw.open("w") as f:
            f.write(f"Flags: real\nNo. Variables: {len(self.data)}\n")
            f.write(f"No. Points: {len(self.data['time'])}\nVariables:\n")
            for i, name in enumerate(self.data):
                f.write(f"{i} {name} {'time' if name == 'time' else 'voltage'}\n")
            f.write("Values:\n")
            for i, values in enumerate(zip(*self.data.values())):
                print(i, *values, file=f)
        (self.gd / "report.json").write_text(json.dumps(self.report))
        self.args.raw_dir = self.raw.parent
        path = Path(cc.reduced_path(self.rec, "main"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cc.cmd_collect(self.args), 0)
            original = path.read_bytes()
            self.assertEqual(cc.cmd_reduce(self.args), 0)
            self.assertEqual(path.read_bytes(), original)

            # Alter a nonbinding timestamp. Python compares these two zeros as
            # equal and the CSV and summary still reproduce.
            reduced = json.loads(gzip.decompress(original))
            samples = reduced[self.case["id"]]["samples"]
            self.assertEqual(repr(samples[0][0]), "0.0")
            samples[0][0] = -0.0
            changed = gzip.compress(json.dumps(reduced).encode())
            path.write_bytes(changed)
            cc.check_set(self.rec, "main")
            with self.assertRaisesRegex(cc.Error, "samples differ from the rawfile"):
                cc.cmd_reduce(self.args)
            self.assertEqual(path.read_bytes(), changed)

    def test_report_error_even_with_usable_raw(self):
        self.report["error"] = {"message": "job failed"}
        self.assert_missing("report error")

    def test_failed_report(self):
        self.report["status"] = "fail"
        self.assert_missing("report status")

    def test_failed_batch_exit(self):
        self.report["environment"]["remote"]["exit_code"] = "1"
        self.assert_missing("batch job state")

    def test_failed_corner_even_with_usable_raw(self):
        self.report["corners"][0]["status"] = "fail"
        self.assert_missing("corner status")

    def test_terminal_sample_only(self):
        self.data = {k: v[-1:] for k, v in self.data.items()}
        self.assert_missing("too few time samples")

    def test_nan_during_hold_is_not_a_peak(self):
        self.data["v(xtop.eaout)"][len(self.data["time"]) // 2] = float("nan")
        self.assert_missing("non-finite")

    def test_missing_device_probe_invalidates_the_case(self):
        del self.data["v(xtop.xamp.c1)"]
        self.assert_missing("not in rawfile")

    def test_measured_overstress_is_a_failed_verdict(self):
        self.data["v(xtop.eaout)"][len(self.data["time"]) // 2] = 0.0
        rc, rows = self.collect()
        self.assertEqual(rc, 3)
        mp = next(r for r in rows if r["device"] == "mpass")
        self.assertEqual(mp["verdict"], "fail")
        self.assertAlmostEqual(float(mp["hold_peak_v"]), 3.63)

    def test_gap_during_hold(self):
        for v in self.data.values():
            del v[6000:7000]
        self.assert_missing("gap exceeds")

    def test_unresolved_release_edge(self):
        i = [i for i, t in enumerate(self.data["time"]) if not 0.011 < t < 0.0110001]
        self.data = {k: [v[j] for j in i] for k, v in self.data.items()}
        self.assert_missing("no sample inside stimulus edge")

    def test_wrong_submitted_core(self):
        self.report["environment"]["netlist_closure"][-1]["sha256"] = cc.sha256_file(self.design)
        self.assert_missing("submitted netlist closure")

    def test_wrong_worker_core(self):
        self.report["environment"]["remote"]["runner_netlist_closure"][-1]["sha256"] = cc.sha256_file(self.design)
        self.assert_missing("worker netlist closure")


if __name__ == "__main__":
    unittest.main()
