# BUG-004 — Excessive Archive Reorganisation Checksum Processing

## 1. Document control

| Item | Value |
|---|---|
| Identifier | BUG-004 |
| Revision | 2 |
| Status | APPROVED |
| Current stage | Final integration documentation prepared; coordinator review pending |
| Overall status | Formal closure, Integration Correction 1, integration and remote CI verification COMPLETE; review of this documentation pending |
| Implementation | BUG-004d.1–d.4 completed and accepted |
| Date identified | 10 December 2026 |
| Related enhancement | ENH-008 — Existing-Archive Reorganisation |
| Specification | `docs/development/change_documents/BUG-004/BUG-004_SPECIFICATION.md` |
| Repository | `cidermark/seestar-toolkit` |
| Baseline | `main` and `origin/main` at `4242a2a859e501ed02467d1d27a67db5b380fb8e` |
| Controlling workflow | `docs/development/SEESTAR_TOOLKIT_CONTROLLED_CHANGE_PLAYBOOK.md` |

Revision 2 is dated 11 December 2026. Coordinator specification review passed;
Mark explicitly approved Revision 2 on 11 December 2026. Revision 1 was approved by Mark: “I approve BUG-004
Specification Revision 1.” Its document review and A01–A12 passed. BUG-004a
is formally COMPLETE following acceptance of AR01–AR10. BUG-004b is formally
COMPLETE on 11 December 2026. BUG-004c is COMPLETE as of 11 December 2026. At that historical checkpoint BUG-004 was ON HOLD and corrective implementation was not authorised. Subsequent separately authorised work is recorded in section 11.

ENH-008 was formally completed, independently validated, integrated into main
and pushed. All 25 acceptance criteria passed; the full regression suite had
1,666 passing tests. ENH-008 Revision 19 governs existing behaviour, safety,
integrity and recovery contracts. BUG-004 is a separate controlled change and
does not reopen ENH-008.

## 2. Objective and scope

Eliminate disproportionate checksum processing and redundant content
verification during archive reorganisation while preserving all approved
ENH-008 functionality, data integrity, filesystem safety and recovery
guarantees. Processing must be proportionate to the work required; performance
improvements must not weaken safety.

Included:

- Recovery completion checksum amplification and unnecessary recovery
  completion checks.
- Redundant observation inventories and file-content verification.
- Unnecessary repeated processing across planning, execution and recovery.
- Secondary performance inefficiencies where evidence demonstrates material
  benefit.
- Measurable performance acceptance criteria and performance regression tests.
- Preservation of all approved ENH-008 contracts.

Excluded:

- General FITS metadata extraction optimisation, which remains ENH-010.
- New reorganisation functionality, archive hierarchy changes and
  conflict-resolution policy changes.
- Unrelated refactoring, weakening mandatory checksum verification or
  source-deletion safeguards, and persistent checksum caches without separate
  approval.

Repeated FITS inspection optimisation is deferred to ENH-010. Not all
repeated verification is assumed redundant: fresh verification may be necessary
at safety boundaries.

## 3. Real-world evidence and accepted investigation

ENH-008 real-world Test 4 involved two source observations, 320 source regular
files, 268 identical files requiring no transfer, 52 regular files and three
directories requiring transfer, no conflicts and no destination renumbering.
The source archive was approximately 7.1 GB and the existing destination
archive approximately 13 GB. Execution took approximately 15 minutes, including
approximately five minutes after the destination directory appeared complete.
The operation reported functional success, including source markers and removal
of the recovery record. A subsequent native macOS `cp -pr` copy of the M 42
observation completed within approximately one second. This is contextual
evidence, not a directly equivalent performance comparison.

The accepted initial investigation confirmed that `_matches()` in
`src/seestar_toolkit/archive/reorganisation_recovery.py` calls
`inventory_observation(path.parent)` when verifying an individual regular file.
That recursively inventories and hashes every regular file in the parent
subtree. `_destination_complete()` invokes `_matches()` for each manifest
entry, causing quadratic checksum processing. The completion check is also
invoked for fresh pending operations before checking whether the saved
observation status is complete.

For the M 27 observation, 268 regular files included 230 light FITS files in
one directory; the observation totalled 6,737,731,219 bytes. The calculated
recovery completion workload was 53,643 hashes and 921,335,770,258 logical
checksum bytes. A conservative total execution estimate was at least 61,683
file hashes and approximately 1.12 TB of logical checksum reads, while actual
file content requiring transfer was zero bytes. These are calculated workloads
supported by source inspection and fixture structure, not measured physical
disk activity or runtime profiling results.

