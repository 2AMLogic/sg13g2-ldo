"""Tests for the testbench-local startup-ramp wrapper (issue #314, DR-0020).
No simulator, no network, no PDK install (a fake OSDI directory is staged).

The wrapper only counts if it REACHES the deck: the request body the batch
fleet simulates must `.include` core_with_ramp.spice. The negative control
re-plans without the wrapper redirect and shows the same check failing.

Cross-stage planning (issue #330): the ramp planner runs after the grid under
the SAME run ID and must leave the grid requests as generated -- runner-only
OSDI preload and the thread limit intact."""
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
RAMP = os.path.abspath(os.path.join(HERE, "..", "ldo-cmos5l-startup-ramp"))
sys.path.insert(0, HERE)
import startup_campaign as sc  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


gen = _load("gen_core_with_ramp", os.path.join(RAMP, "gen_core_with_ramp.py"))
rc = _load("ramp_campaign", os.path.join(RAMP, "ramp_campaign.py"))
CORE = os.path.join(sc.REPO, "design", "sg13cmos5l", "netlist", "ldo_core_cmos5l.spice")


def included_design(group_dir):
    """Resolve the design `.include` of a planned request body to a path."""
    body = open(os.path.join(group_dir, "tb.spice")).read()
    m = re.search(r'^\.include "([^"]*ldo_core[^"]*|[^"]*core_with_ramp[^"]*)"', body, re.M)
    return os.path.normpath(os.path.join(group_dir, m.group(1)))


def reaches_wrapper(group_dir):
    return included_design(group_dir) == os.path.normpath(rc.WRAPPER)


def included_preamble(group_dir):
    """Path of the shared preamble a planned request body includes."""
    inc = [ln for ln in open(os.path.join(group_dir, "tb.spice")).read().splitlines()
           if ln.startswith(".include") and sc.PREAMBLE_NAME in ln]
    return os.path.normpath(os.path.join(group_dir, inc[0].split('"')[1]))


def runner_only_osdi_problems(group_dir):
    """Why a planned request does not leave every OSDI load to the runner
    with the thread limit kept (empty list: it does)."""
    body = open(os.path.join(group_dir, "tb.spice")).read()
    inc = [ln for ln in body.splitlines() if ln.startswith(".include") and sc.PREAMBLE_NAME in ln]
    out = []
    if len(inc) != 1:
        return [f"{len(inc)} includes of {sc.PREAMBLE_NAME}"]
    preamble_path = os.path.normpath(os.path.join(group_dir, inc[0].split('"')[1]))
    preamble = open(preamble_path).read()
    reqs = [os.path.join(group_dir, n) for n in os.listdir(group_dir) if n.endswith("request.json")]
    if len(reqs) != 1:
        return [f"{len(reqs)} request documents"]
    req = json.load(open(reqs[0]))
    if [os.path.basename(p) for p in req["options"].get("osdi_preload") or []] != [
            f"{n}.osdi" for n in sc.bb.OSDI_ORDER]:
        out.append("the request does not stage the six binaries through options.osdi_preload")
    for name, text in (("tb.spice", body), (sc.PREAMBLE_NAME, preamble)):
        active = [s for s in (ln.strip() for ln in text.splitlines()) if s and not s.startswith("*")]
        if any(s.lower().startswith("pre_osdi") for s in active):
            out.append(f"deck-side pre_osdi in {name}")
        if "sha256sum" in text:
            out.append(f"OSDI hash shell command in {name}")
    if "set num_threads=1" not in active_lines(preamble):
        out.append("thread limit missing from the preamble")
    if not os.path.isfile(os.path.join(group_dir, sc.OSDI_INVENTORY)):
        out.append("plan-time OSDI inventory missing")
    return out


def active_lines(text):
    return [s for s in (ln.strip() for ln in text.splitlines()) if s and not s.startswith("*")]


