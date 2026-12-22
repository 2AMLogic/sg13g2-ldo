#!/usr/bin/env python3
"""Unit tests and negative controls for sim/tools/cc_width.py, the one XCc
width-substitution guard the SG13CMOS5L drivers share (issue #482). stdlib
only: no PDK, no simulator.

  * the committed design netlist carries the XCc line exactly once, at the
    width and length the contract pins;
  * every width a campaign substitutes today -- run_sweep.sh's Cc sensitivity
    and value-tolerance tables, ccprobe.py's E3 labels and e4_divider_cc.py's
    E4 levels -- changes only the w= token of that line, byte for byte, and
    the shell-facing CLI writes the same bytes as the Python API;
  * the three consumers delegate: run_sweep.sh's subst_cc_width calls the CLI
    (its independent sed is gone) and both Python callers return the shared
    routine's text;
  * the guard fails closed at 1x as well as off-nominal on a missing,
    duplicated or drifted XCc line, and the CLI turns each refusal into exit
    4 with nothing written;
  * a backslash inside an inline comment, with text after it on the line,
    is not a continuation (#487): the annotated card is substituted like the
    committed one, while a backslash that ends the line or sits in the
    card's active text is still refused;
  * the comment starts where ngspice starts it: after a closed quoted value
    a delimiter starts one, inside a quoted value it does not, and neither
    does a ';' or '$' directly after the closing quote;
  * a line ends where ngspice ends it, at a newline and nowhere else (#495):
    text behind a form feed, a vertical tab or a carriage return is still
    on the card, so a second w= or l= there is refused, and the staged card
    is not read back at the requested width.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "ldo-cmos5l-pvt-sweep"))
import cc_width as cw  # noqa: E402
import ccprobe  # noqa: E402
import e4_divider_cc  # noqa: E402

CLI = os.path.join(HERE, "cc_width.py")
COMMITTED = os.path.join(HERE, "..", "..", "design", "sg13cmos5l", "netlist",
                         "ldo_core_cmos5l.spice")
RUN_SWEEP = os.path.join(HERE, "..", "ldo-cmos5l-pvt-sweep", "run_sweep.sh")
OFF_NOMINAL = "85e-6"  # run_sweep.sh's and ccprobe.py's 0.5x

# Options on which ngspice reads past a comment character, so an assignment
# after it is live: a //, $ or ; inside a quoted value is text, a '$' glued to
# the token before it starts no comment, and neither does a ';' directly after
# a closing quote. Each entry is the text that replaces `mm_ok=1` and the
# duplicate geometry ngspice 47 then reads back in place of the card's own.
LIVE_AFTER_COMMENT_CHARACTER = {
    "width_after_quoted_slashes": ("tag=\"a//b\" mm_ok='1'", "w=160e-6"),
    "width_after_quoted_dollar": ("tag=\"a$b\" mm_ok='1'", "w=160e-6"),
    "width_after_quoted_slashes_and_brace": ('tag="a//b" mm_ok={1}', "w=160e-6"),
    "length_after_quoted_slashes": ("tag=\"a//b\" mm_ok='1'", "l=60e-6"),
    "length_after_quoted_dollar_and_brace": ('tag="a$b" mm_ok={1}', "L=60e-6"),
    "width_after_quoted_semicolon": ("tag=\"a;b\" mm_ok='1'", "w=160e-6"),
    "width_after_single_quoted_slashes": ("tag='a//b' mm_ok='1'", "w=160e-6"),
    "width_after_glued_dollar": ("mm_ok=1 tag=a$b", " w=160e-6"),
    "width_after_quote_and_semicolon": ("mm_ok='1';", " w=160e-6"),
    "width_in_unterminated_quote": ('mm_ok=1 tag="abc ;', " w=160e-6"),
    "continued_width_after_glued_dollar": ("mm_ok=1\n+$", " w=160e-6"),
    "continued_length_after_quoted_dollar": ('mm_ok=1\n+ tag="a$b" mm_ok={1}', "l=60e-6"),
}
# The same quoted text with the geometry behind a real end-of-line comment.
COMMENTED_AFTER_QUOTED_TEXT = (
    "tag=\"a//b\" mm_ok='1' $ w=160e-6",
    "tag=\"a;b\" mm_ok='1' ; w=160e-6",
    "tag=\"a//b\" mm_ok='1' // l=60e-6",
    "mm_ok=1\n+; w=160e-6",
)


def _quoted_annotations(geometry):
    """An expression immediately followed by geometry inside a quoted option."""
    return {
        f"{placement}_{spelling}": f'{prefix}tag="see mm_ok={value}{geometry} here"'
        for placement, prefix in (("inline", ""), ("continued", "mm_ok=1\n+ "))
        for spelling, value in (("braced", "{1}"), ("quoted", "'1'"))
    }


def _committed_text():
    with open(COMMITTED, encoding="utf-8") as fh:
        return fh.read()


def _xcc_line(text):
    """The committed XCc instantiation line, whole."""
    (line,) = [ln for ln in text.split("\n") if ln.startswith(cw.CC_LINE_PREFIX)]
    return line


def _campaign_widths():
    """Every literal width a campaign substitutes today: run_sweep.sh's two Cc
    tables, read from the shell source (the table of record), and the E3 and
    E4 Python tables."""
    with open(RUN_SWEEP, encoding="utf-8") as fh:
        sh = fh.read()
    sens = re.search(r"declare -A CC_WIDTHS=\(([^)]*)\)", sh, re.MULTILINE)
    tol = re.search(r"^CC_TOL_WIDTHS=\(([^)]*)\)", sh, re.MULTILINE)
    return tuple(dict.fromkeys(
        re.findall(r'="([^"]+)"', sens.group(1)) + tol.group(1).split()
        + list(ccprobe.CC_WIDTHS.values()) + list(e4_divider_cc.CC_LEVELS.values())))


def _variants(text):
    """Mutate the committed deck's XCc instance count, nodes or effective geometry."""
    line = _xcc_line(text)
    head, _, tail = cw.xcc_widths(text)[0]
    return {
        "missing": text.replace(line + "\n", "", 1),
        "duplicate": text + line + "\n",
        "indented_duplicate": text.replace(line, line + "\n  " + line, 1),
        "malformed_duplicate": text.replace(line, line + "\n\txCC OTHER MZ wrong_model", 1),
        "second_at_another_width": text + f"{head}w={OFF_NOMINAL}{tail}\n",
        "drifted_width": text.replace(line, f"{head}w=160e-6{tail}", 1),
        "drifted_length": text.replace(line, line.replace(f" l={cw.CC_L}", " l=30e-7", 1), 1),
        "length_expression": text.replace(line, line.replace(cw.CC_L, cw.CC_L + "*2"), 1),
        "repeated_width": text.replace(line, line + " w=160e-6", 1),
        "repeated_length": text.replace(line, line + " L = 60e-6", 1),
        "width_after_quote": text.replace(line, line.replace("mm_ok=1", "mm_ok='1'w=160e-6"), 1),
        "width_after_brace": text.replace(line, line.replace("mm_ok=1", "mm_ok={1}w=160e-6"), 1),
        "length_after_quote": text.replace(line, line.replace("mm_ok=1", "mm_ok='1'l=60e-6"), 1),
        "length_after_brace": text.replace(line, line.replace("mm_ok=1", "mm_ok={1}L=60e-6"), 1),
        **{name: text.replace(line, line.replace("mm_ok=1", option + geometry), 1)
           for name, (option, geometry) in LIVE_AFTER_COMMENT_CHARACTER.items()},
        **{f"{name}_{geometry}": text.replace(line, line.replace("mm_ok=1", option), 1)
           for geometry in ("w=160e-6", "l=60e-6")
           for name, option in _quoted_annotations(geometry).items()},
        "nested_braced_width": text.replace(line, line + ' tag="see t={1+{0}}w=160e-6 here"', 1),
        "continued_width": text.replace(line, line + "\n* options\n+ W=160e-6", 1),
        "backslash_width": text.replace(line, line + " \\\\\nw=160e-6", 1),
        "backslash_length": text.replace(line, line + " \\\\\nl=60e-6", 1),
        # ngspice looks for its `\\` join at the end of the physical line before
        # it strips end-of-line comments (and after it drops a CR and trailing
        # blanks), so a comment that ends in one still continues the card.
        "comment_backslash_width": text.replace(line, line + " ; note \\\\\nw=160e-6", 1),
        "comment_backslash_length": text.replace(line, line + " ; note \\\\ \t\r\nl=60e-6", 1),
        "comment_backslash_on_a_plus_line": text.replace(
            line, line + "\n+ dtemp=0 ; note \\\\\nw=160e-6", 1),
        # Short of that join, #487 admits a backslash only inside the comment
        # and only with text after it on the line.
        "comment_ends_in_one_backslash": text.replace(line, line + " ; note \\", 1),
        "active_backslash": text.replace(line, line + " a\\b ; note", 1),
        "embedded_dollar_width": text.replace(
            line, line + r" p$test=1 w=160e-6 ; routing A\B note", 1),
        "embedded_dollar_continued_width": text.replace(
            line, line + "\n" + r"+ p$test=1 w=160e-6 ; routing A\B note", 1),
        "embedded_dollar_active_backslash": text.replace(line, line + r" p$test\q=1", 1),
        # ngspice skips a quoted value whole when it looks for a comment, so a
        # delimiter inside one hides nothing: the text after the value is active.
        "quoted_delimiter_length": text.replace(line, line + ' tag="a; b" l=60e-6', 1),
        "quoted_delimiter_continued_width": text.replace(
            line, line + "\n+ tag='a // b' w=160e-6", 1),
        "quoted_dollar_width": text.replace(line, line + ' tag="a $ b" w=160e-6', 1),
        "other_quote_inside_length": text.replace(line, line + " tag=\"it's ; \" l=60e-6", 1),
        "unterminated_quote_width": text.replace(line, line + ' tag="a ; w=160e-6', 1),
        # Directly after a closing quote, neither ';' nor '$' starts a comment.
        "semicolon_after_a_closing_quote_width": text.replace(
            line, line.replace("mm_ok=1", "mm_ok='1'", 1) + "; w=160e-6", 1),
        "semicolon_after_a_closing_quote_continued_length": text.replace(
            line, line.replace(" mm_ok=1", "", 1) + "\n+ mm_ok='1'; l=60e-6", 1),
        "dollar_after_a_closing_quote_width": text.replace(
            line, line.replace("mm_ok=1", "mm_ok='1'", 1) + "$ w=160e-6", 1),
        "standalone_comment_joins_width": text.replace(line, line + "\n// note \\\\\nw=160e-6", 1),
        "hash_comment_joins_length": text.replace(line, line + "\n  # note \\\\\nl=60e-6", 1),
        "comment_join_across_blank": text.replace(line, line + "\n// note \\\\\n\nw=160e-6", 1),
        "bare_join_before_width": text.replace(line, line + "\n\\\\\nw=160e-6", 1),
        "joined_hash_exposes_width": text.replace(line, line + "\n// note \\\\\n# w=160e-6", 1),
        "chained_join_through_semicolon": text.replace(
            line, line + "\n// note \\\\\n; note \\\\\nw=160e-6", 1),
        "explicit_width_after_joined_comment": text.replace(
            line, line + "\n// note \\\\\n// second note\n+ w=160e-6", 1),
        "previous_card_joins_across_blank": text.replace("\n" + line, " \\\\\n\n" + line, 1),
        "previous_join_through_comment": text.replace("\n" + line, " \\\\\n* note \\\\\n \t\n" + line, 1),
        "renamed_node": text.replace(line, line.replace("XCc OUT MZ", "XCc VOUT MZ", 1), 1),
        **_line_end_variants(text),
    }


