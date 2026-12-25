"""Offline controls for the row-2 output window and its item-5 citation."""

import json
import math
import unittest
from pathlib import Path

import row2_envelope as ev
import row5_envelope as regulation
import row_envelope as shared
from item5_citation_fixture import Item5CitationFixture

try:
    import klayout_tools.sim as klt
except ImportError:
    klt = None


class Request(unittest.TestCase):
    def test_same_eight_biases_as_row5_each_grades_vout(self):
        req = ev.request_obj("/osdi", shared.coords())
        self.assertEqual(req["backend"], "batch")
        self.assertNotIn("exclude", req)
        self.assertEqual(len(req["corners"]["process"]) * len(req["corners"]["temperature_c"]), 45)
        self.assertEqual(req["measurements"], [])
        steps = req["analysis_steps"]
        self.assertEqual(len(steps), 8)
        for step in steps:
            (m,) = step["measurements"]
            self.assertEqual(m.pop("limits"), {"min": 1.764, "max": 1.836})
            self.assertEqual(m.pop("spec_row"), "dr0007-row2-output")
            self.assertEqual(m, {"name": "vout_v", "expr": "v(vout)", "unit": "V"})
        self.assertEqual(steps, regulation.analysis_steps())

    def test_same_circuit_as_the_row5_bench(self):
        def body(driver):
            template = Path(driver.REPO, driver.TEMPLATE).read_text()
            deck = shared.tb_text(driver.DESIGN_NETLIST, template)
            return [s for s in deck.splitlines() if s and not s.startswith("*")]

        self.assertEqual(body(ev), body(regulation))

    @unittest.skipUnless(klt, "pinned klayout-tools required")
    def test_klt_resolves_and_grades_both_inclusive_limits_on_each_step(self):
        _, specs = klt._resolve_analysis_and_measurements(ev.request_obj("/osdi", shared.coords()))
        self.assertCountEqual([m["name"] for m in specs], ev.GRADED)
        self.assertEqual(klt._summarise_limits(specs)[1], 8)
        for m in specs:
            self.assertEqual(m["spec_row"], "dr0007-row2-output")
            for bound, outside in [(1.764, 0.0), (1.836, 2.0)]:
                self.assertEqual(klt._grade_measurement_value(m, bound)[0], "pass")
                value = math.nextafter(bound, outside)
                self.assertEqual(klt._grade_measurement_value(m, value)[0], "fail")


def fixture_report():
    """Synthetic values for offline tests only. Never write to the evidence tree."""
    return {
        "status": "pass",
        "passed": 45,
        "failed": 0,
        "errored": 0,
        "inconclusive": 0,
        "netlist": "tb.spice",
        "environment": {"backend": {"resolved": "batch"}},
        "coverage": {"measurements_with_limits": 8},
        "measurements": [
            {
                "name": name,
                "status": "pass",
                "limits": {"min": 1.764, "max": 1.836},
                "spec_row": "dr0007-row2-output",
            }
            for name in ev.GRADED
        ],
        "corners": [
            {
                "corner_id": shared.corner_id(*coord),
                "status": "pass",
                "steps": [{"name": step, "kind": "op", "status": "ok"} for step in ev.STEP_NAMES],
                "measurements": [
                    {"name": name, "status": "pass", "value": 1.8} for name in ev.GRADED
                ],
            }
            for coord in shared.coords()
        ],
    }


class Summary(unittest.TestCase):
    def test_extremes_are_over_all_corners_and_points(self):
        report = fixture_report()
        low, high = report["corners"][17], report["corners"][42]
        low["measurements"][2]["value"] = 1.765
        high["measurements"][6]["value"] = 1.832
        prov = {"record_id": "fixture"}
        summary, points = ev.summarise_report(report, prov)
        self.assertTrue(summary["definitive"])
        for key, corner, idx, margin in [
            ("worst_low", low, 2, 0.001),
            ("worst_high", high, 6, 0.004),
        ]:
            w = summary[key]
            self.assertEqual(w["corner_id"], corner["corner_id"])
            self.assertEqual(w["measurement"], ev.GRADED[idx])
            self.assertAlmostEqual(w["margin_v"], margin)
        self.assertEqual(summary["worst_low"]["vin_v"], 2.97)
        self.assertEqual(summary["worst_low"]["iload_ma"], 50)
        self.assertEqual(summary["worst_high"]["vin_v"], 3.63)
        self.assertEqual(summary["worst_high"]["iload_ma"], 25)
        md = ev.summary_md(summary, points, prov)
        for phrase in (
            "1.765",
            "1.832",
            low["corner_id"],
            high["corner_id"],
            "0.90 V",
            "reference error",
            "discrete",
            "mismatch",
            "item 6",
            "schematic",
            "limiter",
            "inclusive",
            "Open",
        ):
            self.assertIn(phrase, md)

    def test_even_an_inconsistent_pass_cannot_hide_an_out_of_window_value(self):
        report = fixture_report()
        m = report["corners"][-1]["measurements"][-1]
        for value, valid in [
            (1.764, True),
            (1.836, True),
            (math.nextafter(1.764, 0), False),
            (math.nextafter(1.836, 2), False),
            (None, False),
        ]:
            with self.subTest(value=value):
                m["value"] = value
                s, _ = ev.summarise_report(report, {"record_id": "fixture"})
                self.assertEqual(s["envelope_status"], "pass")
                self.assertIs(s["definitive"], valid)

    def test_incomplete_or_failing_grid_never_earns_credit(self):
        for change in (
            lambda r: r["corners"].pop(),
            lambda r: r["corners"].__setitem__(1, r["corners"][0]),
            lambda r: r["corners"][0]["steps"].pop(),
            lambda r: r["corners"][0]["steps"][1].update(status="error"),
            lambda r: r["corners"][0]["measurements"].pop(),
            lambda r: r["corners"][0]["measurements"][0].update(status="fail"),
            lambda r: r["corners"][0].update(status="error"),
            lambda r: r["measurements"][1].pop("spec_row"),
            lambda r: r["environment"]["backend"].update(resolved="local"),
            lambda r: r.update(status="fail"),
        ):
            report = fixture_report()
            change(report)
            self.assertFalse(ev.summarise_report(report, {"record_id": "fixture"})[0]["definitive"])

    def test_probe_is_not_definitive(self):
        report = fixture_report()
        keep = {shared.corner_id(*c) for c in shared.coords(probe=True)}
        report["corners"] = [c for c in report["corners"] if c["corner_id"] in keep]
        report["passed"] = 2
        summ, _ = ev.summarise_report(report, {"record_id": "probe", "probe": True})
        self.assertTrue(summ["coordinates_exactly_once"])
        self.assertFalse(summ["definitive"])