Additional confirmed findings were repeated full-observation inventories,
repeated planning and execution revalidation, repeated candidate-root
recognition, multiple checksums within individual file verification, repeated
filesystem capability probes, significant post-transfer content verification,
repeated FITS metadata extraction that loads pixels, and potential quadratic
in-memory final owner lookup. Recovery record serialisation was not identified
as a likely primary cause. Destination index rebuilding was ruled out because it
was skipped during the unattended operation. The quadratic recovery completion
check occurs before reconciliation and must not be attributed directly to the
observed final five-minute period. The exact contribution of each processing
phase to elapsed time remains unmeasured.

## 4. Decision register and approved corrective design

D01 and D02 remain AGREED: two specification revisions and temporary,
non-invasive instrumentation outside tracked files. D03–D07 and D09 are AGREED
as detailed below. D08 is SUPERSEDED by D09. These decisions are approved;
Revision 2 was approved on 11 December 2026.

### D03a — Direct recovery verification

Use root-aware exact-path inspection through the existing safe inspection helper
for individual recovery entries. Preserve regular-file SHA-256, exact stored
symbolic-link target checks, plain-directory checks, containment, descriptor
safety, caller-specific failure and intervention handling, and all genuine
whole-tree checks. Do not hash siblings or recursively inventory a parent for an
individual entry. Persisted manifest fields remain unchanged. Translate expected
inspection failures into non-matches; do not suppress programming errors.

### D03b — Fresh-operation completion bypass

Omit the initial recovery-completion scan only with trusted fresh execution
provenance, pending observation status, no ready report, no recorded resolutions,
successful current source continuity and exact remaining/original manifest
equality. Pending status alone is insufficient. Reject inconsistent fresh
checkpoint states. Preserve all resumed-operation completion checks and recovery
safeguards; normal execution verification remains mandatory.

### D04a–D04c — Bounded inventory and checksum reuse

U01 eliminates duplicate same-root explicit recognition. U02 shares successful
immutable observation inventories inside one bounded recognition context.
Preserve independent candidate discovery, hierarchy validation, scoring,
ambiguity handling, failures and recognition boundaries. Failed inventories and
candidate-specific decisions are not shared; discard the context at recognition
exit and establish a fresh context for execution revalidation. Known path or
namespace changes invalidate affected evidence. Do not treat metadata equality
as proof of unchanged content.

U04 retains the successful immutable inventory from the current main source
continuity call and derives the remaining manifest from that same inventory.
Use it only for immediate preview construction if all eight conditions hold:

1. Trusted fresh execution provenance.
2. Pending observation status.
3. No ready report.
4. No recorded resolutions.
5. Successful main source continuity.
6. Exact remaining/original manifest equality.
7. Successful inventory associated with the same actual observation path.
8. No intervening mutation or callback.

Preserve manifest serialisation and failure diagnostics, observation-relative
path interpretation and local evidence ownership. Invalidate the handoff on
exit, interruption, path change, known mutation, callback, continuity failure or
loss of eligibility. Reject inconsistent fresh checkpoint states. Retain fresh
inventory acquisition for resumed and all other non-eligible applicable paths.
Do not reuse operation-wide preflight continuity across probes or artifact
recovery; never carry reusable evidence across invocations.

U03, U05 and U06 are deferred. U07–U12 remain protected; U13, an invocation-wide
cache, is rejected. Mandatory boundaries: no persistent checksum cache, no
metadata-only substitution for mandatory SHA-256, no stale evidence, no recovery
carry-over of reusable evidence, no weakened execution revalidation, no weakened
source deletion safeguards and no changes to approved ENH-008 behaviour.
Fresh current checks remain mandatory at protected verification boundaries.

### D05a–D05d — Secondary scope

D05a: construct one observation-local owner index before final verification.
Preserve deepest matching lexical ancestor, first result record for duplicate
source paths, exclusion of destination-only records, existing missing-owner
behaviour, verification order, all filesystem and integrity checks and immediate
pre-deletion verification. Do not resolve filesystem paths for lookup. Expected
record-processing complexity is O(R + E × D), instead of O(E × R), with R
reconciliation records, E verification entries and D path depth. This is an
in-memory change and carries no checksum saving. The potential missing-owner
AttributeError is a separate investigation candidate outside BUG-004; no new BUG
identifier is assigned.

D05b: defer repeated FITS inspection optimisation to ENH-010. D05c: preserve
existing capability probes and recovery-record serialisation and writes. D05d:
exclude changes to ancestor-root search boundaries.

### D06 — Performance acceptance

AC01–AC20 in section 7 are mandatory. Comparative limits are specific to the
accepted fixtures, not universal limits. The 35N ceiling excludes additional
predicted U01/U02 savings. The minimum combined checksum reduction against the
accepted 29,568 baseline is approximately 73.48%; corrected performance has not
yet been measured.

### D07 and D09 — Staging, control and fixtures

D07a–D07f govern the four implementation and three independent validation
sub-stages, checkpoints and user-controlled real-world execution in section 9.
D09 preserves the original `test-4_pre` fixture and uses a fresh disposable
`test-4_post` for each separately authorised real-world test. D08, the earlier
proposal to preserve both directories permanently, is superseded.

