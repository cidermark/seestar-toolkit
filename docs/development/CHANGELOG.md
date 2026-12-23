# Seestar Toolkit — Development Changelog

## Current development status — 23 December 2026

ENH-001 through ENH-009 and BUG-001 through BUG-004 are complete. ENH-009
was integrated at `fa043f3`, ENH-008 at `354a20f`, and BUG-004's corrected
integration at `ddb94f8`. Their respective integration and CI evidence is
recorded in their change specifications; the later evidence records are
`884f3e0`, `4242a2a`, and `dba15f0`. These development completions do not
constitute a new published release.

MAINT-001 is active. Its approved specification was committed as `09bcf30`;
M05a–M05d were committed as `5820b6d`, `beef9e2`, `a7406da`, and `cdf7c02`.
M01–M06 were accepted with five approved exceptions; M07a–M07d are complete.
Closure commit `a91353a` was fast-forwarded into main and exact-commit remote
CI passed for integrated commit `a91353a`. M07e and M07f are complete;
M07g final documentation is prepared. Final approval and AC43 remain pending.
ENH-010 through ENH-012 are proposed. Separate inventory registration of
BUG-005 and the unallocated Ruff maintenance task was confirmed by the user. Earlier pending statements below
record the status at their respective checkpoints.

## Unreleased MAINT-001 — final closure preparation

CLOSURE READY — FINAL COORDINATOR APPROVAL PENDING. M07e documentation
commit `e79ece8` was pushed; main and origin aligned. M07f completed approved
branch and filesystem housekeeping: 19 exact paths, 304,753,058 logical bytes;
actual recovered disk space is unestablished. Historical remnants, permanent
evidence and protected resources were retained; the approximately 2.17 GB
temporary pytest tree remains by accepted disposition. Protection checks were
bounded, not forensic. AC28, AC29, AC38, AC41 and AC42 are accepted PASS.

User-confirmed inventory registration on 23 December 2026 records BUG-005 and
an unallocated Ruff formatting maintenance task as PROPOSED — DESIGN NOT
STARTED; priorities unagreed, implementations unauthorised. No separate PDF
defect was registered. Final post-commit/push baseline verification (AC43)
and coordinator approval remain pending. The CI result below applies to
`a91353a`, not later documentation-only commits.

## Unreleased MAINT-001 — integration and CI

