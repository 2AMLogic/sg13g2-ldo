#!/usr/bin/env bash
# Two-injection (Middlebrook) loop-gain comparison campaign (issue #135).
#
#   sim/ldo-cmos5l-pvt-sweep/run_loopgain2.sh                    # batch fleet
#   sim/ldo-cmos5l-pvt-sweep/run_loopgain2.sh --validate         # local, nominal only
#   sim/ldo-cmos5l-pvt-sweep/run_loopgain2.sh --loopgain-ac-max=10g
#
# Operating point + PVT-point restriction (issue #218, DR-0015 E2):
#   --load-ma=F    --cout-uf=F    --esr-ohm=F    (default: legacy 1 / 1 / 0)
#   --only-point=<corner>_<temp>c_r<rlabel>      (e.g. ff_-40c_rwcs)
#   --experiment=e2                               (DR-0015 E2 framing, P3+P6)
#
# A focused campaign (NOT another full sweep): at every point of the same
# 45-point PVT grid as record 20261011-070111-5391c68 (5 MOS corners x
# 3 temperatures x 3 resistor corners, legacy operating point 1 mA / 1 uF /
# 0 ohm, EN tied to VIN), it runs THREE decks through the SAME batch-backend
# path as run_sweep.sh --batch:
#
#   loopgain_ctl_<point>   tb_loopgain_cmos5l.spice.tmpl   single-injection
#                          CONTROL on today's design bytes: the like-for-like
#                          baseline (the historical record's trace is also
#                          cross-checked in the record md) and the validation
#                          target the two-injection reconstruction must
#                          reproduce in-band.
#   loopgain2v_<point>     tb_loopgain2v_cmos5l.spice.tmpl  voltage injection:
#                          the same break, exporting the RAW COMPLEX probe
#                          responses v(fb), v(fbamp).
#   loopgain2i_<point>     tb_loopgain2i_cmos5l.spice.tmpl  current injection:
#                          loop intact behind a 0 V ammeter, shunt AC current
#                          into the driven side (FBAMP).
#
# loopgain2.py then reconstructs Middlebrook's general (bilateral) loop gain
# T = (Tv*Ti - 1)/(Tv + Ti + 2) per frequency (Tv = -v(fb)/v(fbamp),
# Ti = -i_m/(1 + i_m); L = T in this repo's convention), bounds its
# export-rounding resolution per frequency, validates every point against
# its control under the tolerances stated in loopgain2.py's header, writes
# the RESOLVED PREFIX of each trace in the classic 4-column layout, and
# emits the comparison CSV + diagnostics JSON + record md.
# row10_loopgain2.py classifies the traces under the UNCHANGED DR-0014
# rules (a trace truncated below the ceiling is reported ambiguous).
# Nothing here edits a threshold, a ceiling rule or a historical record;
# sim/ stays append-only.
#
# The operating point defaults to the legacy 1 mA / 1 uF / 0 ohm point and
# the grid to all 45 points; a run with NO new arguments renders
# byte-identical decks to the pre-#218 driver (the default literals live in
# loopgain2.py DEFAULT_DECK_LITERALS, sourced through `loopgain2.py op`).
# --load-ma/--cout-uf/--esr-ohm canonicalise through dynamic_doe.py (the
# #64 DoE's own validator; a bad value exits 2). --only-point narrows the
# three nested loops to ONE PVT point (3 decks, matching DR-0015's E2
# pricing), and the ctl-vs-baseline gate then does not apply: its premise
# is the legacy 45-point campaign at the legacy operating point, so it is
# SKIPPED and the record says so (never silently passed, never relaxed).
# --experiment=e2 additionally frames the record as DR-0015's experiment
# E2 (P3 run + the P6 half cited from the committed 45-point record
# 20261012-071449-6a3c1475) and requires DR-0015's exact P3 point/operating
# point, so the record cannot mislabel a different run.
#
# The AC ceiling is the same validated runner input as run_sweep.sh's
# (--loopgain-ac-max / SWEEP_LOOPGAIN_AC_MAX; default here 10g -- the whole
# point of this campaign is the behaviour above the in-band crossing, and
# 10 GHz is the baseline record's axis). ac_sweep.py validates it.
#
# This script never launches a local ngspice GRID: --validate runs exactly
# three single-corner decks at tt/27C (a debug probe, not a grid); the
# 45-point campaign runs only on the batch fleet, and a failed submission is
# reported as such -- never a local fallback.
#
# Environment (same conventions as run_sweep.sh --batch):
#   SWEEP_BATCH_CONCURRENCY    klt requests in flight (default 2)
#   SWEEP_BATCH_PLAN_ONLY      parse + group + print the plan, submit nothing
#   SWEEP_BATCH_REUSE_WORK     an earlier --work dir for byte-identical
#                              request reuse (interruption recovery)
set -euo pipefail