## 5. Accepted profiling decisions and history

All P-D01–P-D11 are AGREED and closed:

| Decision | Accepted decision |
|---|---|
| P-D01 | Preserve all profiling evidence, including unsuccessful attempts, original fixtures, manifests, instrumentation and reports. |
| P-D02 | Investigate ancestor-root recognition and profiling isolation read-only. |
| P-D03 | Correct the outcome checker to use actual digest input accounting, not a fixed one-MiB assumption. |
| P-D04 | Establish a consistent, reproducible, isolated comparative environment. |
| P-D05 | Retain the cumulative 300-second external execution budget, including prior attempts. |
| P-D06 | Use controlled four-candidate ancestor enclosures without changing production recognition. |
| P-D07 | Preserve original evidence and create fresh independent copies of P01–P03. |
| P-D08 | Authorise one additional P01 because the earlier successful operation was insufficiently isolated; this explicitly excepts the original one-execution rule. |
| P-D09 | Attribute checksums by path to fixture-local, external or unattributed processing; account for actual digest bytes without extra measurement-only reads. |
| P-D10 | Require zero external and zero unattributed checksums in the successful comparison. |
| P-D11 | Separate preparation and self-validation from execution; execute only after a separately reviewed and authorised checkpoint. |

The initial P01 CLI attempt failed because `--config` preceded `reorganise`;
no reorganisation occurred, no retry or P02/P03 run followed, and external time
was 0.396679042 seconds. The accepted resolution placed `--config` after
`reorganise` in the normal CLI argument vector.

The second P01 reorganisation succeeded, but its outcome checker incorrectly
assumed every checksum processed one MiB. Independent verification confirmed
source preservation, the `_copied` marker, unchanged destination and recovery
cleanup, with no transfer, conflict or renumbering. Its overall 3,543 checksums,
3,088,590,303 logical bytes and 3.895025750 seconds included external processing;
original instrumentation did not record exact external paths. Initial planning
was 1,623 checksums, 1,075,324,383 bytes and 2.686914417 seconds. Recovery
completion was 1,024 checksums, 1,073,741,824 bytes and 0.550815042 seconds;
subsequent source inspection established that recovery work was fixture-local.
The overall result is excluded from the controlled comparison; recovery values
remain corroborating historical evidence. P02 and P03 had not run. Cumulative
external execution expenditure at that point was 4.629929333 seconds.

BUG-004b.1 investigated recognition read-only. Normal CLI recognition evaluates
up to four ancestor candidates and recursively discovers/inventories observations
before selection. The original layout allowed unrelated content under broader
candidates. The accepted resolution used independent four-candidate enclosures,
with fixtures, configuration, recovery records, instrumentation and results
outside candidate enclosures; production recognition remained unchanged.
Representative source: `NEW_ROOT/Pxx/a/b/source/M 42/observation_01`;
destination: `NEW_ROOT/Pxx/a/b/destination/S50_B90071DF/M 42/observation_01`.
BUG-004b.1 is COMPLETE.

BUG-004b.2a prepared fresh independent fixtures. The original preparation
manifest contained 488 entries. An instrumentation self-test initially failed
because a reference exception operation ran under the patched hashlib observer,
creating an unintended unfinished zero-byte digest. It was a harness self-test
failure, not a production failure; no comparison ran. The accepted continuation
moved reference operations outside the observer without weakening assertions.
ST01–ST14 and assertions A–R passed: seven digests started, five completed, one
failed, one incomplete, 84 input bytes. The checker accepted nonuniform digest
sizes and rejected inconsistent, external, unattributed, failed and incomplete
accounting. No execution budget was consumed.

The remaining preparation manifest contained 42 entries; PP01–PP30 passed,
with PP16 establishing readiness rather than completed execution. Read-only
preflight confirmed CLI vectors, recognition, unsuitable candidate rejection,
no enclosure escapes, identical content, zero external/unattributed checksums
and no fixture mutations. Preparation checksum counts P01/P02/P03 were
256/512/1,024 and are excluded from comparative totals. Seven controller
self-tests passed, including ordering, independent verification, stop
conditions, exclusive execution markers and budget enforcement. BUG-004b.2a is
COMPLETE; execution followed separate authorisation.

## 6. Accepted comparative baseline and limitations

BUG-004b.2b is COMPLETE. One approved normal CLI copy execution per fresh
fixture ran sequentially, each followed by independent outcome verification.
Source hierarchy was `{target}` and destination hierarchy
`{telescope}/{target}`. Each fixture contained one recognised observation with
identical source/destination content, no content transfer, conflict or
renumbering. BP01–BP19 and CE01–CE28 passed.

