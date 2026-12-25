"""Offline tests for crosscheck.py (issue #56).
Run: python3 -m unittest sim/ldo-cmos5l-monte-carlo/test_crosscheck.py"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crosscheck as x  # noqa: E402

HERE = Path(__file__).resolve().parent
RECORDS = HERE / "records"


def draw(proc, idx, value, seed=None, supply=None, status="pass"):
    sup = supply or {}
    sid = "/".join(f"{v:.3f}V" for v in sup.values()) or "novdd"
    return {"corner_id": f"{proc}/{sid}/27C/mc{idx}", "process": proc, "supply_v": sup,
            "temperature_c": 27, "status": status,
            "measurements": [{"name": "vout_v", "value": value, "status": status}],
            "monte_carlo": {"sample_index": idx, "seed": 1000 + idx if seed is None else seed}}


def rep(corners):
    return {"measurements": [{"name": "vout_v", "limits": {"min": 1.764, "max": 1.836}}],
            "corners": corners}


class CrosscheckTests(unittest.TestCase):
    def setUp(self):
        self.mc = rep([draw("tt", i, 1.80 + 0.001 * i) for i in range(5)]
                      + [draw("ss", i, 1.79, seed=9000 + i) for i in range(5)])

    def test_reproduction_identical(self):
        r = x.reproduction(self.mc, rep([draw("tt", i, 1.80 + 0.001 * i) for i in range(3)]), "tt/novdd/27C")
        self.assertTrue(r["ok"])
        self.assertEqual(r["compared"], 3)

    def test_reproduction_detects_value_and_seed_drift(self):
        r = x.reproduction(self.mc, rep([draw("tt", 0, 1.8001), draw("tt", 1, 1.801, seed=1)]), "tt/novdd/27C")
        self.assertFalse(r["ok"])
        self.assertEqual(r["seed_mismatches"], 1)
        self.assertGreater(r["max_abs_diff_v"], x.REPRO_TOL_V)

    def test_reproduction_detects_missing_value(self):
        r = x.reproduction(self.mc, rep([draw("tt", 0, None, status="error")]), "tt/novdd/27C")
        self.assertFalse(r["ok"])

    def test_negctl_pairs_by_sample_index(self):
        neg = rep([draw("tt", i, 1.86 + 0.001 * i, supply={"vref": 0.93}) for i in range(5)])
        r = x.negctl_pairs(self.mc, neg, "tt/novdd/27C")
        self.assertEqual((r["pairs"], r["seed_mismatches"]), (5, 0))
        self.assertAlmostEqual(r["delta_mean_v"], 0.06)
        self.assertAlmostEqual(r["delta_stdev_v"], 0.0)

    def test_attribution_zero_spread_check(self):
        att = rep([draw("tt_nom", i, x.COMMITTED_TT_NOM_V) for i in range(3)]
                  + [draw("tt_mosmm", i, 1.80 + 0.002 * i) for i in range(3)]
                  + [draw("tt_resmm", i, 1.80 + 0.001 * i) for i in range(3)])
        c = x.attribution(att, self.mc, "tt/novdd/27C")["checks"]
        self.assertTrue(c["no_mismatch_zero_spread"])
        self.assertTrue(c["no_mismatch_matches_committed_corner"])
        self.assertAlmostEqual(c["mos_variance_share"], 0.8)

    def test_seeds_and_csv_rows_cover_every_draw(self):
        self.assertTrue(x.seeds_distinct(self.mc)["ok"])
        self.assertFalse(x.seeds_distinct(rep([draw("tt", 0, 1.8, seed=5), draw("tt", 1, 1.8, seed=5)]))["ok"])
        rows = list(x.draw_rows("mc", self.mc))
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[0]["value_state"], "ok")


class RecordCheckTests(unittest.TestCase):
    def setUp(self):
        self.source = RECORDS / "20261009-003009-3ee8306"

    def copy_record(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        rec = Path(tmp.name) / self.source.name
        shutil.copytree(self.source, rec)
        shutil.copyfile(self.source.with_suffix(".csv"), rec.with_suffix(".csv"))
        return rec

    def test_committed_records_reproduce(self):
        records = sorted(p for p in RECORDS.iterdir() if p.is_dir())
        self.assertGreaterEqual(len(records), 2)
        for rec in records:
            with self.subTest(rec=rec.name):
                self.assertEqual(x.check_record(rec), [])

    def test_invariant_failures(self):
        def check(section, key, value, failure):
            doc = json.loads((self.source / "crosscheck.json").read_text())
            section(doc)[key] = value
            self.assertEqual(x.invariant_failures(doc), [failure])

        check(lambda d: d["reproduction"], "ok", False, "reproduction")
        check(lambda d: d["seeds"]["mc"], "ok", False, "seeds")
        for key in ("no_mismatch_zero_spread", "no_mismatch_matches_committed_corner"):
            with self.subTest(key=key):
                check(lambda d: d["attribution"]["checks"], key, False, "sampler control")
        check(lambda d: d["negctl_pairs"], "seed_mismatches", 1, "negative-control seed pairing")

        doc = json.loads((self.source / "crosscheck.json").read_text())
        account = next(a for a in doc["accounting"] if a["request"] == "mc")
        oid, pop = next(iter(account["populations"].items()))
        pop["draws"] += 1
        self.assertEqual(x.invariant_failures(doc), [f"accounting mc {oid}"])

    def test_reports_drift_for_each_artifact_and_dangling_reference(self):
        rec = self.copy_record()
        sample = rec / "yield/tt_27C.samples.json"
        # Universal-newline reads would miss this byte drift.
        sample.write_bytes(sample.read_bytes().replace(b"\n", b"\r\n"))
        missing = rec / "yield/attribution/tt_nom_27C.samples.json"
        extra = missing.with_name("extra.samples.json")
        missing.rename(extra)
        broken = extra.with_name("broken.samples.json")
        broken.symlink_to(missing.name)
        report = rec / "yield/tt_27C.yield.json"
        data = json.loads(report.read_text())
        data["samples"] = "gone.samples.json"
        report.write_text(json.dumps(data))
        (rec / "crosscheck.json").write_text("{}\n")
        rec.with_suffix(".csv").write_text("tampered\n")

        result = subprocess.run([HERE / "run_campaign.sh", "check", rec],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1, result.stderr)
        for path in (sample, missing, extra, broken, report, rec / "crosscheck.json"):
            self.assertIn(str(path.relative_to(rec)), result.stderr)
        self.assertIn(rec.with_suffix(".csv").name, result.stderr)
        self.assertIn("gone.samples.json", result.stderr)

    def test_missing_crosscheck_and_csv(self):
        rec = self.copy_record()
        (rec / "crosscheck.json").unlink()
        rec.with_suffix(".csv").unlink()
        failures = "\n".join(x.check_record(rec))
        self.assertIn("crosscheck.json", failures)
        self.assertIn(rec.with_suffix(".csv").name, failures)

    def test_checks_invariants_against_raw_reports(self):
        rec = self.copy_record()
        path = rec / "raw/row2-repro.sim.json"
        report = json.loads(path.read_text())
        draw = next(c for c in report["corners"] if c.get("monte_carlo"))
        draw["monte_carlo"]["seed"] = -1
        path.write_text(json.dumps(report))
        self.assertIn("crosscheck invariants failed: reproduction", x.check_record(rec))

    def test_invalid_raw_draw_returns_a_failure(self):
        rec = self.copy_record()
        path = rec / "raw/row2-mc.sim.json"
        report = json.loads(path.read_text())
        report["corners"].append(next(c for c in report["corners"] if c.get("monte_carlo")))
        path.write_text(json.dumps(report))
        self.assertIn("duplicate sample_index", "\n".join(x.check_record(rec)))

    def test_only_submit_can_create_record_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            for cmd in ("check", "analyse", "unknown"):
                with self.subTest(cmd=cmd):
                    rec = Path(tmp) / cmd
                    result = subprocess.run([HERE / "run_campaign.sh", cmd, rec],
                                            capture_output=True, text=True, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(rec.exists())

    def test_driver_has_no_inline_python(self):
        script = (HERE / "run_campaign.sh").read_text()
        self.assertNotRegex(script, r"\bpython3\s+-c\b")
        self.assertNotRegex(script, r"""<<-?\s*['"]?PY\w*""")


if __name__ == "__main__":
    unittest.main()
