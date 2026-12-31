#!/usr/bin/env python3
"""Negative controls for row7_envelope.py (issue #317). stdlib only, offline.

The point of these tests is the same as test_row4_envelope.py's: the row-7
envelope cannot be made to look definitive by anything short of a whole,
clean, graded 45-corner matrix with every (Vin, Iload) step ok -- a dropped
corner, a duplicated coordinate, a failed step, an errored corner, an
unresolved derived figure, a relaxed limit, a tampered input must each flip
`definitive` to False or raise a check problem.  The request-shape tests pin
the graded quantity itself: the difference must live inside the request as a
derived expr (the issue's "the verdict must be `klt sim`'s own"), never as an
offline subtraction, and the tolerances that bound the difference's numerical
noise must be pinned in the request too.
"""
import contextlib
import copy
import io
import json
import math
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import row7_envelope as ev  # noqa: E402
import row_envelope as re_  # noqa: E402
from item5_citation_fixture import Item5CitationFixture  # noqa: E402

try:                                    # the pinned klt's own grader, when installed
    import klayout_tools.sim as real_grader
except Exception:                       # noqa: BLE001 -- optional in stdlib-only runs
    real_grader = None


def full_report(n=ev.N_EXPECTED, worst=("ff", 125, "bcs"),
                nl_worst_ua=24.4930, fl_worst_ua=24.6614):
    """A synthetic all-pass 45-corner report in `klt sim`'s own shape, with
    step-scoped supply currents and the derived Iq figures both present.
    Nominal values are in the envelope's measured family: no-load ~22-25 uA,
    full-load supply current ~50.02-50.03 mA."""
    corners = []
    for i, (mos, temp, res) in enumerate(ev.coords()):
        nl = nl_worst_ua * 1e-6 if (mos, temp, res) == worst else 22.9e-6
        fl = fl_worst_ua * 1e-6 if (mos, temp, res) == worst else 23.0e-6
        meas = []
        for vn, vv in ev.VINS:
            for ln, lv in ev.LOADS:
                isup = nl if ln == "i0" else (fl + lv)
                meas.append({"name": f"{vn}_{ln}.isup_a", "value": isup,
                             "status": "pass", "step": f"{vn}_{ln}"})
        for vn, vv in ev.VINS:
            for ln, lv in ev.LOADS:
                name = f"iq_{ln}_{vn}_a"
                val = nl if ln == "i0" else fl
                meas.append({"name": name, "value": val, "status": "pass",
                             "derived_from": [f"{vn}_{ln}.isup_a"]})
        corners.append({
            "corner_id": ev.corner_id(mos, temp, res),
            "status": "pass",
            "diagnostics": [],
            "steps": [{"name": f"{vn}_{ln}", "kind": "op", "status": "ok"}
                      for vn, _ in ev.VINS for ln, _ in ev.LOADS],
            "measurements": meas,
        })
    corners = corners[:n]
    return {
        "schema_version": 3, "netlist": "tb.spice", "status": "pass",
        "corner_count": len(corners), "passed": len(corners), "failed": 0,
        "errored": 0, "inconclusive": 0,
        "coverage": {"measurements_with_limits": len(ev.GRADED)},
        "measurements": [{"name": m["name"], "limits": m.get("limits")}
                         for m in ev.measurements()],
        "corners": corners,
    }


PROV = {"record_id": "test-record", "probe": False, "substitutions": {}}