| Measurement | P01 | P02 | P03 |
|---|---:|---:|---:|
| Regular files, each 1 MiB | 32 | 64 | 128 |
| Overall checksums | 2,176 | 6,400 | 20,992 |
| Recovery-completion checksums | 1,024 | 4,096 | 16,384 |
| Overall logical bytes | 2,281,701,376 | 6,710,886,400 | 22,011,707,392 |
| Overall logical GiB | 2.125 | 6.25 | 20.5 |
| Recovery logical GiB | 1 | 4 | 16 |
| CLI elapsed seconds | 1.590910500 | 4.409735791 | 14.196072542 |
| Recovery elapsed seconds | 0.657527875 | 2.577513583 | 10.418429833 |
| External elapsed seconds | 1.972151167 | 4.774692000 | 14.581115459 |
| Inventory calls | 54 | 86 | 150 |
| Capability probes | 8 | 8 | 8 |
| Recovery writes | 4 | 4 | 4 |
| FITS inspections | 10 | 10 | 10 |

Combined: 224 MiB payload, 29,568 overall checksums, 28.875 GiB logical input,
21,504 recovery checksums and 21 GiB recovery logical input. There were zero
external, unattributed, failed or incomplete checksum operations; digest starts,
completions and exclusive phase accounting reconciled. Independent outcome
checks confirmed source preservation and markers, unchanged destination content
and metadata, recovery cleanup, skipped index rebuilding and no unintended
changes. The historical P01 recovery count and input matched corrected P01.

For these fixtures, recovery counts measured N², overall counts N² + 36N and
inventory calls N + 22. Inclusive phase patterns were initial planning 8N,
execution revalidation 2N, source continuity 2N, source stability 3N,
reconciliation 10N and final leaf verification 4N. These overlap and must not be
added. Elapsed times corroborate workload findings but do not establish
complexity independently.

The cumulative external budget was 300 seconds: 4.629929333 seconds historical,
21.327958626 seconds corrected series, 25.957887959 seconds total and
274.042112041 seconds unused. There was no timeout or unauthorised retry; unused
budget does not authorise additional profiling.

Historical evidence locations, recorded without re-verification here:

- Original workspace: `/private/tmp/bug004b-1co8c6co`.
- Corrected workspace: `/private/tmp/bug004b2a-c2itt5rz`.
- Self-test continuation: `/private/tmp/bug004b2a-c2itt5rz/selftest-cont-1eunu9jm`.
- Preparation and driver: `/private/tmp/bug004b2a-c2itt5rz/remaining-prep-_no3qo6_`.
- Accepted results: `remaining-prep-_no3qo6_/results/P01`, `P02` and `P03`.
- Analysis: `remaining-prep-_no3qo6_/execution-analysis/MEASUREMENTS.txt` and `SHA256SUMS.txt`.

The execution manifest contained 29 entries and was verified; original
preparation evidence remained preserved. Source verification accounted for the
expected `_copied` rename. A reporting-only old-path handling issue was corrected
without harness changes or another run. All 300 baseline repository file hashes
remained unchanged during profiling.

Logical checksum input is not measured physical disk reading. Attribution and
bookkeeping overhead was not quantified, cache effects were not isolated, and the
series has one controlled execution per fixture size. Timings are corroborating
rather than statistical benchmarks. Owner lookup and the surrounding final
verification loop were not independently timed. Synthetic fixtures do not
establish full-sized FITS inspection costs. No corrected implementation has been
measured and no real-world corrected time can be reliably predicted. Corrective
ceilings are source-derived acceptance requirements, not measured results.

## 7. Mandatory acceptance criteria

All AC01–AC20 must pass before formal BUG-004 closure.

| ID | Requirement |
|---|---|
| AC01 | At most one checksum per visited regular file in an individual recovery-completion scan; no sibling hashing or parent inventory. |
| AC02 | Zero initial recovery-completion checksums for eligible fresh operations. |
| AC03 | Linear recovery-completion checksum scaling for equivalent successful complete scans. |
| AC04 | Overall comparative checksum workload at most 35N: P01 1,120; P02 2,240; P03 4,480; total 7,840. |
| AC05 | Maximum comparative logical input: P01 1.09375 GiB; P02 2.1875 GiB; P03 4.375 GiB; total 7.65625 GiB. |
| AC06 | Overall comparative workload within the linear 35N ceiling; eliminate identified quadratic checksum amplification and explain remaining nonlinear processing. |
| AC07 | Eliminate duplicate same-root recognition where U01 applies. |
| AC08 | Construct each reusable successful observation inventory once per valid U02 recognition context. |
| AC09 | Eliminate exactly one redundant inventory pass for eligible U04 fresh preparation. |
| AC10 | Eliminate repeated full reconciliation-result searches during final verification; demonstrate one index per applicable observation, path-depth-bounded lookup and equivalent ownership. |
| AC11 | Repeat the accepted comparative profiling series using equivalent fresh fixtures, CLI route, instrumentation methodology, isolation and independent outcome checks. |
| AC12 | Repeat real-world Test 4 with a fresh disposable fixture; record and assess elapsed time without a fixed threshold. Investigate disappointing performance before formal closure. |
| AC13 | All existing repository tests pass. |
| AC14 | All approved BUG-004 regression tests pass. |
| AC15 | Ruff checks pass. |
| AC16 | All applicable ENH-008 acceptance requirements remain satisfied. |
| AC17 | Recovery interruption and resumption behaviour remains correct. |
| AC18 | Final verification and immediate pre-deletion safeguards remain intact. |
| AC19 | Real-world Test 4 produces expected archive contents, markers, metadata and recovery outcomes. |
| AC20 | No unauthorised behavioural, configuration or recovery-record format changes. |