class Wrapper(unittest.TestCase):
    def test_committed_wrapper_is_the_generator_output(self):
        committed = open(rc.WRAPPER).read()
        self.assertEqual(committed, gen.derive(open(CORE).read()))

    def test_core_subckt_ports_and_reference_rewiring(self):
        w = open(rc.WRAPPER).read()
        self.assertIn(".subckt ldo_core_cmos5l VIN VOUT VSS VREF IBIAS EN", w)
        self.assertIn("Xamp FB VREFR EAOUT ", w)
        self.assertNotIn("Xamp FB VREF EAOUT", w)
        self.assertIn(".save v(xtop.vrefr)", w)
        # the committed core is untouched by construction: it has no ramp
        self.assertNotIn("VREFR", open(CORE).read())

    def test_fails_closed_on_unexpected_core(self):
        with self.assertRaises(SystemExit):
            gen.derive(".subckt ldo_core_cmos5l A B\n.ends\n")


class PlanReachesDeck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        pdk = os.path.join(self.tmp.name, "pdk")
        osdi = os.path.join(pdk, sc.PDK, "libs.tech", "ngspice", "osdi")
        os.makedirs(osdi)
        for n in sc.bb.OSDI_ORDER:
            open(os.path.join(osdi, f"{n}.osdi"), "w").close()
        self._env = os.environ.get("PDK_ROOT")
        os.environ["PDK_ROOT"] = pdk
        self._save = (sc.HERE, sc.DESIGN)
        sc.HERE = self.tmp.name

    def tearDown(self):
        sc.HERE, sc.DESIGN = self._save
        if self._env is None:
            os.environ.pop("PDK_ROOT", None)
        else:
            os.environ["PDK_ROOT"] = self._env
        self.tmp.cleanup()

    def _plan(self):
        sc.write_requests("t", rc.STAGE, rc.ramp_points())
        sd = sc.stage_dir("t", rc.STAGE)
        plan = json.load(open(os.path.join(sd, "plan.json")))
        return [os.path.join(sd, g["group"]) for g in plan["groups"]]

    def test_seven_points_and_every_request_includes_the_wrapper(self):
        self.assertEqual(len(rc.ramp_points()), 7)
        rc.use_wrapper()
        dirs = self._plan()
        self.assertEqual(len(dirs), 7)
        for gd in dirs:
            self.assertTrue(reaches_wrapper(gd), gd)

    def test_negative_control_unredirected_plan_does_not_reach_wrapper(self):
        sc.DESIGN = CORE            # what a plan WITHOUT the wrapper redirect does
        for gd in self._plan():
            self.assertFalse(reaches_wrapper(gd), gd)

    def _grid(self):
        """The 135-point grid (15 requests) planned under run ID `t`."""
        sc.write_requests("t", "grid", sc.grid_points())
        sd = sc.stage_dir("t", "grid")
        plan = json.load(open(os.path.join(sd, "plan.json")))
        return [os.path.join(sd, g["group"]) for g in plan["groups"]]


