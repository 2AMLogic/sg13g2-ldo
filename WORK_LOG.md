# Work Log

Chronological record of recently merged pull requests and closed issues, maintained by the Loom Guide role.

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)
- [2026-09](work_log/WORK_LOG_2026-09.md)

## Entries

### 2026-12-31

- **Issue #529** (closed): SG13CMOS5L core: pass-gate |Vsg| exceeds the 3.3 V HV rating at VIN 3.63 V
- **PR #531**: SG13CMOS5L: clamp the pass-gate source-gate voltage under the 3.3 V HV rating (#529)

### 2026-12-29

- **PR #526**: chore(loom): resync installed Loom to v0.20.203
- **Issue #56** (closed as not planned): Monte Carlo: klt yield evidence for the statistical ratified spec rows (T1 item 6)
- **PR #524**: chore(loom): resync installed Loom to v0.20.200

### 2026-12-28

- **PR #523**: chore(loom): resync installed Loom to v0.20.199
- **Issue #522** (closed as not planned): SG13CMOS5L records use an rhigh model that does not match the recorded PDK commit
- **PR #521**: chore(loom): resync installed Loom to v0.20.196

### 2026-12-26

- **PR #517**: chore(loom): resync installed Loom to v0.20.187
- **PR #516**: evidence(sim): record the row 2 output-accuracy corner envelope (klt sim pass, 45/45)
- **PR #514**: chore(loom): resync installed Loom to v0.20.186
- **Issue #509** (closed): Add a graded klt sim corner envelope for DR-0007 row 2, output accuracy (T1 item 5)

### 2026-12-25

- **PR #513**: chore(loom): resync installed Loom to v0.20.184
- **PR #512**: feat: grade the row 2 output window at all eight regulation biases
- **PR #510**: fix(sim): share ngspice failure signatures across PVT point screens
- **Issue #502** (closed): Route every PVT point screen through one shared log predicate (run_e1op.sh misses the singular-matrix check)

### 2026-12-24

- **PR #507**: chore(loom): resync installed Loom to v0.20.176
- **PR #505**: fix(sim): use the shared singular-matrix screen in the E1 and dropout drivers
- **PR #475**: fix: load startup OSDI models through the runner and gate collection
- **Issue #504** (closed): Use the shared singular-matrix screen in run_e1op.sh and dropout_campaign.py
- **Issue #330** (closed): sim: startup_campaign.py still emits the deck-side pre_osdi preamble retired from batch_backend.py in #313
- **Issue #476** (closed): Run one nominal startup corner on the batch fleet for PR #475

### 2026-12-23

- **PR #481**: Bump Repo Skills 0.29.20 -> 0.29.29

### 2026-12-22

- **PR #494**: fix: reject XCc geometry overrides after quoted and braced values
- **PR #496**: refactor: share the unreadable-request gate rule across row drivers
- **PR #498**: fix: end the XCc card's lines where ngspice ends them
- **PR #489**: fix: accept a backslash inside an inline comment on the XCc card
- **PR #491**: fix: reject hidden ngspice continuations at the XCc card
- **PR #483**: refactor: share the XCc width substitution guard across PVT, E3, E4
- **PR #485**: refactor: consolidate the Cout-ESR wiring rule into esr_deck
- **PR #486**: chore(loom): resync installed Loom to v0.20.165
- **PR #480**: chore(loom): resync installed Loom to v0.20.164
- **Issue #492** (closed): XCc width guard accepts a second width glued to a closing quote or brace
- **Issue #499** (closed): Pin the form-feed-in-quoted-annotation XCc refusal that only the #494+#498 merge produces
- **Issue #490** (closed): Share the rule for which row-envelope checks run when a request is unreadable
- **Issue #495** (closed): XCc width guard accepts a second width behind a form feed, vertical tab or carriage return
- **Issue #497** (closed): XCc width guard accepts a second width on a continuation line behind a control character
- **Issue #487** (closed): XCc width guard rejects a backslash inside an inline SPICE comment
- **Issue #488** (closed): XCc width guard accepts a width continued from a comment line ending in two backslashes
- **Issue #482** (closed): sim: share the XCc width substitution guard across PVT, E3 and E4
- **Issue #484** (closed): sim: share Cout ESR wiring across PVT, loop-gain and startup decks

### 2026-12-21

