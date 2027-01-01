#!/usr/bin/env python3
"""CLI helper for layout/run_flow.sh stage gates, report writers, and GDS mutators.

Replaces the inline ``<<'PY'`` heredocs in ``layout/run_flow.sh`` (issue #428)
so every pure-Python report gate, PDK-deck JSON writer, and row-4 request
renderer is tested offline without a PDK or ``klayout`` Python package:

    layout/flow_checks.py check-drc <drc_report.json>
    layout/flow_checks.py write-pdk-drc-report [--klayout-version V] \\
        <out.json> <pdk_full.lyrdb> <pdk_precheck.lyrdb> <deck_rel> \\
        <tables_full> <tables_precheck>
    layout/flow_checks.py check-drc-control <broken_curated.json>
    layout/flow_checks.py check-extract <extract_report.json>
    layout/flow_checks.py check-lvs <lvs_report.json>
    layout/flow_checks.py check-lvs-control <out.json> <name> <what>
    layout/flow_checks.py check-erc <erc_supply_report.json>
    layout/flow_checks.py check-erc-control <erc-mutated.json>
    layout/flow_checks.py render-pex-row4 [--pdk-models-dir D --osdi-dir D] \\
        <repo> <req_dir> <row4_envelope_py>
    layout/flow_checks.py mutate-drc-gds <in.gds> <out.gds>
    layout/flow_checks.py strip-tgo-gds <in.gds> <out.gds>

Stdlib-only at top-level import: ``klayout.db`` is imported lazily inside only
``mutate_drc_gds`` and ``strip_tgo_gds`` so offline CI jobs without ``klayout``
can import and test every pure-Python subcommand cleanly.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys

#: The census `klt extract` must report, per curated-deck device class. These
#: are DRAWN primitives, not schematic devices: a MOS row contributes one
#: device per finger (Mpass alone is 4 x 28 = 112 of the pfets) and a meander
#: or a cap is one device. Since issue #190 wired the current limiter into the
#: core they break down as:
#:
#:   pfet      112 Mpass fingers + 19 error-amp + 3 enable/bias + 14 limiter
#:   nfet      5 error-amp + 5 limiter
#:   rhigh     Rtop, Rbot, Rz, Rg + limiter Rtail, 20 x Rsns, 32 x Rref
#:   cap_cmomi Cc + the limiter's Ccl
EXPECTED_DEVICE_COUNTS = {"pfet": 148, "nfet": 10, "rhigh": 57, "cap_cmomi": 2}

PDK_DRC_SCHEMA = "sg13g2-ldo.drc.pdk-deck/1"

PDK_DRC_SKIPPED_RULES = {
    "Gat.a1, Gat.a2": "1.2 V (LV) FET channel-length rules; this design has no LV FET",
    "Gat.g, M1.g, M1.i, Mn.g, Mn.i": (
        "45-degree-geometry rules; unrunnable on this host (the deck uses "
        "with_angle(45, absolute), which this KLayout build does not provide) "
        "and vacuous for this layout, which generate.py asserts is Manhattan"
    ),
    "3_2_angle table": "same construct, same reason",
    "Seal.k, Seal.l, Seal.m, Seal.n": "seal-ring rules; no EdgeSeal drawn",
    "density.drc": "not part of the deck's own `main` table selection",
}


def _load_json(path: str | pathlib.Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_drc(report_path: str | pathlib.Path) -> int:
    d = _load_json(report_path)
    print(
        f"  status: {d['status']}  violations: {d['violation_count']}  {d['rule_counts']}"
    )
    print(
        f"  rule categories in scope: {len(d['coverage']['deck_scope'])} -> "
        f"{', '.join(d['coverage']['deck_scope'])}"
    )
    return 0 if d["violation_count"] == 0 else 1


def write_pdk_drc_report(
    out_path: str | pathlib.Path,
    full_stem: str | pathlib.Path,
    precheck_stem: str | pathlib.Path,
    deck_rel: str,
    tables_full: str,
    tables_precheck: str,
    *,
    klayout_version: str | None = None,
) -> int:
    def _read_counts(stem: str | pathlib.Path) -> dict[str, int]:
        stem_str = str(stem)
        return {
            "rules_executed": int(
                pathlib.Path(stem_str + ".rules").read_text(encoding="utf-8").strip()
            ),
            "violations": int(
                pathlib.Path(stem_str + ".count").read_text(encoding="utf-8").strip()
            ),
        }

    if klayout_version is None:
        klayout_v = subprocess.run(
            ["klayout", "-v"], capture_output=True, text=True, check=True
        ).stdout.strip()
    else:
        klayout_v = klayout_version.strip()

    report = {
        "schema": PDK_DRC_SCHEMA,
        "deck": deck_rel,  # relative to $PDK_ROOT -- the install is not in this repo
        "engine": f"standalone {klayout_v}",
        "invocations": [
            {
                "name": "full-strength tables",
                "tables": tables_full.split(),
                "deck_vars": ["no_feol=true", "no_beol=true"],
                **_read_counts(full_stem),
            },
            {
                "name": "precheck-mode tables",
                "tables": tables_precheck.split(),
                "deck_vars": ["no_feol=true", "no_beol=true", "precheck_drc=true"],
                **_read_counts(precheck_stem),
            },
        ],
        "skipped_rules": dict(PDK_DRC_SKIPPED_RULES),
    }
    report["violations_total"] = sum(i["violations"] for i in report["invocations"])
    report["rules_executed_total"] = sum(
        i["rules_executed"] for i in report["invocations"]
    )
    out = pathlib.Path(out_path)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"  wrote {out.name}: "
        f"{report['rules_executed_total']} rules, "
        f"{report['violations_total']} violations"
    )
    return 0


def check_drc_control(report_path: str | pathlib.Path) -> int:
    d = _load_json(report_path)
    print(f"  curated deck on the broken copy: {d['status']} {d['rule_counts']}")
    return 0 if d["violation_count"] > 0 else 1


def check_extract(report_path: str | pathlib.Path) -> int:
    d = _load_json(report_path)
    print(f"  devices: {d['device_counts']}")
    print(f"  nets:    {[n['name'] for n in d['nets']]}")
    return 0 if d["device_counts"] == EXPECTED_DEVICE_COUNTS else 1


def check_lvs(report_path: str | pathlib.Path) -> int:
    d = _load_json(report_path)
    print(f"  status: {d['status']}")
    print(f"  counts: {d['counts']}")
    for m in d.get("mismatches", []):
        print(f"  {m['severity']}: {m['category']}: {m['description']}")
    return 0 if d["status"] == "match" else 1


def check_lvs_control(report_path: str | pathlib.Path, name: str, what: str) -> int:
    d = _load_json(report_path)
    cats = sorted(
        {m["category"] for m in d.get("mismatches", []) if m["severity"] == "error"}
    )
    print(f"  {name} ({what}): status={d['status']}  {cats}")
    # A control that mismatches only because the request itself is malformed
    # proves nothing: the mutation must be what breaks the compare.
    ok = d["status"] != "match" and "reference.unresolved_subckt_call" not in cats
    return 0 if ok else 1


def check_erc(report_path: str | pathlib.Path) -> int:
    d = _load_json(report_path)
    cov = d["erc_coverage"]
    ties = sorted(i for i in cov["checked"] if i.startswith("erc.missing_tie:"))
    print(f"  erc_status: {d['erc_status']}  findings: {d['erc_finding_count']}")
    print(f"  ties checked: {ties}")
    print(f"  checked_by_assertion: {cov['checked_by_assertion']}")
    print(f"  skipped: {cov['skipped']}  inapplicable: {cov['inapplicable']}")
    ok = (
        d["erc_status"] == "clean"
        and not d["erc_findings"]
        and len(ties) == 5
        and not cov["skipped"]
        and not cov["inapplicable"]
        and sorted(cov["checked_by_assertion"]) == ties
    )
    return 0 if ok else 1


def check_erc_control(report_path: str | pathlib.Path) -> int:
    d = _load_json(report_path)
    hits = [f for f in d["erc_findings"] if f["rule"] == "erc.missing_tie"]
    print(
        f"  mutated spec: erc_status={d['erc_status']}  "
        f"missing_tie findings={len(hits)}"
    )
    return 0 if hits else 1


def render_pex_row4(
    repo: str | pathlib.Path,
    req_dir: str | pathlib.Path,
    envelope_py: str | pathlib.Path,
    *,
    pdk_models_dir: str | None = None,
    osdi_dir: str | None = None,
) -> int:
    repo_str = str(repo)
    req_str = str(req_dir)
    env_dir = os.path.dirname(os.path.join(repo_str, str(envelope_py)))
    if env_dir not in sys.path:
        sys.path.insert(0, env_dir)
    import row4_envelope as r

    if pdk_models_dir is None or osdi_dir is None:
        _, resolved_models, resolved_osdi = r.resolve_env()
        models = pdk_models_dir if pdk_models_dir is not None else resolved_models
        osdi = osdi_dir if osdi_dir is not None else resolved_osdi
    else:
        models, osdi = pdk_models_dir, osdi_dir

    depth = len(os.path.relpath(req_str, repo_str).split(os.sep))
    subs = {
        "design_netlist_include": r.design_netlist_include(depth),
        "pdk_models_dir": models,
        "osdi_dir": osdi,
    }
    template_path = os.path.join(repo_str, r.TEMPLATE)
    with open(template_path, encoding="utf-8") as f:
        template_text = f.read()
    files = r.request_files(subs, r.coords(), template_text)
    os.makedirs(req_str)
    for name, text in files.items():
        with open(os.path.join(req_str, name), "w", encoding="utf-8") as f:
            f.write(text)
    return 0


def mutate_drc_gds(in_gds: str | pathlib.Path, out_gds: str | pathlib.Path) -> int:
    import klayout.db as kdb

    ly = kdb.Layout()
    ly.read(str(in_gds))
    top = ly.top_cell()
    # Two planted defects, one per deck: a 0.10 um Metal1 stub (min width 0.16,
    # rule M1.a / metal1.width.1) and a 0.30 um Cont (Cnt.a fixes the size at
    # 0.16 um exactly, min AND max).
    m1 = ly.layer(kdb.LayerInfo(8, 0))
    cont = ly.layer(kdb.LayerInfo(6, 0))
    top.shapes(m1).insert(kdb.Box(-2000, -80000, -1900, -70000))
    top.shapes(cont).insert(kdb.Box(-2000, -60000, -1700, -59700))
    ly.write(str(out_gds))
    return 0


def strip_tgo_gds(in_gds: str | pathlib.Path, out_gds: str | pathlib.Path) -> int:
    import klayout.db as kdb

    ly = kdb.Layout()
    ly.read(str(in_gds))
    ly.top_cell().shapes(ly.layer(kdb.LayerInfo(44, 0))).clear()
    ly.write(str(out_gds))
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flow_checks.py",
        description="Stage gates, report writers, and GDS mutators for layout/run_flow.sh.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser(
        "check-drc", help="Gate curated DRC report (violation_count == 0)."
    )
    p.add_argument("report")

    p = sub.add_parser(
        "write-pdk-drc-report",
        help="Summarise PDK DRC .rules/.count logs into drc_pdk_deck_report.json.",
    )
    p.add_argument("--klayout-version", default=None)
    p.add_argument("out")
    p.add_argument("full_stem")
    p.add_argument("precheck_stem")
    p.add_argument("deck_rel")
    p.add_argument("tables_full")
    p.add_argument("tables_precheck")

    p = sub.add_parser(
        "check-drc-control",
        help="Gate curated DRC report on broken GDS (violation_count > 0).",
    )
    p.add_argument("report")

    p = sub.add_parser(
        "check-extract",
        help="Gate extracted device census against expected counts.",
    )
    p.add_argument("report")

    p = sub.add_parser("check-lvs", help="Gate LVS report (status == 'match').")
    p.add_argument("report")

    p = sub.add_parser(
        "check-lvs-control",
        help="Gate LVS negative control (mismatch without unresolved_subckt_call).",
    )
    p.add_argument("report")
    p.add_argument("name")
    p.add_argument("what")

    p = sub.add_parser(
        "check-erc",
        help="Gate structural ERC report (clean, 3 asserted ties, no skipped/inapplicable).",
    )
    p.add_argument("report")

    p = sub.add_parser(
        "check-erc-control",
        help="Gate ERC negative control (at least one erc.missing_tie finding).",
    )
    p.add_argument("report")

    p = sub.add_parser(
        "render-pex-row4",
        help="Render pex-row4 request files via row4_envelope.py.",
    )
    p.add_argument("--pdk-models-dir", default=None)
    p.add_argument("--osdi-dir", default=None)
    p.add_argument("repo")
    p.add_argument("req_dir")
    p.add_argument("envelope_py")

    p = sub.add_parser(
        "mutate-drc-gds",
        help="Plant Metal1 stub and oversized Cont defects into a GDS copy.",
    )
    p.add_argument("in_gds")
    p.add_argument("out_gds")

    p = sub.add_parser(
        "strip-tgo-gds",
        help="Clear ThickGateOx (44/0) shapes from a GDS copy.",
    )
    p.add_argument("in_gds")
    p.add_argument("out_gds")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.cmd == "check-drc":
        return check_drc(args.report)
    if args.cmd == "write-pdk-drc-report":
        return write_pdk_drc_report(
            args.out,
            args.full_stem,
            args.precheck_stem,
            args.deck_rel,
            args.tables_full,
            args.tables_precheck,
            klayout_version=args.klayout_version,
        )
    if args.cmd == "check-drc-control":
        return check_drc_control(args.report)
    if args.cmd == "check-extract":
        return check_extract(args.report)
    if args.cmd == "check-lvs":
        return check_lvs(args.report)
    if args.cmd == "check-lvs-control":
        return check_lvs_control(args.report, args.name, args.what)
    if args.cmd == "check-erc":
        return check_erc(args.report)
    if args.cmd == "check-erc-control":
        return check_erc_control(args.report)
    if args.cmd == "render-pex-row4":
        return render_pex_row4(
            args.repo,
            args.req_dir,
            args.envelope_py,
            pdk_models_dir=args.pdk_models_dir,
            osdi_dir=args.osdi_dir,
        )
    if args.cmd == "mutate-drc-gds":
        return mutate_drc_gds(args.in_gds, args.out_gds)
    if args.cmd == "strip-tgo-gds":
        return strip_tgo_gds(args.in_gds, args.out_gds)
    return 2


if __name__ == "__main__":
    sys.exit(main())
