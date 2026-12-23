"""Tests for startup_campaign.py planning logic (issue #69): grid size,
request grouping, load resistor mapping, binding-point selection; the
runner-side OSDI load of every request and the collection gates (issue #330).
No simulator or network."""
import argparse
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import startup_campaign as sc  # noqa: E402

OSDI_LOAD_FAILED = {"severity": "error", "code": "osdi_load_failed",
                    "message": "Error: Library inputs/psp103.osdi couldn't be loaded!"}


def _fake_pdk(root):
    """PDK_ROOT holding six distinguishable (fake) OSDI binaries for the PDK."""
    osdi = os.path.join(root, "pdk", sc.PDK, "libs.tech", "ngspice", "osdi")
    os.makedirs(osdi)
    for k, n in enumerate(sc.bb.OSDI_ORDER):
        with open(os.path.join(osdi, f"{n}.osdi"), "wb") as f:
            f.write(f"fake osdi {n} {k}".encode())
    return os.path.join(root, "pdk"), osdi


def _read(path):
    with open(path) as f:
        return f.read()


def active_lines(text, prefix=""):
    """Lines of a SPICE file that are neither comments nor blank and start
    with `prefix`."""
    return [s for s in (ln.strip() for ln in text.splitlines())
            if s and not s.startswith("*") and s.lower().startswith(prefix.lower())]


def included_preamble(group_dir):
    """Path of the shared preamble a planned request body includes."""
    inc = [ln for ln in _read(os.path.join(group_dir, "tb.spice")).splitlines()
           if ln.startswith(".include") and sc.PREAMBLE_NAME in ln]
    return os.path.normpath(os.path.join(group_dir, inc[0].split('"')[1]))


def ascii_transient_rawfile(tr, command="ngspice -b fixture"):
    """A minimal ASCII ngspice transient rawfile holding a startup trace
    (t, vout, en, vin): what `trace_from_raw` reads from a returned corner."""
    names = ["time", "v(vout)", "v(en)", "v(vin)"]
    cols = [tr["t"], tr["vout"], tr["en"], tr["vin"]]
    lines = ["Title: fixture", "Date: fixture", "Plotname: Transient Analysis",
             "Flags: real", f"No. Variables: {len(names)}", f"No. Points: {len(cols[0])}",
             f"Command: {command}", "Variables:"]
    for k, n in enumerate(names):
        lines.append(f"\t{k}\t{n}\t{'time' if k == 0 else 'voltage'}")
    lines.append("Values:")
    for i in range(len(cols[0])):
        lines.append(f"{i}\t{cols[0][i]:.9e}")
        for c in cols[1:]:
            lines.append(f"\t{c[i]:.9e}")
    return "\n".join(lines) + "\n"


class InstalledCommit(unittest.TestCase):
    """_git_head reads the fetcher's .fetched-version marker (issue #155)."""

    def test_marker_is_read_without_git(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, ".fetched-version"), "w") as f:
                f.write("f7bca32694fe3d58be0cc7d9df4b9f5db7161a14\n")
            self.assertEqual(sc._git_head(d), "f7bca32694fe3d58be0cc7d9df4b9f5db7161a14")

    def test_no_marker_no_git_is_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sc._git_head(d), "unknown")

    def test_fleet_store_marker_is_read_without_git(self):
        # the artifact-broker install shape dispatch hosts carry (#379)
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, ".pdk-store.json"), "w") as f:
                json.dump({"version": "f7bca32694fe3d58be0cc7d9df4b9f5db7161a14"}, f)
            self.assertEqual(sc._git_head(d), "f7bca32694fe3d58be0cc7d9df4b9f5db7161a14")

    def test_malformed_marker_is_unknown_not_a_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, ".fetched-version"), "w") as f:
                f.write("not-a-commit\n")
            self.assertEqual(sc._git_head(d), "unknown")


