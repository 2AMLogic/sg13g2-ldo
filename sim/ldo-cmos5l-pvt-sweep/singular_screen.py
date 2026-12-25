#!/usr/bin/env python3
"""Single-pass ngspice log screen for the PVT drivers.

A failure to load a model, converge or write a vector rejects the point.

ngspice prints `Warning: singular matrix:` while the solver walks its own
convergence-aid ladder (source stepping -> dynamic gmin stepping); it is
routinely followed by `Dynamic gmin stepping completed` and a fully
converged analysis, so treating it as fatal would discard good points (the
#31 grid recovered 9 of 135 this way). An unrecovered singular matrix has no
`Warning:` prefix and fails the point.

The two-grep pipeline this replaces
(`grep -iE "singular matrix" LOG | grep -qivE "^[[:space:]]*Warning:"`)
read the log twice, and the second grep exits on the FIRST fatal line: on a
log with one unrecovered line followed by a long run of recovered warnings
(the fleet worker's 100k-line tail), the first grep is still writing when
the pipe closes, dies of SIGPIPE (141), and every driver's `pipefail` makes
the pipeline's status non-zero -- which the `if` around it reads as "no
fatal match". The point is then accepted in error. One process reading the
file once cannot misreport either way, and a readable log is required: a
missing or unreadable log rejects the point too.

    python3 singular_screen.py check-log LOG
        exit 0 -- no fatal signature in LOG
        exit 1 -- LOG carries a fatal signature; the offending line is on stderr
        exit 2 -- LOG is unreadable (or the invocation is malformed)

Offline, stdlib-only, no PDK, no simulator. Pinned by the T1 item 9
inventory with its companion test_singular_screen.py.
"""
import re
import sys
from typing import NamedTuple

# The recoverable form's prefix: case-insensitive, optionally indented
# `Warning:` -- byte-faithful to the second grep's
# `^[[:space:]]*Warning:` (with -i) so sharing the check moves no verdict
# on any log the two-grep form already judged.
_WARNED = re.compile(r"[ \t\r\f\v]*warning:", re.IGNORECASE)
_SINGULAR = re.compile(r"singular matrix", re.IGNORECASE)
_FATAL = re.compile(
    r"Unable to find definition of model|couldn't be loaded|Unknown model type|"
    r"osdi_load_failed|fatal error|gmin stepping failed|no convergence|"
    r"iteration limit reached|no writable vector", re.IGNORECASE)


class LogProblem(NamedTuple):
    code: int
    reason: str  # Stable, path-independent reason for campaign records.
    message: str  # Diagnostic for the CLI.


def fatal_reason(line):
    if _FATAL.search(line):
        return "fatal signature in log"
    if _SINGULAR.search(line) and not _WARNED.match(line):
        return "unrecovered singular matrix"
    return None


def screen(path):
    """Return the first fatal line or read error, or None for a clean log."""
    try:
        # Match the drivers' grep: only LF starts a new log line.
        with open(path, "r", encoding="utf-8", errors="replace", newline="\n") as fh:
            for lineno, line in enumerate(fh, 1):
                reason = fatal_reason(line)
                if reason:
                    return LogProblem(1, reason, f"{path}:{lineno}: {reason}: {line.strip()}")
    except OSError as exc:
        reason = "no log" if isinstance(exc, FileNotFoundError) else "unreadable log"
        return LogProblem(2, reason, f"{path}: unreadable log: {exc}")
    return None


def main(argv):
    if len(argv) == 3 and argv[1] == "check-log":
        verdict = screen(argv[2])
        if verdict is None:
            return 0
        print(f"singular_screen.py: {verdict.message}", file=sys.stderr)
        return verdict.code
    print("usage: singular_screen.py check-log <log>   "
          "(exit 0 clean, 1 fatal, 2 unreadable)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
