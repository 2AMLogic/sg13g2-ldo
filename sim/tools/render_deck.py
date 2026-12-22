#!/usr/bin/env python3
"""The single @@TOKEN@@ testbench-template renderer (issue #236).

Every ngspice testbench template under sim/ declares its parameters as
@@TOKEN@@ placeholders. Until #236 each driver carried its own copy of the
substitution chain -- eight of them across five files, two in
ldo-cmos5l-pvt-sweep/run_sweep.sh alone (the --check-env preflight and
gen_netlist rendered the same three templates through two different token
lists) -- and only startup_campaign.py checked for unsubstituted
placeholders, so the other seven could emit a deck containing a literal
@@TOKEN@@. This module is the one renderer every site calls, and it ALWAYS
fails loudly on any placeholder left in the rendered text (the
startup_campaign.py rule, made universal).

Substitution is a plain str.replace per @@KEY@@. The old shell sites used
`sed -e "s|@@KEY@@|value|g"` chains, which mangle values containing `|`,
`&` or backslashes; str.replace does not (a deliberate behavioural change,
asserted in test_render_deck.py). For every value the shipped scripts
substitute today the output is byte-identical to the old sed chains --
test_render_deck.py proves that against sed itself for every real
template, so a deck cannot move when a site converts.

Python API:
    import render_deck
    text = render_deck.render(template_text, {"MOS_SECTION": "mos_tt", ...})
    render_deck.render_file(template_path, out_path, mapping)
    cout_bottom, esr_line = render_deck.esr_netlist_parts("500e-3", zero_comment)

Shell API (the .sh call sites):
    python3 sim/tools/render_deck.py TEMPLATE OUT KEY=VALUE... \
        [--esr-ohm=OHM --esr-zero-comment=TEXT]

esr_netlist_parts is the one Cout-ESR wiring rule the SG13CMOS5L deck
generators share (issue #484): the PVT sweep (through the --esr-* options,
inside the renderer invocation each deck already needs), the two-injection
loop-gain driver's `op` command and the startup planner all call it. Until
#484 the same decision lived three times -- in a Bash function run_sweep.sh
spawned per deck, in loopgain2.py and in startup_campaign.py.
"""
import argparse
import re
import sys

# The placeholder shape every template uses. The leftover guard keys on the
# bare "@@" marker (any stray @@ fails, even one this regex would not
# classify); the regex only formats the diagnostics.
_PLACEHOLDER = re.compile(r"@@([A-Za-z0-9_]+)@@")


class RenderError(Exception):
    """A template could not be rendered: leftover @@...@@ or bad input."""


def render(text, mapping):
    """Substitute every @@KEY@@ in text from mapping (in mapping order).

    Raises RenderError if any @@ marker survives substitution, naming the
    leftover tokens: a deck with a literal placeholder must never reach a
    simulator (or a record) silently.
    """
    if not isinstance(text, str) or not isinstance(mapping, dict):
        raise RenderError("render() takes (str, dict)")
    for key, value in mapping.items():
        if not re.fullmatch(r"[A-Za-z0-9_]+", key):
            raise RenderError(f"placeholder key {key!r} is not [A-Za-z0-9_]+")
        text = text.replace(f"@@{key}@@", str(value))
    if "@@" in text:
        leftovers = sorted(set(_PLACEHOLDER.findall(text)))
        what = f"unsubstituted placeholder(s) {leftovers}" if leftovers else "a stray @@ marker"
        raise RenderError(f"{what} left in rendered text; supply every token the template declares")
    return text


def render_file(template, out, mapping):
    """Render the template file to out with mapping (both paths, not contents)."""
    with open(template, encoding="utf-8") as f:
        text = f.read()
    rendered = render(text, mapping)
    with open(out, "w", encoding="utf-8") as f:
        f.write(rendered)
    return rendered


def esr_netlist_parts(esr_ohm, zero_comment):
    """The Cout-ESR wiring rule (issue #484) -> (cout_bottom, esr_line), the
    @@COUT_BOTTOM@@ / @@ESR_LINE@@ values for a series ESR given in ngspice
    number syntax, AFTER the caller's own conversion and validation
    (dynamic_doe.netlist_values, loopgain2.op_from_args, startup_campaign's
    mohm -> ohm).

    ESR of exactly "0" wires Cout straight to ground and emits the caller's
    own ``zero_comment`` instead of a zero-valued resistor, which ngspice
    versions treat differently; any other value puts Cout on the private
    COUT_ESR node and adds ``Resr COUT_ESR 0 <esr>`` from it to ground. The
    comment text stays the caller's (the PVT sweep and the loop-gain
    driver's override share one, startup has its own; the loop-gain
    campaign's no-argument default is a fixed literal that never gets
    here); the wiring decision is this function's alone.
    """
    if esr_ohm == "0":
        return "0", zero_comment
    return "COUT_ESR", f"Resr COUT_ESR 0 {esr_ohm}"


def _parse_kv(pairs):
    mapping = {}
    for pair in pairs:
        if "=" not in pair:
            raise RenderError(f"argument {pair!r} is not KEY=VALUE")
        key, value = pair.split("=", 1)
        if not key:
            raise RenderError(f"argument {pair!r} has an empty key")
        mapping[key] = value
    return mapping


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Render a @@TOKEN@@ testbench template; fails on any placeholder left over.")
    ap.add_argument("template", help="template path")
    ap.add_argument("out", help="rendered output path")
    ap.add_argument("pairs", nargs="+", metavar="KEY=VALUE",
                    help="one per template token (unused tokens are harmless; missing ones are fatal)")
    ap.add_argument("--esr-ohm", metavar="OHM",
                    help="series ESR in ngspice number syntax: derive @@COUT_BOTTOM@@ and "
                         "@@ESR_LINE@@ from it (esr_netlist_parts) instead of passing them as "
                         "KEY=VALUE; needs --esr-zero-comment")
    ap.add_argument("--esr-zero-comment", metavar="TEXT",
                    help="the @@ESR_LINE@@ emitted when --esr-ohm is exactly 0")
    # parse_known_args, not parse_args: argparse cannot split one nargs="+"
    # group around options placed mid-list, so the KEY=VALUE pairs on either
    # side of --esr-* are collected here and _parse_kv still validates them.
    a, rest = ap.parse_known_args(argv)
    try:
        mapping = _parse_kv(a.pairs + rest)
        esr = None if a.esr_ohm in (None, "") else a.esr_ohm
        if (esr is None) != (a.esr_zero_comment is None):
            raise RenderError("--esr-ohm and --esr-zero-comment come together")
        if esr is not None:
            clash = sorted(set(mapping) & {"COUT_BOTTOM", "ESR_LINE"})
            if clash:
                raise RenderError(f"{clash} are derived from --esr-ohm; do not also pass them as KEY=VALUE")
            mapping["COUT_BOTTOM"], mapping["ESR_LINE"] = esr_netlist_parts(esr, a.esr_zero_comment)
        render_file(a.template, a.out, mapping)
    except (RenderError, OSError) as exc:
        print(f"render_deck: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
