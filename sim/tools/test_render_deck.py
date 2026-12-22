"""Tests for sim/tools/render_deck.py, the single @@TOKEN@@ renderer (issue #236).

Four layers, the first three matching the acceptance gate of #236:

1.  Semantics: full substitution, the fail-loudly leftover guard, and the
    deliberate behavioural change vs the old `sed -e "s|...|...|g"` chains
    (values containing `|`, `&` or a backslash are substituted verbatim
    where sed mangled them) -- asserted against sed itself, not just stated.
2.  Sed byte-identity: every pre-#236 render site's substitution chain is
    frozen below as ordered (token, value) data; for every real template
    that site rendered, the old mechanism (a sed -e chain built from the
    same data, exactly the command shape the shell scripts used) and the
    new renderer must produce byte-identical output. This is the "decks do
    not move" gate, re-proven on every CI run.
3.  CLI: the shell-callable form used by the converted .sh sites.
4.  Cout-ESR wiring (issue #484): esr_netlist_parts and its --esr-* CLI
    options, the one copy of the rule the PVT sweep, the loop-gain driver
    and the startup planner used to carry each.

Offline and stdlib-only: no simulator, no PDK.
    python3 -m unittest discover -s sim/tools -p 'test_render_deck.py' -v
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render_deck as rd  # noqa: E402

PVT = HERE.parent / "ldo-cmos5l-pvt-sweep"
PDS = HERE.parent / "pass-device-screening"

# Representative real values: the resolved paths and section names the
# scripts substitute at run time. Byte-identity does not depend on which
# representative values are used (substitution is per-token replacement),
# but real ones keep the oracle honest about shapes (paths, comments).
PDK_ROOT = "/home/ubuntu/GitHub/sg13cmos5l-stdcells/pdks/ihp-open-pdk"
OSDI = f"{PDK_ROOT}/ihp-sg13cmos5l/libs.tech/ngspice/osdi"
DESIGN = "design/sg13cmos5l/netlist/ldo_core_cmos5l.spice"


def sed_render(template_text, pairs):
    """The pre-#236 mechanism: a sed -e chain over the template, one
    `s|@@KEY@@|value|g` expression per token, in the site's own order."""
    argv = ["sed"]
    for key, value in pairs:
        argv += ["-e", f"s|@@{key}@@|{value}|g"]
    return subprocess.run(argv, input=template_text, text=True,
                          capture_output=True, check=True).stdout


class Semantics(unittest.TestCase):
    def test_full_substitution(self):
        out = rd.render("* @@A@@ @@B@@\nX @@A@@\n", {"A": "1|2", "B": "x&y"})
        self.assertEqual(out, "* 1|2 x&y\nX 1|2\n")

    def test_unsupplied_token_raises_and_names_it(self):
        with self.assertRaises(rd.RenderError) as cm:
            rd.render("@@A@@ @@MISSING@@\n", {"A": "1"})
        self.assertIn("MISSING", str(cm.exception))

    def test_stray_marker_raises_even_non_token_shaped(self):
        with self.assertRaises(rd.RenderError):
            rd.render("no tokens, but a stray @@ here\n", {})

    def test_empty_value_is_allowed(self):
        self.assertEqual(rd.render("@@E@@\n", {"E": ""}), "\n")

    def test_bad_key_rejected(self):
        with self.assertRaises(rd.RenderError):
            rd.render("x", {"BAD-KEY": "1"})

    def test_pipe_ampersand_backslash_verbatim_where_sed_cannot(self):
        """The deliberate behavioural change (#236): the old sed chains
        treat |, & and \ in VALUES as sed syntax -- `|` collides with the
        s||| delimiter and makes the chain die, `&` and \ are silently
        mangled into the match / dropped; str.replace substitutes all of
        them verbatim."""
        tmpl = "@@V@@\n"
        for value in ("x&y", r"back\slash", "one&two\\\\"):
            self.assertEqual(rd.render(tmpl, {"V": value}), value + "\n")
            self.assertNotEqual(sed_render(tmpl, [("V", value)]), value + "\n")
        with self.assertRaises(subprocess.CalledProcessError):
            sed_render(tmpl, [("V", "a|b")])
        self.assertEqual(rd.render(tmpl, {"V": "a|b"}), "a|b\n")

    def test_token_in_value_follows_order_like_sed(self):
        # A value that itself contains a later token substitutes the same
        # way the sequential sed -e chain did.
        tmpl = "@@A@@ @@B@@\n"
        pairs = [("A", "@@B@@"), ("B", "9")]
        self.assertEqual(rd.render(tmpl, dict(pairs)), sed_render(tmpl, pairs))