class CrossStagePlanning(PlanReachesDeck):
    """The ramp planner after the grid, same run ID (issue #330). It used to
    overwrite the shared `osdi-preamble.cir` with a comment, which silently
    dropped `set num_threads=1` from every grid deck generated before it."""

    def test_grid_then_ramp_same_rid_keeps_both_stages_runner_only_with_the_thread_limit(self):
        grid = self._grid()
        self.assertEqual(len(grid), 15)
        before = {gd: open(os.path.join(gd, "tb.spice"), "rb").read() for gd in grid}
        rc.use_wrapper()
        self.assertEqual(rc.cmd_plan(type("A", (), {"rid": "t"})()), 0)
        sd = sc.stage_dir("t", rc.STAGE)
        ramp_plan = json.load(open(os.path.join(sd, "plan.json")))
        ramp = [os.path.join(sd, g["group"]) for g in ramp_plan["groups"]]
        self.assertEqual(len(ramp), 7)
        for gd in grid + ramp:
            self.assertEqual(runner_only_osdi_problems(gd), [], gd)
        for gd in grid:
            self.assertEqual(open(os.path.join(gd, "tb.spice"), "rb").read(), before[gd])
            self.assertFalse(reaches_wrapper(gd), gd)
        for g, gd in zip(ramp_plan["groups"], ramp):
            self.assertTrue(reaches_wrapper(gd), gd)
            self.assertTrue(os.path.isfile(os.path.join(gd, g["group"] + ".request.json")), gd)
        self.assertEqual(len({included_preamble(gd) for gd in grid + ramp}), 1)

    def test_negative_control_the_old_ramp_override_is_caught(self):
        grid = self._grid()
        preamble = included_preamble(grid[0])
        # what ramp_campaign.py did before #330: replace the shared preamble
        with open(preamble, "w") as f:
            f.write("* intentionally empty: OSDI binaries are loaded by the runner.\n")
        problems = sorted({p for gd in grid for p in runner_only_osdi_problems(gd)})
        self.assertEqual(problems, ["thread limit missing from the preamble"])
        # and the pre-#330 shared preamble: a deck-side load on top of the runner's
        with open(preamble, "w") as f:
            f.write(".control\nset num_threads=1\npre_osdi inputs/psp103.osdi\n"
                    "shell sha256sum inputs/psp103.osdi\n.endc\n")
        problems = sorted({p for gd in grid for p in runner_only_osdi_problems(gd)})
        self.assertEqual(problems, ["OSDI hash shell command in osdi-preamble.cir",
                                   "deck-side pre_osdi in osdi-preamble.cir"])


def _snapshot(root):
    out = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            fp = os.path.join(d, f)
            out[os.path.relpath(fp, root)] = open(fp, "rb").read()
    return out


class PublishedRunIsProtected(PlanReachesDeck):
    """Retrying plan/submit/collect against an existing run must not touch it."""

    def test_retry_preserves_every_file_byte_for_byte(self):
        rc.use_wrapper()
        self._plan()
        sd = sc.stage_dir("t", rc.STAGE)
        for n, body in (("envelope.json", "{}"), ("klt-sim.stderr", "x")):
            open(os.path.join(sd, n), "w").write(body)
        rec = os.path.join(sc.HERE, "records")
        os.makedirs(rec)
        open(os.path.join(rec, "t-startup-ramp.csv"), "w").write("published\n")
        before = _snapshot(sc.HERE)
        a = type("A", (), {"rid": "t"})()
        for cmd in (rc.cmd_plan, rc.cmd_submit, rc.cmd_collect):
            self.assertEqual(cmd(a), 2, cmd.__name__)
        self.assertEqual(_snapshot(sc.HERE), before)

    def test_fresh_rid_is_not_refused(self):
        self.assertEqual(rc._existing_evidence("fresh", "plan"), [])
        self.assertEqual(rc._existing_evidence("fresh", "collect"), [])

