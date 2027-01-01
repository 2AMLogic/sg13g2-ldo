"""Offline tests for layout/lvs_reference.py (issue #114).

Stdlib-only: ``common_sg13cmos5l`` imports ``klayout.db`` at module level, but
``lvs_reference`` only reads plain constants from it, so a stub ``klayout``
package is injected when the real one is not installed. Run:
    python3 -m unittest discover -s layout -p 'test_*.py' -v
"""
import importlib
import pathlib
import sys
import tempfile
import types
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

try:
    import klayout.db  # noqa: F401
except ImportError:  # CI job has no klayout
    _pkg = types.ModuleType("klayout")
    _db = types.ModuleType("klayout.db")
    _pkg.db = _db
    sys.modules["klayout"] = _pkg
    sys.modules["klayout.db"] = _db

lr = importlib.import_module("lvs_reference")

FIXTURE = """\
* fixture
.subckt top A B VSS
XM1 A B VSS VSS sg13_hv_nmos w=5u l=1u ng=1 m=3
XM2 A B VSS VSS sg13_hv_pmos w=2800u l=0.5u ng=1 m=1
XR1 A B VSS rhigh w=1e-6 l=25.43e-6 m=1 b=7
Xsub B A VSS sub
.ends

.subckt sub P Q GND
XMi Q P GND GND sg13_hv_nmos w=20u l=1u ng=1 m=1
XC1 P Q cap_cmomi w=170e-6 l=30e-6 mmin=1
.ends
"""


def write(text: str) -> pathlib.Path:
    d = tempfile.mkdtemp(prefix="lvsref-test-")
    p = pathlib.Path(d) / "n.spice"
    p.write_text(text)
    return p


class RhighTests(unittest.TestCase):
    def test_hand_computed_values(self):
        # 8 stripes: 8*25.43 + 7*0.18 = 204.70 um; /(1 - 0.04) um * 1360 ohm/sq
        # plus the 160 ohm contact term (klayout-tools 0.8.0 deck model)
        deck, pdk = lr.rhigh_reference_ohms(1.0, 25.43, 7)
        self.assertAlmostEqual(deck, 160.0 + 204.70 / 0.96 * 1360.0, places=3)
        # matches the committed reference comments (one decimal)
        self.assertEqual(f"{deck:.1f}", "290151.7")
        self.assertEqual(f"{pdk:.1f}", "300443.6")

    def test_bend_count_matters(self):
        d0, p0 = lr.rhigh_reference_ohms(1.0, 25.43, 0)
        d7, p7 = lr.rhigh_reference_ohms(1.0, 25.43, 7)
        self.assertAlmostEqual(d0, 160.0 + 25.43 / 0.96 * 1360.0, places=3)
        self.assertGreater(d7, 8 * d0 - 7 * 160.0)  # bends add ps length
        self.assertNotAlmostEqual(d7, 8 * d0 - 7 * 160.0, places=1)
        self.assertGreater(p7, p0)

    def test_pdk_exceeds_deck(self):
        deck, pdk = lr.rhigh_reference_ohms(1.0, 28.81, 39)
        self.assertGreater(pdk, deck)


class UmTests(unittest.TestCase):
    def test_literals(self):
        self.assertEqual(lr._um("2800u"), 2800.0)
        self.assertAlmostEqual(lr._um("28.81e-6"), 28.81)


class ParseTests(unittest.TestCase):
    def test_parse(self):
        s = lr.parse_subckts(write(FIXTURE))
        self.assertEqual(set(s), {"top", "sub"})
        self.assertEqual(s["top"]["ports"], ["A", "B", "VSS"])
        inst, nodes, model, params = s["top"]["instances"][0]
        self.assertEqual((inst, nodes, model), ("XM1", ["A", "B", "VSS", "VSS"], "sg13_hv_nmos"))
        self.assertEqual(params["m"], "3")
        self.assertEqual(params["w"], "5u")

    def test_no_subckt_rejected(self):
        with self.assertRaises(SystemExit):
            lr.parse_subckts(write("* nothing here\n"))