Closure documentation commit `a91353a` was fast-forwarded into main from local
`09bcf30`; previous remote main was `dba15f0`. Push succeeded and local and
remote main aligned at `a91353aef71eb088d734755fc93adb07e6f2bb2b`.
[Distribution validation run 51335423619](https://github.com/cidermark/seestar-toolkit/actions/runs/51335423619),
attempt 4, completed successfully on main for that exact commit, with Python
3.11, 3.12, 3.13 and 3.14 successful on macOS arm64. Earlier cancellations had
no execution steps; targeted reruns succeeded. An infrastructure cause was not
confirmed. No repository corrections were required. AC37, AC39 and AC40 pass.
At this checkpoint M07e documentation was prepared for review; subsequent
housekeeping and final-closure preparation are recorded above.

## Unreleased MAINT-001 — closure readiness

Independent validation passed 1,824 regression tests, Ruff lint and isolated
distribution checks. Five acceptance exceptions preserve the actual outcomes:
AC05, AC22 and AC26 NOT ESTABLISHED; AC31 and AC33 FAIL. See the MAINT-001
specification and report for evidence, approved exceptions and limitations.
BUG-005 and a separate unnumbered Ruff formatting maintenance task are proposed;
registration was pending at this checkpoint; subsequent confirmation is recorded above.
No separate PDF defect registration is required. Overall completion remains pending.

## Unreleased ENH-008 — Existing archive reorganisation

Development implementation adds `seestar-toolkit reorganise SOURCE DESTINATION`
for complete-observation copy/move between separate archives, with configurable
hierarchies, chronological numbering, previews, confirmation, observation-scoped
conflict choices and versioning. It preserves Toolkit and user-created content,
verifies file contents, supports symbolic links, marks successful source copies
with `_copied`, and provides persistent recovery discovery, listing and resumption.
`--yes` does not authorise destructive conflicts, cancelled resumption or reduced
publication; `--allow-reduced-publication` is a separate explicit authorisation.

Optional `--rebuild-index` and the post-success prompt call ENH-009 directly.
Indexes use first-hierarchy-level placement; declined, skipped or failed rebuilding
produces a runnable manual command, with a separate source-index reminder.
Index failures leave successful reorganisation and recovery cleanup intact.
Standalone indexing and archive-aware conversion recognise `_copied` observations.

Reorganisation has no whole-operation rollback. Concurrent archive modification
is unsupported; capability checks are snapshots, external-filesystem compatibility
is unverified, metadata preservation has mandatory and best-effort limits, and
ambiguous recovery requires intervention. Reduced publication can expose incomplete
bytes at the final name. Universal crash consistency/power-loss durability is not
established. User instructions are in `docs/user/SEESTAR_TOOLKIT_USER_GUIDE.md`.
Formal ENH-008 acceptance and closure remain pending; no version or release change.

## Unreleased ENH-009 — Standalone archive index rebuilding

ENH-009a (`04ec655`) and ENH-009b (`8de264d`) provide shared Markdown index
generation and standalone rebuilding. ENH-009c implementation adds
`seestar-toolkit index rebuild ARCHIVE_ROOT`, `--dry-run`, validated `--hierarchy`,
existing configuration loading (`--config`), and global `--verbose` index detail.
Standard reporting includes observation and index totals, removal totals,
filesystem failures and path-specific diagnostics. Exit codes are 0 for success,
1 for operational failures (including detectable dry-run failures), and 2 for
argument errors. ENH-009c remains subject to coordinator review and formal closure.

All index consumers use first-hierarchy-level `INDEX.md` placement and shared
formatting. Standalone rebuilding recognises historical/current observations,
identifies the existing hierarchy, applies current configuration to omitted
metadata, and preserves hierarchy values. Observation failures are isolated and
recorded. Historical target recovery retains the approved best-effort limitation.
Rebuilding safely replaces changed indexes, leaves identical content unchanged,
and removes obsolete indexes in conforming scopes after replacement dependencies
are satisfied, including indexes in confirmed observation-free scopes without
replacement. Normal archiving does not perform obsolete index cleanup.

Dry-run shares discovery, metadata resolution, rendering, comparison and cleanup
assessment without filesystem mutations. Write-time failures remain detectable
only during actual operations. FITS/TIFF data, directories, nonconforming
structures, symbolic links and `MASTER_INDEX.md` remain protected. User-facing
instructions are in `docs/user/INDEX_REBUILDING.md` and linked from README.md;
the frozen ENH-007 guide/PDF editions are retained. No version or release change.

## Purpose and conventions

This is the development history of the Seestar Toolkit repository, **not** a list of features necessarily available in the published v1.1.0 package. Significant commits are presented newest first. The **Work summary** column paraphrases the work and is not necessarily the exact Git commit subject.

Earlier commit identifiers were checked during the 23 October 2026 read-only
documentation verification; six date discrepancies identified then were
corrected. Later entries were checked against local Git history during M05b.
Dates below are commit dates, not necessarily dates of approval or publication.

The original Stages 1–9 refer to the v1.1.0 development programme; the later S50 Pro qualification Stage 3 is a separate exercise.

ENH-004 was formally approved and completed on 27 October 2026. ENH-004a
(`ddde7c2`), ENH-004b (`cc3f86a`) and ENH-004c (`8a5b294`) are complete.
T01–T32 coverage was satisfied; 195 focused/regression tests and 664 full-suite
tests passed. Ruff linting, changed-file formatting, root and conversion CLI-help
verification, and Git whitespace checks passed. No implementation defects remain
outstanding. Real-world testing against the user's observing archive has not yet
been performed; the recorded automated validation is not presented as field
testing and is not a formal-closure blocker.

Final closure: ENH-004 formally approved on 27 October 2026. Closure documentation committed as 51c7215. Enhancement merged into main using fast-forward integration; GitHub Actions passed. Local and remote enhancement branches deleted. Real-world observing-archive testing remains outstanding and is not a formal closure blocker.

ENH-005b was completed on 9 November 2026 at `f1de3eb` on
`enh/ENH-005-fits-privacy-processing`. It delivers the standalone,
privacy-safe `header-report` command and its shared metadata policy. Its
closure evidence records 56 focused tests, Ruff lint and formatting checks,
and `git diff --check`; the full test suite was intentionally not run.
Four representative real-world reports were reviewed and accepted.

ENH-005c was completed on 10 November 2026 through the FITS processing
foundation (`c2f0226`), `pii-scrub` CLI integration (`f347677`), and independent
verification (`c690248`). Its focused and regression checks passed; the full
application suite was intentionally deferred to ENH-005d. ENH-005d was
authorised at `aa905af` for temporary-option removal, documentation integration,
and final validation. Its implementation was completed at `2e8c2e1`: it removed
the temporary option, integrated user and development documentation, passed 738
full-suite tests and 74 focused ENH-005 regressions, passed Ruff lint and
changed-file formatting, and validated both generated documentation PDFs. The
repository-wide Ruff formatting check still identifies 16 pre-existing unrelated
files. ENH-005d is complete.

Formal closure documentation was committed as 4262886 and pushed to the enhancement branch. Integration into main remains pending.

ENH-005 formal closure was approved on 10 November 2026 following the completed
implementation, validation, final closure audit, and documentation remediation.
ENH-005a, ENH-005b, ENH-005c.1, ENH-005c.2, ENH-005c.3, ENH-005c overall, and
ENH-005d are complete. The delivered commands are `header-report`, `pii-scrub`,
and `pii-scrub --verify`. Existing implementation and validation evidence,
including commits `f1de3eb`, `c2f0226`, `f347677`, `c690248`, and `2e8c2e1`, is
preserved below. Formal closure documentation was committed as 4262886 and pushed
to the enhancement branch. Integration into main remains pending.

ENH-006 was approved at `85e95c8` on 12 November 2026, implemented at
`96bfa75` on 12 November 2026, and completed its reporting-focused test
coverage at `a9f0938` on 13 November 2026. It adds concise normal dry-run
reporting at the observation level, detailed per-file source-to-destination
mappings with global `--verbose`, and conservative light-TIFF dry-run facts
only. Focused validation covered the reporting contract. Formal closure was
approved on 13 November 2026 following the final closure and documentation
audit. Formal closure documentation was committed as `a0f4ce3` and
fast-forwarded into `main`. GitHub Actions run `43430158866` failed only its
scoped Ruff formatter gate. Corrective commit `25911b4` is strictly
formatter-only, with no user-visible behaviour change; it was fast-forwarded
into and pushed to `main`. GitHub Actions run `43433956734` passed the complete
Distribution validation matrix on `main`, including all four macOS ARM64 Python
jobs. No release activity or enhancement-branch deletion is recorded.

ENH-007 Draft 2.3 was approved on 18 November 2026. Telescope identity and
hierarchy planning were implemented at `9ef8e61`; the D08 specification
amendment was approved at `f6ac79d`; indexing and historical target retention
were implemented at `696e32d`. ENH-007c, ENH-007d and ENH-007e are complete.
Checkpoint 5F accepted E007-01 through E007-21 and D01 through D08 with no
outstanding product defect or acceptance-criteria gap. Evidence records 527
focused tests and 941 complete-suite tests passing, with two expected
duplicate-ZIP-entry warnings, together with passing Ruff, formatting,
public-input, PDF, manifest and
whitespace checks. Two focused test-only regression corrections for E007-13
and E007-16 are included in accepted feature-branch commit `4b61259`.
Distribution validation is inconclusive because external PyPI name resolution
was unavailable and is recorded separately from product validation. Checkpoint
6B commit `4b61259` was verified, and formal ENH-007 development closure was
approved on 20 November 2026 following the Checkpoint 6C PASS review. The
formal closure record was committed as `17147d7` and fast-forwarded into
`main`, containing five feature-branch commits beyond the previous local
`main`. Local integration, push to `origin/main`, and remote verification
passed with local `main`, `origin/main`, and remote `main` at
`17147d7f3ede8bd5100642d18774f41134879a1e`. GitHub Actions Distribution
validation, push event on `main`, run
[`44751144450`](https://github.com/cidermark/seestar-toolkit/actions/runs/44751144450), completed successfully for that exact commit. Final integration-evidence
documentation is in progress. Feature-branch cleanup remains pending; release
is separate scope.

## Development commit history

| Work item | Work summary | Commit | Commit date |
|---|---|---|---|
| MAINT-001a | Standardise development document names and references | `5820b6d` | 2026-12-21 |
| MAINT-001 | Add approved maintenance specification | `09bcf30` | 2026-12-21 |
| BUG-004 | Record integration and CI verification | `dba15f0` | 2026-12-16 |
| BUG-004 | Isolate descriptor identity failure test | `ddb94f8` | 2026-12-16 |
| BUG-004 | Record formal closure | `0090202` | 2026-12-16 |
| BUG-004d.4 | Optimise final verification owner lookup | `2e53710` | 2026-12-15 |
| BUG-004d.3 | Optimise continuity-to-preview inventory reuse | `c9c00e3` | 2026-12-14 |
| BUG-004d.2 | Optimise recognition-phase inventory reuse | `63f0007` | 2026-12-14 |
| BUG-004d.1 | Optimise recovery verification | `c4b7ed3` | 2026-12-14 |
| BUG-004 | Add approved specification | `1626c90` | 2026-12-14 |
| ENH-008 | Record integration and CI verification | `4242a2a` | 2026-12-10 |
| ENH-008 | Complete formal closure and regenerate User Guide PDF | `354a20f` | 2026-12-09 |
| ENH-008c | Complete CLI integration, interaction, indexing and documentation | `0870b4b` | 2026-12-09 |
| ENH-008b | Implement archive execution, reconciliation and recovery | `1ba83a4` | 2026-12-08 |
| ENH-008a | Implement archive recognition and planning | `e9ded99` | 2026-12-04 |
| ENH-008 | Add approved specification | `c566092` | 2026-12-04 |
| ENH-009 | Record integration and CI verification | `884f3e0` | 2026-12-02 |
| ENH-009 | Record formal development closure | `fa043f3` | 2026-12-02 |
| ENH-009c | Implement index rebuild CLI and documentation | `aeffe21` | 2026-12-02 |
| ENH-009b | Implement standalone index rebuilding | `8de264d` | 2026-12-01 |
| ENH-009a | Implement shared index generation | `04ec655` | 2026-11-27 |
| ENH-009 | Record approved specification | `eb0f83f` | 2026-11-26 |
| ENH-007 | Record integration and CI verification | `d13dd95` | 2026-11-20 |
| ENH-007 | Record formal closure and fast-forward integration into `main` | `17147d7` | 2026-11-20 |
| ENH-007d | Implement archive indexing and historical target retention | `696e32d` | 2026-11-18 |
| ENH-007 | Approve the D08 historical target-recovery amendment | `f6ac79d` | 2026-11-18 |
| ENH-007c | Implement telescope identity and hierarchy planning | `9ef8e61` | 2026-11-18 |
| ENH-007 | Correct specification approval status | `bf95287` | 2026-11-18 |
| ENH-007 | Approve Draft 2.3 specification | `f71b0fd` | 2026-11-18 |
| ENH-006 | Apply CI-required Ruff formatting | `25911b4` | 2026-11-13 |
| ENH-006 | Record formal ENH-006 closure | `a0f4ce3` | 2026-11-13 |
| ENH-006 | Complete dry-run reporting test coverage | `a9f0938` | 2026-11-13 |
| ENH-006 | Improve archive dry-run reporting | `96bfa75` | 2026-11-12 |
| ENH-006 | Approve archive dry-run reporting specification | `85e95c8` | 2026-11-12 |
| ENH-005 | Record formal ENH-005 closure | `4262886` | 2026-11-10 |
| ENH-005d | Finalise FITS privacy processing integration | `2e8c2e1` | 2026-11-10 |
| ENH-005d | Authorise final integration and validation | `aa905af` | 2026-11-10 |
| ENH-005c.3 | Add independent FITS privacy verification | `c690248` | 2026-11-10 |
| ENH-005c.2 | Integrate `pii-scrub` CLI and safe publication | `f347677` | 2026-11-10 |
| ENH-005c.1 | Implement FITS privacy processing foundation | `c2f0226` | 2026-11-10 |
| ENH-005b | Implement privacy-safe FITS header reporting | `f1de3eb` | 2026-11-09 |
| ENH-004c | Document and validate archive-aware conversion | `8a5b294` | 2026-10-27 |
| ENH-004b | Integrate archive-aware single-file and batch conversion CLI | `cc3f86a` | 2026-10-27 |
| ENH-004a | Establish safe current-archive recognition and destination inference | `ddde7c2` | 2026-10-27 |
| S50 Pro qualification — Stage 3 | Technical qualification completion, independent closure-readiness PASS and T01–T06 user approval recorded; administrative closure approved subject to documentation and Git workflow completion | `1aac9ec` | 2026-10-26 |
| DOC | Update roadmap with BUG-003 completion | `ff39cb1` | 2026-10-23 |
| BUG-003 | Record BUG-003 closure documentation | `548a632` | 2026-10-21 |
| BUG-003 | Closure documentation | `548a632` | 2026-10-21 |
| BUG-003 | Recognise S50 Pro telescope identities | `ea69b99` | 2026-10-21 |
| ENH-003 | Record final ENH-003 closure bookkeeping | `123c5eb` | 2026-10-13 |
| ENH-003 | Final closure bookkeeping | `123c5eb` | 2026-10-13 |
| DOC | Record ENH-003 completion | `70ec93d` | 2026-10-13 |
| ENH-003c | Integrate archive light TIFF conversion workflow | `511ca08` | 2026-10-13 |
| ENH-003b | Add safe archive light TIFF conversion engine | `e39aa04` | 2026-10-13 |
| ENH-003a | Establish archive light layout foundation | `989c0ea` | 2026-10-09 |
| ENH-002 | Record ENH-002 documentation and closure | `18129d2` | 2026-10-07 |
| ENH-002 | Documentation and closure | `18129d2` | 2026-10-07 |
| ENH-002 | Add configurable observation date policy | `2c48ecd` | 2026-10-07 |
| ENH-001 | Integrate and close configuration management enhancement | `4595540` | 2026-10-05 |
| ENH-001c | Update configuration documentation and validate development PDFs | `b630c24` | 2026-10-05 |
| ENH-001c | Handle malformed hierarchy braces and preserve configuration repair | `2425ccf` | 2026-10-01 |
| ENH-001b | Manage saved locations and extract FITS GPS | `c8ac83d` | 2026-10-01 |
| ENH-001a | Implement ENH-001 configuration foundation and archive preferences | `99c3272` | 2026-09-30 |
| DOC | Record Stage 9 closure and BUG-002 completion | `3c75002` | 2026-09-29 |
| BUG-002 | Telescope-aware reconstruction and incremental archive reconciliation | `11a60b5` | 2026-09-29 |
| 9.4b | Close Stage 9 and v1.1.0 release process | `c0c0336` | 2026-09-24 |
| 9.4b | Correct release evidence | `bf3af81` | 2026-09-23 |
| 9.4b | Release Seestar Toolkit v1.1.0 | `b954d97` | 2026-09-23 |
| 9.4a | Assemble and validate release candidate | `6784f8d` | 2026-09-23 |
| DOC | Record Stage 9.3b and BUG-001 completion | `93a4299` | 2026-09-22 |
| BUG-001 | Stop archive light TIFF generation | `58a57b9` | 2026-09-22 |
| 9.3b | Generate and validate documentation PDFs | `e78c3d0` | 2026-09-21 |
| 9.3a | Complete user and public documentation | `e45ca0d` | 2026-09-21 |
| 9.2b | Validate installed CLI and storage workflows | `62cab64` | 2026-09-14 |
| 9.2a | Validate clean installs and Python compatibility | `1f7de39` | 2026-09-13 |
| 9.1d | Validate and close distribution CI | `c3c14dc` | 2026-09-11 |
| 9.1d | Fix CI whitespace validation | `4c40e54` | 2026-09-11 |
| 9.1d | Add CI validation workflow | `7109ba7` | 2026-09-11 |
| 9.1c | Configure package metadata, versioning and builds | `6a6ddf7` | 2026-09-11 |
| 9.1b | Reorganise repository and documentation | `ff304d7` | 2026-09-10 |
| 9.1a | Audit release requirements, compatibility and packaging | `6d72706` | 2026-09-10 |
| 8.3a | Validate and close Stage 8 | `995c988` | 2026-09-08 |
| 8.2g | Validate full real-data remediation | `a329bd9` | 2026-09-08 |
| 8.2f | Correct mosaic target semantics in archive planning | `491ce26` | 2026-09-08 |
| 8.2d | Correct stack-count diagnostic semantics | `02d92ce` | 2026-09-08 |
| 8.2c | Normalize mosaic target comparison | `25587ef` | 2026-09-07 |
| 8.2b | Correct filename FITS diagnostic semantics | `a5fda62` | 2026-09-07 |
| 8.2a | Correct equal-time reconstruction ordering | `65872ec` | 2026-09-07 |
| 8.1e | Consolidate Stage 8.1 discrepancies | `e1a00f2` | 2026-09-07 |
| 8.1d | Validate Dataset 08 multi-session behavior | `d845067` | 2026-09-07 |
| 8.1c | Validate Datasets 05-07 and 09 | `d5e7f92` | 2026-09-07 |
| 8.1b | Validate Datasets 02-04 | `330d69a` | 2026-09-07 |
| 8.1a | Validate Dataset 01 baseline | `5800b47` | 2026-09-07 |
| 7.1j | Validate and close Stage 7 | `db4db43` | 2026-09-04 |
| 7.1i | Validate complete archive workflows | `ae5abdb` | 2026-09-03 |
| 7.1h | Add target archive indexes | `c3052d5` | 2026-09-03 |
| 7.1g | Add archive CLI and dry-run | `f8f07e5` | 2026-09-03 |
| 7.1f | Integrate archive TIFF orchestration | `07fde20` | 2026-09-03 |
| 7.1e | Add safe archive file operations | `7bdc859` | 2026-09-03 |
| 7.1d | Plan archive destinations | `7c1086f` | 2026-09-03 |
| 7.1c | Reconstruct Seestar observations | `6e8590e` | 2026-09-02 |
| 7.1b | Add Seestar input discovery | `610db0d` | 2026-09-02 |
| 7.1a | Define archive architecture and policies | `22c588a` | 2026-09-02 |
| 6.1h | Validate and close Stage 6 | `de1f14c` | 2026-09-01 |
| 6.1g | Validate Stage 6 conversion and batch workflows | `8969837` | 2026-09-01 |
| 6.1f | Add batch conversion | `e6214e1` | 2026-09-01 |
| 6.1e | Integrate single-file convert CLI | `2fb1614` | 2026-09-01 |
| 6.1d | Validate Siril RGB conversion path | `9458bb7` | 2026-09-01 |
| 6.1c | Validate native Seestar RGB conversion path | `98e42b3` | 2026-08-31 |
| 6.1b | Validate raw Bayer conversion path | `8001815` | 2026-08-31 |
| 6.1a | Define conversion pipeline contract | `6c1ee7e` | 2026-08-31 |
| DOC-7 | Add archive organisation stage to roadmap | `b4a6477` | 2026-08-31 |
| DOC-6 | Reorganize change_documents directory | `980a38a` | 2026-08-31 |
| 5.1f | Validate and close Stage 5 | `75f5c92` | 2026-08-31 |
| 5.1e | Validate integrated TIFF output | `3a940cc` | 2026-08-31 |
| 5.1d | Integrate FITS conversion with TIFF output | `54d8c60` | 2026-08-31 |
| 5.1c | Add float32 TIFF output support | `1debcec` | 2026-08-29 |
| 5.1b | Complete TIFF writer file handling | `7a58987` | 2026-08-29 |
| 5.1a | Add TIFF writer foundation | `b399cd7` | 2026-08-29 |
| 4.1f | Validate and close Stage 4 | `2b62892` | 2026-08-29 |
| 4.1e | Define Stage 4 to Stage 5 handoff | `6ef5566` | 2026-08-29 |
| 4.1d | Validate Siril stacked FITS | `e453343` | 2026-08-29 |
| 4.1c | Validate real Seestar stacked FITS | `2c999ae` | 2026-08-29 |
| 4.1b | Implement RGB layout normalization | `22342e0` | 2026-08-28 |
| 4.1a | Define RGB image handling contract | `d7bb974` | 2026-08-28 |
| 3.1e | Validate and close Stage 3 | `938c1e3` | 2026-08-28 |
| 3.1d | Validate mosaic-session FITS demosaicing | `75ee5e8` | 2026-08-28 |
| 3.1c | Validate real Seestar FITS demosaicing | `041ecb7` | 2026-08-27 |
| 3.1b | Implement genuine Bayer interpolation | `19fa8d8` | 2026-08-27 |
| 3.1a | Add Bayer demosaicing foundation | `9691e8b` | 2026-08-27 |
| DOC-5 | Removed resolved Known Issues | `2d1bde5` | 2026-08-27 |
| DOC-4 | Add Codex development guidance | `d7a2fa9` | 2026-08-27 |
| 2.2e | Validate and close Stage 2 | `3f67cfc` | 2026-08-26 |
| 2.2d | Add reliable FITS image classification | `9271283` | 2026-08-26 |
| DOC-3 | Reformat project changelog | `c4dd737` | 2026-08-26 |
| 2.2c | Expand FITS inspection metadata | `3efd84f` | 2026-08-26 |
| DOC-2 | Update archive layout documentation and changelog | `616bc87` | 2026-08-26 |
| TOOL-1 | Refresh FITS inspection utility | `146147a` | 2026-08-25 |
| DOC-1 | Update documentation through Stage 2.2b.2 | `dd77745` | 2026-08-25 |
| 2.2b.2 | Support RGB FITS Images in the FITS Reader | `1a1f209` | 2026-08-25 |
| 2.2b.1 | Extend FITS image model for multiple image layouts | `bacfe07` | 2026-08-05 |
| 2.2a½ | Document FITS investigation and add developer inspection tools | `e746bbe` | 2026-08-03 |
| x.xx | Reorganize test suite structure | `e86d981` | 2026-07-31 |
| x.xx | Move project to repository root | `50d5251` | 2026-07-31 |
| x.xx | Reorganize project documentation | `bfb756c` | 2026-07-31 |
| 2.2a | Stage 2.2a: Add FITS metadata inspection | `e1ae814` | 2026-07-31 |
| 2.1b | Stage 2.1b: Implement FITS image reader | `cca662b` | 2026-07-30 |
| 2.1a | Stage 2.1a: Add FITS subsystem foundation | `4e8df76` | 2026-07-30 |
| 1.0 | Complete Stage 1 : development environment and project foundations | `d43ed58` | 2026-07-30 |

## Release and closure distinctions

- **v1.1.0:** release commit `b954d97` dated **23 September 2026**; annotated tag `v1.1.0` created **24 September 2026**. Subsequent development work is not represented here as a newly published release.
- **BUG-001, BUG-002 and BUG-003:** completed and closed. BUG-003 implementation `ea69b99`, closure documentation `548a632`, and roadmap update `ff39cb1` are separate recorded events.
- **ENH-001, ENH-002 and ENH-003:** completed and closed.
- **ENH-005:** formally complete, with ChatGPT closure approval recorded on 10
  November 2026. ENH-005a through ENH-005d are complete and the temporary
  development-only `--noscrub` option has been removed. Formal closure documentation
  commit: `4262886`. Main-branch integration remains pending.
- **ENH-006:** formally complete and integrated into `main`. Formal-closure
  documentation commit: `a0f4ce3`; strictly formatter-only follow-up commit:
  `25911b4`. GitHub Actions run `43430158866` failed only the scoped Ruff
  formatter gate, and run `43433956734` passed the complete Distribution matrix
  on `main`, including all four macOS ARM64 Python jobs. This records neither a
  release nor enhancement-branch deletion.
- **ENH-007:** implementation is present on
  `enh/ENH-007-telescope-hierarchy` through `696e32d`; ENH-007c, ENH-007d and
  ENH-007e are complete, and Checkpoint 5F passed. Formal development closure
  was approved on 20 November 2026 following Checkpoint 6C PASS, accepting
  feature-branch commit `4b61259`. Formal closure was recorded at `17147d7`,
  which was fast-forwarded into `main` with five feature-branch commits beyond
  the previous local `main`; local `main`, `origin/main` and remote `main` were
  verified at `17147d7f3ede8bd5100642d18774f41134879a1e`. GitHub Actions
  Distribution validation push run
  [`44751144450`](https://github.com/cidermark/seestar-toolkit/actions/runs/44751144450)
  passed for that exact commit. Final integration-evidence documentation is in
  progress. Feature-branch cleanup has not occurred; release is separate scope.
- **S50 Pro qualification Stage 3:** technical PASS and independent
  closure-readiness PASS recorded; T01–T06 user acceptance was approved on 26
  October 2026. Administrative closure is approved subject to completion of
  the documentation and Git workflow. This pending administrative entry has no
  commit identifier. It is not part of the original Stage 3 demosaicing work.
- The `.DS_Store` input discovery warning recorded during qualification is non-blocking; no product defect was confirmed from that finding.

## Provenance and maintenance

- Earlier table entries reflect the targeted Git verification report supplied on 23 October 2026; later additions were checked against local Git history. Neither check independently reran private external datasets.
- Historical implementation narratives and deferred ideas belong in the relevant change reports, `PROJECT_NOTES.md` and the preserved historical snapshot, rather than being duplicated here.
- Record an actual commit only after it exists. Keep implementation, validation, documentation, formal closure and Git actions distinct.