VALIDATE=0
LOOPGAIN_AC_MAX="${SWEEP_LOOPGAIN_AC_MAX:-10g}"
LOAD_MA="" COUT_UF="" ESR_OHM="" ONLY_POINT="" EXPERIMENT=""
for arg in "$@"; do
  case "${arg}" in
    --validate) VALIDATE=1 ;;
    --loopgain-ac-max=*) LOOPGAIN_AC_MAX="${arg#--loopgain-ac-max=}" ;;
    --load-ma=*) LOAD_MA="${arg#--load-ma=}" ;;
    --cout-uf=*) COUT_UF="${arg#--cout-uf=}" ;;
    --esr-ohm=*) ESR_OHM="${arg#--esr-ohm=}" ;;
    --only-point=*) ONLY_POINT="${arg#--only-point=}" ;;
    --experiment=e2) EXPERIMENT="e2" ;;
    -h|--help) sed -n '2,80p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "run_loopgain2.sh: unknown argument '${arg}'" >&2; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${SIM_DIR}/.." && pwd)"
DESIGN_NETLIST="${REPO_ROOT}/design/sg13cmos5l/netlist/ldo_core_cmos5l.spice"
ERRAMP_NETLIST="${REPO_ROOT}/design/sg13cmos5l/netlist/ldo_erramp_cmos5l.spice"

# Validate + canonicalise the ceiling before anything else runs.
LG_AC_MAX="$(python3 "${SCRIPT_DIR}/ac_sweep.py" ceiling "${LOOPGAIN_AC_MAX}")" || {
  echo "run_loopgain2.sh: invalid --loopgain-ac-max / SWEEP_LOOPGAIN_AC_MAX '${LOOPGAIN_AC_MAX}'." >&2
  exit 2
}
EXPECT_ROWS_LG="$(python3 "${SCRIPT_DIR}/ac_sweep.py" rows "${LG_AC_MAX}")"
LG_AC_LINE="$(python3 "${SCRIPT_DIR}/ac_sweep.py" line "${LG_AC_MAX}")"

# Operating point (issue #218): canonicalise + validate through
# dynamic_doe.py via loopgain2.py's `op` subcommand -- there is no second
# validator to drift, and a bad value exits 2 before anything renders.
OP_FIELDS="$(python3 "${SCRIPT_DIR}/loopgain2.py" op \
  ${LOAD_MA:+--load-ma "${LOAD_MA}"} ${COUT_UF:+--cout-uf "${COUT_UF}"} \
  ${ESR_OHM:+--esr-ohm "${ESR_OHM}"})" || {
  echo "run_loopgain2.sh: invalid --load-ma/--cout-uf/--esr-ohm value (see above)." >&2
  exit 2
}
# One field per line: legacy, token, display, LOAD_A, COUT_F, COUT_BOTTOM,
# ESR_OHM_NET, ESR_LINE. Default literals come from loopgain2.py's
# DEFAULT_DECK_LITERALS, so the no-arguments run renders byte-identical decks.
{
  read -r OP_IS_LEGACY; read -r OP_TOKEN; read -r OP_DISPLAY
  read -r LOAD_A; read -r COUT_F; read -r COUT_BOTTOM; read -r ESR_OHM_NET
  read -r ESR_LINE
} <<< "${OP_FIELDS}"
echo "run_loopgain2.sh: operating point ${OP_DISPLAY} (${OP_TOKEN}); LOAD_A=${LOAD_A} COUT_F=${COUT_F} ESR=${ESR_OHM_NET}"
# The ceiling contract (issue #128) is asserted by ac_sweep.py itself, once,
# for every caller (#236 de-duplicated the second grep copy that used to
# live here -- same delegation pattern as the --check-topology call below).
for tmpl in loopgain loopgain2v loopgain2i; do
  python3 "${SCRIPT_DIR}/ac_sweep.py" check-template "${SCRIPT_DIR}/testbench/tb_${tmpl}_cmos5l.spice.tmpl" || exit 3
