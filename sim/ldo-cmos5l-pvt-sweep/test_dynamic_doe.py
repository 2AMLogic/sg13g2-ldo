"""Fixture tests for dynamic_doe.py (issue #64). stdlib only, no PDK, no
simulator.

    python3 -m unittest discover -s sim/ldo-cmos5l-pvt-sweep -p 'test_*.py' -v
"""
import cmath
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SIM, "tools"))
import dynamic_doe as d  # noqa: E402
import esr_deck  # noqa: E402

FREQS = [10 ** (i / 20) for i in range(161)]  # 1 Hz .. 100 MHz, 20/dec


def op(l=1000, c=1000, e=0):
    return {"load_ua": l, "cout_nf": c, "esr_mohm": e}


def write_lg(path, a0_db=60.0, poles=(1e3, 1e5, 1e6), n=161):
    a0 = 10 ** (a0_db / 20)
    lines = []
    for f in FREQS[:n]:
        h = a0
        for p in poles:
            h /= complex(1, f / p)
        db = 20 * math.log10(abs(h))
        deg = math.degrees(cmath.phase(h))
        lines.append(f"{f:.8e} {db:.8e} {f:.8e} {deg:.8e}")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def write_psrr(path, fn, n=161):
    with open(path, "w") as fh:
        fh.write("\n".join(
            f"{f:.8e} {fn(f):.8e}" for f in FREQS[:n]) + "\n")


def point(bench, o=None, corner=("ss", 125, "bcs")):
    o = o or op()
    return {"bench": bench, "point_id": d.point_id(bench, *corner, o),
            "corner": corner[0], "temp_c": corner[1], "res": corner[2],
            "op": o, "origin": "base"}


def shell_function(name):
    """A top-level function of run_sweep.sh, verbatim. The script cannot be
    sourced (it runs the sweep), so the function text is run on its own."""
    with open(os.path.join(HERE, "run_sweep.sh")) as f:
        src = f.read()
    start = src.index(f"\n{name}() {{\n") + 1
    return src[start:src.index("\n}\n", start) + len("\n}\n")]


def in_bash(script, *args, **shell_vars):
    """Run `script` under run_sweep.sh's own `set -euo pipefail`; `shell_vars`
    are the script-level variables the extracted functions read."""
    r = subprocess.run(
        ["bash", "-c", "set -euo pipefail\n" + script, "run_sweep.sh", *args],
        capture_output=True, text=True, check=False,
        env=dict(os.environ, **shell_vars))
    if r.returncode != 0:
        raise AssertionError(f"bash exited {r.returncode}:\n{r.stderr}")
    return r.stdout


def gen_netlist(p, out_dir):
    """One planned DoE point rendered by run_sweep.sh's own gen_netlist,
    called as --doe-generate calls it: the real token list handing the ESR to
    sim/tools/esr_deck.py (--esr-ohm, issue #484) on the real template.
    The PDK and design-netlist tokens are dummies nothing opens. Returns the
    deck."""
    v = d.netlist_values(p["op"])
    path = in_bash(
        shell_function("gen_netlist")
        + 'gen_netlist "$1" "$2" "$3" "$4" cap_typ "$5" fixture.sch '
          '"170u (nominal)" "$6" "$7" "$8"\n',
        p["bench"], p["point_id"], f"mos_{p['corner']}", f"res_{p['res']}",
        str(p["temp_c"]), v["load_a"], v["cout_f"], v["esr_ohm"],
        PDK_ROOT="fixture-pdk", PDK="fixture", OSDI_DIR="fixture-osdi",
        LG_AC_MAX="100meg", EXPERIMENT_DIR=HERE, SIM_DIR=SIM,
        SNAPSHOTS_OUT=out_dir, CORNERS_OUT=out_dir).strip()
    with open(path) as f:
        return f.read()