class RequestShape(unittest.TestCase):
    def test_matrix_is_45_distinct_coordinates(self):
        cs = ev.coords()
        self.assertEqual(len(cs), 45)
        self.assertEqual(len(set(cs)), 45)
        self.assertEqual(ev.N_EXPECTED, 45)

    def test_six_steps_cover_the_row_window(self):
        steps = ev.analysis_steps()
        self.assertEqual(len(steps), 6)
        names = [s["name"] for s in steps]
        self.assertEqual(len(set(names)), 6)
        alters = {s["name"]: s["alter"] for s in steps}
        for vn, vv in ev.VINS:
            self.assertAlmostEqual(alters[f"{vn}_i0"]["Vin"], vv, places=12)
            self.assertAlmostEqual(alters[f"{vn}_i0"]["Iload"], 0.0, places=12)
            self.assertAlmostEqual(alters[f"{vn}_i50m"]["Vin"], vv, places=12)
            self.assertAlmostEqual(alters[f"{vn}_i50m"]["Iload"], 0.050, places=12)
        for s in steps:
            self.assertEqual(s["analysis"], {"kind": "op", "args": ""})
            self.assertEqual([m["name"] for m in s["measurements"]], ["isup_a"])
            self.assertNotIn("limits", s["measurements"][0])
            self.assertNotIn("spec_row", s["measurements"][0])
        self.assertEqual(sorted(v for _, v in ev.VINS), [2.97, 3.30, 3.63])

    def test_the_verdict_is_klt_sims_own(self):
        # The graded difference must be INSIDE the request as a derived expr
        # over the step results -- never a repo-side subtraction, and never a
        # `.meas` card referencing another measurement's result.
        meas = {m["name"]: m for m in ev.measurements()}
        self.assertEqual(len(meas), 6)
        for vn, vv in ev.VINS:
            self.assertEqual(meas[f"iq_i0_{vn}_a"]["expr"], f"{vn}_i0.isup_a")
            self.assertEqual(meas[f"iq_i50m_{vn}_a"]["expr"],
                             f"{vn}_i50m.isup_a - 0.05")
            for n in (f"iq_i0_{vn}_a", f"iq_i50m_{vn}_a"):
                self.assertEqual(meas[n]["limits"], {"max": 30e-6})
                self.assertEqual(meas[n]["spec_row"], ev.ROW7_ID)
                self.assertIn("expr", meas[n])
                self.assertNotIn("spice", meas[n])

    def test_thresholds_are_the_row_target_not_a_relaxation(self):
        # DR-0007 row 7: "< 30 uA at no load and at full load".
        for m in ev.measurements():
            self.assertEqual(m["limits"], {"max": ev.TARGET_IQ_A})
        self.assertEqual(ev.TARGET_IQ_A, 30e-6)
        self.assertEqual(ev.ROW7_ID, "dr0007-row7-iq")

    def test_solver_tolerances_and_print_precision_are_pinned(self):
        # The numerical-noise bound the record states is only honest while the
        # request itself pins the tolerances it is derived from.
        req = ev.request_obj("/osdi", ev.coords())
        self.assertEqual(req["options"]["ngspice_options"],
                         {"reltol": 1e-9, "abstol": 1e-15})
        self.assertEqual(req["options"]["ngspice_init"], ["set numdgt=12"])
        self.assertEqual(req["analysis_steps"], ev.analysis_steps())
        self.assertEqual(req["options"]["timeout_s"], 600)

    def test_convergence_setting_is_stated_and_never_called_a_bound(self):
        self.assertAlmostEqual(ev.CONVERGENCE_SETTING_A,
                               1e-9 * 0.050 + 30e-6 * 1e-9 + 1e-15, places=30)
        self.assertFalse(hasattr(ev, "NOISE_BOUND_A"))
        s = ev.summarise_report(full_report(), PROV)[0]
        self.assertIn("NOT an error bound", s["solver_convergence_setting_note"])
        self.assertNotIn("numerical_noise_bound_a", s)

    def test_tight_profile_differs_from_standard_only_in_tolerances(self):
        std = ev.request_obj("/osdi", ev.coords())
        tight = ev.request_obj("/osdi", ev.coords(), "tight-1e-10")
        self.assertEqual(tight["options"]["ngspice_options"],
                         {"reltol": 1e-10, "abstol": 1e-15})
        std["options"].pop("ngspice_options")
        tight["options"].pop("ngspice_options")
        self.assertEqual(std, tight)

    def test_full_matrix_excludes_nothing_probe_excludes_the_gaps(self):
        self.assertNotIn("exclude", ev.request_obj("/osdi", ev.coords()))
        probe = ev.request_obj("/osdi", ev.coords(probe=True))
        self.assertEqual(len(probe["exclude"]), 2)

    def test_request_files_are_a_pure_function_of_template_and_subs(self):
        subs = {"design_netlist_include": "../x.spice",
                "pdk_models_dir": "/m", "osdi_dir": "/o"}
        tmpl = "body @@DESIGN_NETLIST@@\n"
        a = ev.request_files(subs, ev.coords(), tmpl)
        b = ev.request_files(subs, ev.coords(), tmpl)
        self.assertEqual(a, b)
        self.assertIn("../x.spice", a["tb.spice"])
        self.assertNotIn("@@", a["tb.spice"])
        self.assertEqual(a["corners.lib"].count(".lib mos_"), 15)
        self.assertIn("/o/psp103.osdi", a["request.json"])
        req = json.loads(a["request.json"])
        self.assertEqual(len(req["analysis_steps"]), 6)
        # 6 graded derived figures + 6 ungraded step supply currents.
        self.assertEqual(len(req["measurements"]), 6)
        n_step_meas = sum(len(s["measurements"]) for s in req["analysis_steps"])
        self.assertEqual(n_step_meas, 6)