## 8. Required regression coverage

D03: test file/directory/link matching, missing and changed objects, unsupported
and unreadable content, parent and symlink substitution, descriptor failures,
whole-tree unexpected content, version/replacement callers, fresh bypass
preconditions, interruption windows, pending resumed records, copy/move,
markers, record cleanup and deterministic per-entry checksum counts.

D04: test U01/U02 candidate enumeration, ranking, ties, hierarchy, failures and
diagnostics, immutable evidence ownership and context lifetime; count
inventories/checksums; require fresh execution revalidation and resumed evidence.
For U04 test all eight eligibility conditions, exact manifest serialisation and
failure diagnostics, fresh copy/move, non-eligible/resumed fallback, partial
moves, source changes, interaction, final verification and deletion safeguards.
Count the one avoided inventory and hashes without conflating descriptor hashes.

D05a: compare indexed selection with the existing rule for exact, nested,
overlapping, duplicate and missing owners, destination-only records, versioned
and merged placements and ignored links. Preserve verification ordering and
failure behaviour, final verification and immediate deletion checks. Assert one
index construction and path-depth-bounded lookup with deterministic operation
counts. Preserve all existing tests and ENH-008 acceptance boundaries.

## 9. Stages, fixture protection and pause

| Stage | Authorisation and closure boundary |
|---|---|
| BUG-004a | COMPLETE — design/baseline preparation. |
| BUG-004b.1, .2a, .2b | COMPLETE — recognition investigation, corrected preparation, accepted comparative series. BUG-004b formally COMPLETE 11 December 2026. |
| BUG-004c | COMPLETE — corrective design closed 11 December 2026. |
| Feature branch and specification checkpoint | Mandatory before implementation: `bug/BUG-004-excessive-checksum-processing`; approved specification commit required. All Git operations remain user-controlled. |
| BUG-004d.1 | D03a/D03b recovery verification. |
| BUG-004d.2 | U01/U02 recognition-phase reuse. |
| BUG-004d.3 | U04 restricted fresh-only consolidation. |
| BUG-004d.4 | S02 indexed owner lookup. |
| BUG-004e.1 | Independent functional and safety regression. |
| BUG-004e.2 | Controlled comparative performance validation. |
| BUG-004e.3 | Controlled real-world performance validation. |
| BUG-004f | Formal closure against all criteria. |
| Integration | Separate integration, remote CI verification, branch cleanup and inventory registration. |

Each implementation sub-stage requires separate formal authorisation, bounded
implementation, evidence review, independent read-only diff review,
user-controlled Git checkpoint and formal completion. One implementation commit
per sub-stage excludes separate documentation commits. Each sub-stage runs
focused new and relevant existing tests, Ruff and diff checks; run the full suite
where risk warrants it, and mandatorily during final validation.

Review profiling harness compatibility before corrected comparisons and preserve
measurement equivalence. Mark executes the actual real-world Toolkit
reorganisation; Codex may prepare fixtures and independently verify outcomes
only under separate authorisation.

Preserve `/Users/mark/tmp/Astro_Tests/ENH-008_testing/test-4_pre` as the protected
original. Recreate `/Users/mark/tmp/Astro_Tests/ENH-008_testing/test-4_post` as
a fresh disposable working copy only during separately authorised real-world
validation; delete it after testing and analysis before the next test. Preserve
all profiling evidence. The working fixture's earlier contents were used for
manual copy testing and are not an untouched record of original execution.

At the BUG-004c checkpoint, BUG-004 was ON HOLD pending explicit resumption,
the feature branch and specification checkpoint, and separate implementation
authorisations. Subsequent authorised work is recorded in section 11. Git
operations and real-world testing remain subject to separate authorisation.

## 10. Approval and closure record