done

# The three templates must still mirror ldo_core_cmos5l (positive assertion,
# cheap, no PDK). The negative controls live in run_sweep.sh
# --check-topology-guard (CI).
"${SCRIPT_DIR}/run_sweep.sh" --check-topology

export PDK=ihp-sg13cmos5l
# shellcheck source=/dev/null
source "${SIM_DIR}/env.sh"
# shellcheck source=/dev/null
source "${SIM_DIR}/tools/preflight.sh"

if [[ -z "${PDK_ROOT:-}" || ! -d "${PDK_ROOT}/${PDK}/libs.tech/ngspice" ]]; then
  echo "run_loopgain2.sh: no resolvable ${PDK} install -- see sim/env.sh output above." >&2
  exit 3
fi
OSDI_DIR="${SG13G2_OSDI_DIR}"

if [[ ! -f "${DESIGN_NETLIST}" || ! -f "${ERRAMP_NETLIST}" ]]; then
  echo "run_loopgain2.sh: design netlists not found -- regenerate them first:" >&2
  echo "run_loopgain2.sh:   python3 design/netlist.py --design sg13cmos5l" >&2
  exit 3
fi

# Rendering (#236): the SAME renderer run_sweep.sh's gen_netlist and
# --check-env use -- sim/tools/render_deck.py, with the substitution set
# gen_netlist applies. The operating point comes from the canonicalised
# LOAD_A/COUT_F/COUT_BOTTOM/ESR_LINE variables above: the default path
# holds the legacy literals (1 mA / 1 uF / 0 ohm; ESR=0 comment byte-for-
# byte the pre-#218 deck), an override holds dynamic_doe's canonical
# syntax. The control bench reuses the single-injection template verbatim;
# only its point-id prefix (loopgain_ctl_) differs, so the three benches'
# exports never collide in one corners dir.
render_deck() {  # <bench> <mos_section> <res_section> <temp> <out> <csv>
  local bench="$1" mos="$2" res="$3" temp="$4" out="$5" csv="$6"
  local tmpl="tb_${bench}_cmos5l.spice.tmpl"
  [[ "${bench}" == "loopgain_ctl" ]] && tmpl="tb_loopgain_cmos5l.spice.tmpl"
  python3 "${SIM_DIR}/tools/render_deck.py" "${SCRIPT_DIR}/testbench/${tmpl}" "${out}" \
    "PDK_ROOT=${PDK_ROOT}" "PDK=${PDK}" "OSDI_DIR=${OSDI_DIR}" \
    "MOS_SECTION=${mos}" "RES_SECTION=${res}" "CAP_SECTION=cap_typ" \
    "TEMP=${temp}" "LG_AC_MAX=${LG_AC_MAX}" "CC_W=170u (nominal)" \
    "DESIGN_NETLIST=${DESIGN_NETLIST}" "LOAD_A=${LOAD_A}" "COUT_F=${COUT_F}" \
    "COUT_BOTTOM=${COUT_BOTTOM}" \
    "ESR_LINE=${ESR_LINE}" \
    "AC_CSV=${csv}"
}

CORNERS=(tt ss ff sf fs)
TEMPS=(-40 27 125)
RES_LABELS=(typ bcs wcs)
BENCHES=(loopgain_ctl loopgain2v loopgain2i)