class SedByteIdentity(unittest.TestCase):
    """Old sed chain vs render_deck.render, per site, on the real templates.

    Each SITES entry freezes a site's templates and ordered (token, value)
    list from before its conversion to the shared renderer. Substituting a
    token absent from the template is a no-op, so those tokens are kept too.
    """

    SITES = {
        # run_sweep.sh --check-env: one deck per bench, both CSV tokens
        # substituted into every template (the AC pair is a no-op for
        # tb_dcsweep and vice versa).
        "run_sweep --check-env": (
            [PVT / "testbench" / f"tb_{b}_cmos5l.spice.tmpl" for b in ("dcsweep", "loopgain", "psrr")],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_tt"), ("RES_SECTION", "res_typ"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "27"), ("LG_AC_MAX", "100meg"), ("CC_W", "nominal (--check-env)"),
             ("LOAD_A", "0.001"), ("COUT_F", "1u"), ("COUT_BOTTOM", "0"),
             ("ESR_LINE", "* ESR=0 (--check-env)"), ("DESIGN_NETLIST", DESIGN),
             ("DC_CSV", "/tmp/check_dcsweep_dc.csv"), ("AC_CSV", "/tmp/check_loopgain_ac.csv")]),
        # run_sweep.sh gen_netlist: per-bench CSV token (extra_sed), a
        # worst-case point (ss/125C/res_bcs) with a real series ESR.
        "run_sweep gen_netlist (dcsweep)": (
            [PVT / "testbench" / "tb_dcsweep_cmos5l.spice.tmpl"],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_ss"), ("RES_SECTION", "res_bcs"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "125"), ("LG_AC_MAX", "100meg"), ("CC_W", "170u (nominal)"),
             ("DESIGN_NETLIST", DESIGN), ("LOAD_A", "0.05"), ("COUT_F", "4.7u"),
             ("COUT_BOTTOM", "COUT_ESR"), ("ESR_LINE", "Resr COUT_ESR 0 500e-3"),
             ("DC_CSV", "corners/ID/dcsweep_ss_125c_rbcs_dc.csv")]),
        "run_sweep gen_netlist (loopgain|psrr)": (
            [PVT / "testbench" / f"tb_{b}_cmos5l.spice.tmpl" for b in ("loopgain", "psrr")],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_ss"), ("RES_SECTION", "res_bcs"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "125"), ("LG_AC_MAX", "100meg"), ("CC_W", "170u (nominal)"),
             ("DESIGN_NETLIST", DESIGN), ("LOAD_A", "0.05"), ("COUT_F", "4.7u"),
             ("COUT_BOTTOM", "COUT_ESR"), ("ESR_LINE", "Resr COUT_ESR 0 500e-3"),
             ("AC_CSV", "corners/ID/loopgain_ss_125c_rbcs_ac.csv")]),
        # run_loopgain2.sh render_deck: the three campaign benches at the
        # campaign's own ceiling and ESR comment.
        "run_loopgain2.sh render_deck": (
            [PVT / "testbench" / f"tb_{b}_cmos5l.spice.tmpl"
             for b in ("loopgain", "loopgain2v", "loopgain2i")],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_ff"), ("RES_SECTION", "res_wcs"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "-40"), ("LG_AC_MAX", "10g"), ("CC_W", "170u (nominal)"),
             ("DESIGN_NETLIST", DESIGN), ("LOAD_A", "0.001"), ("COUT_F", "1u"),
             ("COUT_BOTTOM", "0"),
             ("ESR_LINE", "* ESR=0: Cout wired directly to ground (campaign default)"),
             ("AC_CSV", "corners/ID/loopgain2v_ff_-40c_rwcs_ac.csv")]),
        "run_ccprobe.sh render_deck": (
            [PVT / "testbench" / "tb_loopgain_cmos5l.spice.tmpl"],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_ff"), ("RES_SECTION", "res_wcs"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "-40"), ("LG_AC_MAX", "100meg"), ("CC_W", "85e-6 (0.5x of nominal 170e-6)"),
             ("DESIGN_NETLIST", "netlist-snapshots/ID/design_cc0.5x.spice"),
             ("LOAD_A", "50000e-6"), ("COUT_F", "330n"), ("COUT_BOTTOM", "0"),
             ("ESR_LINE", "* ESR=0: Cout wired directly to ground (P3)"),
             ("AC_CSV", "corners/ID/loopgain_ccprobe_dyn_ff_-40c_rwcs_i50000ua_c330nf_e0mohm_cc0.5x_ac.csv")]),
        # run_e1op.sh render_deck: DC-only bench, no LG_AC_MAX token.
        "run_e1op.sh render_deck": (
            [PVT / "testbench" / "tb_e1op_cmos5l.spice.tmpl"],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_tt"), ("RES_SECTION", "res_typ"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "27"), ("CC_W", "170u (nominal)"), ("DESIGN_NETLIST", DESIGN),
             ("LOAD_A", "0.001"), ("COUT_F", "1u"), ("COUT_BOTTOM", "0"),
             ("ESR_LINE", "* ESR=0: Cout wired directly to ground (all four E1 points)"),
             ("DC_CSV", "corners/ID/val_e1op_dc.csv")]),
        # pass-device-screening/run_sweep.sh: --check-env and the dropout
        # branch of run_point share one chain; the stress branch omits DC_CSV.
        "pass-device-screening --check-env / dropout": (
            [PDS / "testbench" / f"tb_{b}_pmos.spice.tmpl" for b in ("dropout", "stress")],
            [("PDK_ROOT", "/home/ubuntu/share/pdk"), ("PDK", "ihp-sg13g2"),
             ("OSDI_DIR", "/home/ubuntu/share/pdk/ihp-sg13g2/libs.tech/ngspice/osdi"),
             ("MOS_SECTION", "mos_tt"), ("TEMP", "27"), ("W", "1u"), ("L", "0.5u"),
             ("DC_CSV", "/tmp/check_dropout_dc.csv")]),
        "pass-device-screening stress": (
            [PDS / "testbench" / "tb_stress_pmos.spice.tmpl"],
            [("PDK_ROOT", "/home/ubuntu/share/pdk"), ("PDK", "ihp-sg13g2"),
             ("OSDI_DIR", "/home/ubuntu/share/pdk/ihp-sg13g2/libs.tech/ngspice/osdi"),
             ("MOS_SECTION", "mos_fs"), ("TEMP", "125"), ("W", "300u"), ("L", "0.5u")]),
        # startup_campaign.py render_body: six str.replace tokens.
        "startup_campaign.py render_body": (
            [PVT / "testbench" / "tb_startup_cmos5l.spice.tmpl"],
            [("DESIGN_NETLIST", DESIGN), ("VIN_V", "3.63"),
             ("RLOAD_LINE", "Rload VOUT 0 36"), ("COUT_BOTTOM", "COUT_ESR"),
             ("COUT_F", "4700n"), ("ESR_LINE", "Resr COUT_ESR 0 500e-3")]),
        # dropout_campaign.py: dict + str.replace loop, nine tokens.
        "dropout_campaign.py": (
            [PVT / "testbench" / "tb_dropout_cmos5l.spice.tmpl"],
            [("PDK_ROOT", PDK_ROOT), ("PDK", "ihp-sg13cmos5l"), ("OSDI_DIR", OSDI),
             ("MOS_SECTION", "mos_fs"), ("RES_SECTION", "res_wcs"), ("CAP_SECTION", "cap_typ"),
             ("TEMP", "125"), ("DESIGN_NETLIST", DESIGN),
             ("DC_CSV", "corners/ID/dcsweep_fs_125c_rwcs_dc.csv")]),
    }

    def test_every_site_renders_byte_identically_to_its_old_sed_chain(self):
        n_decks = 0
        for site, (templates, pairs) in self.SITES.items():
            for tmpl in templates:
                with self.subTest(site=site, template=tmpl.name):
                    text = tmpl.read_text(encoding="utf-8")
                    old = sed_render(text, pairs)
                    new = rd.render(text, dict(pairs))
                    self.assertEqual(old, new)
                    n_decks += 1
        self.assertGreater(n_decks, 10)

    def test_frozen_sites_leave_no_placeholder(self):
        # Every frozen mapping covers its templates: the universal guard
        # (#236) holds for the values the sites actually pass.
        for site, (templates, pairs) in self.SITES.items():
            for tmpl in templates:
                text = tmpl.read_text(encoding="utf-8")
                rd.render(text, dict(pairs))  # raises on any leftover