class Plan(unittest.TestCase):
    def test_grid_is_135_unique_points_in_3_requests(self):
        pts = sc.grid_points()
        self.assertEqual(len(pts), 135)
        self.assertEqual(len({sc.point_id(p) for p in pts}), 135)
        groups = sc.build_groups(pts)
        self.assertEqual(len(groups), 15)
        self.assertEqual([len(g) for g in groups], [9] * 15)
        for g in groups:
            self.assertEqual(len({sc.section(p) for p in g}), 1)
            self.assertEqual(len({p['temp'] for p in g}), 3)
            self.assertEqual(len({p['vin'] for p in g}), 3)

    def test_load_resistor(self):
        self.assertEqual(sc.load_resistor("1"), "1800")
        self.assertEqual(sc.load_resistor("50"), "36")
        self.assertIsNone(sc.load_resistor("0"))

    def test_ext_is_8_per_binding_point(self):
        b = [dict(sc.NOMINAL), dict(sc.NOMINAL, mos="ss", temp=125)]
        ext = sc.ext_points(b)
        self.assertEqual(len(ext), 16)
        self.assertEqual(len({sc.point_id(p) for p in ext}), 16)
        self.assertEqual({p["load_ma"] for p in ext}, {"0", "50"})
        self.assertEqual({p["cout_nf"] for p in ext}, {330, 4700})
        self.assertEqual({p["esr_mohm"] for p in ext}, {0, 500})

    def test_halfstep_caps_timestep(self):
        h = sc.halfstep_points([dict(sc.NOMINAL)])
        self.assertEqual(h[0]["tmax_ns"], 500)
        self.assertEqual(sc.tran_args(500), "500n 15m 0 500n")
        self.assertEqual(sc.tran_args(1000), "1000n 15m 0 1000n")

    def test_render_body_has_no_placeholder(self):
        p = dict(sc.NOMINAL, esr_mohm=500, load_ma="50", vin=3.63)
        b = sc.render_body(p, "d.spice", "p.cir")
        self.assertNotIn("@@", b)
        self.assertIn("Rload VOUT 0 36", b)
        self.assertIn("Resr COUT_ESR 0 500e-3", b)
        self.assertIn("Vin VIN 0 dc 3.63", b)
        self.assertIn("pwl(0 0 1m 0 1.001m 1 7m 1 7.001m 0 9m 0 9.001m 1 15m 1)", b)
        b0 = sc.render_body(dict(sc.NOMINAL, load_ma="0"), "d.spice", "p.cir")
        self.assertNotIn("\nRload", b0)
        self.assertNotIn("Resr", b0)

    def test_render_body_esr_wiring_is_the_shared_rule_with_startups_comment(self):
        # #484: the Cout / Resr / ESR = 0 lines come from
        # esr_deck.esr_netlist_parts, the same rule the PVT sweep and the
        # loop-gain driver call; only the zero comment is startup's own.
        import esr_deck
        self.assertEqual(sc.ZERO_ESR_COMMENT, "* ESR = 0: Cout wired straight to ground")
        self.assertNotEqual(sc.ZERO_ESR_COMMENT,
                            "* ESR=0: Cout wired directly to ground, no series resistor")
        for esr_mohm, cout, line in (
                (0, "Cout VOUT 0 1000n", "* ESR = 0: Cout wired straight to ground"),
                (500, "Cout VOUT COUT_ESR 1000n", "Resr COUT_ESR 0 500e-3")):
            with self.subTest(esr_mohm=esr_mohm):
                esr_ohm = "0" if esr_mohm == 0 else f"{esr_mohm}e-3"
                self.assertEqual(esr_deck.esr_netlist_parts(esr_ohm, sc.ZERO_ESR_COMMENT),
                                 (cout.split()[2], line))
                lines = sc.render_body(dict(sc.NOMINAL, esr_mohm=esr_mohm), "d.spice", "p.cir").splitlines()
                i = lines.index(cout)
                self.assertEqual(lines[i:i + 2], [cout, line])
                self.assertNotIn("@@", "\n".join(lines))
        zero = sc.render_body(dict(sc.NOMINAL), "d.spice", "p.cir")
        self.assertNotIn("COUT_ESR", zero)
        self.assertNotIn("Resr", zero)

    def test_binding_selection_dedupes_and_flags_nonpass(self):
        def row(mos, v, over, st, exc, off, verdict="pass"):
            return {"mos": mos, "temp": "27", "res": "typ", "vin": v, "verdict": verdict,
                    "start_overshoot_v": over, "start_settle_time_s": st,
                    "start_max_down_excursion_v": exc, "off_vout_max_v": off}
        rows = [row("tt", "3.30", "0.01", "0.001", "0", "0"),
                row("ff", "3.63", "0.30", "0.0005", "0.1", "0"),
                row("ss", "2.97", "0.02", "", "0", "0", verdict="insufficient")]
        b = sc.binding_points(rows)
        keys = [(x["point"]["mos"], x["point"]["vin"]) for x in b]
        self.assertEqual(keys, [("ff", 3.63), ("ss", 2.97)])  # unsettled ranks worst
        self.assertIn("peak overshoot", b[0]["why"])