# PVT-point restriction (issue #218): narrow the three nested loops to ONE
# grid point (<corner>_<temp>c_r<rlabel>, e.g. DR-0015's P3
# ff_-40c_rwcs) so a single-point campaign is 3 decks, not 135 -- DR-0015
# priced E2 at exactly that. The completeness loop and the queued-point
# count below read the same narrowed arrays.
if [[ -n "${ONLY_POINT}" ]]; then
  ONLY_RLABEL="${ONLY_POINT##*_}"; ONLY_RLABEL="${ONLY_RLABEL#r}"   # r<wlabel> -> <wlabel>
  ONLY_HEAD="${ONLY_POINT%_*}"
  ONLY_TEMP="${ONLY_HEAD##*_}"; ONLY_TEMP="${ONLY_TEMP%c}"
  ONLY_CORNER="${ONLY_HEAD%_*}"
  if [[ " ${CORNERS[*]} " != *" ${ONLY_CORNER} "* \
     || " ${TEMPS[*]} " != *" ${ONLY_TEMP} "* \
     || " ${RES_LABELS[*]} " != *" ${ONLY_RLABEL} "* ]]; then
    echo "run_loopgain2.sh: --only-point='${ONLY_POINT}' is not a grid point" >&2
    echo "run_loopgain2.sh:   (want <corner>_<temp>c_r<rlabel>, e.g. ff_-40c_rwcs)" >&2
    exit 2
  fi
  CORNERS=("${ONLY_CORNER}")
  TEMPS=("${ONLY_TEMP}")
  RES_LABELS=("${ONLY_RLABEL}")