| Item | Status |
|---|---|
| Revision 1 | APPROVED; coordinator review and A01–A12 PASS; explicit user approval recorded. |
| BUG-004a | COMPLETE; AR01–AR10 accepted. |
| BUG-004b | COMPLETE 11 December 2026; accepted profiling evidence above. |
| D01–D07 and D09 | AGREED as supplied by Mark; D08 SUPERSEDED. |
| Revision 2 | APPROVED — coordinator specification review PASS; explicit user approval 11 December 2026. |
| BUG-004c | COMPLETE — 11 December 2026. |
| BUG-004 overall at BUG-004c checkpoint | ON HOLD — subsequently resumed; see section 11. |
| Feature branch and specification checkpoint | Completed subsequently; approved specification commit `1626c90c0072eaee54bc48675ce3461755f45063`. |
| Implementation and independent validation | Separately authorised, completed and accepted; see section 11. Formal closure remains pending coordinator review. |
| Integration, remote CI and cleanup | PENDING separate authorisation and evidence review. |

## 11. Implementation, validation and closure review evidence

Mark approved commencement of BUG-004f on 15 December 2026; documentation work
resumed on 16 December 2026. The coordinator reviewed and accepted all
implementation and validation stages and all 20 acceptance criteria. This
record is prepared for coordinator formal closure review; BUG-004 is not yet
formally declared complete. Revision 2 and its approved requirements and design
decisions remain controlling. Earlier status and measurement statements describe
their historical checkpoints and are superseded as current status by this record.

### Implementation and independent validation

| Stage | Accepted scope | Implementation commit |
|---|---|---|
| BUG-004d.1 | D03a/D03b recovery verification optimisation | `c4b7ed33faeaeccce948d690d36e46fd4ea9a9c2` |
| BUG-004d.2 | U01/U02 recognition-phase inventory reuse | `63f0007d497d0ad2c5c54619a1c055818ff12293` |
| BUG-004d.3 | U04 continuity-to-preview inventory reuse, restricted to eligible fresh preparation | `c9c00e32200d07e5c80abdf3e5917936b31e21b4` |
| BUG-004d.4 | D05a final verification owner lookup | `2e53710a4853ffe6e212b3b802f8a6e682176a90` |

BUG-004e.1 independent functional and safety validation, BUG-004e.2 comparative
performance profiling and BUG-004e.3 real-world validation are complete and
coordinator accepted. On Python 3.13.18, the baseline suite had 1,666 tests and
the final suite passed 1,824, with no failures or skips and two expected
duplicate-ZIP warnings. The 158 new regression cases comprise 58, 38, 39 and
23 from d.1 through d.4 respectively. Ruff lint and formatting checks passed.
Applicable ENH-008 functional, integrity, recovery and filesystem safety
requirements were independently reviewed and accepted. These are prior accepted
results; no tests or profiling were rerun for this documentation stage.

### Comparative performance evidence

The controlled comparison used fresh equivalent isolated P01/P02/P03 fixtures
with 32/64/128 one-MiB regular files, the normal CLI route, equivalent digest
instrumentation and independent outcome checks. The following are measured
counts, digest input and elapsed time; reductions and 30N are calculated from
the measured results.

| Measure | Before | After | Reduction |
|---|---:|---:|---:|
| P01 checksum invocations | 2,176 | 960 | 55.88% |
| P02 checksum invocations | 6,400 | 1,920 | 70.00% |
| P03 checksum invocations | 20,992 | 3,840 | 81.71% |
| Combined checksum invocations | 29,568 | 6,720 | 77.27% |
| Combined logical checksum input | 28.875 GiB | 6.5625 GiB | 77.27% |
| Inventory acquisitions | 290 | 48 | 83.45% |
| Combined CLI elapsed | 20.196718833 s | 5.385889334 s | 73.33% |
| Initial recovery-completion checksums | 21,504 | 0 | 100% |
| Initial recovery-completion logical input | 21 GiB | 0 | 100% |

The measured checksum workload is exactly 30N on these fixtures, within the
35N ceiling. The identified quadratic recovery checksum amplification was
eliminated. This does not establish linear complexity for all application work:
source continuity retains a potentially quadratic in-memory comparison. Logical
checksum input is not measured physical disk activity.

### Real-world Test 4 evidence

Fresh fixture reconstruction and readiness verification preceded the accepted
run. Historical elapsed time was approximately 900 s; the accepted corrected
run returned exit status 0, real 145.61 s, user 121.63 s and sys 22.69 s. The
calculated improvement is approximately 6.18 times faster and 83.82% less
elapsed time. The current workload included one additional 6,148-byte
`.DS_Store`; the comparison is representative rather than strictly identical.
Timing and exit status are the accepted execution report, not an independently
authenticated terminal transcript.