- **PR #478**: docs: refresh the roadmap to 2026-12-21
- **Issue #64** (closed): sim: parameterise loop-gain/PSRR benches over load, Cout and ESR for rows 3, 6, 10 dynamic coverage
- **Issue #343** (closed): Run the strict row-7 Iq evidence pair for PR #322 on a batch-enabled worker
- **Issue #74** (closed): Guard decision review: keep stash-scope:create-redirect flagged
- **Issue #75** (closed): Auditor Capability Request: local Python runtime for cheap validation

### 2026-12-19

- **Issue #313** (closed): sim: replay one loop-gain deck at DR-0015 point P3 on the current batch runner, and retire batch_backend.py's deck-side pre_osdi preamble if it is the cause (klayout-tools#5766 hold on #218 and #219)

### 2026-12-18

- **PR #472**: Bump Repo Skills 0.27.8 -> 0.29.20

### 2026-12-16

- **PR #471**: chore(loom): resync installed Loom to v0.20.144
- **PR #469**: chore(loom): resync installed Loom to v0.20.136

### 2026-12-13

- **PR #467**: chore(loom): resync installed Loom to v0.20.125

### 2026-12-08

- **PR #466**: chore(loom): resync installed Loom to v0.20.112

### 2026-12-07

- **PR #464**: chore(loom): resync installed Loom to v0.20.108
- **PR #463**: chore(loom): resync installed Loom to v0.20.103
- **PR #461**: chore(ci): stop restating live facts in ci.yml comments
- **PR #462**: docs: remove stale .github/workflows/README.md, keep ci.yml header
- **PR #458**: refactor(sim): share one PDK-pin projection helper
- **Issue #460** (closed): Remove two hand-copied live facts from ci.yml comments ("last five jobs" at :85, "t1_met_count 8/11" at :502): both drifted again and each fix costs a signoff regeneration
- **Issue #456** (closed): sim: share one PDK-pin projection helper instead of the row_envelope.py and characterization copies
- **Issue #455** (closed): Discover offline simulation tool tests without per-file CI steps
- **Issue #453** (closed): Parse each row envelope report once per record check
- **Issue #451** (closed): Remove .github/workflows/README.md: second copy of ci.yml's header, stale again after #17's resync
- **PR #457**: chore(ci): discover sim/tools tests instead of per-file steps
- **PR #454**: refactor(sim): parse each row envelope record's JSON once per check
- **PR #452**: chore(loom): resync installed Loom to v0.20.101

### 2026-12-06

- **PR #448**: chore(loom): resync installed Loom to v0.20.95

### 2026-12-05

- **PR #446**: chore(loom): resync installed Loom to v0.20.92

### 2026-12-04

- **PR #445**: Install Repo Skills 0.27.8
- **PR #443**: chore(loom): resync installed Loom to v0.20.87

### 2026-12-03

- **PR #436**: chore(loom): resync installed Loom to v0.20.78
- **PR #434**: refactor: verify Monte Carlo campaign records in one Python process
- **Issue #433** (closed): sim/ldo-cmos5l-monte-carlo/run_campaign.sh: move inline check heredoc, python3 -c loop, and temp-dir diffing into crosscheck.py --check
- **PR #432**: refactor: move layout/run_flow.sh inline Python into flow_checks.py
- **Issue #428** (closed): layout/run_flow.sh: move all 11 inline PY heredocs into a tested sibling CLI helper

### 2026-12-02

- **PR #426**: refactor: centralize E1, E3 and E4 sweep setup and validation in Python
- **Issue #425** (closed): sim/ldo-cmos5l-pvt-sweep: move remaining 7 PYEOF heredocs, duplicate point tables, and test_ccprobe import out of run_e1op.sh, run_ccprobe.sh, and run_e4.sh
- **PR #424**: refactor: move run_loopgain2.sh inline Python into loopgain2.py subcommands
- **Issue #422** (closed): sim/ldo-cmos5l-pvt-sweep/run_loopgain2.sh: move 5 inline PYEOF heredocs and 7 python3 -c snippets into loopgain2.py
- **PR #419**: test: seed negative-control setups with copies of the committed reports
- **Issue #417** (closed): Reuse committed characterization reports in negative-control setup

### 2026-12-01

- **PR #409**: chore(loom): resync installed Loom to v0.20.59

### 2026-11-30

- **PR #405**: chore: resync installed Loom surfaces

### 2026-11-27

- **PR #401**: docs: correct the README T1 count after post-layout verification
- **PR #403**: refactor: use the shared deck renderer and width table for E3
- **Issue #402** (closed): sim/ldo-cmos5l-pvt-sweep/run_ccprobe.sh: drop the last sed @@TOKEN@@ renderer, inline check-template grep, and 3 PYEOF table queries

