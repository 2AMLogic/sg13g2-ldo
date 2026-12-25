"""Offline tests for layout/flow_checks.py (issue #428).

Pure-Python checks, the PDK DRC report writer, the row-4 request renderer and
the run_flow.sh heredoc guard run anywhere (stdlib only, no klayout/PDK). The
two GDS-mutator tests run when `klayout.db` is installed and skip otherwise.
Run:
    python3 -m unittest discover -s layout -p 'test_*.py' -v
"""

import contextlib
import copy
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
CELL_DIR = HERE / "sg13cmos5l-ldo_core_cmos5l"
FLOW = HERE / "run_flow.sh"
GDS = CELL_DIR / "sg13cmos5l-ldo_core_cmos5l.gds"

sys.path.insert(0, str(HERE))
import flow_checks


def _has_klayout() -> bool:
    try:
        import klayout.db  # noqa: F401

        return True
    except ImportError:
        return False


def _run_main(*args: str) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = flow_checks.main(list(args))
    return rc, buf.getvalue()


def _write_json(tmp: pathlib.Path, name: str, doc: dict) -> pathlib.Path:
    p = tmp / name
    p.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return p


class CommittedReportPositiveTests(unittest.TestCase):
    """Positive checks against the committed reports under sg13cmos5l-ldo_core_cmos5l/."""

    def test_check_drc_committed(self):
        rc, out = _run_main("check-drc", str(CELL_DIR / "drc_report.json"))
        self.assertEqual(rc, 0)
        self.assertIn("status: clean  violations: 0", out)
        self.assertIn("rule categories in scope:", out)

    def test_check_extract_committed(self):
        rc, out = _run_main("check-extract", str(CELL_DIR / "extract_report.json"))
        self.assertEqual(rc, 0)
        self.assertIn("devices:", out)
        self.assertIn("nets:", out)

    def test_check_lvs_committed(self):
        rc, out = _run_main("check-lvs", str(CELL_DIR / "lvs_report.json"))
        self.assertEqual(rc, 0)
        self.assertIn("status: match", out)
        self.assertIn("counts:", out)

    def test_check_erc_committed(self):
        rc, out = _run_main("check-erc", str(CELL_DIR / "erc_supply_report.json"))
        self.assertEqual(rc, 0)
        self.assertIn("erc_status: clean  findings: 0", out)
        self.assertIn("nwell_tie_VIN", out)
        self.assertIn("nwell_tie_TAIL", out)
        self.assertIn("substrate_tie_VSS", out)

    def test_write_pdk_drc_report_reproduces_committed_bytes(self):
        committed = CELL_DIR / "drc_pdk_deck_report.json"
        expected_bytes = committed.read_bytes()
        doc = json.loads(expected_bytes.decode("utf-8"))
        full_inv, pre_inv = doc["invocations"]
        engine_prefix = "standalone "
        self.assertTrue(doc["engine"].startswith(engine_prefix))
        klayout_v = doc["engine"][len(engine_prefix) :]

        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            full_stem = tmp / "pdk_full.lyrdb"
            pre_stem = tmp / "pdk_precheck.lyrdb"
            pathlib.Path(str(full_stem) + ".rules").write_text(
                f"{full_inv['rules_executed']}\n", encoding="utf-8"
            )
            pathlib.Path(str(full_stem) + ".count").write_text(
                f"{full_inv['violations']}\n", encoding="utf-8"
            )
            pathlib.Path(str(pre_stem) + ".rules").write_text(
                f"{pre_inv['rules_executed']}\n", encoding="utf-8"
            )
            pathlib.Path(str(pre_stem) + ".count").write_text(
                f"{pre_inv['violations']}\n", encoding="utf-8"
            )
            out_path = tmp / "drc_pdk_deck_report.json"
            rc, out = _run_main(
                "write-pdk-drc-report",
                "--klayout-version",
                klayout_v,
                str(out_path),
                str(full_stem),
                str(pre_stem),
                doc["deck"],
                " ".join(full_inv["tables"]),
                " ".join(pre_inv["tables"]),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out_path.read_bytes(), expected_bytes)
            self.assertIn(
                f"wrote drc_pdk_deck_report.json: {doc['rules_executed_total']} rules, "
                f"{doc['violations_total']} violations",
                out,
            )