class Validation(unittest.TestCase):
    def assert_rejected(self, o, *fragments):
        with self.assertRaises(d.InvalidOperatingPoint, msg=o) as cm:
            d.validate_op(o)
        for fragment in fragments:
            self.assertIn(fragment, str(cm.exception))

    def test_rejects_negative_and_zero_cout(self):
        self.assert_rejected(op(-1, 1, 0), "load_ua", "negative")
        self.assert_rejected(op(0, -1, 0), "cout_nf", "negative")
        self.assert_rejected(op(0, 1, -1), "esr_mohm", "negative")
        self.assert_rejected(op(0, 0, 0), "cout_nf", "zero Cout")

    def test_rejects_non_integer_values(self):
        # Base units are integers: a float (however exact), a numeric string
        # or a missing value is refused on every axis.
        for axis in d.AXES:
            for v in (0.5, 1000.0, float("nan"), float("inf"), "1000", None):
                o = op()
                o[axis] = v
                with self.subTest(axis=axis, value=v):
                    self.assert_rejected(o, axis, "not an integer")

    def test_rejects_booleans(self):
        # bool is an int subclass: True must not pass as 1 uA / 1 nF / 1 mohm.
        for axis in d.AXES:
            for v in (True, False):
                o = op()
                o[axis] = v
                with self.subTest(axis=axis, value=v):
                    self.assert_rejected(o, axis, "not an integer")

    def test_zero_load_and_zero_esr_explicit(self):
        self.assertEqual(d.netlist_values(op(0, 1000, 0)),
                         {"load_a": "0", "cout_f": "1000n", "esr_ohm": "0"})

    def test_min_nominal_max_values_exact(self):
        self.assertEqual(d.netlist_values(op(0, 330, 0)),
                         {"load_a": "0", "cout_f": "330n", "esr_ohm": "0"})
        self.assertEqual(d.netlist_values(d.LEGACY_POINT),
                         {"load_a": "1000e-6", "cout_f": "1000n",
                          "esr_ohm": "0"})
        self.assertEqual(d.netlist_values(op(50000, 4700, 500)),
                         {"load_a": "50000e-6", "cout_f": "4700n",
                          "esr_ohm": "500e-3"})

    def read_extra(self, entries):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "extra.json")
            with open(path, "w") as f:
                json.dump(entries, f)
            return d.load_extra(path)

    def test_load_extra_no_file_is_no_points(self):
        self.assertEqual(d.load_extra(None), [])
        self.assertEqual(d.load_extra(""), [])

    def test_load_extra_keeps_corner_and_optional_reason(self):
        self.assertEqual(self.read_extra([
            {"corner": "ff", "temp_c": "-40", "res": "wcs", **op(500, 4700, 125)},
            {"corner": "ss", "temp_c": 125, "res": "bcs", **op(),
             "reason": "midpoint"}]), [
            {"corner": "ff", "temp_c": -40, "res": "wcs",
             "op": op(500, 4700, 125), "reason": ""},
            {"corner": "ss", "temp_c": 125, "res": "bcs",
             "op": op(), "reason": "midpoint"}])

    def test_load_extra_rejects_invalid_operating_points(self):
        for bad in ({"load_ua": -1}, {"cout_nf": 0}, {"cout_nf": 1000.5},
                    {"esr_mohm": True}, {"load_ua": "1000"}):
            axis = next(iter(bad))
            with self.subTest(bad=bad):
                with self.assertRaises(d.InvalidOperatingPoint) as cm:
                    self.read_extra([{"corner": "ss", "temp_c": 125, "res": "bcs",
                                      **op(), **bad}])
                self.assertIn(f"{axis}: ", str(cm.exception))


class Matrix(unittest.TestCase):
    def test_counts_and_unique_ids(self):
        pts = d.plan()
        self.assertEqual(len(pts), 4 * 48 * 2)
        self.assertEqual(len({p["point_id"] for p in pts}), 384)
        self.assertEqual({(p["corner"], p["temp_c"], p["res"]) for p in pts},
                         {("ss", 125, "bcs"), ("ff", -40, "wcs"),
                          ("ss", 125, "wcs"), ("ff", 27, "bcs")})

    def test_ids_distinguish_all_axes_and_corner(self):
        ids = {d.point_id("psrr", "ss", 125, "bcs", op(l, c, e))
               for l in (1, 10, 100) for c in (1, 10, 100) for e in (1, 10, 100)}
        self.assertEqual(len(ids), 27)
        self.assertNotEqual(d.point_id("psrr", "ss", 125, "bcs", op()),
                            d.point_id("psrr", "ss", 125, "wcs", op()))

    def test_extra_points_and_collision_dedup(self):
        extra = [{"corner": "ss", "temp_c": 125, "res": "bcs", "op": op(500),
                  "reason": "t"}] * 2 + [
                 {"corner": "ss", "temp_c": 125, "res": "bcs", "op": op(),
                  "reason": "dup of base"}]
        self.assertEqual(len(d.plan(extra)), 384 + 2)

    def test_tsv_row_shape(self):
        for ln in d.plan_tsv(d.plan()).splitlines():
            self.assertEqual(len(ln.split("\t")), 8)