### 2026-11-26

- **PR #399**: refactor: extract characterization evidence loaders and row graders
- **Issue #398** (closed): Split sim/characterization/generate.py (2,256 lines) into cohesive sibling modules
- **PR #396**: test: remove scratch dirs left by batch-backend and dropout fixtures
- **Issue #392** (closed): test_batch_backend.py and test_dropout_dr0009.py leave their setUp scratch dirs behind
- **Issue #395** (closed): probe-title
- **PR #393**: fix: remove the loop-gain check's scratch dir after each record
- **Issue #389** (closed): Clean up regenerated traces after the loop-gain reproducibility check
- **PR #380**: refactor: share PDK revision check across E1, E3 and E4 drivers
- **Issue #379** (closed): Share the PDK revision check across the E1, E3 and E4 sweep drivers
- **PR #388**: chore: gitignore the daemon's .loom/account-ranking.* state files
- **PR #385**: fix: share the singular-matrix log screen as one single-pass predicate
- **Issue #386** (closed): .loom/account-ranking.codex is untracked in main and fails check-main-clean.sh (daemon runtime state not gitignored)
- **Issue #383** (closed): Share the singular-matrix log check so long sweep logs cannot hide a fatal match
- **PR #382**: test: share the item-5 citation scratch fixture between the row-5 and row-7 suites
- **Issue #381** (closed): Share the scratch manifest fixture for row 5 and row 7 item 5 citation tests

### 2026-11-24

- **PR #377**: sim: remove duplicated row-7 name lists and unused corner_status_key param
- **PR #375**: refactor: share summarise_corners, echoed-options, selection and CLI helpers across row envelope drivers
- **PR #374**: fix: compose run_flow.sh EXIT traps and gitignore the .klt/ scratch dir
- **PR #370**: sim: consolidate the duplicated sha256-file helpers into sim/tools/file_hash.py
- **PR #371**: docs: disclose row-4 pex model_mismatch and flatten_schematic false for item 7
- **PR #361**: fix: refuse probe and non-definitive item-5 citations in row5/row7 envelope checks
- **PR #368**: refactor(sim): share summarise, summary_files and echoed-options check in row_envelope
- **PR #369**: refactor: share one graded-envelope loader between row-5 and row-7 T1 consumers
- **PR #363**: feat(layout): measure the row-4 pex delta on batch and cite it for T1 item 7
- **PR #357**: fix: quote AC-4 df_ug delta on the gate's baseline denominator in prose
- **PR #356**: fix: neutralize stale operating-point comment in two-injection loop-gain templates
- **PR #353**: sim: run DR-0015 experiment E2 -- two-injection bench at P3 with an operating-pointed run_loopgain2.sh
- **PR #352**: fix: print baseline denominator for ccprobe AC-4 f_ug percentage
- **PR #349**: sim: DR-0020 startup-ramp experiment result (reject) with testbench-local wrapper
- **PR #350**: feat: graded klt sim line/load regulation envelope for DR-0007 row 5
- **Issue #376** (closed): Drop two dead leftovers from the #373 row-envelope extraction (duplicated noload/fullload names, unused corner_status_key)
- **Issue #373** (closed): Dedupe remaining row-agnostic summarise_report, check_echoed_options, selection lookup, and CLI setup across row4/5/7_envelope.py
- **Issue #365** (closed): layout/run_flow.sh: stage 10's EXIT trap replaces the WORK cleanup trap, leaking the scratch tempdir
- **Issue #362** (closed): Consolidate ~10 duplicated sha256 file helpers in sim/ into one
- **Issue #366** (closed): Item-7 disclosure: the row-4 pex report's non-null model_mismatch and flatten_schematic: false are not stated anywhere
- **Issue #358** (closed): signoff: row5/row7_envelope.py check should bind the item-5 citation like row4_envelope.py (probe record is indistinguishable to the grader)
- **Issue #372** (closed): sim: close the file handles in the row-envelope drivers' json.load(open(...)) reads
- **Issue #364** (closed): Dedupe row4/5/7 envelope modules: move summarise/summary_files/echo-check into row_envelope.py
- **Issue #367** (closed): Dedupe load_row7_envelope and load_row5_envelope in sim/characterization/generate.py
- **Issue #312** (closed): Post-layout slice 2: klt pex schematic-vs-extracted delta for ratified row 4 (dropout) and the T1 item 7 citation
- **Issue #354** (closed): Prose in sim/ README and DR-0015 still quotes the AC-4 f_ug delta on the measured denominator (-2.29%) beside the 2% bound
- **Issue #355** (closed): sim: two-injection templates hardcode a 'legacy 1mA / 1uF / 0 ohm point' comment that contradicts an override-point deck
- **Issue #218** (closed): sim: run the two-injection loop-gain bench at DR-0015 point P3 (experiment E2)
- **Issue #348** (closed): ccprobe.py record md prints the AC-4 f_ug delta on a different denominator than the gate that bounds it
- **Issue #314** (closed): sim: run DR-0020's bounded confirm/reject experiment for the row-9 reference-ramp soft start (testbench-local, ~8 points)
- **Issue #319** (closed): Row 5 line/load regulation klt sim envelope (child of #316)