class Recollect(unittest.TestCase):
    """recollect re-evaluates committed traces into a NEW record (issue #130)
    without touching the source record."""

    def setUp(self):
        import test_startup_eval as tse
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        self.rec = os.path.join(root, "records")
        tdir = os.path.join(self.rec, "OLD-startup-grid.traces")
        os.makedirs(tdir)
        os.makedirs(os.path.join(root, "startup", "OLD", "grid"))
        json.dump({"requested": 2, "groups": []},
                  open(os.path.join(root, "startup", "OLD", "grid", "plan.json"), "w"))
        for n in ("tmpl", "design.spice"):
            open(os.path.join(root, n), "w").write(n)
        tr = tse._edge_trace()
        sc.write_trace(os.path.join(tdir, "p0.csv.gz"), tr)
        sha = sc.sha256_file(os.path.join(tdir, "p0.csv.gz"))
        cols = ["point", "mos", "temp", "res", "vin", "trace_file", "trace_sha256",
                "samples", "verdict", "off_supply_current_a", "reasons"]
        with open(os.path.join(self.rec, "OLD-startup-grid.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerow({"point": "p0", "mos": "tt", "temp": "27", "res": "typ", "vin": "3.30",
                        "trace_file": "OLD-startup-grid.traces/p0.csv.gz", "trace_sha256": sha,
                        "samples": len(tr["t"]), "verdict": "pass",
                        "off_supply_current_a": "2.8e-05"})
            w.writerow({"point": "p1", "mos": "ss", "temp": "27", "res": "typ", "vin": "3.30",
                        "verdict": "insufficient", "reasons": "no rawfile"})
        json.dump({"rid": "OLD", "stage": "grid", "requested": 2, "engines": ["ngspice-46"],
                   "runner_klt": ["0.5.0"], "client_klt": "klt x", "jobs": [], "osdi_sha256": {},
                   "pdk_pinned_commit": "a", "pdk_installed_commit": "a",
                   "source_sha256": {"startup_eval.py": "oldhash"}},
                  open(os.path.join(self.rec, "OLD-startup-grid.manifest.json"), "w"))
        open(os.path.join(self.rec, "OLD-startup-grid.md"), "w").write("old md\n")
        self.saved = (sc.HERE, sc.REPO, sc.TEMPLATE, sc.DESIGN)
        sc.HERE = root
        sc.REPO = root
        sc.TEMPLATE = os.path.join(root, "tmpl")
        sc.DESIGN = os.path.join(root, "design.spice")
        for n in ("startup_eval.py", "startup_campaign.py"):
            open(os.path.join(root, n), "w").write(n)
        self.addCleanup(lambda: (setattr(sc, "HERE", self.saved[0]), setattr(sc, "REPO", self.saved[1]),
                                 setattr(sc, "TEMPLATE", self.saved[2]), setattr(sc, "DESIGN", self.saved[3])))

    def _snap(self):
        return {n: open(os.path.join(self.rec, n), "rb").read() for n in os.listdir(self.rec)
                if os.path.isfile(os.path.join(self.rec, n))}

    def test_recollect_new_record_old_bytes_untouched(self):
        before = self._snap()
        tpath = os.path.join(self.rec, "OLD-startup-grid.traces", "p0.csv.gz")
        tbytes = open(tpath, "rb").read()
        a = argparse.Namespace(stage="grid", rid="NEW", source_rid="OLD")
        self.assertEqual(sc.cmd_recollect(a), 0)
        after = self._snap()
        for n, b in before.items():
            self.assertEqual(after[n], b)
        self.assertEqual(open(tpath, "rb").read(), tbytes)
        self.assertEqual(sorted(set(after) - set(before)),
                         ["NEW-startup-grid.csv", "NEW-startup-grid.manifest.json", "NEW-startup-grid.md"])
        rows = list(csv.DictReader(open(os.path.join(self.rec, "NEW-startup-grid.csv"))))
        self.assertEqual(rows[0]["trace_file"], "OLD-startup-grid.traces/p0.csv.gz")
        self.assertEqual(rows[0]["verdict"], "pass")
        self.assertEqual(float(rows[0]["off_supply_current_a"]), 2e-6)   # not the stale 2.8e-05
        self.assertEqual(rows[1]["verdict"], "insufficient")
        m = json.load(open(os.path.join(self.rec, "NEW-startup-grid.manifest.json")))
        self.assertEqual(m["rid"], "NEW")
        self.assertEqual(m["recollected_from"]["rid"], "OLD")
        self.assertEqual(m["recollected_from"]["source_evaluator_sha256"], "oldhash")
        self.assertEqual(m["recollected_from"]["traces_dir"], "records/OLD-startup-grid.traces")
        self.assertEqual((m["rows"], m["pass"], m["insufficient"]), (2, 1, 1))

    def test_recollect_refuses_overwrite_same_rid_and_tampered_trace(self):
        with self.assertRaises(sc.CampaignError):
            sc.cmd_recollect(argparse.Namespace(stage="grid", rid="OLD", source_rid="OLD"))
        sc.cmd_recollect(argparse.Namespace(stage="grid", rid="NEW", source_rid="OLD"))
        with self.assertRaises(sc.CampaignError):
            sc.cmd_recollect(argparse.Namespace(stage="grid", rid="NEW", source_rid="OLD"))
        with open(os.path.join(self.rec, "OLD-startup-grid.traces", "p0.csv.gz"), "ab") as f:
            f.write(b"x")
        with self.assertRaises(sc.CampaignError):
            sc.cmd_recollect(argparse.Namespace(stage="grid", rid="NEW2", source_rid="OLD"))