The operation involved two source observations and 321 regular files: 268
identical, 53 requiring transfer, three descendant directories and 915,153,178
bytes of transfer payload; there were zero conflicts and renumberings, two
completed observations and two source `_copied` markers. M 27 had 268 identical
files and no content transfers. M 42 created `observation_02` and preserved
`observation_01`. Independent post-execution verification established that all
321 source files were preserved, all 785 destination observation files were
verified, all expected SHA-256 digests matched, and exact mandatory file mtimes
and permission modes were preserved. Protected fixture contents and required
metadata, existing indexes and out-of-observation content were preserved. The
Test 4 recovery record was absent, the unrelated cancelled Test 5 record was
unchanged, and there were no unexpected contents, renumberings, versions or
temporary publication artifacts. AC12 and AC19 were formally accepted by the
coordinator on 15 December 2026.

### Acceptance dispositions

Each criterion below is coordinator accepted **PASS**, based on the stated
prior validation and the approved criteria in section 7.

| ID | Supporting evidence |
|---|---|
| AC01 | d.1 recovery verification and its 58 regression cases cover per-entry hashing, matching and failure cases; at most one hash per visited regular file, without sibling inventory. |
| AC02 | d.1 eligible fresh-operation coverage and measured P01–P03 initial completion counts of zero. |
| AC03 | d.1 deterministic complete-scan checksum counts establish at most one hash per visited regular file and linear scan scaling. |
| AC04 | P01/P02/P03 measured 960/1,920/3,840, total 6,720, below respective 1,120/2,240/4,480 and 7,840 ceilings. |
| AC05 | Measured 0.9375/1.875/3.75 GiB, total 6.5625 GiB, below respective 1.09375/2.1875/4.375 and 7.65625 GiB ceilings. |
| AC06 | Measured 30N under 35N; initial quadratic recovery checksum work eliminated. Potentially quadratic in-memory continuity comparisons remain. |
| AC07 | d.2 recognition reuse regression coverage verifies duplicate same-root recognition elimination where U01 applies. |
| AC08 | d.2 inventory-count and context-lifetime tests verify one reusable successful inventory per valid U02 context. |
| AC09 | d.3 eligibility, fallback and inventory-count coverage verifies exactly one avoided pass for eligible U04 fresh preparation. |
| AC10 | d.4 ownership equivalence and deterministic operation-count tests establish one local index and path-depth-bounded lookup, preserving verification safeguards. |
| AC11 | e.2 repeated the accepted comparative series with equivalent fresh isolated fixtures, CLI route, instrumentation and independent outcome verification. |
| AC12 | e.3 accepted fresh Test 4: 145.61 s versus approximately 900 s historically; no fixed threshold; coordinator acceptance 15 December 2026. |
| AC13 | e.1 final regression suite: 1,824 passed, no failures or skips, including all pre-existing tests. |
| AC14 | e.1 passed all 158 new BUG-004 regression cases across the four implementation stages. |
| AC15 | e.1 Ruff lint and formatting checks passed. |
| AC16 | e.1 independently reviewed and accepted applicable ENH-008 functional, integrity, recovery and filesystem safety requirements; e.3 verified real-world outcomes. |
| AC17 | d.1 and d.3 interruption, resumption and non-eligible fallback regression cases passed in e.1. |
| AC18 | d.3 and d.4 regression coverage and e.1 safety review retained final verification and immediate pre-deletion safeguards. |
| AC19 | e.3 independent verification confirmed file digests, placement, markers, mandatory metadata, indexes and recovery outcomes; coordinator acceptance 15 December 2026. |
| AC20 | Accepted implementation and e.1 scope review preserved approved behaviour, configuration and recovery-record format; e.2/e.3 independently checked outcomes. |

### Evidence manifests and limitations

The following SHA-256 values identify the evidence `SHA256SUMS.txt` manifests;
all listed entries were verified during closure documentation review:

- Comparative analysis: `/private/tmp/bug004e2b-analysis-83py2kkz/` — `715c8e55c496af97ee53f7d2f33de2d6e45318f96b065dc0c8f8caeb265a46c3`.
- Reconstructed readiness: `/private/tmp/bug004e3a-reconstructed-7v0k7lr6/` — `e1a25718dca2b2190efb80c6c3417e777a28ebde347f8fd9f395fb5b4e7aab52`.
- Independent outcome verification: `/private/tmp/bug004e3c-outcome-e1uj22jn/` — `fa4cddb989ee8721a2b85219da33219bfca5394e80de6efa2c5ac9577e6a5afd`.

Earlier invalid and diagnostic executions are excluded from performance
acceptance. Synthetic timings are single-run samples subject to instrumentation
and filesystem caching effects. Best-effort metadata limitations remain
unchanged; no mandatory metadata failure was identified. General FITS metadata
optimisation remains deferred to ENH-010. The other approved deferred
optimisation opportunities and investigation candidates, including U03/U05/U06
and the missing-owner investigation candidate, remain as recorded in section 4;
no new identifier is assigned. Integration, remote CI verification and branch
cleanup remain separate pending stages, with no completion implied by this record.

## 12. Formal closure, integration and remote CI record