class Netlist(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def planned(self, o):
        """The loopgain and psrr plan rows at operating point o."""
        rows = [p for p in d.plan() if p["op"] == o]
        return [next(p for p in rows if p["bench"] == b) for b in d.BENCHES]

    def test_esr_wiring_is_esr_decks_not_a_shell_copy(self):
        # ESR = 0 wires Cout to ground and emits a comment: no zero-valued
        # resistor is ever written. Any other ESR is a series resistor behind
        # the private COUT_ESR node. Since #484 that decision is made once,
        # in esr_deck.esr_netlist_parts, and gen_netlist hands the ESR to
        # esr_deck.py instead of spawning a private Bash copy per deck; the
        # decks the real path renders are asserted line by line in
        # test_min_nominal_max_render, the rule itself in test_esr_deck.
        src = open(os.path.join(HERE, "run_sweep.sh")).read()
        self.assertNotIn("\nesr_netlist_parts() {\n", src)
        gen = shell_function("gen_netlist")
        self.assertIn('python3 "${SIM_DIR}/tools/esr_deck.py"', gen)
        self.assertIn('--esr-ohm="${esr_ohm}"', gen)
        self.assertNotIn("COUT_BOTTOM=", gen)
        self.assertNotIn("ESR_LINE=", gen)
        comment = ("* ESR=0: Cout wired directly to ground, no series resistor")
        self.assertIn(f'--esr-zero-comment="{comment}"', gen)
        self.assertEqual(esr_deck.esr_netlist_parts(
            d.netlist_values(op(0, 330, 0))["esr_ohm"], comment), ("0", comment))
        self.assertEqual(esr_deck.esr_netlist_parts(
            d.netlist_values(op(50000, 4700, 500))["esr_ohm"], comment),
            ("COUT_ESR", "Resr COUT_ESR 0 500e-3"))

    def test_min_nominal_max_render(self):
        # The Iload / Cout / ESR lines of each rendered deck, in order.
        esr0 = "* ESR=0: Cout wired directly to ground, no series resistor"
        cases = [
            (op(0, 330, 0),
             ["Iload VOUT 0 dc 0", "Cout VOUT 0 330n", esr0]),
            (d.LEGACY_POINT,
             ["Iload VOUT 0 dc 1000e-6", "Cout VOUT 0 1000n", esr0]),
            (op(50000, 4700, 500),
             ["Iload VOUT 0 dc 50000e-6", "Cout VOUT COUT_ESR 4700n",
              "Resr COUT_ESR 0 500e-3"]),
        ]
        for o, expected in cases:
            for p in self.planned(o):
                with self.subTest(op=o, bench=p["bench"]):
                    lines = gen_netlist(p, self.tmp).splitlines()
                    i = next(k for k, ln in enumerate(lines)
                             if ln.startswith("Iload "))
                    self.assertEqual(lines[i:i + 3], expected)

    def test_templates_use_placeholders(self):
        for b in d.BENCHES:
            t = open(os.path.join(HERE, "testbench",
                                  f"tb_{b}_cmos5l.spice.tmpl")).read()
            for ph in ("@@LOAD_A@@", "@@COUT_F@@", "@@COUT_BOTTOM@@",
                       "@@ESR_LINE@@"):
                self.assertEqual(sum(1 for ln in t.splitlines()
                                     if ph in ln and not ln.startswith("*")), 1)

    def test_generator_renders_corner_temp_resistor(self):
        """The decks are rendered by run_sweep.sh's gen_netlist in
        test_min_nominal_max_render; the PDK-bearing --check-env is what
        runs them under ngspice. Here assert the plan carries the corner
        identity."""
        p = next(x for x in d.plan() if x["corner"] == "ff"
                 and x["temp_c"] == -40 and x["op"] == op(50000, 4700, 500))
        self.assertIn("ff_-40c_rwcs", p["point_id"])
        self.assertTrue(p["point_id"].endswith("i50000ua_c4700nf_e500mohm"))
        row = d.plan_tsv([p]).split("\t")
        self.assertEqual(row[2:5], ["mos_ff", "res_wcs", "-40"])


class Parsers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def put_lg(self, o=None, **k):
        p = point("loopgain", o)
        write_lg(os.path.join(self.tmp, p["point_id"] + "_ac.csv"), **k)
        return p

    def put_ps(self, fn, o=None, n=161):
        p = point("psrr", o)
        write_psrr(os.path.join(self.tmp, p["point_id"] + "_ac.csv"), fn, n)
        return p

    def test_pm_gm_known_crossings(self):
        p = self.put_lg()
        m, why = d.parse_point(self.tmp, p)
        self.assertIsNone(why)
        # independent reference: bisect |L|=1 on the analytic function
        def L(f):
            h = 10 ** 3.0
            for q in (1e3, 1e5, 1e6):
                h /= complex(1, f / q)
            return h
        lo, hi = 1.0, 1e8
        for _ in range(200):
            mid = math.sqrt(lo * hi)
            lo, hi = (mid, hi) if abs(L(mid)) > 1 else (lo, mid)
        pm = 180 + math.degrees(cmath.phase(L(lo)))
        self.assertAlmostEqual(m["phase_margin_deg"], pm, delta=0.5)
        lo, hi = 1.0, 1e8
        for _ in range(200):
            mid = math.sqrt(lo * hi)
            ph = -sum(math.degrees(math.atan(mid / q)) for q in (1e3, 1e5, 1e6))
            lo, hi = (mid, hi) if ph > -180 else (lo, mid)
        gm = -20 * math.log10(abs(L(lo)))
        self.assertAlmostEqual(m["gain_margin_db"], gm, delta=0.5)

    def test_no_unity_crossover_is_failure(self):
        p = self.put_lg(a0_db=-20.0)
        m, why = d.parse_point(self.tmp, p)
        self.assertIn("no unity-gain crossover", why)

    def test_no_gm_crossing_is_failure(self):
        p = self.put_lg(poles=(1e3,))  # one pole: phase never reaches -180
        m, why = d.parse_point(self.tmp, p)
        self.assertIn("gain margin unmeasured", why)

    def test_truncated_and_missing(self):
        p = self.put_lg(n=100)
        self.assertIn("truncated", d.parse_point(self.tmp, p)[1])
        q = point("psrr", op(0))
        self.assertIn("missing", d.parse_point(self.tmp, q)[1])

    def test_psrr_selection(self):
        fn = lambda f: 40 + 5 * math.log10(f)  # 55 dB@1k, 65 dB@100k
        p = self.put_ps(fn)
        m, why = d.parse_point(self.tmp, p)
        self.assertIsNone(why)
        self.assertAlmostEqual(m["psrr_db_1khz"], 55.0, places=3)
        self.assertAlmostEqual(m["psrr_db_100khz"], 65.0, places=3)

    def test_psrr_truncated(self):
        p = self.put_ps(lambda f: 50.0, n=40)
        self.assertIn("truncated", d.parse_point(self.tmp, p)[1])

    def test_missing_bench_never_complete(self):
        pts = [point("loopgain"), point("psrr")]
        self.put_lg()  # psrr absent
        rows = d.build_rows(self.tmp, pts)
        self.assertEqual(rows[0]["status"], "failed")
        self.assertIn("psrr: missing", rows[0]["failures"])
        self.assertFalse(d.completeness(rows, pts)["complete"])

    def test_complete_when_all_present(self):
        pts = [point("loopgain"), point("psrr")]
        self.put_lg()
        self.put_ps(lambda f: 55.0)
        rows = d.build_rows(self.tmp, pts)
        self.assertTrue(d.completeness(rows, pts)["complete"])

    def test_multiple_corner_dirs_and_source(self):
        """A refinement record is analysed together with its base record:
        each point is read from the first directory that has it."""
        other = tempfile.mkdtemp()
        try:
            base = [point("loopgain"), point("psrr")]
            ref = [point("loopgain", op(500)), point("psrr", op(500))]
            self.put_lg()
            self.put_ps(lambda f: 55.0)
            for p in ref:
                path = os.path.join(other, p["point_id"] + "_ac.csv")
                if p["bench"] == "loopgain":
                    write_lg(path)
                else:
                    write_psrr(path, lambda f: 56.0)
            rows = d.build_rows([other, self.tmp], base + ref)
            self.assertTrue(d.completeness(rows, base + ref)["complete"])
            src = {r["load_ua"]: r["source"] for r in rows}
            self.assertEqual(src[1000], os.path.basename(self.tmp))
            self.assertEqual(src[500], os.path.basename(other))
            # a point in neither directory is still a missing failure
            gone = [point("psrr", op(0))]
            self.assertIn("missing", d.build_rows([other, self.tmp], gone)[0]["failures"])
        finally:
            shutil.rmtree(other)

    def test_incomplete_matrix_rows(self):
        pts = [point("loopgain"), point("psrr"),
               point("loopgain", op(0)), point("psrr", op(0))]
        self.put_lg()
        self.put_ps(lambda f: 55.0)
        rows = d.build_rows(self.tmp, pts)
        c = d.completeness(rows[:1], pts)  # a row dropped entirely
        self.assertFalse(c["complete"])
        self.assertEqual(c["expected_operating_points"], 2)


def mkrow(l, c, e, corner=("ss", 125, "res_bcs"), **m):
    base = {"phase_margin_deg": 60.0, "gain_margin_db": 20.0,
            "psrr_db_1khz": 60.0, "psrr_db_100khz": 30.0}
    base.update(m)
    return {"corner": corner[0], "temp_c": corner[1], "res_section": corner[2],
            "load_ua": l, "cout_nf": c, "esr_mohm": e, "status": "ok",
            "failures": "", **base}


class Summary(unittest.TestCase):
    def test_extrema_coordinate_and_targets(self):
        rows = [mkrow(0, 330, 0, phase_margin_deg=70),
                mkrow(50000, 4700, 500, phase_margin_deg=44.0),
                mkrow(1000, 1000, 0, psrr_db_1khz=49.0)]
        e = d.extrema(rows)
        self.assertIn("load=50mA cout=4.7uF esr=500mohm",
                      e["phase_margin_deg"]["coord"])
        self.assertFalse(e["phase_margin_deg"]["meets_target"])
        self.assertFalse(e["psrr_db_1khz"]["meets_target"])
        self.assertTrue(e["gain_margin_db"]["meets_target"])
        self.assertEqual(len(d.target_failures(rows)), 2)

    def test_failed_rows_contribute_only_measured_metrics(self):
        # missing/truncated output: no metrics at all -> nothing contributed
        gone = {"corner": "ss", "temp_c": 125, "res_section": "res_bcs",
                "load_ua": 0, "cout_nf": 330, "esr_mohm": 0,
                "status": "failed", "failures": "loopgain: missing"}
        e = d.extrema([gone, mkrow(1000, 1000, 0)])
        self.assertEqual(e["phase_margin_deg"]["value"], 60.0)
        self.assertEqual(e["phase_margin_deg"]["n"], 1)
        # GM unmeasured (no -180 crossing): PM and PSRR still count
        part = mkrow(0, 330, 0, phase_margin_deg=12.0)
        del part["gain_margin_db"]
        part["status"] = "failed"
        e = d.extrema([part, mkrow(1000, 1000, 0)])
        self.assertEqual(e["phase_margin_deg"]["value"], 12.0)
        self.assertEqual(e["gain_margin_db"]["n"], 1)
        self.assertIn((part, "phase_margin_deg"), d.target_failures([part]))
        # non-finite values never count
        nan = mkrow(0, 330, 0, phase_margin_deg=float("nan"))
        self.assertIsNone(d.metric_val(nan, "phase_margin_deg"))

    def test_legacy_tolerance(self):
        rows = []
        legacy = []
        for c in d.CORNERS:
            cr = (c[0], c[1], f"res_{c[2]}")
            rows.append(mkrow(1000, 1000, 0, cr))
            legacy.append({"corner": c[0], "temp_c": str(c[1]),
                           "res_section": cr[2], "phase_margin_deg": "60.05",
                           "gain_margin_db": "20.0", "psrr_db_1khz": "60.0",
                           "psrr_db_100khz": "30.0"})
        self.assertTrue(all(r["ok"] for r in d.compare_legacy(rows, legacy)))
        legacy[0]["gain_margin_db"] = "20.11"
        res = d.compare_legacy(rows, legacy)
        self.assertFalse(res[0]["ok"])
        self.assertIn("tolerance miss", res[0]["note"])
        self.assertFalse(d.compare_legacy([], legacy)[1]["ok"])  # missing = miss


class Refinement(unittest.TestCase):
    def slice_rows(self, values, metric="phase_margin_deg"):
        """Cout slice with the given metric values over the 4 Cout levels."""
        return [mkrow(1000, c, 0, **{metric: v})
                for c, v in zip(d.COUT_LEVELS_NF, values)]

    def reqs(self, rows):
        r, ev = d.refinement_requests(rows)
        return [x for x in r if not x.get("unrefinable")], ev

    def test_monotone_endpoint_bounded_requests_nothing(self):
        r, ev = self.reqs(self.slice_rows([50, 55, 60, 70]))
        self.assertEqual(r, [])
        self.assertTrue(all(e["triggered"] == 0 for e in ev))

    def test_interior_worst_requests_both_adjacent_midpoints(self):
        r, _ = self.reqs(self.slice_rows([70, 60, 50, 65]))
        mids = sorted(x["cout_nf"] for x in r)
        self.assertEqual(mids, [1600, 3450])  # (1000,2200) and (2200,4700)

    def test_non_monotonic_requests(self):
        r, _ = self.reqs(self.slice_rows([60, 52, 58, 56]))
        self.assertTrue(r)
        self.assertTrue(any("non-monotonic" in x["reason"] or
                            "interior worst" in x["reason"] for x in r))

    def test_target_failure_at_endpoint(self):
        r, _ = self.reqs(self.slice_rows([40, 50, 60, 70]))
        self.assertEqual([x["cout_nf"] for x in r], [665])  # (330,1000)
        self.assertIn("target failure", r[0]["reason"])

    def test_requests_keep_other_axes_and_corner(self):
        rows = [mkrow(25000, c, 250, ("ff", -40, "res_wcs"),
                      phase_margin_deg=v)
                for c, v in zip(d.COUT_LEVELS_NF, [70, 60, 50, 65])]
        r, _ = self.reqs(rows)
        for x in r:
            self.assertEqual((x["corner"], x["temp_c"], x["res"]),
                             ("ff", -40, "wcs"))
            self.assertEqual((x["load_ua"], x["esr_mohm"]), (25000, 250))

    def test_odd_interval_reported_unrefinable_not_dropped(self):
        rows = [mkrow(1000, 1000, 1, phase_margin_deg=30),
                mkrow(1000, 1000, 2, phase_margin_deg=60)]
        r, _ = d.refinement_requests(rows)
        self.assertTrue(any(x.get("unrefinable") for x in r))

    def test_partial_row_still_in_slices_of_measured_metrics(self):
        rows = self.slice_rows([70, 60, 50, 65])
        rows[2]["status"] = "failed"          # e.g. GM unmeasured there
        del rows[2]["gain_margin_db"]
        r, ev = self.reqs(rows)
        self.assertEqual(sorted(x["cout_nf"] for x in r), [1600, 3450])
        gm = [e for e in ev if e["metric"] == "gain_margin_db"
              and e["axis"] == "cout_nf"][0]
        self.assertEqual(gm["slices"], 1)     # 3-point GM slice, still there

    def test_only_extra_plan_skips_base_points(self):
        extra = [{"corner": "ss", "temp_c": 125, "res": "bcs", "op": op(500),
                  "reason": "t"},
                 {"corner": "ss", "temp_c": 125, "res": "bcs", "op": op(),
                  "reason": "already a base point"}]
        pts = d.plan(extra, only_extra=True)
        self.assertEqual(len(pts), 2)  # one op x two benches
        self.assertTrue(all(p["op"] == op(500) for p in pts))
        self.assertTrue(all(p["origin"].startswith("refine") for p in pts))

    def test_pending_requests_drop_already_planned(self):
        rows = self.slice_rows([40, 50, 60, 70])
        r, _ = d.refinement_requests(rows)
        self.assertEqual(len(d.pending_requests(r, d.plan())), 1)
        extra = [{"corner": "ss", "temp_c": 125, "res": "bcs",
                  "op": op(1000, 665, 0), "reason": "t"}]
        self.assertEqual(d.pending_requests(r, d.plan(extra)), [])

    def test_refined_requests_validate_and_plan(self):
        r, _ = self.reqs(self.slice_rows([40, 50, 60, 70]))
        extra = [{"corner": x["corner"], "temp_c": x["temp_c"], "res": x["res"],
                  "op": {a: x[a] for a in d.AXES}, "reason": x["reason"]}
                 for x in r]
        self.assertEqual(len(d.plan(extra)), 386)


if __name__ == "__main__":
    unittest.main()