### 2026-11-23

- **PR #338**: sim: run DR-0015 experiment E3 -- Cc-width probe at P3 attributes the class-2 pole to the fixed gate node
- **PR #322**: feat: shared row-envelope module + graded row-7 Iq klt sim envelope (dr0007-row7-iq)
- **PR #347**: fix: refuse a non-string manifest entry name in the writer with StoreError
- **PR #346**: ci: drop the netlist job's duplicate klayout-tools install
- **PR #341**: sim: E4 divider/Cc probe at DR-0015 point P5 (four-point record)
- **PR #344**: fix: mirror the checker's media_type, uri-repo and size rules in the evidence writer
- **Issue #351** (closed): sim: startup_campaign.py still emits the deck-side OSDI preamble that batch_backend.py dropped after #313
- **Issue #219** (closed): sim: f_ug-vs-Cc probe at heavy load, DR-0015 point P3 (experiment E3)
- **Issue #317** (closed): Row 7 Iq envelope: shared row-envelope module and klt sim record (child of #316)
- **Issue #345** (closed): evidence_store: a non-hashable klt manifest `name` escapes put_files as TypeError, not StoreError (residual of the #251/#262/#272 class)
- **Issue #323** (closed): Install the pinned klt release once per netlist and screening CI job
- **Issue #315** (closed): sim: divider/Cc probe at DR-0015 point P5 (experiment E4) to test the rows 3+6+7+10 joint-satisfiability tension
- **Issue #334** (closed): Evidence writer still accepts three checker-only manifest rules (media_type, uri-repo consistency, strict size)
- **PR #340**: refactor: drop test-only dynamic_doe helpers; test the live paths
- **Issue #337** (closed): sim/ldo-cmos5l-pvt-sweep/dynamic_doe.py: remove test-only render_cout_esr, make_op, and to_base_int; test run_sweep.sh and validate_op directly
- **PR #336**: sim: remove unused AXIS_LEVELS constant from dynamic_doe
- **PR #335**: fix: enforce producer values and duplicate names in the evidence writer
- **PR #333**: docs: reword stale ci.yml lint/check:ci comment to the fail-loudly behavior
- **PR #331**: fix: make package.json scripts fail loudly pointing at ci.yml
- **PR #321**: batch backend: drop the deck-side pre_osdi preamble, verify runner-applied osdi_preload (#313)
- **Issue #332** (closed): Stale comment in ci.yml:124-127 calls package.json's lint/check:ci scripts "not configured placeholders"
- **Issue #326** (closed): Use one manifest validator for the evidence writer and CI
- **Issue #229** (closed): Twenty-seven unused module-level constants — four of them claim behaviour they do not have (the dimension #226's scan did not cover)
- **Issue #228** (closed): Remove the placeholder root package.json: five dead scripts that steer agent build-gate detection to a Node toolchain this repo does not have

### 2026-11-22

- **PR #329**: fix: pass CACHE_DIR through the subprocess env in the OSDI test harness
- **Issue #328** (closed): Pass the OSDI fixture cache path safely when TMPDIR contains an apostrophe

### 2026-11-21

- **PR #327**: fix: replace the unusable dpkg-deb recovery recipe with an install instruction
- **Issue #325** (closed): Remove the unusable dpkg-deb recovery recipe from the OSDI build diagnostic

### 2026-11-18

- **PR #310**: ci: report required checks on merge_group and plumb the queue base into the append-only gate
- **Issue #308** (closed): Merge queue: add the merge_group trigger and adapt the PR-metadata gates
- **PR #306**: fix: drop check_artifact_manifests.py verify twin of klt artifact verify
- **Issue #270** (closed): Remove check_artifact_manifests.py verify subcommand: hand-rolled twin of klt artifact verify