class EsrWiring(unittest.TestCase):
    """esr_netlist_parts (issue #484): the one Cout-ESR wiring rule the PVT
    sweep, the two-injection loop-gain driver and the startup planner call,
    where it used to live three times."""

    PVT_ZERO = "* ESR=0: Cout wired directly to ground, no series resistor"
    LOOPGAIN_DEFAULT_ZERO = "* ESR=0: Cout wired directly to ground (campaign default)"
    STARTUP_ZERO = "* ESR = 0: Cout wired straight to ground"
    # tb_loopgain rendered at the DoE's max point; every token but the ESR pair.
    BASE = ["PDK_ROOT=/pdk", "PDK=p", "OSDI_DIR=/osdi", "MOS_SECTION=mos_ss",
            "RES_SECTION=res_bcs", "CAP_SECTION=cap_typ", "TEMP=125",
            "LG_AC_MAX=100meg", "CC_W=170u (nominal)", "DESIGN_NETLIST=/design.spice",
            "LOAD_A=50000e-6", "COUT_F=4700n", "AC_CSV=/out.csv"]

    def test_zero_grounds_cout_with_the_callers_comment(self):
        for comment in (self.PVT_ZERO, self.LOOPGAIN_DEFAULT_ZERO, self.STARTUP_ZERO, ""):
            with self.subTest(comment=comment):
                self.assertEqual(rd.esr_netlist_parts("0", comment), ("0", comment))

    def test_any_other_value_is_a_series_resistor_behind_cout_esr(self):
        for esr in ("250e-3", "500e-3", "1", "1k"):
            with self.subTest(esr=esr):
                self.assertEqual(rd.esr_netlist_parts(esr, self.PVT_ZERO),
                                 ("COUT_ESR", f"Resr COUT_ESR 0 {esr}"))

    def test_only_the_canonical_zero_is_zero(self):
        # Callers canonicalise first (dynamic_doe.netlist_values emits "0"
        # for a zero ESR, startup_campaign converts its mohm the same way);
        # any other spelling is formatted verbatim, as the three copies did.
        self.assertEqual(rd.esr_netlist_parts("0e-3", self.PVT_ZERO),
                         ("COUT_ESR", "Resr COUT_ESR 0 0e-3"))

    def _render(self, tail):
        """Run the CLI on tb_loopgain with `tail` as everything after OUT.
        Returns (CompletedProcess, deck text or None when nothing was written)."""
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.spice")
            rc = subprocess.run(
                [sys.executable, str(HERE / "render_deck.py"),
                 str(PVT / "testbench" / "tb_loopgain_cmos5l.spice.tmpl"), out, *tail],
                capture_output=True, text=True)
            text = open(out, encoding="utf-8").read() if os.path.exists(out) else None
            return rc, text

    def test_cli_options_render_the_bytes_the_explicit_tokens_did(self):
        # run_sweep.sh's gen_netlist used to pass COUT_BOTTOM=/ESR_LINE= from
        # its own Bash esr_netlist_parts; the --esr-* options must render the
        # very same deck for a zero ESR and for a series one, wherever the
        # options sit among the KEY=VALUE pairs.
        for esr, bottom, line in (("0", "0", self.PVT_ZERO),
                                  ("500e-3", "COUT_ESR", "Resr COUT_ESR 0 500e-3")):
            rc, explicit = self._render([*self.BASE, f"COUT_BOTTOM={bottom}", f"ESR_LINE={line}"])
            self.assertEqual(rc.returncode, 0, rc.stderr)
            for options in ([f"--esr-ohm={esr}", f"--esr-zero-comment={self.PVT_ZERO}"],
                            [f"--esr-zero-comment={self.PVT_ZERO}", f"--esr-ohm={esr}"]):
                for tail in ([*self.BASE, *options], [*options, *self.BASE],
                             [*self.BASE[:5], *options, *self.BASE[5:]]):
                    with self.subTest(esr=esr, first=tail[0], options=options[0][:12]):
                        rc, derived = self._render(tail)
                        self.assertEqual(rc.returncode, 0, rc.stderr)
                        self.assertEqual(derived, explicit)
                        self.assertIn(f"Cout VOUT {bottom} 4700n\n{line}\n", derived)

    def test_cli_options_need_each_other_and_refuse_the_explicit_tokens(self):
        options = ["--esr-ohm=0", "--esr-zero-comment=* zero"]
        tails = [[*self.BASE, options[0]], [*self.BASE, options[1]],
                 [*self.BASE, "--esr-ohm=", options[1]],
                 [*self.BASE, *options, "COUT_BOTTOM=0"],
                 [*self.BASE, "COUT_BOTTOM=0", *options],
                 [*self.BASE, *options, "ESR_LINE=* zero"]]
        for tail in tails:
            with self.subTest(tail=tail[len(self.BASE):]):
                rc, text = self._render(tail)
                self.assertEqual(rc.returncode, 1, rc.stderr)
                self.assertIn("render_deck:", rc.stderr)
                self.assertIsNone(text)

    def test_cli_still_refuses_what_is_not_a_pair(self):
        # Negative control for the parse_known_args in main(): an argument the
        # renderer does not know is not silently taken for a KEY=VALUE pair.
        for junk in ("--unknown", "--unknown=1", "CC_W"):
            with self.subTest(junk=junk):
                rc, text = self._render([*self.BASE, junk])
                self.assertEqual(rc.returncode, 1, rc.stderr)
                self.assertIn("render_deck:", rc.stderr)
                self.assertIn(junk.split("=")[0], rc.stderr)
                self.assertIsNone(text)


