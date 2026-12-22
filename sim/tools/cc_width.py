#!/usr/bin/env python3
"""The one XCc width-substitution guard the SG13CMOS5L drivers share (issue #482).

Cc, the Miller capacitor, is `XCc OUT MZ cap_cmomi w=<w> l=30e-6 ...` in
design/sg13cmos5l/netlist/ldo_core_cmos5l.spice, and its width is the knob
every Cc experiment turns (cap_cmomi has no corner or mismatch model, so a
value sweep is the only real one): run_sweep.sh's Cc sensitivity sweep and
Cc value-tolerance window, ccprobe.py (E3) and e4_divider_cc.py (E4) each
substitute a literal width into a COPY of the committed netlist, which is
never written.

Until #482 that substitution was spelled three times -- a sed plus a diff
check in run_sweep.sh's subst_cc_width, a prefix replace in ccprobe.py and a
line regex in e4_divider_cc.py. They agreed on the committed netlist but not
on their guards: the shell path accepted a drifted nominal width at 1x and a
duplicated XCc line, which both Python paths refuse. This module is the
strict one that all three call; each keeps a thin adapter for its own label
table, exception type, message prefix and exit code.

The contract, pinned to the committed design:
  * the deck carries EXACTLY ONE `XCc OUT MZ cap_cmomi w=... l=30e-6 ...` line
    at any width -- zero (line missing, node or model renamed, l drifted) or
    more than one (duplicate) refuses;
  * that line's width is the committed CC_NOMINAL_W, checked unconditionally
    so a drifted baseline cannot pass as a no-op at 1x;
  * only the w= token is rewritten: l=30e-6, the MoM-cap options and every
    other byte are preserved, and at the nominal width the text is returned
    unchanged.

Python API:
    import cc_width
    cc_width.subst_cc_width(text, w)   # the substituted text, or CcSubstitutionError
    cc_width.xcc_widths(text)          # [(head, w, tail)] of every XCc line at l=CC_L

Shell API (run_sweep.sh's subst_cc_width):
    python3 sim/tools/cc_width.py subst IN OUT --w 85e-6
                                        # exit 0: OUT written; exit 4: the substitution
                                        # did not reach the deck and nothing is written
"""
import argparse
import re
import sys

# ---- the contract, pinned to design/sg13cmos5l/netlist/ldo_core_cmos5l.spice
# Cc at the committed compensation (DR-0005: w=170um l=30um cap_cmomi; #20 drew
# 30e-6, #25 raised w to 100e-6, #35 to 170e-6). Moving it means changing it
# here, in the design and in run_sweep.sh's CC_NOMINAL_W together -- ccprobe.py
# check-contract cross-checks the three.
CC_NOMINAL_W = "170e-6"
CC_L = "30e-6"
CC_LINE_PREFIX = "XCc OUT MZ cap_cmomi "
# The committed line's prefix, spelled once: what the design must draw.
XCc_TOKEN = f"{CC_LINE_PREFIX}w={CC_NOMINAL_W} l={CC_L}"
# Every XCc line at the committed l, whatever its width. The committed line
# carries the MoM-cap options after l=30e-6 (`... mmin=1 mmax=4 feed=double
# subblock=0 m=1 mm_ok=1`); only the w= token is rewritten.
CC_LINE_RE = re.compile(
    r"^(" + re.escape(CC_LINE_PREFIX) + r")w=(\S+)( l=" + re.escape(CC_L) + r"\b.*)$",
    re.MULTILINE)


class CcSubstitutionError(RuntimeError):
    """An XCc width substitution was refused: the deck does not carry exactly
    one XCc line at the committed width, or the requested width is not one
    token -- an override applied to it would not reach the deck."""


def xcc_widths(text):
    """(head, w, tail) for every `XCc OUT MZ cap_cmomi w=<w> l=<CC_L>...` line."""
    return CC_LINE_RE.findall(text)


def subst_cc_width(text, w):
    """Rewrite the w= token of the committed XCc instantiation to `w`, leaving
    the rest of the line (l=30e-6 and the MoM-cap options) and every other
    byte untouched.

    Fails unless exactly one XCc line is found and its width is the committed
    one -- at `w == CC_NOMINAL_W` as well, where the text comes back
    unchanged -- so a missing, duplicated or drifted line raises
    CcSubstitutionError instead of substituting nothing."""
    if not w or w.split() != [w]:
        raise CcSubstitutionError(f"Cc width -> {w!r}: the width must be one non-empty token")
    found = xcc_widths(text)
    if len(found) != 1:
        raise CcSubstitutionError(
            f"Cc width -> {w}: expected exactly one {CC_LINE_PREFIX.strip()} line at "
            f"l={CC_L}, found {len(found)}")
    head, found_w, tail = found[0]
    if found_w != CC_NOMINAL_W:
        raise CcSubstitutionError(
            f"Cc width -> {w}: the XCc line's w= is {found_w}, not the committed {CC_NOMINAL_W}")
    return CC_LINE_RE.sub(lambda _m: f"{head}w={w}{tail}", text)


def cmd_subst(a):
    """Write the Cc-substituted copy of netlist IN to OUT (exit 4 = the
    substitution did not reach the deck -- the FATAL, not a no-op)."""
    try:
        with open(a.infile, encoding="utf-8", newline="") as fh:
            out = subst_cc_width(fh.read(), a.w)
    except CcSubstitutionError as exc:
        print(f"cc_width: subst: FATAL -- {exc}", file=sys.stderr)
        return 4
    with open(a.outfile, "w", encoding="utf-8", newline="") as fh:
        fh.write(out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("subst", help="write the Cc-substituted copy of netlist IN to OUT")
    s.add_argument("infile")
    s.add_argument("outfile")
    s.add_argument("--w", required=True)
    a = ap.parse_args(argv)
    return cmd_subst(a)


if __name__ == "__main__":
    sys.exit(main())