class Check(Item5CitationFixture, unittest.TestCase):
    EV = ev
    ROW_ID = ev.ROW2_ID

    def setUp(self):
        super().setUp()
        self.drop_row_members()
        # Keep a controlled passing case even if the fleet reports a failure.
        matrices = [rid for rid in shared.records(self.root) if not rid.endswith("-probe")]
        self.rid = "fixture"
        self.record = Path(self.root, self.rid)
        # Exercise mutations on a copy of the batch record once available.
        self.tamper_target = Path(self.root, matrices[-1]) if matrices else self.record
        self.record.mkdir()
        subs = {
            "design_netlist_include": shared.design_netlist_include(4, ev.DESIGN_NETLIST),
            "osdi_dir": "/osdi",
            "pdk_models_dir": "/models",
        }
        files = ev.request_files(subs, shared.coords(), Path(self.repo, ev.TEMPLATE).read_text())
        shared.write_or_check(self.record, files, check=False)
        prov = {
            "record_id": self.rid,
            "probe": False,
            "substitutions": subs,
            "input_sha256": {p: ev.sha256_file(Path(self.repo, p)) for p in ev.INPUTS},
            shared.PDK_PIN_PROJECTION_FIELD: shared.pdk_pin_projection_sha256(),
        }
        report = fixture_report()
        report["environment"].update(
            ngspice_options=ev.NGSPICE_OPTIONS,
            models_lib_sha256=ev.sha256_file(self.record / "corners.lib"),
        )
        report["provenance"] = {
            "input": {"content_hash": "sha256:" + ev.sha256_file(self.record / "tb.spice")}
        }
        (self.record / "provenance.json").write_text(json.dumps(prov))
        (self.record / "report.json").write_text(json.dumps(report))
        self.write_summary(self.record)

    def write_summary(self, record):
        files, _ = ev.summary_files(record)
        shared.write_or_check(record, files, check=False)

    def test_citation_optional_but_enforced_when_present(self):
        self.assertEqual(self.check(), 0, self.stderr)
        self.cite(self.rid)
        self.assertEqual(self.check(), 0, self.stderr)
        Path(self.repo, ev.DESIGN_NETLIST).write_text("* changed\n")
        self.assertEqual(self.check(), 1)
        self.assertIn("changed since the run", self.stderr)

    def test_missing_or_changed_bounds_and_tags_in_request_or_report(self):
        for file in ("request.json", "report.json"):
            path = self.tamper_target / file
            original = path.read_text()
            limit_error = "request limits" if file == "request.json" else "graded against"
            for key, changed in (("min", 1.70), ("max", 1.90), ("spec_row", "foreign")):
                for value in (None, changed):
                    with self.subTest(file=file, key=key, value=value):
                        doc = json.loads(original)
                        m = (
                            doc["analysis_steps"][4]["measurements"][0]
                            if file == "request.json"
                            else doc["measurements"][4]
                        )
                        target = m if key == "spec_row" else m["limits"]
                        if value is None:
                            del target[key]
                        else:
                            target[key] = value
                        path.write_text(json.dumps(doc))
                        self.assertEqual(self.check(), 1, self.stderr)
                        self.assertIn("spec_row" if key == "spec_row" else limit_error, self.stderr)
            path.write_text(original)

    def test_missing_corner_fails_even_with_regenerated_summaries(self):
        path = self.tamper_target / "report.json"
        report = json.loads(path.read_text())
        report["corners"].pop()
        path.write_text(json.dumps(report))
        self.write_summary(self.tamper_target)
        self.assertEqual(self.check(), 1)
        self.assertIn("coordinate", self.stderr)

    def test_regenerated_summaries_cannot_hide_a_false_pass(self):
        path = self.record / "report.json"
        report = json.loads(path.read_text())
        for value in (1.763, 1.837):
            with self.subTest(value=value):
                report["corners"][0]["measurements"][0]["value"] = value
                path.write_text(json.dumps(report))
                self.write_summary(self.record)
                self.assertEqual(self.check(), 1)
                self.assertIn("inconsistent", self.stderr)

    def test_cited_failure_is_rejected_even_when_reproducible(self):
        path = self.record / "report.json"
        report = json.loads(path.read_text())
        report.update(status="fail", passed=44, failed=1)
        corner = report["corners"][0]
        corner["status"] = "fail"
        corner["measurements"][0].update(value=1.76, status="fail")
        report["measurements"][0]["status"] = "fail"
        path.write_text(json.dumps(report))
        self.write_summary(self.record)
        self.assertEqual(self.check(), 0, self.stderr)
        self.cite(self.rid)
        self.assertEqual(self.check(), 1)
        self.assertIn("not definitive", self.stderr)


if __name__ == "__main__":
    unittest.main()
