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
  * the deck carries exactly one active instance named XCc, with the
    committed nodes, model and literal length, no second w= or l=, and no
    backslash continuation (a backslash inside an inline comment, with text
    after it on the line, is not one). An inline comment is what ngspice
    strips from the line: a delimiter inside a quoted value starts none;
  * a line is what ngspice reads as one. It ends at a newline and nowhere
    else, so text behind a form feed or a vertical tab is still on the card,
    and a carriage return is dropped wherever it sits. On the XCc card one
    may only end the line (#495);
  * that line's width is the committed CC_NOMINAL_W, checked unconditionally
    so a drifted baseline cannot pass as a no-op at 1x;
  * only the w= token is rewritten: l=30e-6, the MoM-cap options and every
    other byte are preserved, and at the nominal width the text is returned
    unchanged.

Python API:
    import cc_width
    cc_width.subst_cc_width(text, w)   # the substituted text, or CcSubstitutionError
    cc_width.has_xcc_geometry(text, w) # the staged text has one XCc at w and CC_L
    cc_width.xcc_widths(text)          # [(head, w, tail)] of every XCc line at l=CC_L

Shell API (run_sweep.sh's subst_cc_width):
    python3 sim/tools/cc_width.py subst IN OUT --w 85e-6
                                        # exit 0: OUT written; exit 4: the substitution
                                        # did not reach the deck and nothing is written
"""
import argparse
import re
import sys
from itertools import cycle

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
# A form feed or a vertical tab before the name counts as well. ngspice turns
# a line that starts with a form feed into a comment, and ngspice 47 stopped
# with an error on one that starts with a vertical tab. The guard relies on
# neither.
CC_INSTANCE_RE = re.compile(r"^[ \t\f\v]*XCc(?=\s|$)", re.IGNORECASE)
CC_LINE_RE = re.compile(
    r"([ \t]*" + re.escape(CC_LINE_PREFIX) + r")w=(\S+)( l=" + re.escape(CC_L) + r"(?=\s|$).*)")


# Assignment, excluding comparison operators, followed by any blanks before its value.
_OPTION_VALUE = re.compile(r"(?<![=!<>])=(?!=)\s*")
_GEOMETRY_ASSIGNMENT = re.compile(r"[wl]\s*=", re.IGNORECASE)


class CcSubstitutionError(RuntimeError):
    """An XCc width substitution was refused: the deck does not carry exactly
    one XCc line at the committed width, or the requested width is not one
    token -- an override applied to it would not reach the deck."""


def _physical_lines(text):
    """The deck's lines as the file has them, without their newlines.

    A line ends where ngspice's readline ends one (src/frontend/inpcom.c, the
    same in ngspice 46 and 47): at a newline and nowhere else.
    str.splitlines() also ends a line at a form feed, a vertical tab, a lone
    carriage return and U+001C to U+001E, U+0085, U+2028 and U+2029, all of
    which ngspice leaves on the card (#495). Joining the result with newlines
    gives the text back byte for byte."""
    return text.split("\n")


def _as_read(line):
    """One physical line as ngspice reads it: readline drops every carriage
    return, wherever it sits, so the text on either side of one is joined."""
    return line.replace("\r", "")


def _carriage_return_inside(line):
    """Whether a physical line carries a carriage return anywhere but at its
    end, where it is part of the line ending."""
    return "\r" in line.rstrip("\r")


def xcc_widths(text):
    """(head, w, tail) for every `XCc OUT MZ cap_cmomi w=<w> l=<CC_L>...` line."""
    return [match.groups() for line in _physical_lines(text)
            if (match := CC_LINE_RE.fullmatch(_as_read(line)))]


def xcc_instance_count(text):
    """How many lines instantiate something named XCc, whatever follows the
    name -- so an instance CC_LINE_RE does not match is still counted."""
    return sum(1 for line in _physical_lines(text) if CC_INSTANCE_RE.match(_as_read(line)))


def _comment_start(line):
    """Where the inline comment of one physical line starts, or len(line).

    A port of the scan in ngspice's inp_stripcomments_line
    (src/frontend/inpcom.c, the same in ngspice 46 and 47) for a device card
    in the default mode: outside .control and the PSPICE compatibility modes.
    The guard reads the card as ngspice does, so nothing the simulator keeps
    is taken for a comment."""
    i, end = 0, len(line)
    while i < end:
        c = line[i]
        i += 1
        if c in "\"'":
            # A quoted value is skipped whole, so a delimiter inside it starts
            # no comment. It closes at the next quote of its own kind that no
            # backslash precedes, and runs to the end of the line without one.
            while i < end and (line[i] != c or line[i - 1] == "\\"):
                i += 1
            i += 1
            continue
        # ';' is looked for one character ahead, so the scan never tests the
        # one that directly follows a closing quote: ngspice keeps that ';'
        # and the text after it.
        if i < end and line[i] == ";":
            return i
        if c == "$":
            # '$' counts after a space, tab or comma. In an option name such
            # as p$test it leaves the rest of the card active.
            if i >= 2 and line[i - 2] in " \t,":
                return i - 1
        elif c == "/" and i < end and line[i] == "/":
            return i - 1
    return end


def _active(line):
    """The text of one physical line that ngspice keeps: all of it up to the
    inline comment. Quoted values stay in it, under the geometry and
    backslash checks."""
    return line[:_comment_start(line)]


def _backslash_joins(line):
    """Whether a backslash on this physical line of the card can change what
    ngspice reads. It looks for its `\\\\` join at the end of the line before
    it strips inline comments, so a backslash that ends the line is refused
    even inside a comment; one with text after it is refused in the active
    text and is otherwise discarded with the comment (#487)."""
    line = line.rstrip()
    return line.endswith("\\") or "\\" in _active(line)


def _joined_from_previous(lines, index):
    """ngspice keeps a pending double-backslash join across blank lines."""
    for i in range(index - 1, -1, -1):
        previous = lines[i].strip()
        if not previous:
            continue
        if i == index - 1 and previous.endswith("\\"):
            return True  # Retain the guard's stricter immediate-line check.
        if not previous.endswith("\\\\"):
            return False
        # A '*' or '$' comment can carry a pending join, but cannot start one.
        if not previous.startswith(("*", "$")):
            return True
    return False


def _repeats_geometry(options):
    # Keep the guard's explicit separators and its check after a closing
    # quote or brace. A literal tag="}w=..." has no such boundary.
    separated = re.sub(r"""'[^']*'|"[^"]*"|}""", r"\g<0> ", options)
    if re.search(r"(?:^|[\s,])[wl]\s*=", separated, re.IGNORECASE):
        return True

    # ngspice's inp_change_quotes turns single quotes into alternating braces.
    # inp_get_params consumes an ordinary value up to whitespace, even if it
    # starts with a double quote. Thus the next word in a quoted annotation
    # can itself assign an expression, with another parameter at its end.
    braces = cycle("{}")
    options = re.sub("'", lambda _: next(braces), options)
    cursor = 0
    while assignment := _OPTION_VALUE.search(options, cursor):
        cursor = assignment.end()
        if not options.startswith("{", cursor):
            while cursor < len(options) and not options[cursor].isspace():
                cursor += 1
            continue
        depth = 1
        cursor += 1
        while cursor < len(options) and depth:
            char = options[cursor]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            cursor += 1
        if _GEOMETRY_ASSIGNMENT.match(options, cursor):
            return True
    return False


def _check_card_options(raw, lines, index, options, w):
    """Check carriage returns, backslash joins and repeated geometry on the
    same logical XCc card. `raw` holds the deck's physical lines and `lines`
    the same lines as ngspice reads them."""
    backslash_error = f"Cc width -> {w}: the XCc line uses a backslash continuation"
    # ngspice drops a carriage return, so the text on either side of one is
    # joined: it reads `mm_ok='1'<CR>w=160e-6` as a second width that no blank
    # or comma announces. A carriage return inside the card is refused.
    cr_error = f"Cc width -> {w}: the XCc line carries a carriage return inside the card"
    if _carriage_return_inside(raw[index]):
        raise CcSubstitutionError(cr_error)
    if _joined_from_previous(lines, index) or _backslash_joins(lines[index]):
        raise CcSubstitutionError(backslash_error)

    parts = [options]
    pending_join = False
    for i in range(index + 1, len(lines)):
        line = lines[i].strip()
        if not line:
            continue
        if pending_join:
            # ngspice prepends '+' before stripping comments. Only '//' and
            # ';' still start comments immediately after that generated '+'.
            if not line.startswith(("//", ";")):
                raise CcSubstitutionError(backslash_error)
        elif line.startswith(("*", "$")):
            continue
        elif line.startswith("+"):
            if _carriage_return_inside(raw[i]):
                raise CcSubstitutionError(cr_error)
            if _backslash_joins(line):
                raise CcSubstitutionError(backslash_error)
            parts.append(_active(line)[1:])
        elif not line.startswith(("//", "#")) and line != r"\\":
            # A standalone ';' starts a separate card for continuation purposes.
            break
        pending_join = line.endswith("\\\\")

    if _repeats_geometry(" ".join(parts)):
        raise CcSubstitutionError(f"Cc width -> {w}: the XCc line repeats a w= or l= assignment")


def _checked_xcc_card(raw, w):
    """Locate the sole XCc instance among the deck's physical lines and verify
    its literal length and unique geometry.

    Returns the card's index and its match. The match is on the line as
    ngspice reads it. Its offsets hold on the physical line as well, because
    the checks allow a carriage return only at the end of the card's line."""
    lines = [_as_read(line) for line in raw]
    instances = [i for i, line in enumerate(lines) if CC_INSTANCE_RE.match(line)]
    expected = f"Cc width -> {w}: expected exactly one {CC_LINE_PREFIX.strip()} line at l={CC_L}"
    if len(instances) != 1:
        raise CcSubstitutionError(f"{expected}, found {len(instances)}")
    index = instances[0]
    card = lines[index]
    match = CC_LINE_RE.fullmatch(card)
    if match is None:
        raise CcSubstitutionError(f"{expected}, found 0")
    # The comment is found on the whole line, as ngspice finds it, and the
    # tokens CC_LINE_RE already matched are then dropped from the front.
    options = _active(card)[match.start(3) + len(f" l={CC_L}"):]
    _check_card_options(raw, lines, index, options, w)
    return index, match


def has_xcc_geometry(text, w):
    """Read back the whole staged card and check its width against the requested point."""
    try:
        _, match = _checked_xcc_card(_physical_lines(text), w)
    except CcSubstitutionError:
        return False
    return match.group(2) == w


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
    lines = _physical_lines(text)
    index, match = _checked_xcc_card(lines, w)
    found_w = match.group(2)
    if found_w != CC_NOMINAL_W:
        raise CcSubstitutionError(
            f"Cc width -> {w}: the XCc line's w= is {found_w}, not the committed {CC_NOMINAL_W}")
    start, end = match.span(2)
    lines[index] = lines[index][:start] + w + lines[index][end:]
    return "\n".join(lines)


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