class _ScratchCampaign(unittest.TestCase):
    """A scratch campaign root: fake PDK (six distinguishable OSDI binaries),
    `sc.HERE`/`sc.REPO` redirected into a temporary directory."""

    def _start(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        self._env = os.environ.get("PDK_ROOT")
        _, self.osdi = _fake_pdk(root)
        os.environ["PDK_ROOT"] = os.path.join(root, "pdk")
        self.saved = (sc.HERE, sc.REPO, sc.DESIGN)
        sc.HERE, sc.REPO = root, root
        sc.DESIGN = os.path.join(root, "design.spice")
        with open(sc.DESIGN, "w") as f:
            f.write(".subckt ldo_core_cmos5l VIN VOUT VSS VREF IBIAS EN\n.ends\n")
        self.addCleanup(self._stop)

    def _stop(self):
        sc.HERE, sc.REPO, sc.DESIGN = self.saved
        if self._env is None:
            os.environ.pop("PDK_ROOT", None)
        else:
            os.environ["PDK_ROOT"] = self._env

    def _plan(self, rid, stage, pts):
        sc.write_requests(rid, stage, pts)
        sd = sc.stage_dir(rid, stage)
        plan = json.load(open(os.path.join(sd, "plan.json")))
        return [(os.path.join(sd, g["group"]), g["group"]) for g in plan["groups"]]


class RequestOsdi(_ScratchCampaign):
    """The shared builder delegates every OSDI load to the runner (issue #330)."""

    def setUp(self):
        self._start()

    def test_decks_carry_no_osdi_load_and_keep_the_thread_limit(self):
        groups = self._plan("t", "grid", sc.grid_points())
        self.assertEqual(len(groups), 15)
        preamble = os.path.join(sc.HERE, "startup", "t", sc.PREAMBLE_NAME)
        for gd, gname in groups:
            body = _read(os.path.join(gd, "tb.spice"))
            self.assertEqual(active_lines(body, "pre_osdi"), [], gname)
            self.assertNotIn("sha256sum", body)
            self.assertEqual(included_preamble(gd), preamble)
            req = json.load(open(os.path.join(gd, "request.json")))
            self.assertEqual(req["options"]["osdi_preload"],
                             [os.path.join(self.osdi, f"{n}.osdi") for n in sc.bb.OSDI_ORDER])
        text = _read(preamble)
        self.assertEqual(text, sc.PREAMBLE_TEXT)
        self.assertEqual(active_lines(text), [".control", "set num_threads=1", ".endc"])
        self.assertNotIn("sha256sum", text)

    def test_inventory_binds_the_request_to_the_staged_digests(self):
        gd, gname = self._plan("t", "nominal", [dict(sc.NOMINAL)])[0]
        inv = json.load(open(os.path.join(gd, sc.OSDI_INVENTORY)))
        self.assertEqual(inv["request_sha256"], sc.sha256_file(os.path.join(gd, "request.json")))
        staged = {f"{n}.osdi": sc.sha256_file(os.path.join(self.osdi, f"{n}.osdi"))
                  for n in sc.bb.OSDI_ORDER}
        self.assertEqual([e["name"] for e in inv["osdi_preload"]], list(staged))
        self.assertEqual({e["name"]: e["sha256"] for e in inv["osdi_preload"]}, staged)
        self.assertEqual(sc.expected_osdi(gd, gname), (staged, []))

    def test_later_stage_same_rid_touches_no_earlier_deck_and_a_foreign_preamble_is_refused(self):
        (nom, _), *_ = self._plan("t", "nominal", [dict(sc.NOMINAL)])

        def snap(d):
            return {n: _read(os.path.join(d, n)) for n in sorted(os.listdir(d))}
        before = snap(nom)
        preamble = os.path.join(sc.HERE, "startup", "t", sc.PREAMBLE_NAME)
        text = _read(preamble)
        grid = self._plan("t", "grid", sc.grid_points())     # another stage, same run ID
        self.assertEqual({included_preamble(gd) for gd, _ in grid}, {preamble})
        self.assertEqual(_read(preamble), text)
        self.assertEqual(snap(nom), before)
        # a matching preamble is returned without ever being reopened for
        # writing (opening with "w" truncates it, even briefly)
        real_open = open
        def no_write(path, mode="r", *a, **k):
            if os.path.abspath(str(path)) == os.path.abspath(preamble) and "r" not in mode:
                raise AssertionError("existing preamble reopened for writing")
            return real_open(path, mode, *a, **k)
        with unittest.mock.patch("builtins.open", no_write):
            self.assertEqual(sc.write_preamble(os.path.dirname(preamble)), preamble)
        self.assertEqual(os.listdir(os.path.dirname(preamble)).count(sc.PREAMBLE_NAME), 1)
        # a preamble with other content (hand-edited, or left by an older
        # driver) is not overwritten: decks already planned include it
        with open(preamble, "a") as f:
            f.write("pre_osdi inputs/psp103.osdi\n")
        with self.assertRaisesRegex(sc.CampaignError, "not rewritten"):
            self._plan("t", "ext", sc.ext_points([dict(sc.NOMINAL)]))
        self.assertTrue(_read(preamble).endswith("pre_osdi inputs/psp103.osdi\n"))
        self.assertEqual(snap(nom), before)
        self.assertEqual(os.listdir(sc.stage_dir("t", "ext")), [])


class Collect(_ScratchCampaign):
    """Collection gates on synthetic reports over a real plan (issue #330)."""

    def setUp(self):
        import test_startup_eval as tse
        self._start()
        root = sc.HERE
        os.makedirs(os.path.join(root, "sim"))
        with open(os.path.join(root, "sim", "pdk-cmos5l.json"), "w") as f:
            json.dump({"pinned_commit": "f7bca32694fe3d58be0cc7d9df4b9f5db7161a14"}, f)
        for n in ("startup_eval.py", "startup_campaign.py"):
            with open(os.path.join(root, n), "w") as f:
                f.write(n)
        saved = (sc.TEMPLATE, sc.subprocess)
        sc.TEMPLATE = os.path.join(root, "tmpl")
        with open(sc.TEMPLATE, "w") as f:
            f.write(".include \"@@DESIGN_NETLIST@@\"\n")
        sc.subprocess = argparse.Namespace(run=lambda *a, **k: argparse.Namespace(stdout="klt test"))
        self.addCleanup(lambda: (setattr(sc, "TEMPLATE", saved[0]),
                                 setattr(sc, "subprocess", saved[1])))
        # one request, two corners (27 C and 125 C): a report can be mixed
        self.rid = "rid"
        self.pts = [dict(sc.NOMINAL, temp=27), dict(sc.NOMINAL, temp=125)]
        (self.gd, self.gname), = self._plan(self.rid, "grid", self.pts)
        self.staged, problems = sc.expected_osdi(self.gd, self.gname)
        self.assertEqual(problems, [])
        # the plausible trace an errored corner can still return (#313)
        self.raw = os.path.join(root, "waveform.raw")
        with open(self.raw, "w") as f:
            f.write(ascii_transient_rawfile(tse.make(tse.good)))

    def _corner(self, p, status="pass", diagnostics=()):
        return {"corner_id": f"{sc.section(p)}/{p['vin']:.3f}V/{p['temp']}C",
                "process": sc.section(p), "temperature_c": p["temp"],
                "supply_v": {"vin": p["vin"]}, "status": status,
                "measurements": [{"name": "liveness_vout", "value": 1.80016, "unit": "V",
                                  "status": "pass"}],
                "diagnostics": list(diagnostics), "artifacts": {"raw": self.raw}}

    def _write_report(self, corners, preload=None, worker=None, **extra):
        if preload is None:
            preload = [{"name": n, "sha256": s, "scope": "external", "path": None}
                       for n, s in self.staged.items()]
        if worker is None:
            worker = [{"name": "corners.lib", "sha256": "0" * 64}] + [
                {"name": n, "sha256": s} for n, s in self.staged.items()]
        rep = {"status": "error" if any(c["status"] == "error" for c in corners) else "pass",
               "environment": {
                   "osdi_preload": preload,
                   "remote": {"job_id": "klt-sim-testjob", "runner_klt_version": "0.9.0",
                              "instance_type": "m7i.4xlarge", "lifecycle": "spot",
                              "worker_environment": {"model_inputs": worker}}},
               "corners": corners}
        rep.update(extra)
        with open(os.path.join(self.gd, "report.json"), "w") as f:
            json.dump(rep, f)

    def _collect(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sc.cmd_collect(argparse.Namespace(rid=self.rid, stage="grid")), 0)
        rec = os.path.join(sc.HERE, "records")
        with open(os.path.join(rec, f"{self.rid}-startup-grid.csv")) as f:
            rows = {r["point"]: r for r in csv.DictReader(f)}
        with open(os.path.join(rec, f"{self.rid}-startup-grid.manifest.json")) as f:
            meta = json.load(f)
        return rows, meta, _read(os.path.join(rec, f"{self.rid}-startup-grid.md"))

    def _refused(self, row, *needles):
        """An insufficient row: no accepted trace, no pass/fail evidence."""
        self.assertEqual(row["verdict"], "insufficient")
        for n in needles:
            self.assertIn(n, row["reasons"])
        for k in ("trace_file", "trace_sha256", "samples", "raw_sha256", "start_pass",
                  "reen_pass", "start_overshoot_v", "off_vout_max_v"):
            self.assertEqual(row.get(k, ""), "", k)

    def _accepted(self, p, row):
        self.assertEqual(row["verdict"], "pass", row["reasons"])
        self.assertEqual(row["reasons"], "")
        self.assertTrue(os.path.isfile(os.path.join(sc.HERE, "records", row["trace_file"])))

    def test_valid_provenance_and_clean_corners_are_evaluated(self):
        info = {"severity": "info", "code": "info"}
        warning = {"severity": "warning", "code": "warning"}
        self._write_report([self._corner(p, diagnostics=[warning]) for p in self.pts],
                           diagnostics=[info])
        rows, meta, md = self._collect()
        for p in self.pts:
            self._accepted(p, rows[sc.point_id(p)])
        self.assertEqual(meta["osdi_sha256"], dict(sorted(self.staged.items())))
        self.assertEqual(meta["osdi_provenance"],
                         {self.gname: {"verified": True, "problems": []}})
        self.assertIn("verified for 1 of 1", md)
        self.assertNotIn("UNVERIFIED", md)

    def test_errored_corner_with_plausible_trace_is_refused_its_sibling_evaluates(self):
        bad, good = (self._corner(p) for p in self.pts)
        bad.update(status="error", diagnostics=[OSDI_LOAD_FAILED])   # the report is then status "error" itself
        self._write_report([bad, good])
        rows, meta, md = self._collect()
        self._refused(rows[sc.point_id(self.pts[0])], "error-severity diagnostics", "osdi_load_failed")
        self._accepted(self.pts[1], rows[sc.point_id(self.pts[1])])
        self.assertEqual((meta["evaluated"], meta["insufficient"]), (1, 1))
        self.assertEqual(meta["osdi_sha256"], dict(sorted(self.staged.items())))
        self.assertNotIn("UNVERIFIED", md)

    def test_duplicate_corner_is_refused_in_either_order_its_sibling_evaluates(self):
        first, second = self.pts
        clean = self._corner(first)
        errored = self._corner(first, status="error", diagnostics=[OSDI_LOAD_FAILED])
        for duplicates in ([errored, clean], [clean, errored], [clean, clean]):
            with self.subTest(statuses=[c["status"] for c in duplicates]):
                self._write_report([*duplicates, self._corner(second)])
                rows, meta, _ = self._collect()
                self._refused(rows[sc.point_id(first)], "duplicate corner")
                self._accepted(second, rows[sc.point_id(second)])
                self.assertEqual((meta["evaluated"], meta["insufficient"]), (1, 1))

    def test_invalid_digest_is_unverified_even_when_all_three_sources_agree(self):
        inventory_path = os.path.join(self.gd, sc.OSDI_INVENTORY)
        inventory = json.loads(_read(inventory_path))
        entry = inventory["osdi_preload"][0]
        for digest in ("", "0" * 63, "0" * 65, "g" * 64):
            with self.subTest(digest=digest):
                self.staged[entry["name"]] = entry["sha256"] = digest
                with open(inventory_path, "w") as f:
                    json.dump(inventory, f)
                self._write_report([self._corner(p) for p in self.pts])
                rows, meta, _ = self._collect()
                for p in self.pts:
                    self._refused(rows[sc.point_id(p)], entry["name"], "SHA-256")
                self.assertFalse(meta["osdi_provenance"][self.gname]["verified"])
                self.assertEqual(meta["osdi_sha256"], {})

    def test_malformed_report_and_corner_fields_preserve_valid_siblings_and_groups(self):
        affected, sibling = self.pts
        later = dict(sc.NOMINAL, res="wcs")
        self.rid = "malformed"
        (gd, _), (other_gd, _) = self._plan(self.rid, "grid", [affected, sibling, later])
        self._write_group_report(other_gd, later)
        self.gd = gd
        self._write_report([self._corner(affected), self._corner(sibling)])
        report_path = os.path.join(gd, "report.json")
        original = _read(report_path)
        malformed = [OSDI_LOAD_FAILED, [dict(OSDI_LOAD_FAILED, code=["error"])],
                     [dict(OSDI_LOAD_FAILED, severity=["error"])], [None], None]
        cases = [(scope, "diagnostics", value) for scope in ("report", "corner")
                 for value in malformed]
        cases.extend([("report", "corners", 1), ("remote", "runner_klt_version", ["47"]),
                      ("corner", "artifacts", "bad"),
                      ("corner", "artifacts", {"raw": [self.raw]})])
        for scope, field, value in cases:
            with self.subTest(scope=scope, field=field, value=value):
                report = json.loads(original)
                target = {"report": report, "corner": report["corners"][0],
                          "remote": report["environment"]["remote"]}[scope]
                target[field] = value
                with open(report_path, "w") as f:
                    json.dump(report, f)
                rows, _, _ = self._collect()
                self._refused(rows[sc.point_id(affected)], field)
                if scope != "corner":
                    self._refused(rows[sc.point_id(sibling)], field)
                else:
                    self._accepted(sibling, rows[sc.point_id(sibling)])
                self._accepted(later, rows[sc.point_id(later)])

    def test_errored_status_without_a_diagnostic_is_refused_too(self):
        bad, good = (self._corner(p) for p in self.pts)
        bad["status"] = "error"
        self._write_report([bad, good])
        rows, _, _ = self._collect()
        self._refused(rows[sc.point_id(self.pts[0])], "corner status error")
        self._accepted(self.pts[1], rows[sc.point_id(self.pts[1])])

    def test_missing_or_mismatched_provenance_rejects_the_whole_group(self):
        preload = [{"name": n, "sha256": s, "scope": "external", "path": None}
                   for n, s in self.staged.items()]
        worker = [{"name": "corners.lib", "sha256": "0" * 64}] + [
            {"name": n, "sha256": s} for n, s in self.staged.items()]
        cases = {
            "not reported by environment.osdi_preload": dict(preload=preload[:-1]),
            "environment.osdi_preload sha256": dict(
                preload=preload[:-1] + [dict(preload[-1], sha256="f" * 64)]),
            "not reported by worker_environment.model_inputs": dict(worker=worker[:1]),
            "worker_environment.model_inputs sha256": dict(
                worker=worker[:-1] + [dict(worker[-1], sha256="f" * 64)]),
            "did not stage": dict(preload=preload + [{"name": "rogue.osdi", "sha256": "0" * 64}]),
        }
        for needle, kw in cases.items():
            with self.subTest(needle=needle):
                self._write_report([self._corner(p) for p in self.pts], **kw)
                rows, meta, md = self._collect()
                for p in self.pts:
                    self._refused(rows[sc.point_id(p)], "OSDI provenance", needle)
                self.assertEqual(meta["osdi_sha256"], {})
                self.assertEqual(meta["osdi_provenance"][self.gname]["verified"], False)
                self.assertIn("UNVERIFIED", md)

    def test_report_level_error_rejects_the_group_however_plausible_the_traces(self):
        corners = [self._corner(p) for p in self.pts]
        cases = {
            "klt report error": dict(error={"code": "job_failed", "message": "worker lost"}),
            "error-severity diagnostics": dict(diagnostics=[
                {"severity": "error", "code": "ngspice_fatal", "message": "fatal"}]),
            "no errored corner to attribute it to": dict(status="error"),
        }
        for needle, kw in cases.items():
            with self.subTest(needle=needle):
                self._write_report(corners, **kw)
                rows, meta, _ = self._collect()
                for p in self.pts:
                    self._refused(rows[sc.point_id(p)], "group rejected", needle)
                self.assertEqual(meta["evaluated"], 0)

    def test_unrequested_error_cannot_explain_the_report_status(self):
        corners = [self._corner(p) for p in self.pts]
        unrequested = self._corner(dict(sc.NOMINAL, temp=-40), status="error")
        self._write_report([*corners, unrequested])
        rows, _, _ = self._collect()
        for p in self.pts:
            self._refused(rows[sc.point_id(p)], "no errored corner to attribute it to")

    def test_provenance_is_bound_to_the_original_request_inputs(self):
        req = os.path.join(self.gd, "request.json")
        renamed = os.path.join(self.gd, self.gname + ".request.json")
        original = _read(req)
        # what the ramp planner's --batch-set leaves behind: the request
        # renamed after its file stem. Same bytes, so still bound.
        os.replace(req, renamed)
        self._write_report([self._corner(p) for p in self.pts])
        rows, meta, _ = self._collect()
        for p in self.pts:
            self._accepted(p, rows[sc.point_id(p)])
        self.assertEqual(meta["osdi_provenance"][self.gname]["verified"], True)
        # the request edited after planning is no longer the request that was staged
        with open(renamed, "w") as f:
            f.write(original.replace('"timeout_s": 150', '"timeout_s": 1'))
        rows, meta, _ = self._collect()
        for p in self.pts:
            self._refused(rows[sc.point_id(p)], "edited after planning")
        self.assertEqual(meta["osdi_provenance"][self.gname]["verified"], False)
        # two request documents: which one was submitted cannot be told
        with open(req, "w") as f:
            f.write(original)
        rows, _, _ = self._collect()
        self._refused(rows[sc.point_id(self.pts[0])], "2 request documents")
        os.remove(req)
        # no plan-time inventory: nothing to verify the report against
        os.remove(os.path.join(self.gd, sc.OSDI_INVENTORY))
        rows, _, _ = self._collect()
        self._refused(rows[sc.point_id(self.pts[0])], "not bound to the request inputs")

    def _two_groups(self):
        """Replan the stage as two groups (tt and ff); only the tt group's
        report is written by the caller, ff keeps a valid one."""
        self.rid = "rid2"
        # groups are planned in sorted order: ff first, tt second; pts[i] is in group i
        self.pts = [dict(sc.NOMINAL, mos="ff"), dict(sc.NOMINAL)]
        (g1, n1), (g2, n2) = self._plan(self.rid, "grid", self.pts)
        self.assertIn("ff", n1)
        self.staged, _ = sc.expected_osdi(g1, n1)
        return (g1, n1), (g2, n2)

    def _write_group_report(self, gd, p, preload=None, worker=None, **extra):
        self.gd = gd
        self._write_report([self._corner(p)], preload=preload, worker=worker, **extra)

    def test_conflicting_duplicate_hash_is_ambiguous_in_either_list(self):
        good_pre = [{"name": n, "sha256": s, "scope": "external", "path": None}
                    for n, s in self.staged.items()]
        good_wk = [{"name": "corners.lib", "sha256": "0" * 64}] + [
            {"name": n, "sha256": s} for n, s in self.staged.items()]
        bogus = {"name": "psp103.osdi", "sha256": "e" * 64}
        cases = {"environment.osdi_preload": dict(preload=[bogus] + good_pre),
                 "worker_environment.model_inputs": dict(worker=[bogus] + good_wk)}
        for needle, kw in cases.items():
            with self.subTest(needle=needle):
                self._write_report([self._corner(p) for p in self.pts], **kw)
                rows, meta, _ = self._collect()
                for p in self.pts:
                    self._refused(rows[sc.point_id(p)], "ambiguous digest", needle)
                self.assertEqual(meta["osdi_sha256"], {})
                self.assertFalse(meta["osdi_provenance"][self.gname]["verified"])

    def test_malformed_inputs_reject_their_group_and_the_next_group_is_collected(self):
        (g1, n1), (g2, n2) = self._two_groups()
        req = os.path.join(g1, "request.json")
        original = _read(req)

        def bad_request(mutate):
            doc = json.loads(original)
            mutate(doc)
            with open(req, "w") as f:
                json.dump(doc, f)

        def bad_inventory(value):
            inv_path = os.path.join(g1, sc.OSDI_INVENTORY)
            inv = json.load(open(inv_path))
            inv["osdi_preload"] = value
            inv["request_sha256"] = sc.sha256_file(req)
            with open(inv_path, "w") as f:
                json.dump(inv, f)
        inv_orig = _read(os.path.join(g1, sc.OSDI_INVENTORY))
        cases = {
            "preload [null]": lambda: bad_request(lambda d: d["options"].update(osdi_preload=[None])),
            "options list": lambda: bad_request(lambda d: d.update(options=[])),
            "numeric inventory preload": lambda: bad_inventory(5),
            "string report remote": lambda: None,
            "string report environment": lambda: None,
        }
        for label, mutate in cases.items():
            with self.subTest(label=label):
                with open(req, "w") as f:
                    f.write(original)
                with open(os.path.join(g1, sc.OSDI_INVENTORY), "w") as f:
                    f.write(inv_orig)
                mutate()
                extra = {}
                if label == "string report remote":
                    extra = dict(environment=None)
                self._write_group_report(g1, self.pts[0])
                if label.startswith("string report"):
                    rep = json.load(open(os.path.join(g1, "report.json")))
                    if label.endswith("remote"):
                        rep["environment"]["remote"] = "oops"
                    else:
                        rep["environment"] = "oops"
                    json.dump(rep, open(os.path.join(g1, "report.json"), "w"))
                self._write_group_report(g2, self.pts[1])
                rows, meta, _ = self._collect()
                self.assertEqual(rows[sc.point_id(self.pts[0])]["verdict"], "insufficient")
                self._accepted(self.pts[1], rows[sc.point_id(self.pts[1])])
                self.assertFalse(meta["osdi_provenance"][n1]["verified"])
                self.assertTrue(meta["osdi_provenance"][n2]["verified"])


if __name__ == "__main__":
    unittest.main()