def _line_end_variants(text):
    """Cards that differ between Python's str.splitlines() and ngspice's line
    reader (#495). ngspice ends a line at a newline only. It keeps a form feed
    and a vertical tab on the card as white space and drops every carriage
    return, so the text behind each of them is still XCc's."""
    line = _xcc_line(text)
    head, _, tail = cw.xcc_widths(text)[0]
    quoted = line.replace("mm_ok=1", "mm_ok='1'", 1)
    return {
        # the three cards of #495: ngspice 47 simulates w=160e-6 for each
        "form_feed_width": text.replace(line, line + "\fw=160e-6", 1),
        "vertical_tab_width": text.replace(line, line + "\vw=160e-6", 1),
        "carriage_return_after_quote_width": text.replace(line, quoted + "\rw=160e-6", 1),
        # and the same three with a length: ngspice 47 simulates l=60e-6
        "form_feed_length": text.replace(line, line + "\fl=60e-6", 1),
        "vertical_tab_length": text.replace(line, line + "\vl=60e-6", 1),
        "carriage_return_after_quote_length": text.replace(line, quoted + "\rl=60e-6", 1),
        # The dropped carriage return puts the ';' directly after the closing
        # quote, where it starts no comment.
        "carriage_return_before_semicolon_width": text.replace(
            line, quoted + "\r; w=160e-6", 1),
        "carriage_return_on_a_plus_line_width": text.replace(
            line, line.replace(" mm_ok=1", "", 1) + "\n+ mm_ok='1'\rw=160e-6", 1),
        # A carriage return inside the instance name is dropped as well: the
        # line is a second XCc.
        "carriage_return_in_a_second_name": text + f"X\r{head[1:]}w={OFF_NOMINAL}{tail}\n",
        # ngspice comments out a line that starts with a form feed, so the
        # deck it simulates would carry no Cc at all.
        "form_feed_before_the_card": text.replace(line, "\f" + line, 1),
        # These four were refused before #495 as well, and still are.
        "form_feed_before_a_second_card": text + f"\f{head}w={OFF_NOMINAL}{tail}\n",
        "vertical_tab_before_a_second_card": text + f"\v{head}w={OFF_NOMINAL}{tail}\n",
        "form_feed_before_a_plus_line_width": text.replace(line, line + "\n\f+ w=160e-6", 1),
        "carriage_return_before_a_plus_line_width": text.replace(
            line, line + "\n\r+ w=160e-6", 1),
    }