fi
N_GRID_POINTS=$(( ${#CORNERS[@]} * ${#TEMPS[@]} * ${#RES_LABELS[@]} ))

# DR-0015 experiment E2 framing (issue #218): the record's side-by-side
# table and title. Requires the brief's exact P3 point and operating point
# (DR-0015's six-points table), so a different run cannot be mislabelled.
if [[ "${EXPERIMENT}" == "e2" ]]; then
  if [[ -z "${ONLY_POINT}" || "${OP_IS_LEGACY}" != "False" ]]; then
    echo "run_loopgain2.sh: --experiment=e2 needs --only-point and a non-legacy operating point" >&2
    exit 2
  fi
  if [[ "${ONLY_POINT}" != "ff_-40c_rwcs" || "${OP_TOKEN}" != "i50000ua_c330nf_e0mohm" ]]; then
    echo "run_loopgain2.sh: --experiment=e2 is DR-0015's P3 (ff_-40c_rwcs, 50 mA, 0.33 uF, 0 mohm)," >&2
    echo "run_loopgain2.sh:   got --only-point=${ONLY_POINT} at ${OP_TOKEN}" >&2
    exit 2
  fi
fi
# Columns each bench's wrdata export promises (screening; loopgain2.py
# re-validates the content on reconstruction).
declare -A BENCH_COLS=( [loopgain_ctl]=4 [loopgain2v]=8 [loopgain2i]=4 )

screen_point() {  # <point_id> -- exit 0 iff log clean AND export complete
  local point_id="$1"
  local log="${CORNERS_OUT}/${point_id}.log"
  local csv="${CORNERS_OUT}/${point_id}_ac.csv"
  local bench="${point_id%%_[a-z][a-z]_*}"
  [[ -f "${log}" ]] || return 1
  # singular matrix: the shared single-pass predicate (singular_screen.py,
  # issue #383), same rule as run_sweep.sh's screen.
  if grep -qiE "Unable to find definition of model|couldn't be loaded|Unknown model type|fatal error|gmin stepping failed|no convergence|iteration limit reached" "${log}" \
     || ! python3 "${SCRIPT_DIR}/singular_screen.py" check-log "${log}"; then
    return 1
  fi
  python3 "${SCRIPT_DIR}/loopgain2.py" check-export "${csv}" "${BENCH_COLS[${bench}]}" "${LG_AC_MAX}" || return 1
  return 0
}

# --------------------------------------------------------------------------- #
# --validate: three single-corner decks at tt/27C, run LOCALLY (a debug
# probe, not a grid), reconstructed and checked against the stated
# tolerances BEFORE any fleet submission. Also proves the DC operating point
# is unchanged across the three benches (the op echo each deck writes).
# --------------------------------------------------------------------------- #
if [[ ${VALIDATE} -eq 1 ]]; then
  if ! "${SIM_DIR}/tools/build-osdi.sh" --check >/dev/null 2>&1; then
    echo "run_loopgain2.sh: OSDI models missing/unloadable -- run PDK=${PDK} sim/tools/build-osdi.sh first." >&2
    exit 3
  fi
  command -v ngspice >/dev/null 2>&1 || { echo "run_loopgain2.sh: ngspice not on PATH." >&2; exit 3; }
  TMP="$(mktemp -d)"
  trap 'rm -rf "${TMP}"' EXIT
  echo "run_loopgain2.sh: --validate: three tt/27C decks at ${LG_AC_LINE} in ${TMP}"
  for bench in "${BENCHES[@]}"; do
    pid="val_${bench}"
    render_deck "${bench}" mos_tt res_typ 27 "${TMP}/${pid}.spice" "${TMP}/${pid}_ac.csv"
    ngspice -b "${TMP}/${pid}.spice" > "${TMP}/${pid}.log" 2>&1 || {
      echo "run_loopgain2.sh: --validate: ngspice FAILED on ${pid} -- see ${TMP}/${pid}.log" >&2
      exit 1
    }
    rows="$(wc -l < "${TMP}/${pid}_ac.csv")"
    [[ ${rows} -eq ${EXPECT_ROWS_LG} ]] || {
      echo "run_loopgain2.sh: --validate: ${pid}: ${rows} rows, expected ${EXPECT_ROWS_LG}" >&2
      exit 1
    }
  done
  # DC operating-point identity, reconstruction and the stated tolerance
  # checks (loopgain2.py is strict).
  python3 "${SCRIPT_DIR}/loopgain2.py" validate-probe --dir "${TMP}"
  echo "run_loopgain2.sh: --validate OK (all loopgain2.py tolerances held)"
  exit 0
fi

# --------------------------------------------------------------------------- #
# batch campaign: render + queue 45 x 3 decks, submit via batch_backend.py,
# screen, reconstruct, compare, classify, write the record.
# --------------------------------------------------------------------------- #
[[ -f "${OSDI_DIR}/psp103.osdi" ]] || {
  echo "run_loopgain2.sh: ${OSDI_DIR}/psp103.osdi missing -- run PDK=${PDK} sim/tools/build-osdi.sh first." >&2
  exit 3
}
command -v klt >/dev/null 2>&1 || { echo "run_loopgain2.sh: klt not on PATH." >&2; exit 3; }

REPO_GIT_SHA="$(cd "${REPO_ROOT}" && git rev-parse --short HEAD 2>/dev/null || echo unknown)"
RECORD_ID="$(date -u +%Y%m%d-%H%M%S)-${REPO_GIT_SHA}"
EXPERIMENT_DIR="${SCRIPT_DIR}"
SNAPSHOTS_OUT="${EXPERIMENT_DIR}/netlist-snapshots/${RECORD_ID}"
CORNERS_OUT="${EXPERIMENT_DIR}/corners/${RECORD_ID}"
RECORDS_DIR="${EXPERIMENT_DIR}/records"
EVIDENCE_DIR="${EXPERIMENT_DIR}/evidence/${RECORD_ID}"
CMP_CSV="${RECORDS_DIR}/${RECORD_ID}.loopgain2.csv"
CMP_JSON="${EVIDENCE_DIR}/loopgain2-report.json"
MD_OUT="${RECORDS_DIR}/${RECORD_ID}.loopgain2.md"
mkdir -p "${SNAPSHOTS_OUT}" "${CORNERS_OUT}" "${EVIDENCE_DIR}"

# The campaign's shape, committed next to the raw exports (issue #218): the
# record md and the row10 wrapper read their conditions, point count and
# producer pins from here -- a restricted or non-legacy campaign must not be
# described by the legacy 45-point strings.
# Fixed positional arguments, empty strings kept: the driver's own parsed
# values (ONLY_POINT, EXPERIMENT, and the raw --load-ma/--cout-uf/--esr-ohm
# the op subcommand already validated) are passed straight through, with no
# flag re-parsing that could drop an empty value and shift the pairing.
python3 "${SCRIPT_DIR}/loopgain2.py" write-campaign --out "${EVIDENCE_DIR}/campaign.json" \
  --only-point="${ONLY_POINT}" --experiment="${EXPERIMENT}" \
  --load-ma="${LOAD_MA}" --cout-uf="${COUT_UF}" --esr-ohm="${ESR_OHM}"

BATCH_WORK="$(mktemp -d "${TMPDIR:-/tmp}/ldo-cmos5l-loopgain2.XXXXXX")"
BATCH_QUEUE="${BATCH_WORK}/queue.tsv"
: > "${BATCH_QUEUE}"

for corner in "${CORNERS[@]}"; do
  for temp in "${TEMPS[@]}"; do
    for rlabel in "${RES_LABELS[@]}"; do
      mos_section="mos_${corner}"
      res_section="res_${rlabel}"
      for bench in "${BENCHES[@]}"; do
        point_id="${bench}_${corner}_${temp}c_r${rlabel}"
        netlist="${SNAPSHOTS_OUT}/${point_id}.spice"
        csv="${CORNERS_OUT}/${point_id}_ac.csv"
        render_deck "${bench}" "${mos_section}" "${res_section}" "${temp}" "${netlist}" "${csv}"
        printf '%s\t%s\n' "${point_id}" "${netlist}" >> "${BATCH_QUEUE}"
      done
    done
  done
done
echo "run_loopgain2.sh: queued $(wc -l < "${BATCH_QUEUE}") points (${#BENCHES[@]} benches x ${N_GRID_POINTS} grid points) at ${LG_AC_LINE}, ${OP_DISPLAY}"

if [[ -n "${SWEEP_BATCH_PLAN_ONLY:-}" ]]; then
  python3 "${SCRIPT_DIR}/batch_backend.py" run --queue "${BATCH_QUEUE}" \
    --corners-out "${CORNERS_OUT}" --work "${BATCH_WORK}" --osdi-dir "${OSDI_DIR}" \
    --submit-concurrency "${SWEEP_BATCH_CONCURRENCY:-2}" --plan-only
  echo "run_loopgain2.sh: SWEEP_BATCH_PLAN_ONLY set -- plan printed, nothing submitted;" >&2
  echo "run_loopgain2.sh: delete ${SNAPSHOTS_OUT} and ${CORNERS_OUT} by hand." >&2
  exit 0
fi

batch_rc=0
python3 "${SCRIPT_DIR}/batch_backend.py" run \
  --queue "${BATCH_QUEUE}" --corners-out "${CORNERS_OUT}" \
  --work "${BATCH_WORK}" --osdi-dir "${OSDI_DIR}" \
  --submit-concurrency "${SWEEP_BATCH_CONCURRENCY:-2}" \
  ${SWEEP_BATCH_REUSE_WORK:+--reuse-work "${SWEEP_BATCH_REUSE_WORK}"} || batch_rc=$?
if [[ ${batch_rc} -ne 0 ]]; then
  echo "run_loopgain2.sh: batch_backend.py exited ${batch_rc}; the affected points are screened as FAILED below." >&2
fi
if [[ -f "${CORNERS_OUT}/_batch/backend.env" ]]; then
  # shellcheck source=/dev/null
  source "${CORNERS_OUT}/_batch/backend.env"
  NGSPICE_VERSION="${BATCH_NGSPICE_VERSION} (EDA batch fleet runner, klt ${BATCH_RUNNER_KLT})"
else
  NGSPICE_VERSION="unknown (no backend.env: the submission failed)"
fi

total=0
passed=0
failed_points=()
while IFS=$'\t' read -r point_id _netlist; do
  total=$((total + 1))
  if screen_point "${point_id}"; then
    passed=$((passed + 1))
  else
    echo "run_loopgain2.sh: FAILED ${point_id} -- see ${CORNERS_OUT}/${point_id}.log" >&2
    failed_points+=("${point_id}")
  fi
done < "${BATCH_QUEUE}"

if [[ ${passed} -eq 0 ]]; then
  echo "run_loopgain2.sh: no points passed screening -- refusing to reconstruct or write a record." >&2
  exit 1
fi

# --- Reconstruction + per-point comparison (loopgain2.py) ------------------- #
report_rc=0
python3 "${SCRIPT_DIR}/loopgain2.py" report \
  --corners-dir "${CORNERS_OUT}" --ceiling "${LG_AC_MAX}" \
  --out-csv "${CMP_CSV}" --out-json "${CMP_JSON}" || report_rc=$?
if [[ ${report_rc} -ne 0 ]]; then
  echo "run_loopgain2.sh: loopgain2.py report FAILED (${report_rc}); the record md is still written below," >&2
  echo "run_loopgain2.sh: marking every invalid point in it. This campaign is NOT clean evidence." >&2
fi

# --- Cross-check the control against the HISTORICAL baseline record --------- #
# The campaign's own control is the like-for-like comparison baseline. The
# committed 20261011-070111-5391c68 trace at the same point additionally
# ties this run to the historical evidence: same design bytes (sha256s
# below), same PDK pin, same analysis line, so the two single-injection
# traces must agree to solver/reduction precision. Reported (max over the
# whole axis, all 45 points); > 1 dB would mean the historical comparison
# is NOT like-for-like and fails the campaign loudly.
#
# The gate applies ONLY to the legacy 45-point campaign at the legacy
# operating point (issue #218): a restricted or non-legacy run violates its
# stated premise, so it is SKIPPED -- visibly, into the record -- never
# silently passed and never relaxed. A single-point run additionally
# records the informational same-point comparison against the newest
# committed single-injection trace at the same PVT corner AND operating
# point (the #64 dynamic-doe campaigns'); that number is context, not a
# gate, and carries its known cross-vintage cause.
BASELINE_CMP_JSON="${EVIDENCE_DIR}/ctl-vs-baseline.json"
baseline_rc=0
python3 "${SCRIPT_DIR}/loopgain2.py" ctl-vs-baseline \
  --corners-dir "${CORNERS_OUT}" --out-json "${BASELINE_CMP_JSON}" \
  --only-point="${ONLY_POINT}" \
  --load-ma="${LOAD_MA}" --cout-uf="${COUT_UF}" --esr-ohm="${ESR_OHM}" || baseline_rc=$?
if [[ ${baseline_rc} -ne 0 ]]; then
  echo "run_loopgain2.sh: the control does NOT match the historical baseline record -- see ${BASELINE_CMP_JSON}" >&2
  exit 1
fi

# --- DR-0014 classification of the reconstructed traces (unchanged rules) --- #
# Runs BEFORE the record md (issue #218): an E2 campaign's md cites this
# step's row10-margins outputs for its side-by-side table.
row10_rc=0
python3 "${SCRIPT_DIR}/row10_loopgain2.py" --record "${RECORD_ID}" || row10_rc=$?
if [[ ${row10_rc} -ne 0 ]]; then
  echo "run_loopgain2.sh: row10_loopgain2.py classification FAILED" >&2
  exit 1
fi

# --- Record md --------------------------------------------------------------- #
# Generated offline from the committed files only (loopgain2.py record-md),
# so `loopgain2.py check` can byte-compare it.
if ! python3 "${SCRIPT_DIR}/loopgain2.py" record-md --record "${RECORD_ID}"; then
  echo "run_loopgain2.sh: record md generation FAILED" >&2
  exit 1
fi

echo "run_loopgain2.sh: record ${RECORD_ID}: ${passed}/${total} points passed screening (${NGSPICE_VERSION});"
echo "run_loopgain2.sh:   comparison ${CMP_CSV}"
echo "run_loopgain2.sh:   record     ${MD_OUT}"
echo "run_loopgain2.sh:   evidence   ${EVIDENCE_DIR}/row10-margins.{csv,json,md}"

if [[ ${#failed_points[@]} -gt 0 || ${batch_rc} -ne 0 || ${report_rc} -ne 0 ]]; then
  exit 1
fi
exit 0