class FlattenTests(unittest.TestCase):
    def setUp(self):
        self.s = lr.parse_subckts(write(FIXTURE))

    def test_ports_mapped_and_params_preserved(self):
        flat = lr.flatten(self.s, "top")
        by = {f[0]: f for f in flat}
        # a callee's devices are scoped by the instance that pulled them in
        # (Xsub -> sub_), so two instances of one cell cannot collide (#190)
        self.assertEqual(set(by), {"XM1", "XM2", "XR1", "Xsub_Mi", "Xsub_C1"})
        # sub ports P,Q,GND bound to caller nets B,A,VSS
        self.assertEqual(by["Xsub_Mi"][1], ["A", "B", "VSS", "VSS"])
        self.assertEqual(by["Xsub_C1"][1], ["B", "A"])
        self.assertEqual(by["Xsub_Mi"][3]["w"], "20u")
        self.assertEqual(by["Xsub_C1"][3]["w"], "170e-6")

    def test_internal_nets_are_scoped(self):
        self.s["sub"]["instances"][0] = ("XMi", ["Q", "P", "GND", "INT"], "sg13_hv_nmos", {})
        flat = {f[0]: f for f in lr.flatten(self.s, "top")}
        # INT is local to `sub`, so it must come out as sub_INT, not INT (#190):
        # an unscoped internal name merges with a same-named net in a sibling cell
        self.assertEqual(flat["Xsub_Mi"][1][3], "sub_INT")

    def test_two_instances_of_one_cell_stay_distinct(self):
        self.s["sub"]["instances"][0] = ("XMi", ["Q", "P", "GND", "INT"], "sg13_hv_nmos", {})
        self.s["top"]["instances"].append(("Xsub2", ["B", "A", "VSS"], "sub", {}))
        by = {f[0]: f for f in lr.flatten(self.s, "top")}
        self.assertIn("Xsub_Mi", by)
        self.assertIn("Xsub2_Mi", by)
        # the two copies' local INT nets are different nodes
        self.assertEqual(by["Xsub_Mi"][1][3], "sub_INT")
        self.assertEqual(by["Xsub2_Mi"][1][3], "sub2_INT")

    def test_duplicate_device_name_rejected(self):
        # a top-level device colliding with a scoped one must not be merged away
        self.s["top"]["instances"].append(
            ("Xsub_Mi", ["A", "B", "VSS", "VSS"], "sg13_hv_nmos", {"w": "1u", "l": "1u"})
        )
        with self.assertRaises(SystemExit):
            lr.flatten(self.s, "top")

    def test_unknown_model_rejected(self):
        self.s["top"]["instances"].append(("Xz", ["A"], "mystery", {}))
        with self.assertRaises(SystemExit):
            lr.flatten(self.s, "top")

    def test_nested_hierarchy_rejected(self):
        self.s["deep"] = {"ports": ["X"], "instances": [("Xd", ["X"], "sub", {})]}
        self.s["top"]["instances"].append(("Xdeep", ["A"], "deep", {}))
        with self.assertRaises(SystemExit):
            lr.flatten(self.s, "top")

    def test_port_count_mismatch_rejected(self):
        self.s["top"]["instances"][-1] = ("Xsub", ["B", "A"], "sub", {})
        with self.assertRaises(ValueError):
            lr.flatten(self.s, "top")