class CommittedDesign(unittest.TestCase):
    def test_contract_pins_the_committed_values(self):
        self.assertEqual((cw.CC_NOMINAL_W, cw.CC_L), ("170e-6", "30e-6"))
        self.assertEqual(cw.XCc_TOKEN, f"XCc OUT MZ cap_cmomi w={cw.CC_NOMINAL_W} l={cw.CC_L}")

    def test_committed_netlist_carries_the_line_once(self):
        found = cw.xcc_widths(_committed_text())
        self.assertEqual([(h, w, t[:len(f" l={cw.CC_L}")]) for h, w, t in found],
                         [(cw.CC_LINE_PREFIX, cw.CC_NOMINAL_W, f" l={cw.CC_L}")])


class EveryCampaignWidth(unittest.TestCase):
    def test_each_width_changes_only_the_xcc_w_token(self):
        text = _committed_text()
        line = _xcc_line(text)
        widths = _campaign_widths()
        self.assertIn(cw.CC_NOMINAL_W, widths)
        for w in widths:
            with self.subTest(w=w):
                out = cw.subst_cc_width(text, w)
                self.assertEqual(out, text.replace(
                    line, line.replace(f"w={cw.CC_NOMINAL_W}", f"w={w}", 1), 1))
                self.assertEqual([x for _, x, _ in cw.xcc_widths(out)], [w])
        self.assertEqual(cw.subst_cc_width(text, cw.CC_NOMINAL_W), text)

    def test_cli_writes_the_same_bytes_as_the_python_api(self):
        text = _committed_text()
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src.spice")
            with open(src, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
            for w in _campaign_widths():
                with self.subTest(w=w):
                    out = os.path.join(tmp, f"{w}.spice")
                    result = subprocess.run([sys.executable, CLI, "subst", src, out, "--w", w],
                                            capture_output=True, text=True, check=False)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    with open(out, "rb") as fh:
                        self.assertEqual(fh.read(), cw.subst_cc_width(text, w).encode("utf-8"))

    def test_run_sweep_subst_function_calls_the_shared_guard(self):
        with open(RUN_SWEEP, encoding="utf-8") as fh:
            sh = fh.read()
        body = re.search(r"subst_cc_width\(\) \{.*?^\}", sh, re.MULTILINE | re.DOTALL).group(0)
        self.assertEqual(body.count(
            'tools/cc_width.py" subst "${DESIGN_NETLIST}" "${out}" --w "${w}"'), 1)
        self.assertIn("exit 4", body)
        # the runner no longer spells the XCc line itself: no sed, no token copy
        self.assertNotIn("sed ", body)
        self.assertNotIn("cap_cmomi", body)
        self.assertNotIn("XCc OUT MZ cap_cmomi w=", sh)

    def test_python_callers_delegate_to_the_shared_guard(self):
        text = _committed_text()
        for module in (ccprobe, e4_divider_cc):
            self.assertIs(module.CC_NOMINAL_W, cw.CC_NOMINAL_W)
        self.assertIs(ccprobe.CC_L, cw.CC_L)
        self.assertIs(ccprobe.XCc_TOKEN, cw.XCc_TOKEN)
        self.assertIs(ccprobe.CcSubstitutionError, cw.CcSubstitutionError)
        for label in ccprobe.CC_LABELS:
            with self.subTest(caller="ccprobe", label=label):
                self.assertEqual(ccprobe.subst_cc_width(text, label),
                                 cw.subst_cc_width(text, ccprobe.CC_WIDTHS[label]))
        for w in e4_divider_cc.CC_LEVELS.values():
            with self.subTest(caller="e4_divider_cc", w=w):
                self.assertEqual(e4_divider_cc.subst_cc(text, w), cw.subst_cc_width(text, w))


class NegativeControls(unittest.TestCase):
    """The guard on the committed netlist with its XCc line damaged: at the
    nominal width (1x) as well as off-nominal, nothing is substituted."""

    def setUp(self):
        self.text = _committed_text()
        self.variants = _variants(self.text)
        for name, bad in self.variants.items():
            self.assertNotEqual(bad, self.text, f"fixture {name} did not change the deck")

    def test_every_variant_raises_at_1x_and_off_nominal(self):
        for name, bad in self.variants.items():
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(variant=name, w=w):
                    with self.assertRaises(cw.CcSubstitutionError) as cm:
                        cw.subst_cc_width(bad, w)
                    self.assertIn(f"Cc width -> {w}:", str(cm.exception))
                    staged = bad.replace(cw.XCc_TOKEN, f"{cw.CC_LINE_PREFIX}w={w} l={cw.CC_L}", 1)
                    self.assertFalse(cw.has_xcc_geometry(staged, w))

    def test_refusal_names_what_was_found(self):
        for name, n in (("missing", 0), ("drifted_length", 0), ("renamed_node", 0),
                        ("duplicate", 2), ("second_at_another_width", 2)):
            with self.subTest(variant=name), self.assertRaisesRegex(
                    cw.CcSubstitutionError,
                    f"expected exactly one XCc OUT MZ cap_cmomi line at l={cw.CC_L}, found {n}"):
                cw.subst_cc_width(self.variants[name], OFF_NOMINAL)
        with self.assertRaisesRegex(
                cw.CcSubstitutionError, "the XCc line's w= is 160e-6, not the committed 170e-6"):
            cw.subst_cc_width(self.variants["drifted_width"], cw.CC_NOMINAL_W)

    def test_backslash_refusals_name_the_continuation(self):
        for name in ("backslash_width", "backslash_length", "comment_backslash_width",
                     "comment_backslash_length", "comment_backslash_on_a_plus_line",
                     "comment_ends_in_one_backslash", "active_backslash"):
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(variant=name, w=w), self.assertRaisesRegex(
                        cw.CcSubstitutionError, "the XCc line uses a backslash continuation"):
                    cw.subst_cc_width(self.variants[name], w)

    def test_text_behind_a_form_feed_or_vertical_tab_is_on_the_card(self):
        for name in ("form_feed_width", "vertical_tab_width", "form_feed_length",
                     "vertical_tab_length", "form_feed_before_a_plus_line_width"):
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(variant=name, w=w), self.assertRaisesRegex(
                        cw.CcSubstitutionError, "the XCc line repeats a w= or l= assignment"):
                    cw.subst_cc_width(self.variants[name], w)

    def test_carriage_return_inside_the_card_is_refused(self):
        for name in ("carriage_return_after_quote_width", "carriage_return_after_quote_length",
                     "carriage_return_before_semicolon_width",
                     "carriage_return_on_a_plus_line_width",
                     "carriage_return_before_a_plus_line_width"):
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(variant=name, w=w), self.assertRaisesRegex(
                        cw.CcSubstitutionError,
                        "the XCc line carries a carriage return inside the card"):
                    cw.subst_cc_width(self.variants[name], w)

    def test_line_end_refusals_count_the_lines_ngspice_reads(self):
        for name, n in (("carriage_return_in_a_second_name", 2), ("form_feed_before_the_card", 0),
                        ("form_feed_before_a_second_card", 2),
                        ("vertical_tab_before_a_second_card", 2)):
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(variant=name, w=w), self.assertRaisesRegex(
                        cw.CcSubstitutionError,
                        f"expected exactly one XCc OUT MZ cap_cmomi line at l={cw.CC_L}, found {n}"):
                    cw.subst_cc_width(self.variants[name], w)
        for name in ("carriage_return_in_a_second_name", "form_feed_before_a_second_card",
                     "vertical_tab_before_a_second_card"):
            with self.subTest(variant=name):
                self.assertEqual(cw.xcc_instance_count(self.variants[name]), 2)
        self.assertEqual(cw.xcc_widths(self.variants["form_feed_before_the_card"]), [])

    def test_staged_line_end_card_is_not_read_back_at_the_requested_width(self):
        """E4 reads the staged card back before it patches a deck: a card that
        carries its w= at the requested width and other geometry behind one
        of these characters is not the requested point."""
        token = f"{cw.CC_LINE_PREFIX}w={cw.CC_NOMINAL_W} l={cw.CC_L}"
        for name, bad in _line_end_variants(self.text).items():
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(variant=name, w=w):
                    self.assertEqual(bad.count(token), 1)
                    staged = bad.replace(token, f"{cw.CC_LINE_PREFIX}w={w} l={cw.CC_L}", 1)
                    self.assertFalse(cw.has_xcc_geometry(staged, w))

    def test_a_line_ends_at_a_newline_and_nowhere_else(self):
        """Text that is one comment or one other card to ngspice is no XCc
        card and no continuation of one, whatever str.splitlines() makes of
        it. Each deck is substituted like the committed one."""
        line = _xcc_line(self.text)
        for before, after in (
                # one comment line: ngspice 47 keeps the staged width
                ("", "\n* note\r+ w=160e-6"), ("", "\n* note\f+ w=160e-6"),
                ("", "\n* note\v+ l=60e-6"),
                ("* note\f" + line.replace(cw.CC_NOMINAL_W, "160e-6") + "\n", ""),
                ("* note\r" + line.replace(cw.CC_NOMINAL_W, "160e-6") + "\n", ""),
                # the next card, with its own geometry behind the character
                ("", "\nRother a b 1k\fw=160e-6"), ("", "\nRother a b 1k\rl=60e-6")):
            text = self.text.replace(line, before + line + after, 1)
            self.assertNotEqual(text, self.text)
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(before=before, after=after, w=w):
                    want = text.replace(line, line.replace(cw.CC_NOMINAL_W, w, 1), 1)
                    self.assertEqual(cw.subst_cc_width(text, w), want)
                    self.assertTrue(cw.has_xcc_geometry(want, w))
                    self.assertEqual(cw.xcc_instance_count(want), 1)
                    self.assertEqual([x for _, x, _ in cw.xcc_widths(want)], [w])

    def test_comments_and_other_instance_names_do_not_change_geometry(self):
        line = _xcc_line(self.text)
        annotated = line + " $ w=160e-6\n+ dtemp=0 ; l=60e-6"
        text = self.text.replace(line, "* " + line + "\n" + annotated + "\nXCc2 other pins model")
        self.assertEqual(cw.subst_cc_width(text, OFF_NOMINAL), text.replace(
            annotated, annotated.replace("w=170e-6", "w=85e-6")))

    def test_geometry_text_in_comments_and_quoted_values_is_preserved(self):
        line = _xcc_line(self.text)
        for option in ("mm_ok='1';w=160e-6", 'mm_ok=1 tag="w=160e-6"',
                       "mm_ok=1 tag='w=160e-6'", 'mm_ok=1 tag="}w=160e-6"'):
            text = self.text.replace(line, line.replace("mm_ok=1", option), 1)
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(option=option, w=w):
                    expected = text.replace(cw.XCc_TOKEN, f"{cw.CC_LINE_PREFIX}w={w} l={cw.CC_L}", 1)
                    self.assertEqual(cw.subst_cc_width(text, w), expected)
                    self.assertTrue(cw.has_xcc_geometry(expected, w))

    def test_width_must_be_one_token(self):
        for w in ("", "85e-6 ", "85 e-6"):
            with self.subTest(w=w), self.assertRaises(cw.CcSubstitutionError):
                cw.subst_cc_width(self.text, w)

    def test_unrelated_backslash_lines_do_not_change_geometry(self):
        line = _xcc_line(self.text)
        for before, after in (
                ("* note \\\\\n\n", ""), ("$ note \\\\\n\n", ""),
                ("", "\n* note \\\\"), ("", "\n$ note \\\\"), ("", "\n; note \\\\\nw=160e-6"),
                ("", "\nRother a b 1k \\\\\ntemp=27")):
            with self.subTest(before=before, after=after):
                text = self.text.replace(line, before + line + after, 1)
                want = text.replace(line, line.replace(cw.CC_NOMINAL_W, OFF_NOMINAL), 1)
                self.assertEqual(cw.subst_cc_width(text, OFF_NOMINAL), want)

    def test_comment_only_joins_preserve_the_requested_width(self):
        line = _xcc_line(self.text)
        for block in (r"// first note \\" + "\n// second note",
                      r"# first note \\" + "\n// second note",
                      "; boundary\n" + r"// note \\" + "\nw=160e-6",
                      r"// first note \\" + "\n; second note w=160e-6"):
            text = self.text.replace(line, line + "\n" + block, 1)
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(block=block, w=w):
                    expected = text.replace(line, line.replace(cw.CC_NOMINAL_W, w), 1)
                    self.assertEqual(cw.subst_cc_width(text, w), expected)
                    self.assertTrue(cw.has_xcc_geometry(expected, w))


class InlineCommentBackslash(unittest.TestCase):
    """#487: a backslash inside an inline comment, with text after it on the
    same line, joins no line -- ngspice strips it with the comment. The card
    is substituted like the committed one, comment bytes included."""

    NOTES = {
        "semicolon": " ; routing A\\B note",
        "dollar": " $ routing A\\B note",
        "tab_dollar": "\t$ was l=60e-6 ; routing A\\B note",
        "embedded_dollar_before_comment": r" p$test=1 ; routing A\B note",
        "slashes": " // routing A\\B note",
        "plus_line": "\n+ dtemp=0 ; routing A\\B note",
        "assignment_in_comment": " ; was w=160e-6 \\ l=60e-6",
    }

    def setUp(self):
        self.text = _committed_text()
        self.line = _xcc_line(self.text)

    def _annotated(self, note):
        return self.text.replace(self.line, self.line + note, 1)

    def _want(self, annotated, w):
        """`annotated` with only the XCc w= token moved to `w`."""
        return annotated.replace(
            self.line, self.line.replace(f"w={cw.CC_NOMINAL_W}", f"w={w}", 1), 1)

    def test_cli_writes_the_annotated_card_with_only_the_width_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, note in self.NOTES.items():
                annotated = self._annotated(note)
                src = os.path.join(tmp, f"{name}.spice")
                with open(src, "w", encoding="utf-8", newline="") as fh:
                    fh.write(annotated)
                for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                    with self.subTest(note=name, w=w):
                        out = os.path.join(tmp, f"{name}-{w}.spice")
                        result = subprocess.run([sys.executable, CLI, "subst", src, out, "--w", w],
                                                capture_output=True, text=True, check=False)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        with open(out, "rb") as fh:
                            got = fh.read()
                        self.assertEqual(got, self._want(annotated, w).encode("utf-8"))
                        # at 1x every byte is the input's
                        self.assertEqual(got == annotated.encode("utf-8"), w == cw.CC_NOMINAL_W)

    def test_e3_and_e4_adapters_accept_the_annotated_card(self):
        annotated = self._annotated(self.NOTES["semicolon"])
        for label in ccprobe.CC_LABELS:
            with self.subTest(caller="ccprobe", label=label):
                self.assertEqual(ccprobe.subst_cc_width(annotated, label),
                                 self._want(annotated, ccprobe.CC_WIDTHS[label]))
        for w in e4_divider_cc.CC_LEVELS.values():
            with self.subTest(caller="e4_divider_cc", w=w):
                out = e4_divider_cc.subst_cc(annotated, w)
                self.assertEqual(out, self._want(annotated, w))
                # E4 reads the staged card back before it patches a deck
                self.assertTrue(cw.has_xcc_geometry(out, w))


class QuotedValueBeforeComment(unittest.TestCase):
    """A comment delimiter after a closed quoted value starts a comment, as it
    does in ngspice, so a width, a length or a backslash mentioned in that
    comment changes nothing. The card is substituted like the committed one."""

    # name -> (committed text to replace on the XCc line, its replacement,
    #          text appended to the line)
    CARDS = {
        "card": ("mmin=1", "mmin='1'", " ; previous w=160e-6"),
        "plus_line": (" mm_ok=1", "", "\n+ mm_ok='1' ; previous l=60e-6"),
        "backslash_note": ("mmin=1", "mmin='1'", " ; routing A\\B note"),
        "plus_line_backslash_note": (" mm_ok=1", "", "\n+ mm_ok='1' ; routing A\\B note"),
        "double_quote_then_dollar": (
            "mm_ok=1", 'mm_ok=1 tag="a b"', " $ previous w=160e-6 A\\B"),
        "slashes_at_the_closing_quote": ("mm_ok=1", "mm_ok='1'", "// previous l=60e-6"),
        "delimiter_inside_then_comment": (
            "mm_ok=1", 'mm_ok=1 tag="a; b"', " ; previous w=160e-6"),
    }

    def setUp(self):
        self.text = _committed_text()
        self.line = _xcc_line(self.text)

    def _deck(self, name, w):
        """The committed deck with the named card in place of the XCc line,
        its w= token at `w`."""
        old, new, note = self.CARDS[name]
        self.assertIn(old, self.line)
        card = self.line.replace(old, new, 1) + note
        return self.text.replace(
            self.line, card.replace(f"w={cw.CC_NOMINAL_W}", f"w={w}", 1), 1)

    def test_cli_writes_the_quoted_card_with_only_the_width_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in self.CARDS:
                annotated = self._deck(name, cw.CC_NOMINAL_W)
                src = os.path.join(tmp, f"{name}.spice")
                with open(src, "w", encoding="utf-8", newline="") as fh:
                    fh.write(annotated)
                for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                    with self.subTest(card=name, w=w):
                        out = os.path.join(tmp, f"{name}-{w}.spice")
                        result = subprocess.run([sys.executable, CLI, "subst", src, out, "--w", w],
                                                capture_output=True, text=True, check=False)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        with open(out, "rb") as fh:
                            got = fh.read()
                        self.assertEqual(got, self._deck(name, w).encode("utf-8"))
                        # at 1x every byte is the input's
                        self.assertEqual(got == annotated.encode("utf-8"), w == cw.CC_NOMINAL_W)

    def test_staged_quoted_card_reads_back_at_the_requested_width(self):
        """E4 reads the staged card back before it patches a deck."""
        for name in self.CARDS:
            for w in (cw.CC_NOMINAL_W, OFF_NOMINAL):
                with self.subTest(card=name, w=w):
                    out = cw.subst_cc_width(self._deck(name, cw.CC_NOMINAL_W), w)
                    self.assertEqual(out, self._deck(name, w))
                    self.assertTrue(cw.has_xcc_geometry(out, w))


class CommentBoundary(unittest.TestCase):
    """The text of one physical line the guard keeps under its checks is the
    text ngspice keeps: inp_stripcomments_line's scan in the default mode."""

    def test_active_text_ends_where_ngspice_starts_the_comment(self):
        for line, active in (
                ("XCc a b c m=1 ; note", "XCc a b c m=1 "),
                ("XCc a b c m=1 $ note", "XCc a b c m=1 "),
                ("XCc a b c m=1,$ note", "XCc a b c m=1,"),
                ("XCc a b c m=1\t$ note", "XCc a b c m=1\t"),
                ("XCc a b c m=1 // note", "XCc a b c m=1 "),
                ("XCc a b c p$t=1 ; note", "XCc a b c p$t=1 "),
                ("XCc a b c p$t=1", "XCc a b c p$t=1"),
                # a closed quoted value, then each delimiter
                ("XCc a b c m='1' ; note", "XCc a b c m='1' "),
                ('XCc a b c m="1" $ note', 'XCc a b c m="1" '),
                ("XCc a b c m='1'// note", "XCc a b c m='1'"),
                # a delimiter inside a quoted value starts no comment
                ('XCc a b c t="a; b" x=1', 'XCc a b c t="a; b" x=1'),
                ("XCc a b c t='a $ b // c' x=1 ; note", "XCc a b c t='a $ b // c' x=1 "),
                # the other kind of quote does not close the value
                ("XCc a b c t=\"it's ; \" x=1", "XCc a b c t=\"it's ; \" x=1"),
                # nor does a quote that a backslash precedes
                ('XCc a b c t="a\\" ; b" x=1', 'XCc a b c t="a\\" ; b" x=1'),
                # an unclosed value runs to the end of the line
                ('XCc a b c t="a ; note', 'XCc a b c t="a ; note'),
                # ';' and '$' directly after a closing quote start no comment
                ("XCc a b c m='1'; x=1", "XCc a b c m='1'; x=1"),
                ("XCc a b c m='1'$ x=1", "XCc a b c m='1'$ x=1"),
                ("XCc a b c m='1';; note", "XCc a b c m='1';"),
                ("+ m='1' ; note", "+ m='1' "),
                ("+; note", "+"),
        ):
            with self.subTest(line=line):
                self.assertEqual(cw._active(line), active)


class Cli(unittest.TestCase):
    def _cli(self, *args):
        return subprocess.run([sys.executable, CLI, *args],
                              capture_output=True, text=True, check=False)

    def test_negative_controls_exit_4_and_write_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, bad in _variants(_committed_text()).items():
                src = os.path.join(tmp, f"{name}.spice")
                with open(src, "w", encoding="utf-8", newline="") as fh:
                    fh.write(bad)
                for label, e4_label in (("1x", "1x"), ("0.5x", "0.65x")):
                    w = ccprobe.cc_w(label)
                    e4_w = e4_divider_cc.CC_LEVELS[e4_label]
                    out = os.path.join(tmp, f"{name}-{label}.out")
                    commands = (
                        ([CLI, "subst", src, out, "--w", w], "cc_width: subst: FATAL -- Cc width ->"),
                        ([ccprobe.__file__, "subst", src, out, label], "ccprobe: subst: FATAL --"),
                        ([e4_divider_cc.__file__, "design-copy", src, out, "--w", e4_w,
                          "--l", e4_divider_cc.RDIV_NOMINAL_L], "e4_divider_cc: OVERRIDE REFUSED:"),
                    )
                    for command, message in commands:
                        with self.subTest(variant=name, w=w, cli=command[0]):
                            result = subprocess.run([sys.executable, *command], capture_output=True,
                                                    text=True, check=False)
                            self.assertEqual(result.returncode, 4, result.stderr)
                            self.assertIn(message, result.stderr)
                            self.assertFalse(os.path.exists(out))

    def test_annotated_cards_without_a_duplicate_keep_the_requested_width(self):
        """The negative controls' annotations with no live duplicate -- alone,
        or with the geometry text behind a real comment -- change only the w=
        token, through every entry point."""
        text = _committed_text()
        line = _xcc_line(text)
        options = dict.fromkeys([option for option, _ in LIVE_AFTER_COMMENT_CHARACTER.values()]
                                + list(COMMENTED_AFTER_QUOTED_TEXT)
                                + list(_quoted_annotations("").values())
                                + ['tag="see {1}w=160e-6 here"', 'tag="mm_ok={1}w=160e-6 here"'])
        with tempfile.TemporaryDirectory() as tmp:
            for n, option in enumerate(options):
                card = text.replace(line, line.replace("mm_ok=1", option), 1)
                self.assertNotEqual(card, text)
                src = os.path.join(tmp, f"{n}.spice")
                with open(src, "w", encoding="utf-8", newline="") as fh:
                    fh.write(card)
                for label, e4_label in (("1x", "1x"), ("0.5x", "0.65x")):
                    w = ccprobe.cc_w(label)
                    e4_w = e4_divider_cc.CC_LEVELS[e4_label]
                    commands = (
                        ([CLI, "subst", src], ["--w", w], w),
                        ([ccprobe.__file__, "subst", src], [label], w),
                        ([e4_divider_cc.__file__, "design-copy", src],
                         ["--w", e4_w, "--l", e4_divider_cc.RDIV_NOMINAL_L], e4_w),
                    )
                    for k, (command, point, want_w) in enumerate(commands):
                        with self.subTest(option=option, w=want_w, cli=command[0]):
                            out = os.path.join(tmp, f"{n}-{label}-{k}.out")
                            result = subprocess.run([sys.executable, *command, out, *point],
                                                    capture_output=True, text=True, check=False)
                            self.assertEqual(result.returncode, 0, result.stderr)
                            want = card.replace(
                                cw.XCc_TOKEN, f"{cw.CC_LINE_PREFIX}w={want_w} l={cw.CC_L}", 1)
                            with open(out, "rb") as fh:
                                self.assertEqual(fh.read(), want.encode("utf-8"))
                            self.assertTrue(cw.has_xcc_geometry(want, want_w))

    def test_1x_copy_is_the_committed_bytes_and_the_source_is_untouched(self):
        with open(COMMITTED, "rb") as fh:
            before = fh.read()
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "onex.spice")
            result = self._cli("subst", COMMITTED, out, "--w", cw.CC_NOMINAL_W)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(out, "rb") as fh:
                self.assertEqual(fh.read(), before)
        with open(COMMITTED, "rb") as fh:
            self.assertEqual(fh.read(), before)

    def test_lf_and_crlf_decks_pass_every_entry_point_with_only_the_width_changed(self):
        """The positive baseline of #495: the committed LF deck and a CRLF copy
        without a final newline, through the shared CLI, E3 and E4 at both
        test widths. Only the w= token moves, and at 1x no byte does. A
        doubled carriage return before the newline is a line ending too."""
        lf = _committed_text()
        line = _xcc_line(lf)
        decks = {"lf": lf, "crlf": lf.replace("\n", "\r\n").rstrip("\r\n"),
                 "crcrlf": lf.replace("\n", "\r\r\n")}
        with tempfile.TemporaryDirectory() as tmp:
            for kind, text in decks.items():
                src = os.path.join(tmp, f"{kind}.spice")
                with open(src, "wb") as fh:
                    fh.write(text.encode("utf-8"))
                for label, e4_label in (("1x", "1x"), ("0.5x", "0.65x")):
                    w, e4_w = ccprobe.cc_w(label), e4_divider_cc.CC_LEVELS[e4_label]
                    out = os.path.join(tmp, f"{kind}-{label}.out")
                    for command, width in (
                            ([CLI, "subst", src, out, "--w", w], w),
                            ([ccprobe.__file__, "subst", src, out, label], w),
                            ([e4_divider_cc.__file__, "design-copy", src, out, "--w", e4_w,
                              "--l", e4_divider_cc.RDIV_NOMINAL_L], e4_w)):
                        with self.subTest(deck=kind, w=width, cli=command[0]):
                            if os.path.exists(out):
                                os.remove(out)
                            result = subprocess.run([sys.executable, *command], capture_output=True,
                                                    text=True, check=False)
                            self.assertEqual(result.returncode, 0, result.stderr)
                            want = text.replace(line, line.replace(
                                f"w={cw.CC_NOMINAL_W}", f"w={width}", 1), 1)
                            with open(out, "rb") as fh:
                                got = fh.read()
                            self.assertEqual(got, want.encode("utf-8"))
                            self.assertEqual(got == text.encode("utf-8"), width == cw.CC_NOMINAL_W)
                            self.assertTrue(cw.has_xcc_geometry(got.decode("utf-8"), width))

    def test_every_other_byte_survives_including_line_endings(self):
        """CRLF line endings and a missing final newline round-trip: only the
        w= token moves."""
        line = _xcc_line(_committed_text())
        crlf = _committed_text().replace("\n", "\r\n").rstrip("\r\n").encode("utf-8")
        want = crlf.replace(line.encode("utf-8"), line.replace(
            f"w={cw.CC_NOMINAL_W}", f"w={OFF_NOMINAL}", 1).encode("utf-8"), 1)
        self.assertNotEqual(crlf, want)
        with tempfile.TemporaryDirectory() as tmp:
            src, out = os.path.join(tmp, "src.spice"), os.path.join(tmp, "out.spice")
            with open(src, "wb") as fh:
                fh.write(crlf)
            result = self._cli("subst", src, out, "--w", OFF_NOMINAL)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(out, "rb") as fh:
                self.assertEqual(fh.read(), want)


if __name__ == "__main__":
    unittest.main()
