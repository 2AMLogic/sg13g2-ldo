#!/usr/bin/env python3
"""The Cout-ESR wiring rule, and the ESR-aware entry to the renderer (#484).

esr_netlist_parts is the one rule the SG13CMOS5L deck generators share: the
PVT sweep (through the CLI below), the two-injection loop-gain driver's `op`
command and the startup planner all call it. Until #484 the same decision
lived three times -- in a Bash function run_sweep.sh spawned per deck, in
loopgain2.py and in startup_campaign.py.

It sits here and not in render_deck.py because committed row-envelope records
pin that file byte for byte (their provenance.json `input_sha256`): editing
the renderer makes every one of those citations stale.

Python API:
    import esr_deck
    cout_bottom, esr_line = esr_deck.esr_netlist_parts("500e-3", zero_comment)

Shell API (run_sweep.sh's gen_netlist):
    python3 sim/tools/esr_deck.py TEMPLATE OUT KEY=VALUE... \\
        --esr-ohm=OHM --esr-zero-comment=TEXT
This derives @@COUT_BOTTOM@@ / @@ESR_LINE@@ and hands everything else to
render_deck.main() in the same process, so a deck costs one Python as before.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_deck  # noqa: E402

_DERIVED = ("COUT_BOTTOM", "ESR_LINE")


def esr_netlist_parts(esr_ohm, zero_comment):
    """(cout_bottom, esr_line), the @@COUT_BOTTOM@@ / @@ESR_LINE@@ values for a
    series ESR given in ngspice number syntax, AFTER the caller's own
    conversion and validation (dynamic_doe.netlist_values,
    loopgain2.op_from_args, startup_campaign's mohm -> ohm).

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


def main(argv=None):
    ap = argparse.ArgumentParser(
        allow_abbrev=False,
        description="Render a testbench template, deriving the Cout-ESR tokens from --esr-ohm. "
                    "All other arguments are render_deck.py's: TEMPLATE OUT KEY=VALUE...")
    ap.add_argument("--esr-ohm", metavar="OHM", required=True,
                    help="series ESR in ngspice number syntax")
    ap.add_argument("--esr-zero-comment", metavar="TEXT", required=True,
                    help="the @@ESR_LINE@@ emitted when --esr-ohm is exactly 0")
    a, render_argv = ap.parse_known_args(argv)
    clash = [arg for arg in render_argv if arg.split("=", 1)[0] in _DERIVED]
    if not a.esr_ohm or clash:
        why = f"{clash} are derived from --esr-ohm" if clash else "--esr-ohm is empty"
        print(f"esr_deck: {why}", file=sys.stderr)
        return 1
    derived = esr_netlist_parts(a.esr_ohm, a.esr_zero_comment)
    return render_deck.main(render_argv + [f"{k}={v}" for k, v in zip(_DERIVED, derived)])


if __name__ == "__main__":
    sys.exit(main())