BUG-004 was formally closed on **16 December 2026**. The formal closure commit
is `0090202485fc6f4990e572090d804f68a0f81b07` (`docs: record BUG-004 formal
closure`). It was fast-forward integrated into `main` and successfully pushed
to `origin/main`. All 20 original acceptance criteria remain accepted. Section
11 and earlier pending statements describe their historical checkpoints; the
approved Revision 2 requirements, decisions, acceptance criteria, formal
closure evidence and limitations remain intact.

### Original remote validation and accepted investigation

The original Distribution validation run, **49795809165**, tested the formal
closure commit. Python 3.11.9 completed with **1,823 passed, 1 failed** and two
accepted duplicate-ZIP warnings. The failing test was
`test_descriptor_identity_failure_closes_descriptor`. Python 3.12, 3.13 and
3.14 failed hosted-runner acquisition before test execution; independent GitHub
capacity annotations attribute these failures to infrastructure, not test
execution.

The accepted investigation identified an overly broad patch of shared
`os.fstat` in the test. Diagnostics confirmed interference with unrelated
regular descriptors and pytest capture, and demonstrated correct production
rejection and actual descriptor closure. The exact remote caller of `fstat(6)`
remains unconfirmed: the residual uncertainty in I02 was explicitly accepted.
The remaining investigation criteria were accepted. The evidence justified no
production, dependency or workflow correction. No additional BUG identifier
was required.

Investigation evidence: `/private/tmp/bug004-ci-investigation-ya6zbg/`, including
`INVESTIGATION_REPORT.txt` and its verified `SHA256SUMS.txt` manifest.

### Integration Correction 1

The approved test-only correction is commit
`ddb94f83b6bb4db0d788d6643a4fbf812c5487c3` — `BUG-004: isolate descriptor
identity failure test`. It changed only
`tests/unit/archive/test_reorganisation_recovery_verification.py`: 23 insertions
and 4 deletions. Production source, dependencies and workflow configuration
were unchanged.

The test injects the fault only for the target device and inode, delegates
unrelated descriptor operations, and scopes the patches with a monkeypatch
context. The original functions are restored before closure assertions. The
original assertions are preserved, actual descriptor closure is verified with
`EBADF`, and exactly one intended fault injection is asserted. An isolation
assertion detects the original broad-patch defect. The test count is unchanged.

Implementation evidence is in `/private/tmp/bug004-integration-correction1-85alzo/`;
independent review and validation evidence is in
`/private/tmp/bug004-independent-correction1-5w0vcb65/`. Each directory's
`SHA256SUMS.txt` manifest was verified. Independent criteria **IC01–IC14 all
PASS**: baseline and scope, target isolation, delegation, restoration, rejection
and closure, preserved assertions, capture modes, safety regressions, full
regression, lint and formatting, acceptance impact, evidence integrity and final
state were reviewed.

Independent validation used Python 3.13.18, pytest 9.1.1, pluggy 1.6.0 and
Ruff 0.16.0. The corrected test passed once with normal capture and once with
capture disabled; the recovery verification module passed 58 tests and selected
recovery and safety modules passed 235. The full regression passed **1,824 in
38.61 seconds**, with no failures or skips and two accepted duplicate-ZIP
warnings. Repository-wide Ruff, configured formatting (82 files), changed-file
formatting and whitespace checks passed.

Fresh validation supports AC01, AC13, AC14, AC17 and AC18; the remaining
criteria retain their previously accepted evidence. Historical performance and
real-world validation remain applicable because production code is unchanged.
All 20 acceptance criteria remain accepted, along with the previously recorded
performance and real-world limitations.

### Corrected integration and remote verification

The correction was fast-forward reintegrated into `main` and successfully
pushed to `origin/main`. [Distribution validation run 49808176201](https://github.com/cidermark/seestar-toolkit/actions/runs/49808176201)
was triggered by a push to `main`, tested exactly
`ddb94f83b6bb4db0d788d6643a4fbf812c5487c3`, and concluded **success** on macOS
arm64 in 6 minutes 30 seconds. Read-only GitHub inspection confirmed all four
jobs completed successfully:

| Python | Result | Duration | Job ID |
|---|---|---|---|
| 3.11 | PASS | 1m 23s | 153457852250 |
| 3.12 | PASS | 1m 59s | 153457852324 |
| 3.13 | PASS | 2m 00s | 153457851713 |
| 3.14 | PASS | 2m 00s | 153457852401 |

Runner capacity annotations are advisory. Remote individual test counts are
not asserted here.

Formal closure, Integration Correction 1, local integration, remote integration
and remote CI verification are **COMPLETE**. Preparation of this documentation
record is complete; its coordinator review, commit, push and remote validation
remain pending. Feature branch deletion and Enhancement Inventory update also
remain pending. The accepted uncertainty about the original remote `fstat(6)`
caller remains.

End of specification.