class RenderTests(unittest.TestCase):
    def render(self, text=FIXTURE):
        p = write(text)
        # render() prints a repo-relative source path; stage the fixture there
        orig = lr.REPO_ROOT
        lr.REPO_ROOT = p.parent
        try:
            return lr.render(p, "cell", "top")
        finally:
            lr.REPO_ROOT = orig

    def test_render_cards(self):
        out = self.render()
        lines = out.splitlines()
        self.assertIn(".SUBCKT cell A B VSS", lines)
        self.assertIn(".ENDS cell", lines)
        # m folded into W: 3 x 5u = 15u; X prefix replaced by M
        self.assertIn("MM1 A B VSS VSS nfet L=1U W=15U", lines)
        self.assertIn("MM2 A B VSS VSS pfet L=0.5U W=2800U", lines)
        self.assertIn("RR1 A B VSS 290151.666667 rhigh L=204.7U W=1U", lines)
        self.assertIn("Xsub_C1 B A cap_cmomi W=170U L=30U", lines)
        self.assertTrue(any("folded" in ln and "m=3" in ln for ln in lines))

    def test_negative_control_mutation_changes_output(self):
        base = self.render()
        self.assertNotEqual(base, self.render(FIXTURE.replace("m=3", "m=2")))
        self.assertNotEqual(base, self.render(FIXTURE.replace("b=7", "b=6")))
        self.assertNotEqual(base, self.render(FIXTURE.replace("w=2800u", "w=2801u")))

    def test_dropped_device_model_rejected(self):
        with self.assertRaises(SystemExit):
            self.render(FIXTURE.replace("sg13_hv_pmos", "sg13_lv_pmos"))


if __name__ == "__main__":
    unittest.main()


CHAIN_FIXTURE = """\
* fixture: a 3-body series rhigh chain plus a gate tap
.subckt top A B VSS
XR1 A n1 VSS rhigh w=2e-6 l=7.09e-6 m=1 b=0
XR2 n1 n2 VSS rhigh w=2e-6 l=7.09e-6 m=1 b=0
XR3 n2 B VSS rhigh w=2e-6 l=7.09e-6 m=1 b=0
.ends
"""


class SeriesFoldTests(unittest.TestCase):
    """`options.combine_devices` folds a separately contacted series chain into
    one device; the reference has to state that same single device (#190)."""

    def fold(self, text=CHAIN_FIXTURE):
        s = lr.parse_subckts(write(text))
        return lr.fold_series_rhigh(lr.flatten(s, "top"), s["top"]["ports"])

    def test_chain_folds_to_one_device_across_the_outer_nets(self):
        out = self.fold()
        self.assertEqual(len(out), 1)
        inst, nodes, model, params = out[0]
        self.assertEqual(model, "rhigh")
        self.assertEqual(params["_series_members"], 3)
        self.assertEqual(sorted(nodes[:2]), ["A", "B"])
        self.assertEqual(nodes[2], "VSS")

    def test_folded_resistance_is_the_combined_body(self):
        params = self.fold()[0][3]
        n = params["_series_members"]
        # one 3x-long body, not 3x a one-body resistance: the deck's contact
        # term is absorbed by the fold, so the two differ
        folded = lr.rhigh_deck_ohms(2.0, 7.09 * n)
        self.assertNotAlmostEqual(folded, n * lr.rhigh_deck_ohms(2.0, 7.09), places=1)
        self.assertAlmostEqual(folded, 1.6e-4 / 2e-6 + 1360.0 * 7.09 * n / (2.0 - 0.04), places=6)

    def test_gate_tap_survives_the_fold(self):
        # a link net that also reaches a MOS gate is not one the combiner may
        # eliminate, so the fold must stop at it: the chain breaks into the
        # body above the tap and the two bodies below it, and n1 stays a node
        text = CHAIN_FIXTURE.replace(
            ".ends", "XMt n1 n1 VSS VSS sg13_hv_nmos w=1u l=1u ng=1 m=1\n.ends"
        )
        out = self.fold(text)
        res = [(nodes, params) for _i, nodes, m, params in out if m == "rhigh"]
        self.assertEqual(len(res), 2)
        self.assertEqual(
            sorted(p.get("_series_members", 1) for _n, p in res), [1, 2]
        )
        self.assertTrue(any("n1" in nodes[:2] for nodes, _p in res))
        # and nothing folded straight across the tap
        self.assertFalse(any(sorted(nodes[:2]) == ["A", "B"] for nodes, _p in res))

    def test_mixed_geometry_chain_refused(self):
        with self.assertRaises(SystemExit):
            self.fold(CHAIN_FIXTURE.replace("XR2 n1 n2 VSS rhigh w=2e-6", "XR2 n1 n2 VSS rhigh w=3e-6"))
