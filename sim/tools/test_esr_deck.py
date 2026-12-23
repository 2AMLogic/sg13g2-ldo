"""Tests for sim/tools/esr_deck.py, the Cout-ESR wiring rule (issue #484).

esr_netlist_parts is the one rule the PVT sweep, the two-injection loop-gain
driver and the startup planner call, where it used to live three times; the
CLI is the form run_sweep.sh's gen_netlist runs, in front of render_deck.py.

Offline and stdlib-only: no simulator, no PDK.
    python3 -m unittest discover -s sim/tools -p 'test_esr_deck.py' -v
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import esr_deck  # noqa: E402

PVT = HERE.parent / "ldo-cmos5l-pvt-sweep"

PVT_ZERO = "* ESR=0: Cout wired directly to ground, no series resistor"
LOOPGAIN_DEFAULT_ZERO = "* ESR=0: Cout wired directly to ground (campaign default)"
STARTUP_ZERO = "* ESR = 0: Cout wired straight to ground"
# tb_loopgain rendered at the DoE's max point; every token but the ESR pair.
BASE = ["PDK_ROOT=/pdk", "PDK=p", "OSDI_DIR=/osdi", "MOS_SECTION=mos_ss",
        "RES_SECTION=res_bcs", "CAP_SECTION=cap_typ", "TEMP=125",
        "LG_AC_MAX=100meg", "CC_W=170u (nominal)", "DESIGN_NETLIST=/design.spice",
        "LOAD_A=50000e-6", "COUT_F=4700n", "AC_CSV=/out.csv"]


class Rule(unittest.TestCase):
    def test_zero_grounds_cout_with_the_callers_comment(self):
        for comment in (PVT_ZERO, LOOPGAIN_DEFAULT_ZERO, STARTUP_ZERO, ""):
            with self.subTest(comment=comment):
                self.assertEqual(esr_deck.esr_netlist_parts("0", comment), ("0", comment))

    def test_any_other_value_is_a_series_resistor_behind_cout_esr(self):
        for esr in ("250e-3", "500e-3", "1", "1k"):
            with self.subTest(esr=esr):
                self.assertEqual(esr_deck.esr_netlist_parts(esr, PVT_ZERO),
                                 ("COUT_ESR", f"Resr COUT_ESR 0 {esr}"))

    def test_only_the_canonical_zero_is_zero(self):
        # Callers canonicalise first (dynamic_doe.netlist_values emits "0"
        # for a zero ESR, startup_campaign converts its mohm the same way);
        # any other spelling is formatted verbatim, as the three copies did.
        self.assertEqual(esr_deck.esr_netlist_parts("0e-3", PVT_ZERO),
                         ("COUT_ESR", "Resr COUT_ESR 0 0e-3"))


class Cli(unittest.TestCase):
    def _render(self, script, tail):
        """Run `script` on tb_loopgain with `tail` as everything after OUT.
        Returns (CompletedProcess, deck text or None when nothing was written)."""
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.spice")
            rc = subprocess.run(
                [sys.executable, str(HERE / script),
                 str(PVT / "testbench" / "tb_loopgain_cmos5l.spice.tmpl"), out, *tail],
                capture_output=True, text=True)
            text = None
            if os.path.exists(out):
                with open(out, encoding="utf-8") as f:
                    text = f.read()
            return rc, text

    def test_options_render_the_bytes_the_explicit_tokens_did(self):
        # run_sweep.sh's gen_netlist used to pass COUT_BOTTOM=/ESR_LINE= from
        # its own Bash esr_netlist_parts; the --esr-* options must render the
        # very same deck for a zero ESR and for a series one, wherever the
        # options sit among the KEY=VALUE pairs.
        for esr, bottom, line in (("0", "0", PVT_ZERO),
                                  ("500e-3", "COUT_ESR", "Resr COUT_ESR 0 500e-3")):
            rc, explicit = self._render(
                "render_deck.py", [*BASE, f"COUT_BOTTOM={bottom}", f"ESR_LINE={line}"])
            self.assertEqual(rc.returncode, 0, rc.stderr)
            options = [f"--esr-ohm={esr}", f"--esr-zero-comment={PVT_ZERO}"]
            for tail in ([*BASE, *options], [*options, *BASE],
                         [*BASE[:5], *options, *BASE[5:]]):
                with self.subTest(esr=esr, first=tail[0]):
                    rc, derived = self._render("esr_deck.py", tail)
                    self.assertEqual(rc.returncode, 0, rc.stderr)
                    self.assertEqual(derived, explicit)
                    self.assertIn(f"Cout VOUT {bottom} 4700n\n{line}\n", derived)

    def test_refusals_write_no_deck(self):
        options = ["--esr-ohm=0", "--esr-zero-comment=* zero"]
        tails = [[*BASE, options[0]], [*BASE, options[1]],
                 [*BASE, "--esr-ohm=", options[1]],
                 [*BASE, *options, "COUT_BOTTOM=0"],
                 [*BASE, "ESR_LINE=* zero", *options],
                 [*BASE, *options, "--unknown=1"],
                 [*BASE, *options, "CC_W"]]
        for tail in tails:
            with self.subTest(tail=tail[len(BASE):]):
                rc, text = self._render("esr_deck.py", tail)
                self.assertNotEqual(rc.returncode, 0, rc.stderr)
                self.assertIsNone(text)


if __name__ == "__main__":
    unittest.main()