class SummaryVerdict(unittest.TestCase):
    def summ(self, report, prov=None):
        return ev.summarise_report(report, prov or PROV)[0]

    def test_clean_full_matrix_is_definitive(self):
        s = self.summ(full_report())
        self.assertTrue(s["definitive"])
        self.assertEqual(s["n_corners_reported"], 45)
        self.assertTrue(s["coordinates_exactly_once"])
        self.assertAlmostEqual(s["worst_noload"]["iq_ua"], 24.4930, places=6)
        self.assertAlmostEqual(s["worst_fullload"]["iq_ua"], 24.6614, places=6)
        self.assertAlmostEqual(s["margin_fullload_ua"], 30.0 - 24.6614, places=6)
        self.assertEqual(s["worst_fullload"]["mos"], "ff")
        self.assertEqual(s["worst_fullload"]["temp_c"], 125)

    def test_a_dropped_corner_is_not_definitive(self):
        s = self.summ(full_report(n=44))
        self.assertFalse(s["definitive"])
        self.assertFalse(s["coordinates_exactly_once"])

    def test_a_duplicated_coordinate_is_not_definitive(self):
        r = full_report()
        r["corners"].append(copy.deepcopy(r["corners"][0]))
        r["corner_count"] = r["passed"] = len(r["corners"])
        s = self.summ(r)
        self.assertFalse(s["coordinates_exactly_once"])
        self.assertFalse(s["definitive"])

    def test_a_failed_step_is_not_definitive(self):
        r = full_report()
        r["corners"][3]["steps"][2]["status"] = "error"
        s = self.summ(r)
        self.assertFalse(s["definitive"])

    def test_values_with_an_errored_corner_are_not_definitive(self):
        r = full_report()
        r["corners"][3]["status"] = "error"
        r["corners"][3]["diagnostics"] = [{"severity": "error",
                                           "code": "step_failed",
                                           "message": "analysis produced no plot"}]
        r["status"], r["passed"], r["errored"] = "error", 44, 1
        s = self.summ(r)
        self.assertEqual(s["error_diagnostics_total"], 1)
        self.assertFalse(s["definitive"])

    def test_a_failing_graded_measurement_is_not_definitive(self):
        r = full_report()
        c = r["corners"][7]
        for m in c["measurements"]:
            if m["name"] == "iq_i50m_v3v30_a":
                m["value"], m["status"] = 31.2e-6, "fail"
        r["status"], r["passed"], r["failed"] = "fail", 44, 1
        s = self.summ(r)
        self.assertFalse(s["all_graded_measurements_pass"])
        self.assertFalse(s["definitive"])
        self.assertAlmostEqual(s["worst_fullload"]["iq_ua"], 31.2, places=6)
        self.assertLess(s["margin_fullload_ua"], 0)

    def test_an_unresolved_derived_figure_is_not_definitive(self):
        # The derived-input-unavailable case: a step failed late and klt sim
        # reported the derived figure with no value rather than grading it.
        r = full_report()
        for m in r["corners"][11]["measurements"]:
            if m["name"] in ev.GRADED:
                m["value"], m["status"] = None, "error"
        s = self.summ(r)
        self.assertFalse(s["definitive"])

    def test_ungraded_matrix_is_not_definitive(self):
        r = full_report()
        r["coverage"]["measurements_with_limits"] = 0
        self.assertFalse(self.summ(r)["definitive"])

    def set_graded(self, r, value, name="iq_i50m_v3v30_a", idx=5):
        for m in r["corners"][idx]["measurements"]:
            if m["name"] == name:
                m["value"] = value
                m["status"] = "pass"      # klt sim's inclusive `max` grades it so

    def test_a_value_exactly_at_the_target_is_not_definitive(self):
        # DR-0007 row 7 is a strict "< 30 uA"; klt sim's `max` is inclusive.
        r = full_report()
        self.set_graded(r, ev.TARGET_IQ_A)
        s = self.summ(r)
        self.assertTrue(s["all_graded_measurements_pass"])
        self.assertFalse(s["all_graded_strictly_below_target"])
        self.assertFalse(s["definitive"])
        # the next representable value below the target IS a pass
        r = full_report()
        self.set_graded(r, math.nextafter(ev.TARGET_IQ_A, 0.0))
        self.assertTrue(self.summ(r)["definitive"])

    def test_one_step_repeated_six_times_is_not_definitive(self):
        r = full_report()
        r["corners"][2]["steps"] = [copy.deepcopy(r["corners"][2]["steps"][0])
                                    for _ in range(6)]
        self.assertFalse(self.summ(r)["definitive"])

    def test_a_missing_named_step_is_not_definitive(self):
        r = full_report()
        r["corners"][2]["steps"][3]["name"] = "v3v30_i0"        # a duplicate name
        self.assertFalse(self.summ(r)["definitive"])

    def test_a_graded_measurement_repeated_in_a_corner_is_not_definitive(self):
        r = full_report()
        c = r["corners"][4]
        c["measurements"].append(copy.deepcopy(c["measurements"][-1]))
        self.assertFalse(self.summ(r)["definitive"])

    def test_a_graded_declaration_missing_from_the_report_is_not_definitive(self):
        r = full_report()
        r["measurements"] = [m for m in r["measurements"]
                             if m["name"] != "iq_i50m_v3v63_a"]
        s = self.summ(r)
        self.assertFalse(s["graded_declarations_exactly_once"])
        self.assertFalse(s["definitive"])

    def test_a_graded_declaration_repeated_in_the_report_is_not_definitive(self):
        r = full_report()
        r["measurements"].append(copy.deepcopy(r["measurements"][0]))
        self.assertFalse(self.summ(r)["definitive"])

    def test_probe_record_is_never_definitive(self):
        prov = {"record_id": "p", "probe": True, "substitutions": {}}
        r = full_report()
        r["corners"] = [c for c in r["corners"]
                        if c["corner_id"] in {ev.corner_id(*x) for x in ev.coords(probe=True)}]
        r["corner_count"] = r["passed"] = len(r["corners"])
        s = self.summ(r, prov)
        self.assertEqual(s["n_corners_reported"], 2)
        self.assertTrue(s["probe"])
        self.assertFalse(s["definitive"])

    def test_summary_carries_the_convergence_setting_and_exclusions(self):
        s = self.summ(full_report())
        self.assertLess(s["solver_convergence_setting_a"], 1e-10)
        self.assertIn("reltol", s["solver_convergence_setting_note"])
        joined = " ".join(s["exclusions"])
        self.assertIn("0.90 V reference", joined)
        self.assertIn("IBIAS", joined)
        self.assertIn("#190", joined)
        md = ev.summary_md(s, ev.summarise_report(full_report(), PROV)[1], PROV)
        self.assertIn("Solver convergence setting (not an error bound)", md)
        self.assertIn("Exclusions this evidence must be read with", md)
        self.assertEqual(md, ev.summary_md(s, ev.summarise_report(full_report(), PROV)[1], PROV))


