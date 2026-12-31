#!/usr/bin/env python3
"""Shared machinery for the graded `klt sim` row-envelope benches (issue #317).

The drivers for DR-0007 rows 2, 4, 5 and 7 share one bench pattern:

  * mint an append-only timestamped record directory,
  * build a `klt sim` request whose per-row `limits` are declared INSIDE the
    request (so the per-corner and whole-matrix verdict is the tool's own,
    never this repo's Python),
  * submit it to the EDA batch fleet (`--wait-for-capacity 600`, never a
    local grid),
  * summarise the returned envelope into the record, and
  * re-verify every committed record offline (CI, stdlib only).

Everything row-agnostic lives in this module: the 45-point corner grid,
the request skeleton, the corners.lib renderer, the record-submit flow, the
offline record checks and -- since #358 -- the signoff item-5 citation
resolver and its enforcement, parameterized by each driver's repo root,
record directory, row id and slug.  Each driver owns its measurements,
thresholds and summary text.

Byte-critical contract (the Hermit note on issue #317): the first line of
every `corners.lib` names the DRIVER that generated it, and that file is
pinned by the fleet report's `environment.models_lib_sha256` -- a check
`klt sim --check` and this repo's `check` subcommands re-verify.  The
shared renderer therefore takes the header lines as an ARGUMENT; a refactor
that moved the renderer into this module silently changed those bytes and
broke every committed record's reproduction (verified in memory before this
module was written: all three committed row-4 libraries matched their
recorded hashes with the driver-path header and all three differed with a
`row_envelope.py` header).  A new driver passes its own path in
`header_lines`; it must never copy another driver's.

No .control block ever appears in a driver's template: the fleet runner
applies `options.osdi_preload` itself, so a deck-side `pre_osdi` load makes
every corner fail (see row4_envelope.py's header for the incident).
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import render_deck  # noqa: E402
from file_hash import sha256_file  # noqa: E402 -- the one sha256-file helper (#362)
import pdk_pin  # noqa: E402 -- the one PDK-pin projection helper (#456)

PDK = "ihp-sg13cmos5l"
PDK_PIN = "sim/pdk-cmos5l.json"

# The 45-point PVT grid every row bench shares: 5 MOS x 3 resistor x 3
# temperature corners, capacitor corner pinned at typ (the MoM-cap model has
# no corner spread at this PDK pin -- DR-0007's evidence base did the same).
MOS = ["tt", "ff", "ss", "sf", "fs"]
RES = ["typ", "bcs", "wcs"]
CAP = "typ"
TEMPS = [-40, 27, 125]
N_EXPECTED = len(MOS) * len(RES) * len(TEMPS)        # 45
PROBE_COORDS = [("tt", 27, "typ"), ("ss", 125, "typ")]

# ngspice must preload the OSDI-compiled device models (PSP 1.0.3 MOSFETs,
# rhigh resistors, MoM caps) or every device resolves to nothing.
OSDI_ORDER = ["psp103", "psp103_nqs", "mosvar", "r3_cmc", "cap_cmomi", "cap_cmomf"]

# DR-0021: the PDK pin is NOT byte-pinned. sim/pdk-cmos5l.json is a prose fact
# sheet no code consumes, so a whole-file hash made a documentation edit stale
# the citation. Records pin a canonical projection of the keys that decide
# which PDK tree was fetched; legacy records (PDK_PIN inside `input_sha256`)
# keep their whole-file byte compare. The projection is sim/tools/pdk_pin.py's
# (#456), shared with the characterization generator.
PDK_PIN_KEYS = pdk_pin.PDK_PIN_KEYS
PDK_PIN_PROJECTION_FIELD = "pdk_pin_projection_sha256"

# The fixed tail of every corners.lib: one .lib section per (MOS, RES, CAP)
# bundle, after the driver-supplied header lines.
_CORNERS_LIB_TAIL = [
    "* one .lib section per (MOS, RES, CAP) corner bundle; `klt sim` selects",
    "* one of them per corner through the request's corners.process axis.",
]


class Error(Exception):
    pass


# --------------------------------------------------------------------------- #
# the 45-point grid
# --------------------------------------------------------------------------- #

def coords(probe=False):
    """The (mos, temp, res) coordinates, each exactly once."""
    if probe:
        return list(PROBE_COORDS)
    return [(m, t, r) for m in MOS for t in TEMPS for r in RES]


def section_of(mos, res):
    return f"mos_{mos}__res_{res}__cap_{CAP}"


def corner_id(mos, temp, res):
    """The `corner_id` `klt sim` reports for this coordinate."""
    return f"{section_of(mos, res)}/novdd/{temp}C"


# --------------------------------------------------------------------------- #
# request generation (pure: template text + substitutions -> bytes)
# --------------------------------------------------------------------------- #

def tb_text(design_netlist_include, template_text):
    # One renderer for every deck (#236): sim/tools/render_deck.py. It fails
    # loudly on any unsubstituted @@TOKEN@@.
    return render_deck.render(template_text, {"DESIGN_NETLIST": design_netlist_include})


def corners_lib_text(models_dir, cs, header_lines):
    """The models.lib text: driver header lines + one .lib section per corner
    bundle. `header_lines[0]` must name the DRIVER (see this module's header:
    those bytes are pinned by the fleet report)."""
    if (not header_lines
            or not re.fullmatch(r"\* generated by \S+\.py:", header_lines[0])):
        raise Error("corners.lib header must be '* generated by <driver path>.py:' "
                    "-- those bytes are pinned by the fleet report")
    out = list(header_lines) + list(_CORNERS_LIB_TAIL)
    for name in sorted({section_of(m, r) for m, _, r in cs}):
        mos = name.split("__")[0][len("mos_"):]
        res = name.split("__")[1][len("res_"):]
        out += [f".lib {name}",
                f'.lib "{models_dir}/cornerMOShv.lib" mos_{mos}',
                f'.lib "{models_dir}/cornerRES.lib" res_{res}',
                f'.lib "{models_dir}/cornerCAP.lib" cap_{CAP}',
                f".endl {name}"]
    return "\n".join(out) + "\n"


def request_skeleton(cs, analysis_key, analysis_value, measurements, osdi_dir,
                     extra_options=None, timeout_s=1800):
    """The request dict every row bench shares, in the canonical key order
    (json.dumps preserves insertion order, so this order is part of the
    committed bytes and must not move). The row-specific half is the analysis
    half (`analysis` or `analysis_steps`) and the measurements."""
    sections = sorted({section_of(m, r) for m, _, r in cs})
    temps = sorted({t for _, t, _ in cs})
    present = {(section_of(m, r), t) for m, t, r in cs}
    exclude = [{"process": s, "temperature_c": t}
               for s in sections for t in temps if (s, t) not in present]
    req = {
        "netlist": "tb.spice",
        "backend": "batch",
        # capacity_wait_s is the host-rule requirement ("--wait-for-capacity
        # 600 on every batch klt sim"); `submit` passes the flag too.
        "batch": {"runner_version_check": "warn", "capacity_wait_s": 600},
        "models": {"lib": "corners.lib"},
        analysis_key: analysis_value,
        "measurements": measurements,
        "corners": {"process": sections, "temperature_c": temps},
        "options": {
            "timeout_s": timeout_s,
            "keep_artifacts": True,
            # No waveform export: every graded quantity is a scalar measurement,
            # so the job neither writes nor ships rawfiles.
            "waveforms": False,
            "stage_model_inputs": True,
            "osdi_preload": [f"{osdi_dir}/{n}.osdi" for n in OSDI_ORDER],
        },
    }
    if extra_options:
        req["options"].update(extra_options)
    if exclude:
        req["exclude"] = exclude
    return req


def request_files(subs, cs, template_text, header_lines, request_obj_fn):
    """The three request-dir files, as {name: text}. Deterministic."""
    return {
        "tb.spice": tb_text(subs["design_netlist_include"], template_text),
        "corners.lib": corners_lib_text(subs["pdk_models_dir"], cs, header_lines),
        "request.json": json.dumps(request_obj_fn(subs["osdi_dir"], cs), indent=1) + "\n",
    }


# Rows 2 and 5 grade the same eight solves. Preserve the order of the
# original row-5 request, including the two mid-supply points in the middle.
VOUT_SUPPLIES = [("v2v97", 2.97), ("v3v30", 3.30), ("v3v63", 3.63)]
VOUT_LOADS = [("i0", 0.0), ("i25m", 0.025), ("i50m", 0.050)]
VOUT_OPTIONS = {"reltol": 1e-9, "abstol": 1e-15}


def vout_operating_points():
    return [(vin, load) for vin in VOUT_SUPPLIES for load in VOUT_LOADS
            if (vin, load) != (VOUT_SUPPLIES[1], VOUT_LOADS[1])]


def vout_steps(**gate):
    """Reset both sources at each bias. Only row 2 grades VOUT directly."""
    return [{
        "name": f"{vn}_{ln}",
        "analysis": {"kind": "op", "args": ""},
        "alter": {"Vin": vv, "Iload": lv},
        "measurements": [{"name": "vout_v", "expr": "v(vout)", "unit": "V", **gate}],
    } for (vn, vv), (ln, lv) in vout_operating_points()]


def vout_request(osdi_dir, cs, steps, derived, *, timeout_s):
    return request_skeleton(
        cs, "analysis_steps", steps, derived, osdi_dir,
        extra_options={"ngspice_options": dict(VOUT_OPTIONS),
                       "ngspice_init": ["set numdgt=12"]},
        timeout_s=timeout_s)


def design_netlist_include(depth, design_netlist):
    """The repo-relative `.include` target for a request dir `depth` levels
    below the repo root (row4-envelope/<record-id>/ is 4)."""
    return "/".join([".."] * depth) + "/" + design_netlist


# --------------------------------------------------------------------------- #
# record plumbing shared by submit and check
# --------------------------------------------------------------------------- #

def pdk_pin_projection_sha256(path=None):
    """sha256 of the canonical JSON of the PDK pin's fetch-determining keys
    (sim/tools/pdk_pin.py, #456). A missing or non-string projected key raises
    ValueError: a renamed key must never be a silent skip (it would pin an
    empty projection and let a real pin change through)."""
    return pdk_pin.projection_sha256(path or os.path.join(REPO, PDK_PIN))


def resolve_env():
    out = subprocess.run(
        ["bash", "-c", f"export PDK={PDK}; source {REPO}/sim/env.sh >/dev/null 2>&1; "
         "echo $PDK_ROOT; echo $SG13G2_OSDI_DIR"],
        capture_output=True, text=True).stdout.split()
    if len(out) != 2:
        raise Error("cannot resolve PDK_ROOT / OSDI dir from sim/env.sh "
                    f"(PDK={PDK}); install the PDK or set PDK_ROOT")
    pdk_root, osdi = out
    models = os.path.join(pdk_root, PDK, "libs.tech", "ngspice", "models")
    for d in (models, osdi):
        if not os.path.isdir(d):
            raise Error(f"missing {d}")
    return pdk_root, models, osdi


def write_or_check(record_dir, files, check):
    bad = []
    for name, text in sorted(files.items()):
        path = os.path.join(record_dir, name)
        if check:
            if not os.path.exists(path):
                bad.append(f"{name}: missing")
            else:
                with open(path) as f:
                    if f.read() != text:
                        bad.append(f"{name}: stale")
        else:
            with open(path, "w") as f:
                f.write(text)
    return bad


def records(root):
    if not os.path.isdir(root):
        return []
    return sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))


def f9(v):
    return "" if v is None else (f"{v:.9g}" if isinstance(v, float) else str(v))


def read_json(path):
    """One JSON document, read through a context manager: no handle is left
    for the garbage collector (#372)."""
    with open(path) as f:
        return json.load(f)


def summary_files_from(report, prov, slug, summarise_report, summary_md):
    """(files, summ) for one record from its PARSED report and provenance:
    the machine-readable `<slug>-envelope.json` and the human
    `<slug>-envelope.md`, both derived purely from those two documents. The
    row supplies its own `summarise_report` / `summary_md`. Pure: no file is
    opened here, so `check` renders from the same documents its gates judge."""
    summ, points = summarise_report(report, prov)
    return {
        f"{slug}-envelope.json": json.dumps({"summary": summ, "points": points},
                                            indent=1, sort_keys=True) + "\n",
        f"{slug}-envelope.md": summary_md(summ, points, prov),
    }, summ


def summary_files(record_dir, slug, summarise_report, summary_md):
    """The file-based entry point for `submit` and `summarise`: parse the
    record's report.json + provenance.json, then render."""
    report = read_json(os.path.join(record_dir, "report.json"))
    prov = read_json(os.path.join(record_dir, "provenance.json"))
    return summary_files_from(report, prov, slug, summarise_report, summary_md)


def summarise_cmd(a, root, summary_files_fn):
    """The `summarise [--check]` subcommand. `root` is passed per call because
    the tests rebind each row module's ROOT to a throwaway copy."""
    record_dir = os.path.join(root, a.record_id)
    if not os.path.isdir(record_dir):
        raise Error(f"no such record: {record_dir}")
    files, summ = summary_files_fn(record_dir)
    bad = write_or_check(record_dir, files, check=a.check)
    if bad:
        raise Error("summary files stale or missing: " + ", ".join(bad))
    print(json.dumps(summ, indent=1, sort_keys=True))
    return 0


def echoed_options_match(report, request):
    """True iff the fleet report echoes, as `environment.ngspice_options`,
    exactly the tolerances the request asked for.  The request is only an
    ask; the report is what the engine says it ran."""
    asked = (request.get("options") or {}).get("ngspice_options")
    echoed = (report.get("environment") or {}).get("ngspice_options")
    return asked is not None and echoed == asked


def summarise_corners(report, prov, *, graded, ungraded=(), step_names=None,
                      target_of=None, window=None, point_fields=None):
    """The row-agnostic half of `summarise_report`: harvest per-corner points,
    build the 15 common summary keys and the base `definitive` conjunction.

    graded/ungraded: measurement names carried on every point (graded ones
    also get a `_status`). step_names: when given, points carry
    `n_steps_reported` / `steps_all_ok` and the summary gains
    `graded_declarations_exactly_once` and a value check. Supply either
    `target_of(name)` for strict upper targets or `window` for an inclusive
    min/max interval. Both checks join `definitive`. point_fields:
    optional fn(corner, meas) -> dict of row-specific point fields.
    Returns (summ, points, base_definitive); the driver adds its row-specific
    keys and ANDs any extra gate into `definitive`."""
    cs = coords(prov.get("probe", False))
    want = {corner_id(*c): c for c in cs}
    seen = {}
    points = []
    for c in report.get("corners", []):
        cid = c.get("corner_id")
        seen[cid] = seen.get(cid, 0) + 1
        meas = {m["name"]: m for m in c.get("measurements", [])}
        errs = [d for d in c.get("diagnostics", []) if d.get("severity") == "error"]
        coord = want.get(cid)
        p = {
            "corner_id": cid,
            "mos": coord[0] if coord else None,
            "temp_c": coord[1] if coord else None,
            "res_section": f"res_{coord[2]}" if coord else None,
            "corner_status": c.get("status"),
            "error_diagnostics": len(errs),
        }
        if step_names is not None:
            p["n_steps_reported"] = len(c.get("steps", []))
            # Each expected named step exactly once and ok, each graded
            # figure exactly once (six repeats of one step must not pass).
            p["steps_all_ok"] = corner_shape_ok(c, step_names, graded)
        if point_fields:
            p.update(point_fields(c, meas))
        for n in list(graded) + list(ungraded):
            p[n] = meas.get(n, {}).get("value")
        for n in graded:
            p[n + "_status"] = meas.get(n, {}).get("status")
        points.append(p)
    points.sort(key=lambda p: p["corner_id"])

    status_counts = {}
    for p in points:
        status_counts[p["corner_status"]] = status_counts.get(p["corner_status"], 0) + 1
    graded_ok = all(p[n + "_status"] == "pass" for p in points for n in graded)
    summ = {
        "record_id": prov["record_id"],
        "probe": bool(prov.get("probe", False)),
        "n_expected": len(cs),
        "n_corners_reported": len(points),
        "coordinates_exactly_once": sorted(seen) == sorted(want) and set(seen.values()) <= {1},
        "envelope_status": report.get("status"),
        "passed": report.get("passed"),
        "failed": report.get("failed"),
        "errored": report.get("errored"),
        "inconclusive": report.get("inconclusive"),
        "corner_status_counts": dict(sorted(status_counts.items())),
        "error_diagnostics_total": sum(p["error_diagnostics"] for p in points),
        "measurements_with_limits": (report.get("coverage") or {}).get("measurements_with_limits"),
        "graded_measurements": list(graded),
        "all_graded_measurements_pass": graded_ok,
        "definitive": False,
    }
    base = bool(
        not summ["probe"]
        and summ["n_corners_reported"] == len(cs) == N_EXPECTED
        and summ["coordinates_exactly_once"]
        and summ["envelope_status"] == "pass"
        and summ["passed"] == N_EXPECTED
        and not summ["failed"] and not summ["errored"] and not summ["inconclusive"]
        and summ["error_diagnostics_total"] == 0
        and graded_ok
        and summ["measurements_with_limits"] == len(graded)
    )
    if step_names is not None:
        if (window is None) == (target_of is None):
            raise ValueError("step measurements need exactly one of target_of or window")
        if window is not None:
            values_ok = all(isinstance(p[n], (int, float))
                            and window["min"] <= p[n] <= window["max"]
                            for p in points for n in graded)
            summ["all_graded_within_window"] = values_ok
        else:
            # Rows 5 and 7 are strict even though klt's max is inclusive.
            values_ok = all(p[n] is not None and p[n] < target_of(n)
                            for p in points for n in graded)
            summ["all_graded_strictly_below_target"] = values_ok
        rep_names = [m.get("name") for m in report.get("measurements", [])
                     if m.get("name") in set(graded)]
        declared_once = sorted(rep_names) == sorted(graded)
        summ["graded_declarations_exactly_once"] = declared_once
        base = bool(base and all(p["steps_all_ok"] for p in points)
                    and values_ok and declared_once)
    return summ, points, base


def run_cli(doc, slug, cmd_submit, cmd_check, cmd_summarise,
            add_extra_args=None):
    """The shared submit/check/summarise argparse setup and Error dispatch.
    add_extra_args(sp, submit_parser) lets a driver add flags to `submit` and
    its own subparsers (row 7's --profile/--pair-of and `pair`)."""
    ap = argparse.ArgumentParser(description=doc.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("submit", help="mint a new record on the EDA batch fleet")
    s.add_argument("--probe", action="store_true",
                   help=f"{len(coords(True))} coordinates only, for a capacity / "
                        "toolchain probe; never citable")
    s.add_argument("--dry-run", action="store_true",
                   help="build and validate the request without submitting")
    s.set_defaults(fn=cmd_submit)
    if add_extra_args:
        add_extra_args(sp, s)
    c = sp.add_parser("check", help="offline: every committed record reproduces (CI)")
    c.set_defaults(fn=cmd_check)
    m = sp.add_parser("summarise", help="rewrite one record's summary files")
    m.add_argument("record_id")
    m.add_argument("--check", action="store_true")
    m.set_defaults(fn=cmd_summarise)
    a = ap.parse_args()
    try:
        return a.fn(a)
    except Error as exc:
        print(f"{slug}_envelope: {exc}", file=sys.stderr)
        return 1


# --------------------------------------------------------------------------- #
# submit (the fleet run; one append-only record per invocation)
# --------------------------------------------------------------------------- #

def submit_record(a, *, slug, root, template_rel, design_netlist_rel,
                  header_lines, request_files_fn, summary_files_fn,
                  invocation_fmt, prov_extra, post_fn=None):
    """Mint a new record on the EDA batch fleet. Never runs SPICE locally.

    `request_files_fn(subs, cs, template_text)` and
    `summary_files(record_dir) -> (files, summ)` are the driver's row-specific
    halves; `post_fn(record_dir)`, if given, runs on THIS invocation's own
    freshly minted record once its summary is written (never a lookup of
    "the newest record", which a concurrent run can change); `invocation_fmt` is a `.format(probe=...)` template for
    provenance, `prov_extra(rid, probe)` adds the row's own provenance keys.
    """
    cs = coords(a.probe)
    pdk_root, models, osdi = resolve_env()
    sha7 = subprocess.run(["git", "-C", REPO, "rev-parse", "--short", "HEAD"],
                          capture_output=True, text=True).stdout.strip() or "unknown"
    rid = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + sha7
    if a.probe:
        rid += "-probe"
    record_dir = os.path.join(root, rid)
    if os.path.exists(record_dir):
        raise Error(f"{record_dir} exists; records are append-only")

    depth = len(os.path.relpath(record_dir, REPO).split(os.sep))
    subs = {"design_netlist_include": design_netlist_include(depth, design_netlist_rel),
            "pdk_models_dir": models, "osdi_dir": osdi}
    template_text = open(os.path.join(REPO, template_rel)).read()
    files = request_files_fn(subs, cs, template_text)

    os.makedirs(record_dir)
    write_or_check(record_dir, files, check=False)

    art = tempfile.mkdtemp(prefix=f"{slug}-envelope-artifacts.")
    cmd = ["klt", "sim", "request.json", "--backend", "batch",
           "--wait-for-capacity", "600", "-o", art, "--format", "json"]
    if a.dry_run:
        cmd.append("--dry-run")
    print(f"{slug}_envelope: cd " + os.path.relpath(record_dir, REPO)
          + " && " + " ".join(cmd), file=sys.stderr)
    with open(os.path.join(record_dir, "report.json"), "w") as out, \
            open(os.path.join(record_dir, "klt-sim.stderr"), "w") as err:
        rc = subprocess.call(cmd, cwd=record_dir, stdout=out, stderr=err)
    stderr_text = open(os.path.join(record_dir, "klt-sim.stderr")).read()
    sys.stderr.write(stderr_text)
    if a.dry_run:
        print(f"{slug}_envelope: --dry-run (exit {rc}); scratch record {record_dir} "
              "is NOT evidence -- delete it by hand.", file=sys.stderr)
        return rc

    prov = {
        "record_id": rid,
        "probe": bool(a.probe),
        "git_sha": sha7,
        "invocation": invocation_fmt.format(probe=" --probe" if a.probe else ""),
        "klt_sim_exit": rc,
        "klt_sim_argv": " ".join(cmd),
        "substitutions": subs,
        "pdk": PDK,
        "pdk_root": pdk_root,
        "pdk_pin": PDK_PIN,
        "batch_job_ids": sorted(set(re.findall(r"klt-sim-[0-9a-f]+", stderr_text))),
        PDK_PIN_PROJECTION_FIELD: pdk_pin_projection_sha256(),
    }
    prov.update(prov_extra(rid, bool(a.probe)))
    with open(os.path.join(record_dir, "provenance.json"), "w") as f:
        json.dump(prov, f, indent=1, sort_keys=True)
        f.write("\n")

    files, summ = summary_files_fn(record_dir)
    write_or_check(record_dir, files, check=False)
    if post_fn is not None:
        post_fn(record_dir)
    print(json.dumps(summ, indent=1, sort_keys=True))
    if not summ["definitive"] and not a.probe:
        print(f"{slug}_envelope: NOT definitive -- this record must not be cited "
              "as row evidence. Read the record's summary and report.json's "
              "diagnostics.", file=sys.stderr)
        return rc or 1
    return rc


# --------------------------------------------------------------------------- #
# offline record checks (steps 1-4 of `check`; the row-specific citation
# rules stay in each driver)
# --------------------------------------------------------------------------- #

def load_record(record_dir, rid, problems):
    """(report, request, prov): the three JSON documents a record's checks
    read, each parsed ONCE per record (#453) and handed to every gate, so the
    summary, the echoed-option, hash-pin and declared-gate checks all judge
    one copy of the evidence instead of re-reading the files.

    Fail-closed: a document that is missing, not JSON, or not a JSON object
    is appended to `problems` and comes back None. check_report_gates then
    skips only the gates that need it; nothing unreadable is ever treated as
    absent-and-fine, and the check cannot pass over it."""
    docs = []
    for name in ("report.json", "request.json", "provenance.json"):
        try:
            doc = read_json(os.path.join(record_dir, name))
            if not isinstance(doc, dict):
                raise ValueError("not a JSON object")
        except (OSError, ValueError) as exc:
            problems.append(f"{rid}: cannot read {name}: {exc}")
            doc = None
        docs.append(doc)
    return tuple(docs)


def recorded_template(prov, template_rel):
    """The template file holding the revision this record says it rendered:
    the current template, or a superseded one kept under testbench/history/
    (#529). A record that matches neither is checked against the current
    template and reads stale. This only governs whether a record reproduces
    itself; a CITED record must still match the current template
    (stale_inputs)."""
    current = os.path.join(REPO, template_rel)
    recorded = (prov.get("input_sha256") or {}).get(template_rel)
    history = os.path.join(os.path.dirname(current), "history")
    candidates = [current]
    if os.path.isdir(history):
        candidates += [os.path.join(history, n) for n in sorted(os.listdir(history))]
    for path in candidates:
        if recorded == sha256_file(path):
            return path
    return current


def check_request_and_summary(record_dir, rid, problems, *, report, prov, slug,
                              request_files_fn, template_rel,
                              summarise_report, summary_md):
    """Steps 1-2: the request reproduces byte-for-byte from the template plus
    the recorded substitutions, and the summary files reproduce from the
    record's report + provenance (`report` / `prov`: the parsed documents
    load_record returned). With no readable report there is no summary to
    compare -- the request is still reconstructed and None comes back."""
    cs = coords(prov.get("probe", False))
    with open(recorded_template(prov, template_rel)) as f:
        template_text = f.read()
    want = request_files_fn(prov["substitutions"], cs, template_text)
    problems += [f"{rid}: request {b}"
                 for b in write_or_check(record_dir, want, check=True)]
    if report is None:
        return None
    files, summ = summary_files_from(report, prov, slug, summarise_report,
                                     summary_md)
    problems += [f"{rid}: summary {b}"
                 for b in write_or_check(record_dir, files, check=True)]
    return summ


def check_echoed_options(rid, problems, report, request):
    """The record's report echoes exactly the solver options its request
    asked for. Both are the parsed documents load_record read."""
    if not echoed_options_match(report, request):
        problems.append(
            f"{rid}: report.json environment.ngspice_options "
            f"{(report.get('environment') or {}).get('ngspice_options')!r} != "
            f"request.json options.ngspice_options "
            f"{(request.get('options') or {}).get('ngspice_options')!r}")


def selected_record(repo, selection_key):
    """The record id sim/characterization/selection.json cites under
    `selection_key` (None: no record cited). `repo` is taken at call time so
    tests that rebind a driver's REPO keep working."""
    with open(os.path.join(repo, "sim", "characterization", "selection.json")) as f:
        sel = json.load(f)
    return (sel.get(selection_key) or {}).get("id")


def check_selected_record(repo, selection_key, row_label, summaries, problems,
                          stale_inputs_fn, allow_none=False):
    """The cited record must be committed and describe the tree as it is now.
    allow_none: a missing citation is fine (row 5 before it is cited)."""
    selected = selected_record(repo, selection_key)
    if selected is None and allow_none:
        return selected
    if selected not in summaries:
        problems.append(f"selection.json cites {row_label} record {selected}, "
                        "which is not committed")
    else:
        problems += stale_inputs_fn(selected)
    return selected


def check_hash_pins(record_dir, rid, problems, report, *, slug, tail):
    """Step 3: the envelope's recorded input hash is the committed tb.spice,
    its models-lib hash is the committed corners.lib, and the report's
    netlist names THIS record's tb.spice (`report`: the parsed document
    load_record read)."""
    tb = sha256_file(os.path.join(record_dir, "tb.spice"))
    lib = sha256_file(os.path.join(record_dir, "corners.lib"))
    got = ((report.get("provenance") or {}).get("input") or {}).get("content_hash")
    if got != "sha256:" + tb:
        problems.append(f"{rid}: envelope provenance.input.content_hash {got} != "
                        f"sha256 of the committed tb.spice (sha256:{tb})")
    # `klt sim` records `netlist` either as the request's own relative string
    # or, when it resolves inside the repo, as {"path": <repo-relative>,
    # "scope": "repo"}. Either way it must name THIS record's tb.spice -- that
    # is the file the signoff grader re-hashes.
    nl = report.get("netlist")
    nl_path = nl.get("path") if isinstance(nl, dict) else nl
    if nl_path != "tb.spice" and not str(nl_path).endswith(tail):
        problems.append(f"{rid}: envelope netlist is {nl_path!r}, "
                        f"neither 'tb.spice' nor a path ending {tail!r}")
    env_lib = (report.get("environment") or {}).get("models_lib_sha256")
    if env_lib != lib:
        problems.append(f"{rid}: envelope models_lib_sha256 {env_lib} != "
                        f"sha256 of the committed corners.lib ({lib})")


def corner_shape_ok(corner, step_names, graded):
    """True iff this reported corner ran each expected named step exactly once
    (all `ok`) and carries each graded measurement exactly once.

    Counting steps (`len(steps) == 6`) is not enough: six repeats of one step
    satisfy it while five of the six operating points never ran, and a graded
    figure resolved from a dict of measurements silently hides a repeat.
    """
    steps = corner.get("steps", [])
    names = [s.get("name") for s in steps]
    if sorted(n for n in names if isinstance(n, str)) != sorted(step_names) \
            or len(names) != len(step_names):
        return False
    if any(s.get("status") != "ok" for s in steps):
        return False
    mnames = [m.get("name") for m in corner.get("measurements", [])]
    return all(mnames.count(n) == 1 for n in graded)


def declared_measurements(request):
    """Top-level figures plus gated step figures, named as in klt's rollup.

    Rows 5 and 7 leave raw step measurements ungraded and untagged.
    Include a step claiming either field so it cannot escape inspection.
    """
    out = list(request.get("measurements", []))
    for step in request.get("analysis_steps", []):
        for m in step.get("measurements", []):
            if "limits" in m or "spec_row" in m:
                out.append({**m, "name": f"{step['name']}.{m['name']}"})
    return out


def check_declared_gates(rid, problems, report, request, *, measurements_fn,
                         graded, row_id, slug):
    """Step 4: the request the envelope was graded against still declares the
    limits and spec_row tags this driver says it does -- a relaxed gate or a
    dropped tag cannot hide in the record (`report` / `request`: the parsed
    documents load_record read)."""
    # Exactly once (review of #322): a dict comprehension below would collapse
    # a repeated declaration, and a report with a graded declaration removed
    # would simply never reach the per-measurement loop. Compare NAME LISTS.
    wanted = measurements_fn()
    requested = declared_measurements(request)
    want_names = [m["name"] for m in wanted]
    req_names = [m["name"] for m in requested]
    if sorted(req_names) != sorted(want_names):
        problems.append(f"{rid}: request declares measurements {sorted(req_names)}, "
                        f"expected each of {sorted(want_names)} exactly once")
    rep_names = [m.get("name") for m in report.get("measurements", [])
                 if m.get("name") in set(graded)]
    if sorted(rep_names) != sorted(graded):
        problems.append(f"{rid}: envelope declares graded measurements "
                        f"{sorted(rep_names)}, expected each of {sorted(graded)} "
                        "exactly once -- the fleet graded something else")
    declared = {m["name"]: m.get("limits") for m in requested}
    expect = {m["name"]: m.get("limits") for m in wanted}
    if declared != expect:
        problems.append(f"{rid}: request limits {declared} != the row gates {expect}")
    tagged = {m["name"]: m.get("spec_row") for m in requested}
    want_tags = {m["name"]: m.get("spec_row") for m in wanted}
    if tagged != want_tags:
        problems.append(f"{rid}: request spec_row tags {tagged} != {want_tags}")
    for m in report.get("measurements", []):
        if m["name"] in graded and m.get("limits") != expect[m["name"]]:
            problems.append(f"{rid}: envelope measurement {m['name']} graded against "
                            f"{m.get('limits')}, not {expect[m['name']]}")
        if m["name"] in graded and m.get("spec_row") != row_id:
            problems.append(f"{rid}: envelope measurement {m['name']} carries spec_row "
                            f"{m.get('spec_row')!r}, not {row_id!r}; the signoff grader "
                            "derives row coverage from this tag")
        if m["name"] not in graded and m.get("spec_row") is not None:
            problems.append(f"{rid}: ungraded measurement {m['name']} claims spec_row "
                            f"{m.get('spec_row')!r}; a row it does not grade must "
                            "not be claimed")


def check_report_gates(record_dir, rid, problems, report, request, *, slug,
                       measurements_fn, graded, row_id, echoed_options):
    """Steps 3-4 and the echoed-option gate, for whichever of the record's
    documents load_record could read. This is the ONE place that decides
    which of those gates still run when a document is unreadable (#490): the
    rule was a copy in each driver, and after #453 it had to be restored in
    all three separately.

      * No readable report: none of these gates has anything to judge.
        load_record already recorded the unreadable document as a problem.
      * A readable report: its hash pins are ALWAYS verified. They compare
        the report with the record's committed tb.spice / corners.lib and
        need no request, so a missing request never hides a changed hash.
      * Report and request both readable: the echoed solver options first
        (`echoed_options` -- True for a driver whose request asks for
        `ngspice_options`, rows 2, 5 and 7; row 4 asks for none), then the hash
        pins, then the declared gates. That is the diagnostic order.

    `report` / `request` are the parsed documents load_record returned (None:
    unreadable); neither is read again here (#453). `echoed_options` has no
    default on purpose: a new driver must say whether it asks for solver
    options rather than skip that gate by omission."""
    if report is None:
        return
    if echoed_options and request is not None:
        check_echoed_options(rid, problems, report, request)
    check_hash_pins(record_dir, rid, problems, report, slug=slug,
                    tail=f"{slug}-envelope/{rid}/tb.spice")
    if request is not None:
        check_declared_gates(rid, problems, report, request,
                             measurements_fn=measurements_fn, graded=graded,
                             row_id=row_id, slug=slug)


def check_vout_record(root, rid, problems, *, slug, request_files_fn, template_rel,
                      summarise_report, summary_md, measurements_fn, graded, row_id):
    """Reproduce and verify a row-2 or row-5 record from one read of each file."""
    record_dir = os.path.join(root, rid)
    if not os.path.exists(os.path.join(record_dir, "provenance.json")):
        problems.append(f"{rid}: no provenance.json")
        return None
    report, request, prov = load_record(record_dir, rid, problems)
    if prov is None:
        return None
    summ = check_request_and_summary(
        record_dir, rid, problems, report=report, prov=prov, slug=slug,
        request_files_fn=request_files_fn, template_rel=template_rel,
        summarise_report=summarise_report, summary_md=summary_md)
    check_report_gates(record_dir, rid, problems, report, request, slug=slug,
                       measurements_fn=measurements_fn, graded=graded,
                       row_id=row_id, echoed_options=True)
    return summ


def stale_inputs(repo, root, rid, inputs):
    """Problems for a record whose recorded inputs no longer match the tree.

    Applied to the CITED record only: an older record describes the design as
    it was and is history, but a citation must describe the design as it is --
    the same freshness rule the signoff grader applies to its own pins.
    `repo`/`root` are parameters (not this module's own globals) so a driver's
    unit tests can point them at a throwaway copy.
    """
    prov = json.load(open(os.path.join(root, rid, "provenance.json")))
    out = []
    if PDK_PIN_PROJECTION_FIELD in prov:
        try:
            now = pdk_pin_projection_sha256(os.path.join(repo, PDK_PIN))
        except (OSError, ValueError) as e:
            out.append(f"cited record {rid}: {e}")
        else:
            want = prov[PDK_PIN_PROJECTION_FIELD]
            if now != want:
                out.append(f"cited record {rid}: PDK pin {PDK_PIN} changed in "
                           f"{'/'.join(PDK_PIN_KEYS)} since the run (recorded "
                           f"{want[:12]}..., tree {now[:12]}...); the citation is "
                           "stale -- re-run the driver's `submit` and re-pin")
    for rel, want in sorted(prov.get("input_sha256", {}).items()):
        path = os.path.join(repo, rel)
        if not os.path.exists(path):
            out.append(f"cited record {rid}: input {rel} no longer exists")
        elif sha256_file(path) != want:
            out.append(f"cited record {rid}: input {rel} changed since the run "
                       f"(recorded {want[:12]}..., tree {sha256_file(path)[:12]}...); "
                       "the citation is stale -- re-run the driver's `submit` "
                       "and re-pin")
    return out


# --------------------------------------------------------------------------- #
# the signoff manifest's item-5 citation (shared by the row drivers, #358)
# --------------------------------------------------------------------------- #

def cited_item5_record(repo, root, row_id, slug):
    """(record_id, pinned content_hash) of THIS driver's member under
    signoff/sg13g2-ldo.json item 5, or (None, None) when item 5 has no
    member under `root`'s directory.

    Item 5 is a multi-citation item: the entry is a LIST of members, each
    optionally naming the `spec_rows` it covers. Exactly one member may sit
    under this driver's record directory; more than one, a `rows` list that
    is not exactly [row_id], or a `file` that is not
    <root>/<record-id>/report.json (one path segment for the record id) is
    a malformed citation and raises. Members are matched by the directory
    name (<slug>-envelope/) first and the full <root> prefix second, so a
    member under a foreign directory with the same suffix is refused by the
    shape rule rather than silently ignored.

    `repo`/`root` are parameters (not this module's own globals) so a
    driver's unit tests can point them at a throwaway copy, the same
    contract as stale_inputs().
    """
    m = json.load(open(os.path.join(repo, "signoff", "sg13g2-ldo.json")))
    ent = (m.get("evidence") or {}).get("5")
    if ent is None:
        return None, None
    members = ent if isinstance(ent, list) else [ent]
    mine = [x for x in members if isinstance(x, dict)
            and f"{slug}-envelope/" in str(x.get("file", ""))]
    if not mine:
        return None, None
    if len(mine) > 1:
        raise Error(f"signoff item 5 cites {len(mine)} {slug}-envelope records; "
                    "exactly one is expected")
    ent = mine[0]
    rows = ent.get("rows")
    if rows != [row_id]:
        raise Error(f"signoff item 5's {slug}-envelope citation declares rows "
                    f"{rows!r}, not [{row_id!r}] -- the envelope grades that "
                    "row and no other")
    want = os.path.relpath(root, repo).replace(os.sep, "/") + "/"
    rel = str(ent.get("file", ""))
    rid = rel[len(want):-len("/report.json")]
    if not rel.startswith(want) or not rel.endswith("/report.json") \
            or not rid or "/" in rid:
        raise Error(f"signoff item 5 cites {rel!r}; the {slug}-envelope citation "
                    f"must be {want}<record-id>/report.json")
    return rid, ent.get("content_hash")


def check_item5_citation(repo, root, row_id, slug, summaries, problems,
                         stale_inputs_fn, require_standard_solver_profile=False):
    """The signoff-manifest half of a driver's `check` (#358): resolve THIS
    driver's item-5 member and refuse a citation that is not the committed,
    `definitive`, non-`probe` record its `content_hash` pins.

    Why this is driver-side and not left to `klt signoff`: the grader pins
    `tb.spice`, and a `--probe` record (or a row-7 tight-tolerance pair,
    whose tolerances live in request.json, not the netlist) shares that
    byte-identical file with the full matrix, so the grader's own checks
    cannot tell a probe from the definitive matrix. `summaries` is the
    driver's {record_id: summary} over its committed records -- a record
    missing from it is not committed; `stale_inputs_fn(rid)` is the
    driver's own freshness wrapper; `require_standard_solver_profile`
    (row 7) additionally refuses a citation of the paired sensitivity
    record instead of the standard matrix it measured.

    Returns the cited record id, or None when item 5 cites no record under
    `root` -- legal: the row-5/row-7 members land in their own PR (#318)
    and the check must pass both before and after they do. A malformed
    member is appended to `problems` (so the whole check's findings print
    together), never silently treated as uncited.
    """
    try:
        cited, pinned = cited_item5_record(repo, root, row_id, slug)
    except Error as exc:
        problems.append(str(exc))
        return None
    if cited is None:
        print(f"{slug}_envelope: signoff item 5 cites no {slug}-envelope record; "
              "records checked for self-consistency only.", file=sys.stderr)
        return None
    if cited not in summaries:
        problems.append(f"signoff item 5 cites record {cited}, which is not committed")
        return cited
    summ = summaries[cited]
    tb = sha256_file(os.path.join(root, cited, "tb.spice"))
    if pinned != "sha256:" + tb:
        problems.append(f"signoff item 5 content_hash {pinned} != sha256:{tb} "
                        f"(the cited record's tb.spice)")
    problems += stale_inputs_fn(cited)
    if summ is None or not summ["definitive"]:
        problems.append(f"signoff item 5 cites record {cited}, whose summary is not "
                        "definitive; an incomplete or failing matrix must stay uncited")
    elif summ["probe"]:
        problems.append(f"signoff item 5 cites probe record {cited}")
    if require_standard_solver_profile:
        try:
            with open(os.path.join(root, cited, "provenance.json")) as f:
                profile = json.load(f).get("solver_profile", "standard")
        except (OSError, ValueError) as exc:
            problems.append(f"signoff item 5 cites record {cited}: cannot read its "
                            f"solver profile ({exc})")
            profile = None
        if profile != "standard":
            problems.append(f"signoff item 5 cites record {cited}, whose solver_profile "
                            f"is {profile!r}, not 'standard'; a tight-tolerance pair "
                            "measures observed solver sensitivity and is never the "
                            "graded matrix a citation pins")
    return cited