### 2026-11-17

- **PR #302**: docs(ci): name both jobs that fetch and cache-key the ihp-sg13cmos5l PDK
- **PR #301**: chore(loom): resync installed Loom to v0.19.1306
- **PR #299**: fix: gate item 9 attestation klt/PDK pins in check_pin_sync.py
- **PR #216**: feat(signoff): attest T1 items 1/9/10 with klt signoff --attest
- **Issue #220** (closed): ci.yml header says the ihp-sg13cmos5l PDK is "fetched only by netlist-check" — pass-device-screening-check fetches it too
- **Issue #298** (closed): Gate item 9's attestation pins (klt / PDK revision) in check_pin_sync.py
- **Issue #199** (closed): T1 grading: attest items 1, 9, 10 with klt signoff --attest instead of hand-rolled inventory envelopes

### 2026-11-16

- **PR #277**: chore(loom): resync installed Loom to v0.19.1302
- **PR #294**: docs: Tree docstring says four gated files, matching FILES in check_pin_sync tests
- **Issue #289** (closed): Two stale descriptions of check_pin_sync.py's scope after #267 widened the table to six pairs
- **PR #291**: fix: fail closed when put_files' manifest temp dir raises OSError
- **PR #288**: feat: gate the intra-file PDK pin copies and ci.yml's SG13G2 version
- **PR #279**: docs: decouple pdk-cmos5l fetch_method from the ci.yml KLAYOUT_TOOLS_REF value
- **Issue #292** (closed): DR-0021's Status bullet names the pre-#279 row-4 cited record
- **Issue #275** (closed): sim/pdk-cmos5l.json's fetch_method cites a stale KLAYOUT_TOOLS_REF (159527a5, ci.yml says 046ba746)
- **Issue #272** (closed): evidence_store: put_files' private temp dir can still escape as a non-StoreError (residual of the #262 class)
- **Issue #267** (closed): Gate sim/pdk-cmos5l.json's pinned_tarball_url SHA against its own pinned_commit
- **PR #280**: docs: correct DR-0017 stale item-6 citation claim via addendum; regrade ROADMAP items 5/6
- **Issue #254** (closed): spec: DR-0017 line 632 still says "Item 6 stays uncited" — stale after #225 cited the row-2 campaign
- **PR #274**: signoff: pin each driver's companion test and enforce the pairing
- **Issue #246** (closed): signoff item-9 inventory pins test_e1_oppoints.py but not test_row4_envelope.py
- **PR #284**: feat: pin row-4 PDK provenance by canonical projection instead of file bytes
- **Issue #282** (closed): row4-envelope provenance pins whole input files byte-level: a prose-only edit forces a fleet re-run
- **PR #281**: docs: name the pinned design and layout READMEs in signoff items 1 and 2 bullets
- **PR #271**: docs: record DR-0020 — row-9 startup overshoot remedy plan
- **PR #261**: refactor(sim): route row4_envelope tb_text through render_deck
- **Issue #276** (closed): signoff README item-1 bullet under-describes what item 1 pins (omits design/README.md and design/test_netlist.py)
- **Issue #245** (closed): A ninth @@TOKEN@@ render site survived #236: row4_envelope.py tb_text() has no leftover-@@ guard
- **Issue #221** (closed): spec: proposed decision record for a row-9 startup remedy on SG13CMOS5L (plan only)
- **PR #273**: evidence_store: convert preflight's remaining escape sites to StoreError
- **PR #266**: ci: gate ci.yml's klt/KLayout/PDK pins against their hardcoded copies
- **PR #264**: docs: record klayout-tools#5786 in the campaign's upstream-issues list and date the item-6 0.8.0 verdict
- **PR #260**: docs: refresh stale layout/DRC/LVS status in challenge-6 proposal
- **Issue #269** (closed): signoff CI: reproduction green can predate a sibling regeneration merge, so it does not prove post-merge reproduction
- **Issue #262** (closed): evidence_store: preflight's uri-scheme probe can still escape as a traceback (residual #251 item-1 site)
- **Issue #252** (closed): docs/chipalooza/challenge-6-proposal.md still says layout is empty and DRC/LVS not started — refresh or delete
- **Issue #250** (closed): Gate layout/run_flow.sh's klt + KLayout engine pins against ci.yml (no drift check today)
- **Issue #248** (closed): signoff: record klayout-tools#5786 in the Monte Carlo campaign's upstream-issues list

### 2026-11-15