@unittest.skipUnless(os.path.isdir(ev.ROOT) and ev.records(),
                     "no committed row7-envelope record")
class CommittedRecords(unittest.TestCase):
    """Tamper controls run on a COPY: committed evidence is append-only."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="row7-envelope-test.")
        self.root = os.path.join(self.tmp, "row7-envelope")
        shutil.copytree(ev.ROOT, self.root)
        self._orig = ev.ROOT
        ev.ROOT = self.root

    def tearDown(self):
        ev.ROOT = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def records(self):
        return ev.records()

    def test_committed_records_pass_their_own_check(self):
        problems = []
        for rid in self.records():
            ev.check_record(rid, problems)
        self.assertEqual(problems, [])

    def test_tampering_the_netlist_is_caught(self):
        rid = self.records()[0]
        with open(os.path.join(self.root, rid, "tb.spice"), "a") as f:
            f.write("* tampered\n")
        problems = []
        ev.check_record(rid, problems)
        self.assertTrue(any("tb.spice" in p for p in problems), problems)
        self.assertTrue(any("content_hash" in p for p in problems), problems)

    def test_relaxing_a_recorded_limit_is_caught(self):
        rid = self.records()[0]
        path = os.path.join(self.root, rid, "request.json")
        req = json.load(open(path))
        for m in req["measurements"]:
            if m["name"] in ev.GRADED:
                m["limits"] = {"max": 50e-6}
        json.dump(req, open(path, "w"), indent=1)
        problems = []
        ev.check_record(rid, problems)
        self.assertTrue(any("limits" in p for p in problems), problems)

    @unittest.skipUnless(real_grader is not None,
                         "klayout_tools.sim not importable (pinned klt not installed)")
    def test_perturbed_limit_through_the_real_grader_makes_the_envelope_fail(self):
        # Tighten ONLY the six declared limits to 10 uA (below every measured
        # value) and push each recorded value through klt's own grading
        # function -- `_grade_measurement_value`, the one `klt sim` itself
        # calls per measurement. The statuses it RETURNS (not statuses this
        # test sets) are written back into a scratch copy of the report, and
        # the tool's summary must then refuse the record.
        rid = self.records()[0]
        path = os.path.join(self.root, rid, "report.json")
        rep = json.load(open(path))
        specs = {m["name"]: dict(m, limits={"max": 10e-6})
                 for m in ev.measurements()}
        n = 0
        for m in rep.get("measurements", []):
            if m["name"] in ev.GRADED:
                m["limits"] = {"max": 10e-6}
        failed = 0
        for c in rep["corners"]:
            for m in c["measurements"]:
                if m["name"] in specs:
                    status, _margin, _diag = real_grader._grade_measurement_value(
                        specs[m["name"]], m["value"])
                    m["status"] = status
                    n += 1
                    failed += status == "fail"
        self.assertEqual(n, 6 * ev.N_EXPECTED)
        self.assertEqual(failed, n, "the real grader must fail every value > 10 uA")
        prov = json.load(open(os.path.join(self.root, rid, "provenance.json")))
        summ, _ = ev.summarise_report(rep, prov)
        self.assertFalse(summ["all_graded_measurements_pass"])
        self.assertFalse(summ["definitive"])

    @unittest.skipUnless(real_grader is not None,
                         "klayout_tools.sim not importable (pinned klt not installed)")
    def test_equality_with_the_target_passes_klt_but_fails_the_tool(self):
        # klt's `max` limit is inclusive ...
        status, _m, _d = real_grader._grade_measurement_value(
            {"name": "x", "limits": {"max": ev.TARGET_IQ_A}}, ev.TARGET_IQ_A)
        self.assertEqual(status, "pass")
        # ... DR-0007's "< 30 uA" is strict, so the tool's verdict refuses a
        # record whose figure sits AT the target, through the real code path.
        rid = self.records()[0]
        rep = json.load(open(os.path.join(self.root, rid, "report.json")))
        prov = json.load(open(os.path.join(self.root, rid, "provenance.json")))
        spec = {"name": "iq_i0_v2v97_a", "limits": {"max": ev.TARGET_IQ_A}}
        for m in rep["corners"][0]["measurements"]:
            if m["name"] == "iq_i0_v2v97_a":
                m["value"] = ev.TARGET_IQ_A
                m["status"] = real_grader._grade_measurement_value(spec, m["value"])[0]
        self.assertEqual(ev.summarise_report(rep, prov)[0]["definitive"], False)

    def tamper_report(self, rid, mutate):
        path = os.path.join(self.root, rid, "report.json")
        rep = json.load(open(path))
        mutate(rep)
        json.dump(rep, open(path, "w"), indent=1)

    def test_a_graded_declaration_removed_from_the_report_is_caught(self):
        rid = self.records()[0]
        self.tamper_report(rid, lambda r: r.update(measurements=[
            m for m in r["measurements"] if m["name"] not in ev.GRADED]))
        problems = []
        ev.check_record(rid, problems)
        self.assertTrue(any("exactly once" in p for p in problems), problems)

    def test_a_graded_declaration_repeated_in_the_report_is_caught(self):
        rid = self.records()[0]
        self.tamper_report(rid, lambda r: r["measurements"].append(
            copy.deepcopy(next(m for m in r["measurements"] if m["name"] in ev.GRADED))))
        problems = []
        ev.check_record(rid, problems)
        self.assertTrue(any("exactly once" in p for p in problems), problems)

    def test_a_repeated_step_in_a_corner_makes_the_record_not_definitive(self):
        rid = self.records()[0]

        def rep6(r):
            c = r["corners"][0]
            c["steps"] = [copy.deepcopy(c["steps"][0]) for _ in range(6)]
        self.tamper_report(rid, rep6)
        prov = json.load(open(os.path.join(self.root, rid, "provenance.json")))
        rep = json.load(open(os.path.join(self.root, rid, "report.json")))
        self.assertFalse(ev.summarise_report(rep, prov)[0]["definitive"])

    def test_a_changed_pdk_pin_makes_the_cited_record_stale(self):
        # Scratch repo holding only the pin and the record's hashed inputs; the
        # record pins the projection of the REAL pin, the scratch pin differs.
        rid = "20261231-163546-988cceda"  # current inputs (#529)
        repo = os.path.join(self.tmp, "repo")
        for rel in [ev.PDK_PIN] + list(ev.INPUTS):
            os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
            shutil.copy2(os.path.join(ev.REPO, rel), os.path.join(repo, rel))
        self.assertEqual(re_.stale_inputs(repo, self.root, rid, ev.INPUTS), [])
        pin = os.path.join(repo, ev.PDK_PIN)
        doc = json.load(open(pin))
        doc["pinned_commit"] = "0" * 40
        json.dump(doc, open(pin, "w"))
        out = re_.stale_inputs(repo, self.root, rid, ev.INPUTS)
        self.assertTrue(any("PDK pin" in p for p in out), out)

    def test_row7_check_flags_a_stale_cited_record(self):
        self.assertTrue(callable(ev.stale_inputs))
        self.assertEqual(ev.stale_inputs(ev.selected_record()), [],
                         "the committed cited record must be current")

    def test_corners_lib_tampering_is_caught(self):
        rid = self.records()[0]
        with open(os.path.join(self.root, rid, "corners.lib"), "a") as f:
            f.write("* tampered\n")
        problems = []
        ev.check_record(rid, problems)
        self.assertTrue(any("corners.lib" in p or "models_lib_sha256" in p
                            for p in problems), problems)

    def selected_id(self):
        return ev.selected_record()

    def test_selected_record_is_definitive(self):
        # The record characterization CITES (selection.json -- never "the
        # newest directory") must be a whole, clean, graded matrix. A newer
        # failed run is history and must not break this.
        rid = self.selected_id()
        self.assertIn(rid, self.records())
        prov = json.load(open(os.path.join(self.root, rid, "provenance.json")))
        self.assertFalse(prov.get("probe"))
        self.assertEqual(prov.get("solver_profile", "standard"), "standard")
        summ, _ = ev.summarise_report(
            json.load(open(os.path.join(self.root, rid, "report.json"))), prov)
        self.assertTrue(summ["definitive"], "the cited record must be definitive")

    def test_a_newer_failed_run_is_kept_as_history_and_does_not_block_the_cited_one(self):
        rid = self.selected_id()
        newer = "99991231-235959-failrun"
        shutil.copytree(os.path.join(self.root, rid), os.path.join(self.root, newer))
        path = os.path.join(self.root, newer, "report.json")
        rep = json.load(open(path))
        rep["status"], rep["passed"], rep["failed"] = "fail", 0, rep["corner_count"]
        for c in rep["corners"]:
            c["status"] = "fail"
            for m in c["measurements"]:
                if m["name"] in ev.GRADED:
                    m["status"], m["value"] = "fail", 31e-6
        json.dump(rep, open(path, "w"), indent=1)
        prov_path = os.path.join(self.root, newer, "provenance.json")
        prov = json.load(open(prov_path))
        prov["record_id"] = newer
        json.dump(prov, open(prov_path, "w"), indent=1, sort_keys=True)
        # the newer record is not definitive ...
        summ, _ = ev.summarise_report(rep, prov)
        self.assertFalse(summ["definitive"])
        self.assertGreater(ev.records()[-1], rid)
        # ... and the selected-record test still reads selection.json.
        self.test_selected_record_is_definitive()
        self.assertEqual(self.selected_id(), rid)

    def test_check_record_parses_each_document_once(self):
        # #453: report, request and provenance are each parsed once per
        # record and handed to every gate. A gate that re-opened report.json
        # -- or the profile read that re-opened provenance.json -- is the
        # regression this pins. The standard record has no pair comparison.
        rid = self.selected_id()
        with mock.patch.object(json, "load", wraps=json.load) as load:
            problems = []
            ev.check_record(rid, problems)
        self.assertEqual(problems, [])
        self.assertEqual(
            sorted(os.path.basename(c.args[0].name) for c in load.call_args_list),
            ["provenance.json", "report.json", "request.json"])

    def test_an_unreadable_document_is_a_problem_not_a_crash(self):
        # Before #453 each of these aborted `check` with an uncaught
        # exception. Fail-closed is kept -- a problem is appended, so the
        # command exits 1 -- but it is now reported instead of a traceback.
        def overwrite(text):
            def apply(path):
                with open(path, "w") as f:
                    f.write(text)
            return apply
        rid = self.selected_id()
        cases = [("report.json", overwrite("{not json"), True),
                 ("report.json", os.remove, True),
                 ("request.json", os.remove, False),
                 ("provenance.json", overwrite("[]"), True)]
        for name, tamper, summ_is_none in cases:
            with self.subTest(name=name, tamper=tamper):
                path = os.path.join(self.root, rid, name)
                tamper(path)
                problems = []
                summ = ev.check_record(rid, problems)
                self.assertEqual(summ is None, summ_is_none, problems)
                self.assertTrue(any(f"cannot read {name}" in p for p in problems),
                                problems)
                shutil.copy2(os.path.join(self._orig, rid, name), path)

    def test_the_check_command_exits_1_on_an_unreadable_record(self):
        rid = self.selected_id()
        with open(os.path.join(self.root, rid, "report.json"), "w") as f:
            f.write("{not json")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = ev.cmd_check(types.SimpleNamespace())
        self.assertEqual(rc, 1)
        self.assertIn(f"{rid}: cannot read report.json", err.getvalue())


class SubmitPairTarget(unittest.TestCase):
    """The paired comparison lands in the record THIS invocation minted."""

    def test_pair_written_to_minted_record_not_newest(self):
        import types
        from unittest import mock
        base = ev.records()[0]
        minted = "/scratch/minted-record"
        written = []

        def fake_submit(a, **kw):
            kw["post_fn"](minted)
            return 0

        args = types.SimpleNamespace(profile="tight-1e-10", pair_of=base,
                                     probe=False, dry_run=False)
        # a LATER record exists in ROOT; it must not be touched
        with mock.patch.object(ev.re_, "submit_record", fake_submit), \
                mock.patch.object(ev, "pair_files",
                                  lambda rd, b: {"row7-pair.json": rd}), \
                mock.patch.object(ev.re_, "write_or_check",
                                  lambda d, files, check: written.append((d, files))
                                  or []):
            self.assertEqual(ev.cmd_submit(args), 0)
        self.assertEqual(written, [(minted, {"row7-pair.json": minted})])


class PairComparison(unittest.TestCase):
    """The tight-tolerance pair: an observation with stated coverage."""

    def pair(self, delta=2e-12, drop=0, same_inputs=True, opts_ok=True,
             echo_override=None):
        tmp = tempfile.mkdtemp(prefix="row7-pair-test.")
        self.addCleanup(shutil.rmtree, tmp, True)
        dirs = {}
        for tag in ("base", "tight"):
            d = os.path.join(tmp, tag)
            os.makedirs(d)
            rep = full_report()
            if tag == "tight":
                for c in rep["corners"]:
                    for m in c["measurements"]:
                        if m["name"] in ev.GRADED:
                            m["value"] += delta
                if drop:
                    rep["corners"] = rep["corners"][:-drop]
            prof = "tight-1e-10" if tag == "tight" and opts_ok else "standard"
            req = ev.request_obj("/osdi", ev.coords(), prof)
            # the report echoes what the engine ran; by default what was asked
            echo = dict(req["options"]["ngspice_options"])
            if echo_override and tag in echo_override:
                echo = echo_override[tag]
            rep["environment"] = {"ngspice_options": echo}
            prov = {"record_id": tag, "solver_profile": prof, "input_sha256": {"a": "1" if same_inputs
                                                       or tag == "base" else "2"},
                    "pdk_pin_projection_sha256": "p"}
            for name, doc in (("report.json", rep), ("request.json", req),
                              ("provenance.json", prov)):
                json.dump(doc, open(os.path.join(d, name), "w"))
            dirs[tag] = d
        return ev.pair_summary(dirs["base"], dirs["tight"])

    def test_largest_observed_change_and_coverage_are_reported(self):
        p = self.pair(delta=2e-12)
        self.assertTrue(p["complete"])
        self.assertEqual(p["pairs_compared"], 270)
        self.assertAlmostEqual(p["max_abs_delta_a"], 2e-12, places=18)
        self.assertEqual(len(p["max_abs_delta_a_by_measurement"]), 6)
        self.assertIn("not a bound", p["interpretation"])

    def test_echoed_tolerances_must_match_each_request(self):
        # The tight report echoing the BASE tolerances (request says 1e-10)
        # must not complete the pair, nor must a mismatched base echo.
        base_opts = dict(ev.NGSPICE_OPTIONS)
        self.assertFalse(self.pair(echo_override={"tight": base_opts})["complete"])
        self.assertFalse(self.pair(
            echo_override={"base": {"reltol": 1e-10, "abstol": 1e-15}})["complete"])
        self.assertFalse(self.pair(echo_override={"tight": {}})["complete"])

    def test_echoed_options_match_helper(self):
        req = ev.request_obj("/osdi", ev.coords(), "tight-1e-10")
        good = {"environment": {"ngspice_options": dict(ev.PROFILES["tight-1e-10"])}}
        self.assertTrue(ev.echoed_options_match(good, req))
        self.assertFalse(ev.echoed_options_match({}, req))
        self.assertFalse(ev.echoed_options_match(
            {"environment": {"ngspice_options": dict(ev.NGSPICE_OPTIONS)}}, req))

    def test_missing_corners_make_the_pair_incomplete(self):
        p = self.pair(drop=1)
        self.assertFalse(p["complete"])
        self.assertEqual(p["pairs_compared"], 264)

    def test_different_inputs_make_the_pair_incomplete(self):
        self.assertFalse(self.pair(same_inputs=False)["complete"])

    def test_same_tolerances_are_not_a_pair(self):
        self.assertFalse(self.pair(opts_ok=False)["complete"])


@unittest.skipUnless(os.path.isdir(ev.ROOT) and ev.records(),
                     "no committed row7-envelope record")
class SignoffItem5Coupling(Item5CitationFixture, unittest.TestCase):
    """The signoff-manifest side of the row-7 citation (issue #358).

    Same contract as test_row5_envelope.py's class, plus the row-7-only
    rule the curator flagged: the tight-1e-10 pair record is `definitive`,
    non-probe and shares the standard matrix's byte-identical tb.spice, so
    ONLY its solver_profile distinguishes it -- the item-5 citation check
    must refuse it on that alone. Every control runs on a scratch repo +
    record tree; committed evidence is append-only. The scratch setup
    itself is the shared item5_citation_fixture (issue #381).
    """

    RID = "20261231-163546-988cceda"             # the standard, cited matrix
    TIGHT = "20261231-164806-988cceda"           # definitive tight-1e-10 pair

    EV = ev
    ROW_ID = ev.ROW7_ID

    def rewrite_summaries(self, rid):
        files, _ = ev.summary_files(os.path.join(self.root, rid))
        for name, text in files.items():
            with open(os.path.join(self.root, rid, name), "w") as f:
                f.write(text)

    def make_non_definitive(self):
        """A scratch copy of the standard matrix that self-verifies but
        fails -- a standard-profile record refused ONLY for its verdict."""
        rid = "99991231-235959-failrun"
        shutil.copytree(os.path.join(self.root, self.RID), os.path.join(self.root, rid))
        path = os.path.join(self.root, rid, "report.json")
        rep = json.load(open(path))
        rep["status"], rep["passed"], rep["failed"] = "fail", 44, 1
        rep["netlist"]["path"] = self.prefix() + rid + "/tb.spice"
        for c in rep["corners"]:
            c["status"] = "fail"
            for m in c["measurements"]:
                if m["name"] in ev.GRADED:
                    m["status"], m["value"] = "fail", 31e-6
        json.dump(rep, open(path, "w"), indent=1)
        prov_path = os.path.join(self.root, rid, "provenance.json")
        prov = json.load(open(prov_path))
        prov["record_id"] = rid
        json.dump(prov, open(prov_path, "w"), indent=1, sort_keys=True)
        self.rewrite_summaries(rid)
        return rid

    def make_probe(self):
        """A scratch 2-corner probe of the standard matrix: byte-identical
        tb.spice, request rewritten for the probe coordinates, summaries
        regenerated -- a record that fully self-verifies and is refused
        only as a citation."""
        rid = "99991231-235959-probe"
        shutil.copytree(os.path.join(self.root, self.RID), os.path.join(self.root, rid))
        prov_path = os.path.join(self.root, rid, "provenance.json")
        prov = json.load(open(prov_path))
        prov["record_id"] = rid
        prov["probe"] = True
        template = open(os.path.join(ev.REPO, ev.TEMPLATE)).read()
        files = ev.request_files(prov["substitutions"], ev.coords(probe=True),
                                 template)
        for name, text in files.items():
            with open(os.path.join(self.root, rid, name), "w") as f:
                f.write(text)
        path = os.path.join(self.root, rid, "report.json")
        rep = json.load(open(path))
        keep = {ev.corner_id(*c) for c in ev.coords(probe=True)}
        rep["corners"] = [c for c in rep["corners"] if c["corner_id"] in keep]
        rep["corner_count"] = rep["passed"] = len(rep["corners"])
        rep["netlist"]["path"] = self.prefix() + rid + "/tb.spice"
        rep["environment"]["models_lib_sha256"] = ev.sha256_file(
            os.path.join(self.root, rid, "corners.lib"))
        json.dump(rep, open(path, "w"), indent=1)
        json.dump(prov, open(prov_path, "w"), indent=1, sort_keys=True)
        self.rewrite_summaries(rid)
        return rid

    def test_uncited_item5_passes_and_resolves_to_nothing(self):
        self.drop_row_members()
        self.assertEqual(ev.cited_record(), (None, None))
        self.assertEqual(self.check(), 0)
        self.assertIn("cites no row7-envelope record", self.stderr)

    def test_well_formed_citation_of_the_standard_matrix_passes(self):
        self.cite(self.RID)
        self.assertEqual(ev.cited_record(),
                         (self.RID, "sha256:" + ev.sha256_file(
                             os.path.join(self.root, self.RID, "tb.spice"))))
        self.assertEqual(self.check(), 0)
        self.assertIn("signoff item 5 cites " + self.RID, self.stdout.getvalue())

    def test_probe_record_cited_is_refused(self):
        # Byte-identical tb.spice (the pin matches -- no content_hash
        # problem), a self-verifying record; only the verdict refuses it.
        self.cite(self.make_probe())
        self.assertEqual(self.check(), 1)
        self.assertIn("not definitive", self.stderr)
        self.assertNotIn("content_hash", self.stderr)
        self.assertNotIn("solver_profile", self.stderr)

    def test_non_definitive_standard_record_cited_is_refused(self):
        self.cite(self.make_non_definitive())
        self.assertEqual(self.check(), 1)
        self.assertIn("not definitive", self.stderr)
        self.assertNotIn("solver_profile", self.stderr)

    def test_tight_profile_pair_cited_is_refused(self):
        # The curator-flagged trap: definitive, non-probe, tb.spice
        # byte-identical to the standard matrix's -- solver_profile is the
        # ONLY offline signal, and it must be enough.
        self.cite(self.TIGHT)
        self.assertEqual(self.check(), 1)
        self.assertIn("solver_profile", self.stderr)
        self.assertNotIn("not definitive", self.stderr)
        self.assertNotIn("content_hash", self.stderr)

    def test_foreign_rows_is_refused(self):
        self.cite(self.RID, rows=["dr0007-row5-line-load-regulation"])
        with self.assertRaises(ev.Error):
            ev.cited_record()
        self.assertEqual(self.check(), 1)
        self.assertIn("declares rows", self.stderr)

    def test_missing_rows_is_refused(self):
        self.cite(self.RID, omit_rows=True)
        with self.assertRaises(ev.Error):
            ev.cited_record()
        self.assertEqual(self.check(), 1)
        self.assertIn("declares rows", self.stderr)

    def test_duplicate_driver_member_is_refused(self):
        self.cite(self.RID)
        self.cite(self.RID)
        with self.assertRaises(ev.Error):
            ev.cited_record()
        self.assertEqual(self.check(), 1)
        self.assertIn("exactly one", self.stderr)

    def test_wrong_content_hash_pin_is_refused(self):
        self.cite(self.RID, content_hash="sha256:" + ev.sha256_file(
            os.path.join(self.root, self.RID, "report.json")))
        self.assertEqual(self.check(), 1)
        self.assertIn("content_hash", self.stderr)

    def test_uncommitted_record_cited_is_refused(self):
        self.cite("20260101-000000-nope")
        self.assertEqual(self.check(), 1)
        self.assertIn("not committed", self.stderr)

    def test_wrong_file_shape_is_refused(self):
        self.cite(self.RID, file=self.prefix() + self.RID + "/request.json")
        with self.assertRaises(ev.Error):
            ev.cited_record()
        self.assertEqual(self.check(), 1)
        self.assertIn("must be", self.stderr)

    def test_nested_record_id_path_is_refused(self):
        self.cite("a/b", content_hash="sha256:" + "0" * 64)
        with self.assertRaises(ev.Error):
            ev.cited_record()
        self.assertEqual(self.check(), 1)
        self.assertIn("must be", self.stderr)

    def test_tampered_tb_spice_on_the_cited_record_is_refused(self):
        self.cite(self.RID)
        with open(os.path.join(self.root, self.RID, "tb.spice"), "a") as f:
            f.write("* tampered\n")
        self.assertEqual(self.check(), 1)
        self.assertIn("content_hash", self.stderr)

    def test_stale_input_on_the_cited_record_is_refused(self):
        self.cite(self.RID)
        with open(os.path.join(self.repo, "design/sg13cmos5l/netlist/"
                            "ldo_erramp_cmos5l.spice"), "a") as f:
            f.write("* touched\n")
        self.assertEqual(self.check(), 1)
        self.assertIn("changed since the run", self.stderr)

    def test_the_selection_json_side_stays_active(self):
        # AC: the item-8 selection checks (record id and pair evidence)
        # must survive the item-5 addition.
        sel_path = os.path.join(self.repo, "sim", "characterization",
                                "selection.json")
        sel = json.load(open(sel_path))
        sel["row7_envelope_evidence"]["id"] = "20260101-000000-nope"
        json.dump(sel, open(sel_path, "w"), indent=2)
        self.assertEqual(self.check(), 1)
        self.assertIn("selection.json cites row-7 record", self.stderr)

    def test_the_pair_evidence_side_stays_active(self):
        sel_path = os.path.join(self.repo, "sim", "characterization",
                                "selection.json")
        sel = json.load(open(sel_path))
        sel["row7_envelope_evidence"]["pair_evidence"]["tight_record_id"] = \
            "20260101-000000-nope"
        json.dump(sel, open(sel_path, "w"), indent=2)
        self.assertEqual(self.check(), 1)
        self.assertIn("pair record", self.stderr)


if __name__ == "__main__":
    unittest.main()