class Cli(unittest.TestCase):
    def test_renders_file_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as d:
            tmpl = os.path.join(d, "t.tmpl")
            out = os.path.join(d, "out.spice")
            with open(tmpl, "w") as f:
                f.write("* @@A@@ @@B@@\n")
            rc = subprocess.run(
                [sys.executable, str(HERE / "render_deck.py"), tmpl, out, "A=1|2", "B=x&y"],
                capture_output=True, text=True)
            self.assertEqual(rc.returncode, 0, rc.stderr)
            with open(out) as f:
                self.assertEqual(f.read(), "* 1|2 x&y\n")

    def test_leftover_token_fails_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            tmpl = os.path.join(d, "t.tmpl")
            out = os.path.join(d, "out.spice")
            with open(tmpl, "w") as f:
                f.write("@@A@@ @@FORGOTTEN@@\n")
            rc = subprocess.run(
                [sys.executable, str(HERE / "render_deck.py"), tmpl, out, "A=1"],
                capture_output=True, text=True)
            self.assertEqual(rc.returncode, 1)
            self.assertIn("FORGOTTEN", rc.stderr)
            self.assertFalse(os.path.exists(out))

    def test_missing_template_and_bad_kv_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.spice")
            rc = subprocess.run(
                [sys.executable, str(HERE / "render_deck.py"), os.path.join(d, "nope"), out, "A=1"],
                capture_output=True, text=True)
            self.assertEqual(rc.returncode, 1)
            with open(os.path.join(d, "t.tmpl"), "w") as f:
                f.write("@@A@@\n")
            rc = subprocess.run(
                [sys.executable, str(HERE / "render_deck.py"), os.path.join(d, "t.tmpl"), out, "A"],
                capture_output=True, text=True)
            self.assertEqual(rc.returncode, 1)


if __name__ == "__main__":
    unittest.main()