class GateNegativeControlTests(unittest.TestCase):
    """Negative controls for every report gate."""

    def test_check_drc_rejects_nonzero_violations(self):
        doc = json.loads((CELL_DIR / "drc_report.json").read_text(encoding="utf-8"))
        doc["status"] = "violations"
        doc["violation_count"] = 2
        doc["rule_counts"] = {"metal1.width.1": 2}
        with tempfile.TemporaryDirectory() as td:
            p = _write_json(pathlib.Path(td), "drc.json", doc)
            rc, out = _run_main("check-drc", str(p))
            self.assertEqual(rc, 1)
            self.assertIn("violations: 2", out)

    def test_check_drc_control_accepts_violations_and_rejects_clean(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            dirty = _write_json(
                tmp,
                "dirty.json",
                {
                    "status": "violations",
                    "violation_count": 1,
                    "rule_counts": {"metal1.width.1": 1},
                },
            )
            rc, out = _run_main("check-drc-control", str(dirty))
            self.assertEqual(rc, 0)
            self.assertIn("curated deck on the broken copy: violations", out)

            clean = _write_json(
                tmp,
                "clean.json",
                {"status": "clean", "violation_count": 0, "rule_counts": {}},
            )
            rc, _ = _run_main("check-drc-control", str(clean))
            self.assertEqual(rc, 1)

    def test_check_extract_rejects_wrong_device_census(self):
        doc = json.loads((CELL_DIR / "extract_report.json").read_text(encoding="utf-8"))
        doc["device_counts"]["pfet"] = 127
        with tempfile.TemporaryDirectory() as td:
            p = _write_json(pathlib.Path(td), "extract.json", doc)
            rc, _ = _run_main("check-extract", str(p))
            self.assertEqual(rc, 1)

    def test_check_lvs_rejects_mismatch(self):
        doc = json.loads((CELL_DIR / "lvs_report.json").read_text(encoding="utf-8"))
        doc["status"] = "mismatch"
        doc["mismatches"] = [
            {
                "severity": "error",
                "category": "netlist.device_mismatch",
                "description": "synthetic mismatch",
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            p = _write_json(pathlib.Path(td), "lvs.json", doc)
            rc, out = _run_main("check-lvs", str(p))
            self.assertEqual(rc, 1)
            self.assertIn("error: netlist.device_mismatch: synthetic mismatch", out)

    def test_check_lvs_control_gates_real_mismatch_and_forbids_unresolved_subckt(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            real_mismatch = _write_json(
                tmp,
                "real.json",
                {
                    "status": "mismatch",
                    "mismatches": [
                        {
                            "severity": "error",
                            "category": "netlist.device_mismatch",
                            "description": "param differs",
                        },
                        {
                            "severity": "warning",
                            "category": "device.geometry_not_compared",
                            "description": "secondary",
                        },
                    ],
                },
            )
            rc, out = _run_main(
                "check-lvs-control", str(real_mismatch), "param-ctl", "W changed"
            )
            self.assertEqual(rc, 0)
            self.assertIn(
                "param-ctl (W changed): status=mismatch  ['netlist.device_mismatch']",
                out,
            )

            matched = _write_json(
                tmp, "match.json", {"status": "match", "mismatches": []}
            )
            rc, _ = _run_main(
                "check-lvs-control", str(matched), "noop-ctl", "unchanged"
            )
            self.assertEqual(rc, 1)

            malformed = _write_json(
                tmp,
                "malformed.json",
                {
                    "status": "mismatch",
                    "mismatches": [
                        {
                            "severity": "error",
                            "category": "reference.unresolved_subckt_call",
                            "description": "broken ref",
                        }
                    ],
                },
            )
            rc, _ = _run_main(
                "check-lvs-control", str(malformed), "bad-ctl", "malformed"
            )
            self.assertEqual(rc, 1)

    def test_check_erc_rejects_every_failure_mode(self):
        base = json.loads(
            (CELL_DIR / "erc_supply_report.json").read_text(encoding="utf-8")
        )
        mutations = {
            "dirty_status": lambda d: d.__setitem__("erc_status", "violations"),
            "nonempty_findings": lambda d: d.__setitem__(
                "erc_findings", [{"rule": "erc.missing_tie"}]
            ),
            "skipped_present": lambda d: d["erc_coverage"].__setitem__(
                "skipped", [{"id": "x", "reason": "y"}]
            ),
            "inapplicable_present": lambda d: d["erc_coverage"].__setitem__(
                "inapplicable",
                [{"id": "x", "reason": "substrate_isolation_undecidable"}],
            ),
            "missing_tie": lambda d: (
                d["erc_coverage"].__setitem__(
                    "checked",
                    [
                        i
                        for i in d["erc_coverage"]["checked"]
                        if "nwell_tie_TAIL" not in i
                    ],
                ),
                d["erc_coverage"].__setitem__(
                    "checked_by_assertion",
                    [
                        i
                        for i in d["erc_coverage"]["checked_by_assertion"]
                        if "nwell_tie_TAIL" not in i
                    ],
                ),
            ),
            "assertion_mismatch": lambda d: d["erc_coverage"].__setitem__(
                "checked_by_assertion", d["erc_coverage"]["checked_by_assertion"][:-1]
            ),
        }
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            for label, mutate in mutations.items():
                doc = copy.deepcopy(base)
                mutate(doc)
                p = _write_json(tmp, f"erc_{label}.json", doc)
                with self.subTest(case=label):
                    rc, _ = _run_main("check-erc", str(p))
                    self.assertEqual(rc, 1)

    def test_check_erc_control_requires_missing_tie_finding(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            hit = _write_json(
                tmp,
                "hit.json",
                {
                    "erc_status": "violations",
                    "erc_findings": [
                        {"rule": "erc.missing_tie", "tie": "nwell_tie_TAIL"}
                    ],
                },
            )
            rc, out = _run_main("check-erc-control", str(hit))
            self.assertEqual(rc, 0)
            self.assertIn("missing_tie findings=1", out)

            miss = _write_json(
                tmp, "miss.json", {"erc_status": "clean", "erc_findings": []}
            )
            rc, _ = _run_main("check-erc-control", str(miss))
            self.assertEqual(rc, 1)

            wrong_rule = _write_json(
                tmp,
                "wrong_rule.json",
                {
                    "erc_status": "violations",
                    "erc_findings": [{"rule": "erc.supply_short"}],
                },
            )
            rc, _ = _run_main("check-erc-control", str(wrong_rule))
            self.assertEqual(rc, 1)


class RenderPexRow4Tests(unittest.TestCase):
    """Offline tests for render-pex-row4 (no PDK required)."""

    def test_renders_expected_request_files(self):
        with tempfile.TemporaryDirectory() as td:
            # Stage a scratch request dir two levels below REPO (matching .klt/pex-row4-request)
            req_dir = pathlib.Path(td) / "lvl1" / "pex-row4-request"
            fake_models = "/fake/pdk/models"
            fake_osdi = "/fake/pdk/osdi"
            rc, _ = _run_main(
                "render-pex-row4",
                "--pdk-models-dir",
                fake_models,
                "--osdi-dir",
                fake_osdi,
                str(REPO),
                str(req_dir),
                "sim/ldo-cmos5l-pvt-sweep/row4_envelope.py",
            )
            self.assertEqual(rc, 0)
            expected_files = {"tb.spice", "corners.lib", "request.json"}
            self.assertEqual({p.name for p in req_dir.iterdir()}, expected_files)

            tb = (req_dir / "tb.spice").read_text(encoding="utf-8")
            self.assertNotIn("@@", tb)
            self.assertIn("design/sg13cmos5l/netlist/ldo_core_cmos5l.spice", tb)

            lib = (req_dir / "corners.lib").read_text(encoding="utf-8")
            self.assertIn(fake_models, lib)
            self.assertTrue(
                lib.startswith(
                    "* generated by sim/ldo-cmos5l-pvt-sweep/row4_envelope.py:"
                )
            )

            req = json.loads((req_dir / "request.json").read_text(encoding="utf-8"))
            self.assertEqual(req["netlist"], "tb.spice")
            self.assertEqual(req["models"]["lib"], "corners.lib")
            self.assertTrue(
                all(
                    p.startswith(fake_osdi + "/")
                    for p in req["options"]["osdi_preload"]
                )
            )
            self.assertEqual(
                len(req["corners"]["process"]) * len(req["corners"]["temperature_c"]),
                45,
            )

    def test_calls_resolve_env_when_dirs_not_supplied(self):
        with tempfile.TemporaryDirectory() as td:
            req_dir = pathlib.Path(td) / "pex-row4-request"
            sim_dir = str(REPO / "sim" / "ldo-cmos5l-pvt-sweep")
            if sim_dir not in sys.path:
                sys.path.insert(0, sim_dir)
            import row4_envelope

            with mock.patch.object(
                row4_envelope,
                "resolve_env",
                return_value=("/fake/pdk", "/fake/models", "/fake/osdi"),
            ) as mocked:
                rc = flow_checks.render_pex_row4(
                    REPO, req_dir, "sim/ldo-cmos5l-pvt-sweep/row4_envelope.py"
                )
            self.assertEqual(rc, 0)
            mocked.assert_called_once()
            self.assertIn(
                "/fake/models", (req_dir / "corners.lib").read_text(encoding="utf-8")
            )


class OfflineImportAndSourceGuardTests(unittest.TestCase):
    """Stdlib-only import safety and zero-heredoc source guard on layout/run_flow.sh."""

    def test_import_and_pure_subcommand_never_import_klayout(self):
        with tempfile.TemporaryDirectory() as td:
            poison = pathlib.Path(td)
            (poison / "klayout.py").write_text(
                'raise ImportError("klayout must not be imported by pure flow_checks subcommands")\n',
                encoding="utf-8",
            )
            env = dict(os.environ, PYTHONPATH=str(poison))
            proc = subprocess.run(
                [
                    sys.executable,
                    str(HERE / "flow_checks.py"),
                    "check-drc",
                    str(CELL_DIR / "drc_report.json"),
                ],
                capture_output=True,
                check=False,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_run_flow_has_zero_inline_python_heredocs(self):
        text = FLOW.read_text(encoding="utf-8")
        hits = re.findall(r"<<['\"]?(?:PY|PYEOF)['\"]?", text)
        self.assertEqual(hits, [], f"inline Python heredocs remain in {FLOW}: {hits}")


@unittest.skipUnless(_has_klayout(), "klayout.db not installed (offline CI job)")
class GdsMutatorTests(unittest.TestCase):
    """Tool-backed tests for mutate-drc-gds and strip-tgo-gds."""

    def test_mutate_drc_gds_inserts_m1_and_cont_defects(self):
        import klayout.db as kdb

        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td) / "broken.gds"
            rc, _ = _run_main("mutate-drc-gds", str(GDS), str(out))
            self.assertEqual(rc, 0)

            orig = kdb.Layout()
            orig.read(str(GDS))
            mut = kdb.Layout()
            mut.read(str(out))

            for layer_num in (8, 6):
                before = (
                    orig.top_cell()
                    .shapes(orig.layer(kdb.LayerInfo(layer_num, 0)))
                    .size()
                )
                after = (
                    mut.top_cell().shapes(mut.layer(kdb.LayerInfo(layer_num, 0))).size()
                )
                self.assertEqual(after, before + 1, f"layer {layer_num}/0 shape count")

    def test_strip_tgo_gds_clears_thick_gate_ox(self):
        import klayout.db as kdb

        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td) / "no_tgo.gds"
            rc, _ = _run_main("strip-tgo-gds", str(GDS), str(out))
            self.assertEqual(rc, 0)

            orig = kdb.Layout()
            orig.read(str(GDS))
            mut = kdb.Layout()
            mut.read(str(out))

            tgo_before = orig.top_cell().shapes(orig.layer(kdb.LayerInfo(44, 0))).size()
            tgo_after = mut.top_cell().shapes(mut.layer(kdb.LayerInfo(44, 0))).size()
            self.assertGreater(tgo_before, 0)
            self.assertEqual(tgo_after, 0)


if __name__ == "__main__":
    unittest.main()