- **PR #259**: refactor(design): delegate netlist.py's xschem export to klt netlist
- **PR #263**: fix(characterization): move superseded-statement provenance into _row_context so row_7_iq is pure
- **PR #255**: sim: drop four never-read bindings in item-9 testbench modules
- **PR #257**: fix: evidence writer's fail-closed contract is now literal (StoreError, rollback, pinned schema)
- **PR #242**: test: cover read_raw via complex_rawfile; drop dead corner_key
- **Issue #176** (closed): Simplify design/netlist.py: delegate xschem export to klt netlist
- **Issue #240** (closed): row_7_iq duplicates its provenance entry when called twice (shared mutable RowContext.sources)
- **Issue #232** (closed): Remove four never-read bindings in the hash-pinned item-9 testbench modules
- **Issue #251** (closed): evidence_store: narrow gaps in the documented fail-closed contract
- **Issue #226** (closed): sim/ldo-cmos5l-pvt-sweep: four never-called helpers — adopt complex_rawfile as read_raw's missing test, drop corner_key
- **PR #253**: test(sim): add guard-last checker for tracked test files
- **PR #241**: build: bump klayout-tools pins to the 0.9.2 release and regenerate evidence
- **PR #227**: refactor(sim): extract run_sweep.sh's post-process heredoc into a tested sweep_report module
- **Issue #256** (closed): signoff/README.md's item-6 measured-verdict paragraph says "the pinned build" but names klayout-tools 0.8.0
- **Issue #247** (closed): No check prevents reintroducing a mid-file `if __name__` guard in a test file
- **Issue #223** (closed): Extract run_sweep.sh's 411-line embedded Python heredoc into a tested sibling module
- **Issue #210** (closed): Bump klayout-tools pin 0.8.0 -> 0.9.2 (substrate-continuity ERC now evaluated; stage 8 needs --deck sg13cmos5l)
- **PR #249**: docs: record DR-0019 — startup record rows carry no log anchor
- **PR #244**: fix: move unittest.main() guard to end of test_row4_envelope.py
- **PR #243**: refactor(sim): collapse eight template renderers into sim/tools/render_deck.py
- **PR #239**: signoff: cite row-2 Monte Carlo campaign under T1 item 6 with declared partial coverage
- **PR #237**: refactor(characterization): split generate.py build() into per-row grading functions
- **PR #234**: ci: hash build-osdi.sh into the pass-device-screening PDK cache key
- **PR #217**: docs: roadmap as of 2026-11-13
- **PR #184**: feat(sim): store new evidence in the artifact store, commit manifests only
- **Issue #238** (closed): Should a startup record row anchor the klt log next to raw_sha256? (the dropped log path at startup_campaign.py:464)
- **Issue #236** (closed): Eight copies of the testbench @@TOKEN@@ renderer: CI's --check-env preflight does not exercise the renderer the corner grid uses
- **Issue #235** (closed): test_row4_envelope.py: `unittest.main()` guard sits mid-file, so a direct run silently skips the 6 ManifestCoupling controls
- **Issue #225** (closed): signoff: re-test item 6 partial-row-coverage citation — klayout-tools#2908 is CLOSED and the pinned 0.8.0 ruleset documents spec_rows/rows
- **Issue #224** (closed): Split the 605-line build() in sim/characterization/generate.py into per-row functions
- **Issue #222** (closed): CI: the PDK cache now carries built OSDI models but its key ignores sim/tools/build-osdi.sh, so a toolchain pin bump can silently reuse stale models
- **Issue #183** (closed): Adopt the common artifact store for sim evidence (manifests in git, bytes via klt artifact)

### 2026-11-14

- **PR #231**: feat(sim): grade row 4 with a klt sim limits-bearing corner matrix and cite it under T1 item 5
- **Issue #55** (closed): Corner verification: klt sim corner-matrix envelopes against the ratified spec (T1 item 5)
- **Issue #230** (closed): sim/ldo-cmos5l-pvt-sweep: five copies of sha256-a-file in one directory, under three names and two path conventions

### 2026-11-10

- **PR #211**: ci: gate attribution yield verdicts and supersede two stale klt 0.7.0 reports
- **Issue #206** (closed): Gate yield/attribution verdicts in monte-carlo-record (decision on 0.8.0 drift)

### 2026-11-06

- **PR #205**: ci: re-run committed klt yield verdicts in monte-carlo-record
- **Issue #204** (closed): CI: re-run committed klt yield verdicts now that klayout-tools[yield] installs from PyPI