class ClausesHonorCollectorRejection(PlanReachesDeck):
    """`clauses` must not reopen or grade evidence `collect` rejected."""
    COLS = ["point", "mos", "res", "temp", "vin", "group", "load_ma", "cout_nf", "verdict",
            "start_pass", "reen_pass", "start_max_vsg_pass_v", "reen_max_vsg_pass_v",
            "start_peak_supply_current_a"]

    def _record(self, rows):
        import csv
        rec = os.path.join(sc.HERE, "records")
        os.makedirs(rec, exist_ok=True)
        with open(os.path.join(rec, f"t-startup-{rc.STAGE}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=self.COLS, restval="")
            w.writeheader()
            w.writerows(rows)

    def _row(self, n, **kw):
        base = dict(point=f"p{n}", mos="tt", res="typ", temp="27", vin="3.30", group="g",
                    load_ma="1", cout_nf="1000", verdict="insufficient")
        base.update(kw)
        return base

    def _clauses(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), \
                unittest.mock.patch.object(rc, "t_ramp_us",
                                           side_effect=AssertionError("rawfile opened")):
            rc.cmd_clauses(type("A", (), {"rid": "t"})())
        return buf.getvalue()

    def test_entirely_insufficient_record_stays_inconclusive(self):
        self._record([self._row(i) for i in range(7)])
        out = self._clauses()
        self.assertIn("Overall: INCONCLUSIVE", out)
        self.assertNotIn("FAIL", out)

    def test_genuine_failure_in_another_row_still_rejects(self):
        failing = self._row(9, verdict="fail", start_pass="False", reen_pass="False",
                            start_max_vsg_pass_v="0.5", reen_max_vsg_pass_v="0.5")
        self._record([self._row(i) for i in range(6)] + [failing])
        self.assertIn("Overall: REJECT", self._clauses())


class RampWindow(unittest.TestCase):
    def test_late_rise_is_not_reported_for_the_startup_window(self):
        # 0 V through 9 ms, 0.9 V at 9.3 ms: a re-enable ramp only
        t = [i * 1e-5 for i in range(1500)]
        v = [0.0 if x < 9e-3 else min(0.9, (x - 9e-3) / 300e-6 * 0.9) for x in t]
        self.assertIsNone(rc.ramp_from_series(t, v, *rc.START_WINDOW_S))
        got = rc.ramp_from_series(t, v, *rc.REEN_WINDOW_S)
        self.assertAlmostEqual(got, 300.0, delta=15.0)

    def test_ramp_inside_window(self):
        t = [i * 1e-5 for i in range(1500)]
        v = [0.0 if x < 1e-3 else min(0.9, (x - 1e-3) / 450e-6 * 0.9) for x in t]
        self.assertAlmostEqual(rc.ramp_from_series(t, v, *rc.START_WINDOW_S), 450.0, delta=15.0)


class ClauseStatuses(unittest.TestCase):
    ROW = {"load_ma": "1", "cout_nf": "1000", "start_peak_supply_current_a": "0.01",
           "start_pass": "True", "reen_pass": "False",
           "start_max_vsg_pass_v": "0.9", "reen_max_vsg_pass_v": "0.8"}

    def test_missing_rawfile_is_na_not_fail(self):
        st, *_ = rc.evaluate_row(self.ROW, False, None, None)
        self.assertEqual((st["b"], st["d"]), ("n/a", "n/a"))
        self.assertEqual((st["a"], st["c"]), ("FAIL", "ok"))

    def test_observed_failure_is_fail(self):
        st, *_ = rc.evaluate_row(self.ROW, True, 484.0, 484.0)
        self.assertEqual((st["b"], st["d"]), ("FAIL", "FAIL"))

    def test_unmeasurable_ramp_with_rawfile_is_fail(self):
        st, *_ = rc.evaluate_row(self.ROW, True, None, None)
        self.assertEqual((st["b"], st["d"]), ("FAIL", "FAIL"))

    def test_overall(self):
        na = {"a": "ok", "b": "n/a", "c": "ok", "d": "n/a"}
        self.assertEqual(rc.overall([na] * 7, 7), "INCONCLUSIVE")
        self.assertEqual(rc.overall([na] * 6 + [dict(na, a="FAIL")], 7), "REJECT")
        ok = dict.fromkeys("abcd", "ok")
        self.assertEqual(rc.overall([ok] * 7, 7), "CONFIRM")
        self.assertEqual(rc.overall([ok] * 6, 6), "INCONCLUSIVE")

    def test_published_record_prints_start_pass_and_rejects_without_rawfiles(self):
        import contextlib
        import io
        rid = "20261123-212501-9e332bb0"
        if not os.path.isfile(os.path.join(HERE, "records", f"{rid}-startup-ramp.csv")):
            self.skipTest("published record absent")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc.cmd_clauses(type("A", (), {"rid": rid})())
        out = buf.getvalue()
        self.assertIn("True/False FAIL", out)
        self.assertNotIn("fail/False", out)
        self.assertIn("Overall: REJECT", out)
        self.assertNotIn("n/a FAIL", out)


if __name__ == "__main__":
    unittest.main()
