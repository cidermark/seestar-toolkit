# ENH-008 — Existing-Archive Reorganisation

## 1. Document control

| Item | Value |
|---|---|
| Enhancement | ENH-008 |
| Revision | 9 |
| Status | IN PROGRESS — ENH-008a and ENH-008b COMPLETE; ENH-008c NOT STARTED |
| Design approval date | 3 December 2026 |
| Specification | `docs/development/change_documents/ENH-008/ENH-008_SPECIFICATION.md` |
| Repository | cidermark/seestar-toolkit |
| Baseline | `main` at `884f3e0`, synchronised with `origin/main` at specification creation |
| Current authorisation | ENH-008a and ENH-008b complete; ENH-008c and subsequent activities require separate authorisation |

The Seestar Toolkit Controlled Change Playbook governs the workflow. ENH-009 provides the existing standalone index rebuilding interface and a precedent for controlled development; it does not change the requirements below.

## 2. Objective and scope

Provide controlled copying and moving of existing Seestar Toolkit archived observations between separate archive roots, optionally into a different hierarchy, without reimporting or reconstructing observations. Preserve original observation boundaries and complete observation contents, including user-created content. Source and destination may use identical or different supported hierarchies.

Included are archive recognition and validation, planning and preview, observation identity, chronological numbering, safe transfer and reconciliation, conflict handling, recovery, reporting, CLI integration, and optional direct integration with ENH-009 index rebuilding. Recognition of `_copied` observations includes standalone index rebuilding; compatibility changes shall be narrowly scoped.

Excluded are reimporting or reconstructing observations; reprocessing FITS or TIFF images; modifying FITS headers; in-place reorganisation within one archive root; reorganisation of arbitrary non-Toolkit content outside recognised observations; Master Archive Index generation; JSON Archive Index generation; ENH-010 FITS Metadata Extraction Optimisation; and unrelated refactoring.

## 3. Approved design decisions

All decisions D01–D15 are AGREED. D13, D14 and D15 were approved on 7 December 2026. The approved requirements below govern implementation; implementation details must not silently change them.

### D01 — Source copy marker

After a successful copy, rename the source observation directory from `observation_NN` to `observation_NN_copied`. Explicitly ignored conflicts are successful resolutions and are included in this meaning of `_copied`. Do not mark failed or incomplete copies; moves do not apply the marker.

An existing marker is not proof of transfer to the requested destination. Verify destination contents before deciding whether further action is needed. Recognise marked observations on retries and offer appropriate recovery if the destination is missing or incomplete.

### D02 — Archive root validation

Allow selection of an entire source archive, a hierarchy subdirectory, or an individual observation. Source and destination roots must differ and must not overlap in either direction. Each root must use one consistent hierarchy.

Validate the entire destination archive before making changes. Reject incompatible or ambiguous destination hierarchies and incorrectly selected parent directories containing nested Toolkit archives, even when a nested archive uses the requested hierarchy. Support new and empty destination archives and preserve unrelated directories. Do not guess ambiguous source or destination structures.

### D03 — Chronological observation numbering

Preserve original observation boundaries; do not reconstruct or combine distinct capture sessions. Within each destination hierarchy grouping, order incoming and existing observations chronologically using established Toolkit capture-time information. Safely renumber existing observations as necessary, preserving their complete contents, and preserve existing numbering where possible. Include proposed renumbering in the preview. Do not introduce a new timestamp-resolution policy.

### D04 — Content merging and conflict resolution

Transfer complete observation contents, including Toolkit-managed and user-created files and directories, such as `fits_images`, `seestar_stacked`, `tiff_images`, `siril_processed`, `finals` and other user-created content. Automatically merge directories without conflicts; transfer source-only items and preserve destination-only items. Verify identical regular files using SHA-256; automatically skip and count them without prompting.

Offer these choices for genuine conflicts: Keep both, Overwrite, Ignore, Keep both all, Overwrite all, Ignore all, and Cancel. Bulk choices apply only to remaining conflicts in the current observation and reset for the next observation. Cancel stops the entire reorganisation.

Keep both uses generic `_vNN` versioning for files and directories, for example `siril_processed_v01`, `siril_processed_v02`, `M31_final_v01.tif` and `M31_final_v02.tif`. Select the next available version without overwriting existing items and avoid unnecessary nested version suffixes. Do not introduce application-specific merging rules. Differences in processing content do not create a new observation when original observation identity has been established.

### D05 — Optional index rebuilding

Following fully successful reorganisation, offer:

```text
Would you like to rebuild the destination archive indexes? [y/N]
```

Use the existing ENH-009 Python interface directly, without a subprocess or duplicate index generation. If declined, display the complete runnable standalone index rebuilding command, including the appropriate hierarchy argument where necessary. Do not offer rebuilding after failed or partially completed reorganisation. Report rebuilding failure separately; it does not invalidate an otherwise successful reorganisation. Unattended operation skips rebuilding unless explicitly requested.

### D06 — Ignored conflicts

Ignore is explicitly authorised and successful. For copy, preserve both the ignored source item and destination item, and apply the `_copied` marker upon successful completion. For move, preserve the destination item, remove the explicitly ignored source item and remove the source observation upon successful completion. Clearly communicate the deletion consequence in move conflict prompts, including Ignore all. Count ignored items separately; resolved Ignore decisions do not cause partial completion or failure.

### D07 — Identical files during move operations

For copy, skip verified identical files and retain the source. For move, remove source files after verifying identical destination contents. If verification fails, preserve the source and report failure. No additional confirmation is required for verified identical files. Do not change existing archive command behaviour.

D15 clarifies metadata precedence and the narrowly scoped D14 exception for verified identical destination files.

### D08 — Interrupted operations and safe retries

Recognise completed transfers and avoid duplicate observations. Retry incomplete operations automatically only where safe; report ambiguous recovery situations and obtain user intervention where required. Never overwrite or delete content without necessary verification or explicit authorisation. Preserve safely completed transfers and continue independent observations where safe. Report completed, retried, skipped and failed observations. Prevent silent loss of processing content. The recovery mechanism may be determined during implementation subject to these requirements.

### D09 — Preview and confirmation

Provide a comprehensive dry-run preview without filesystem modifications, including selected observations, destination paths, proposed transfers, identical items, conflicts, proposed renumbering and summary counts. Normal execution requires preview and confirmation. Unattended operation requires explicit selection. Bypassing initial confirmation does not authorise destructive conflict resolution. Unresolved unattended conflicts fail the affected observation; continue independent observations where safe. Cancellation prevents further changes and preserves safely completed transfers.

### D10 — Symbolic links and special files

Recreate symbolic links without following them, preserving stored absolute and relative target paths exactly. Apply standard conflict resolution and compare links by stored target paths. Count identical symbolic links separately. Warn about potentially affected relative links without accessing their targets; never modify or delete link targets. During moves remove source links only after verified recreation or explicit conflict resolution.

Reject unsupported special files and report unreadable content as failure. Detect unsupported content during planning wherever possible. Never silently delete unsupported or unreadable content.

### D11 — Observation identity

Establish identity using original light FITS and Seestar-generated stacked FITS filenames and SHA-256 contents:

- All original FITS filenames and contents identical: same observation.
- No matching original FITS files: different observations.
- Partial FITS match: ambiguous.
- Matching filenames with different contents: ambiguous.
- No original FITS files: identity cannot be established.

Do not automatically merge ambiguous observations. Observation numbering, TIFFs, processing files and final images do not establish identity.

### D12 — Destination hierarchy

Source and destination hierarchies may be identical or different. Support all 64 existing hierarchy arrangements. Separate, non-overlapping archive roots remain mandatory.

### D13 — Destination filesystem compatibility and publication safety

Approved 7 December 2026. Support alternative safe publication mechanisms where available. Determine relevant destination filesystem capabilities before modifying observations; use the safest supported publication mechanism. Retain hard-link publication where appropriate and supported, and support alternative exclusive-publication mechanisms where their safety and compatibility can be established. Do not automatically reject a destination solely because it lacks hard-link publication or another preferred exclusive mechanism.

Capability checks may use isolated temporary probe entries during execution. Safely manage probe artifacts and report probe and cleanup failures. Dry-run planning must not modify archive contents. Capability detection does not guarantee against subsequent filesystem changes.

Where no supported exclusive-publication mechanism is available, a supported fallback with reduced publication guarantees may be used only with explicit user authorisation. Before observation changes, explain the specific reduced guarantees, limitations and risks, and require explicit interactive authorisation. If declined, abort without observation changes. Never silently select the reduced-guarantee fallback. The user may accept reduced guarantees because alternative destination storage may not be available; such acceptance does not bypass mandatory data-protection requirements.

Regardless of mechanism, SHA-256 verification remains mandatory. Source deletion requires successful destination verification and satisfaction of all mandatory preservation requirements. Do not knowingly overwrite existing destination content without authorisation. Archive boundary and path safety remain mandatory; report failed and incomplete transfers. Never silently convert symbolic links to regular files. Unsupported mandatory operations must fail safely. Existing cancellation, conflict-resolution and recovery requirements remain applicable. If mandatory safeguards cannot be satisfied, reduced-guarantee authorisation must not permit the unsafe operation.

For unattended operation, `--yes` does not authorise reduced publication guarantees. A separate explicit option, provisionally named `--allow-unsafe-publication`, authorises only reduced publication guarantees; it does not disable other safety, verification or conflict-resolution safeguards.

Document established compatibility, unverified compatibility and known limitations separately. Do not claim universal support for filesystem types without evidence. Operating-system support does not establish support for every filesystem mounted on that operating system.

### D14 — Filesystem metadata preservation

Approved 7 December 2026. Preserve filesystem metadata during reorganisation under this policy:

| Attribute | Requirement |
|---|---|
| File contents | Mandatory; SHA-256 verified |
| File modification time | Mandatory, within destination filesystem precision |
| Directory modification time | Preserve where practical |
| Regular-file permissions | Preserve where supported and safe |
| Directory permissions | Preserve where supported and safe |
| Access time | Best effort |
| Creation time | Best effort |
| Extended attributes | Best effort |
| Access control lists | Best effort, where safe |
| Ownership | Retain destination defaults |
| Filesystem change time | Not required |
| Symbolic-link stored target | Mandatory; exact preservation |
| FITS headers | Mandatory; unchanged |

Content verification or mandatory metadata preservation failure fails the transfer and preserves the source. Report best-effort preservation failures as warnings. Accept the representable equivalent for destination timestamp precision differences. Do not apply metadata that would compromise security; report a warning. For moves, satisfy all mandatory preservation requirements before removing the corresponding source file.

For merged directories, existing destination directory metadata takes precedence; do not overwrite it merely because incoming content is merged. Do not claim universal metadata preservation without evidence.

D15 provides a narrowly scoped exception to mandatory source modification-time preservation for moves where an existing destination regular file has verified identical contents. All applicable D14 requirements remain mandatory for newly transferred, overwritten and versioned files.

### D15 — Identical file metadata reconciliation

Approved 7 December 2026. Where an existing destination regular file has SHA-256 verified identical contents to its source, existing destination filesystem metadata takes precedence.

For copy, automatically skip the byte-identical file, preserve source and destination, and retain their respective metadata. Do not modify destination metadata to match the source. For move, verify destination content identity using SHA-256, retain existing destination metadata and permit source removal after successful verification and satisfaction of all other applicable safety requirements. Preserve the source if verification fails.

Metadata differences alone are not genuine file-content conflicts and must not trigger conflict-resolution prompts. Report detected metadata differences separately from content conflicts. Do not silently modify existing destination metadata.

For this identical-file move only, D15 excepts D14's mandatory source modification-time preservation: the original source modification time may be lost when the source is removed. This is an approved consequence of retaining existing destination metadata. D15 does not weaken content verification, archive boundary protection, source preservation on failure or any other mandatory safeguard.

## 4. Additional approved requirements

### Copied observation recognition

Recognise `_copied` observations as valid archived observations, including during standalone index rebuilding. Keep compatibility changes narrowly scoped.

### Source index maintenance

Report that source indexes may require rebuilding and display the appropriate standalone command. Do not add an interactive source-index rebuilding prompt.

### Missing hierarchy metadata

Reuse established Toolkit metadata and hierarchy recognition rules. Report failure where required hierarchy components cannot be established.

### Reporting

Provide directory, observation and overall summaries distinguishing transferred, identical, source-only, destination-only, conflicting, overwritten, versioned, ignored, symbolic-link and failed items. Display individual identical filenames only in verbose output. Only genuine conflicts require user interaction. Include relevant counts in dry-run output.

## 5. CLI design

Introduce:

```text
seestar-toolkit reorganise <source> <destination>
```

Options: `--source-action copy`, `--source-action move`, `--hierarchy`, `--dry-run`, `--yes`, `--rebuild-index` and the provisionally named `--allow-unsafe-publication` for explicit unattended authorisation of reduced publication guarantees under D13. Reuse the existing global `--verbose` option and existing configuration and CLI precedence rules wherever applicable. `--yes` does not implicitly authorise overwriting or ignoring conflicting content or reduced publication guarantees. The separate publication option does not bypass mandatory safeguards. CLI implementation requires separate stage authorisation.

## 6. Deferred enhancement

Enhanced observation status markers are a potential future enhancement. An additional `_ignored` suffix, potentially producing `observation_01_copied_ignored`, could distinguish successful copies containing explicitly ignored items. This functionality is excluded from ENH-008 and has no assigned enhancement identifier. The `_copied` marker includes successful copy operations containing explicitly resolved Ignore decisions.

## 7. Implementation stages and control

Each stage requires separate authorisation and closure. Stage evidence shall address its allocated acceptance criteria, focused tests and relevant regressions; the coordinator reviews evidence before closure. No stage is authorised by this specification creation.

### ENH-008a — Recognition, Planning and Preview

Implement archive recognition, hierarchy validation, observation identity, chronological numbering, content inventory and non-destructive dry-run planning. Closure requires reviewed evidence for E008-01–E008-07, including ambiguity, all hierarchy arrangements and preview safety. Execution and later-stage CLI integration are excluded.

### ENH-008b — Execution, Reconciliation and Recovery

Implement safe copying and moving, directory merging, conflict resolution, versioning, renumbering, symbolic links, source markers and interrupted-operation recovery. Closure requires reviewed evidence for E008-08–E008-17, including failures, verification and preservation of contents. CLI integration and documentation remain in stage c.

ENH-008b is COMPLETE — implementation and independent acceptance validation were formally accepted by the development coordinator on 8 December 2026. Overall ENH-008 completion remains pending.

The coordinator and user approved four controlled implementation steps:

1. Execution foundations and filesystem safety. COMPLETE — coordinator accepted 7 December 2026.
2. Content reconciliation and conflict resolution. COMPLETE — coordinator accepted 8 December 2026.
3. Observation execution and renumbering. COMPLETE — coordinator accepted 8 December 2026.
4. Recovery and failure isolation. COMPLETE — coordinator accepted 8 December 2026.

The steps do not replace the formal ENH-008b stage. Corrective work and subsequent steps require separate authorisation; this amendment does not authorise implementation.

Step 1 foundations must distinguish verified byte identity from metadata equivalence, identify and report detected differences, preserve existing destination metadata during identical-content verification, and provide structured evidence for later reconciliation and moves. Step 1 does not implement source removal or complete conflict reconciliation. Subsequent ENH-008b steps apply D15 during identical-file reconciliation and move execution.

### ENH-008c — CLI Integration and Documentation

Implement CLI integration, interactive and unattended operation, reporting, ENH-009 integration, narrowly scoped `_copied` recognition compatibility, user guide and CHANGELOG. Include the separate, provisionally named `--allow-unsafe-publication` option and D13 authorisation behaviour. Closure requires reviewed evidence for E008-18–E008-23 and applicable regression checks.

### Independent validation and formal closure

Perform independent acceptance validation, full regression testing, formal closure, Git integration and remote CI verification under separate authorisation. Closure requires reviewed evidence for E008-24 and E008-25 and all requirements in section 10.

## 8. Acceptance criteria

E008-01–E008-07 were previously accepted as PASS. E008-08–E008-17 were formally accepted as PASS on 8 December 2026. E008-18–E008-25 remain PENDING. Detailed test scenarios may be developed during authorised implementation stages.

| ID | Requirement | Stage |
|---|---|---|
| E008-01 | Source selection and observation recognition | a |
| E008-02 | Archive root and hierarchy validation | a |
| E008-03 | Support for all 64 hierarchy arrangements | a |
| E008-04 | Observation identity and ambiguity detection | a |
| E008-05 | Preservation of observation boundaries | a |
| E008-06 | Chronological numbering and renumbering planning | a |
| E008-07 | Complete, non-destructive dry-run preview | a |
| E008-08 | Verified copy, D14 metadata preservation and `_copied` marking | b — PASS (accepted 8 December 2026) |
| E008-09 | Verified move and source removal after D14 mandatory preservation requirements, subject to D15 identical-file exception | b — PASS (accepted 8 December 2026) |
| E008-10 | Automatic merging, D14 merged-directory metadata precedence and D15 identical-file handling | b — PASS (accepted 8 December 2026) |
| E008-11 | Individual conflict resolution | b — PASS (accepted 8 December 2026) |
| E008-12 | Bulk conflict resolution and versioning | b — PASS (accepted 8 December 2026) |
| E008-13 | Successful handling of ignored conflicts | b — PASS (accepted 8 December 2026) |
| E008-14 | Safe execution of observation renumbering | b — PASS (accepted 8 December 2026) |
| E008-15 | Symbolic link preservation and special-file handling, including D13 mandatory safeguards | b — PASS (accepted 8 December 2026) |
| E008-16 | Interrupted-operation recovery and safe retries | b — PASS (accepted 8 December 2026) |
| E008-17 | Failure isolation, filesystem safety and D13 capability detection and publication safeguards | b — PASS (accepted 8 December 2026) |
| E008-18 | CLI and configuration integration, including D13 publication authorisation option | c |
| E008-19 | Confirmation, cancellation and unattended operation, including D13 reduced-guarantee authorisation | c |
| E008-20 | Directory, observation and overall reporting, including D13 limitations, D14 warnings and D15 metadata differences separately from content conflicts | c |
| E008-21 | ENH-009 index rebuilding integration | c |
| E008-22 | `_copied` observation recognition compatibility | c |
| E008-23 | User documentation and CHANGELOG | c |
| E008-24 | Existing Toolkit behaviour preserved | Final |
| E008-25 | Independent validation and full regression suite | Final |

## 9. Validation and evidence

Authorised stages shall develop focused automated tests and relevant regression checks for their allocated criteria, including representative failure and recovery cases. Validate all 64 hierarchy arrangements, identity ambiguity, non-destructive planning, content and link preservation, conflict choices, renumbering, interrupted operations, CLI modes and index integration as applicable. Preserve existing tests and Toolkit behaviour. Full regression testing and independent acceptance validation are required for final closure; evidence and limitations shall be recorded and reviewed before the relevant stage or overall closure.

### ENH-008a implementation, independent validation and closure evidence

The development coordinator formally accepted and closed ENH-008a on **4 December 2026**. E008-01, E008-02, E008-03, E008-04, E008-05, E008-06 and E008-07 are **PASS**. ENH-008 as a whole remains in progress; the implementation and closure-record commit is pending.

Initial implementation recorded 194 focused tests passed and 1,338 full regression tests passed. Initial independent validation recorded 219 passed and two failed. Both independently identified defects were corrected and seven permanent regression tests added. Final results were 201 focused tests, 1,070 selected regression tests and 1,345 full regression tests passed. The original independent validation suite passed 221 tests; 15 additional independent correction checks passed. All 64 supported hierarchy arrangements were validated, including 192 independent hierarchy workflow cases within the 221 independent validation cases, not additional to them. No test failures remain outstanding.

Ruff lint, implementation-file formatting and whitespace checks passed. Non-destructive planning and symbolic-link safety were independently validated. All 279 repository file hashes were preserved during independent revalidation.

#### Resolved findings

- **F008a-01 — Damaged observation boundaries** (E008-01, E008-05): Conservative ancestor-boundary handling protects damaged ordinary and `_copied` observations while retaining explicit, validated disambiguation for legitimate observation-like hierarchy names. The original reproduction, permanent regression tests and additional independent boundary checks passed. **RESOLVED.**
- **F008a-02 — Inconsistent blocked-placement preview counts** (E008-07): Blocked observations report zero proposed transfers consistently at directory, observation and overall levels while retaining inventory counts and failure diagnostics. The original reproduction, permanent regression tests and additional independent mixed-group checks passed. **RESOLVED.**

#### Limitations and future-stage obligations

Two established duplicate-ZIP fixture warnings remain unchanged. Sixteen pre-existing repository-wide formatting failures remain outside ENH-008 scope. Ambiguous observation-like hierarchy boundaries require explicit, validated disambiguation. Planning results represent filesystem snapshots. ENH-008b must revalidate filesystem state, identities, hashes and path safety before execution; all previously approved ENH-008b execution, reconciliation, recovery and safety requirements remain applicable. No ENH-008a acceptance defects remain outstanding.

### ENH-008b Step 1 implementation and follow-up

Step 1 implementation was delivered with 69 new focused execution tests, 201 existing ENH-008a tests, 1,111 selected regression tests and 1,414 full regression tests passed. Ruff lint, changed-file formatting and whitespace checks passed. The two established duplicate-ZIP warnings remained. The coordinator's review required follow-up on two findings. A subsequent read-only investigation ran 12 targeted tests successfully and made no repository modifications. Neither finding was classified as violating an explicit Revision 2 requirement.

- **F008b-01 — Destination filesystem compatibility:** RESOLVED under D13 within Step 1 scope.
- **F008b-02 — Filesystem metadata preservation:** RESOLVED under D14 within Step 1 scope.
- **F008b-03 — Specification record correction:** RESOLVED; the ENH-008a commit record was corrected.
- **F008b-04 — Incomplete fallback publication cleanup and reporting:** RESOLVED by the targeted correction and its validation.

The D13/D14 corrective implementation was interrupted before changes when an ambiguity was identified between D07 and D14 for identical destination files with differing filesystem metadata. D15 was approved on 7 December 2026 to resolve that ambiguity; the interruption did not change implementation files. D13, D14 and D15 were subsequently implemented and validated within Step 1 scope.

The coordinator accepted and formally closed ENH-008b Step 1 on **7 December 2026**. Accepted evidence comprises 69 initial permanent tests, 22 additional D13–D15 corrective tests and seven F008b-04 tests: **98 Step 1 permanent tests passed**. The final full regression suite passed **1,443 tests**, with the two established duplicate-ZIP warnings and no new warnings. Ruff lint, changed-file formatting and whitespace checks passed; existing tests and assertions were preserved.

Step 1 completion does not formally accept the complete ENH-008b acceptance criteria. E008-08–E008-25 remain PENDING. Destination capability preflight across relevant locations is a later execution responsibility; compatibility with external filesystems remains unverified. Best-effort metadata preservation has platform limitations. Concurrent filesystem changes retain residual race limitations. D15 reconciliation and source removal belong to later steps, and recovery orchestration belongs to Step 4. Interactive/CLI integration remains ENH-008c.

### ENH-008b Step 2 implementation and closure evidence

The coordinator reviewed and accepted ENH-008b Step 2 on **8 December 2026**; review outcome **PASS**. The implementation provides recursive content reconciliation; identical regular-file and symbolic-link handling; D15 metadata precedence and difference reporting; individual and observation-scoped bulk conflict resolution; generic file and directory versioning; overwrite preparation and protection of existing destination content; Ignore and cancellation outcomes; existing destination directory metadata precedence; and structured reconciliation results for subsequent execution and reporting. The implementation and permanent tests are `src/seestar_toolkit/archive/reorganisation_reconciliation.py` and `tests/unit/archive/test_reorganisation_reconciliation.py`.

All **17 new permanent Step 2 cases passed**. Relevant archive regressions passed **1,157 tests**. The final full regression suite passed **1,460 tests**, reconciling as 1,443 + 17 = 1,460. The two established duplicate-ZIP warnings remained, with no new warnings. Ruff lint, changed-file formatting and whitespace checks passed. Existing tests and assertions were preserved. The earlier combined focused run of 313 tests preceded the final three symbolic-link cases; the final full suite covered all final test cases. No outstanding Step 2 defects were identified.

Step 2 completion does not formally accept the complete ENH-008b acceptance criteria; E008-08–E008-25 remain PENDING. Later responsibilities and accepted limitations include destination capability preflight across relevant locations; establishing observation identity and placement before reconciliation; observation-level execution and cancellation handling; verified source removal and Ignore move consequences in Step 3; review of retained replacement artifacts and persistent recovery in Step 4; interactive conflict prompts in ENH-008c; and existing concurrent filesystem race limitations.

### ENH-008b Step 3 implementation and closure evidence

The coordinator reviewed and accepted ENH-008b Step 3 on **8 December 2026**; review outcome **PASS**. The implementation provides observation-level plan execution and destination capability preflight; explicit reduced-publication authorisation; complete observation copy and move; reconciliation with existing observations; verified source removal and source protection; D14 mandatory metadata preservation and D15 identical-file metadata precedence; approved Ignore consequences for copy and move; successful source `_copied` marking; chronological observation renumbering; renumbering collision protection and retained artifact reporting; symbolic-link preservation and safe removal; cancellation handling; and structured execution results for subsequent recovery and reporting. The two new files are `src/seestar_toolkit/archive/reorganisation_observations.py` and `tests/unit/archive/test_reorganisation_observations.py`. Previously approved implementation and test files were not changed.

All **17 new permanent Step 3 cases passed**. Combined ENH-008a and ENH-008b focused tests passed **333**; relevant archive regressions passed **1,174**. The final full regression suite passed **1,477 tests**, reconciling as 1,460 + 17 = 1,477. The two established duplicate-ZIP warnings remained, with no new warnings. Ruff lint, changed-file formatting and whitespace checks passed. Existing tests and assertions were preserved. No outstanding Step 3 defects were identified.

Step 3 completion does not formally accept the complete ENH-008b acceptance criteria; E008-08–E008-25 remain PENDING. Interrupted-operation recovery and safe retries, recovery of retained renumbering and replacement artifacts, and complete operation-level failure isolation remain Step 4 responsibilities. The current executor stops on failure and preserves completed work. Interactive prompts, user-facing reporting and CLI integration remain ENH-008c responsibilities. Existing concurrent filesystem race limitations remain; external filesystem compatibility remains unverified.

### ENH-008b Step 4 implementation and closure evidence

The coordinator reviewed and accepted ENH-008b Step 4 on **8 December 2026**; review outcome **PASS**. Recovery uses persistent records outside both archive roots, recording original content manifests, SHA-256 hashes, placements, resolution mappings and artifact identities across separate invocations. It recognises completed operations, prevents duplicate observations, and recovers missing or incomplete destinations for marked source observations, incomplete copies and partially completed moves while preserving D11 identity requirements. Verified version placements are reused. Verified renumbering artifacts can be recovered and verified replacement backups restored; ambiguous or unproven artifacts are preserved and reported. Independent observations and hierarchy groups continue sequentially where safe, dependent operations are protected, and cancelled work requires explicit authorisation to resume. Structured recovery and execution results are provided through the internal `start_reorganisation()` and `resume_reorganisation()` interfaces.

Step 4 created `src/seestar_toolkit/archive/reorganisation_recovery.py` and `tests/unit/archive/test_reorganisation_recovery.py`, and updated `src/seestar_toolkit/archive/reorganisation_observations.py` and `src/seestar_toolkit/archive/reorganisation_reconciliation.py`.

All **19 new permanent Step 4 test cases passed**. Combined ENH-008 focused tests passed **352**; relevant archive regressions passed **1,193**. The final full regression suite passed **1,496 tests**, reconciling as 1,477 + 19 = 1,496. The two established duplicate-ZIP warnings remained, with no new warnings. Ruff lint, changed-file formatting and whitespace checks passed. Existing tests and assertions were preserved. No outstanding Step 4 defects were identified.

Recovery depends on trustworthy local records and sufficient current filesystem evidence; unproven artifacts require user intervention. Concurrent execution is not supported. Universal crash consistency and power-loss durability are not established, and external filesystem compatibility remains unverified. CLI prompts, authorisation options, reporting integration and index integration remain ENH-008c responsibilities. These are accepted limitations or later-stage responsibilities, not unresolved Step 4 findings. Step 4 completion does not formally accept the ENH-008b acceptance criteria; E008-08–E008-25 remain PENDING. ENH-008b implementation is complete, with independent acceptance validation and formal stage closure pending.

### ENH-008b independent acceptance and formal stage closure

On **8 December 2026**, initial independent acceptance validation recommended **FOLLOW-UP REQUIRED**: 21 independent scenarios passed and six failed, identifying F008b-05–F008b-07. The permanent full regression suite passed 1,496 tests. Independent validation made no repository modifications. Original evidence is retained at `/private/tmp/enh008b-acceptance`.

- **F008b-05 — Capability preflight blocks valid type conflicts: RESOLVED.** Preflight selected a conflicting regular file as a probe directory. The correction selects an appropriate existing plain directory without traversing links or modifying the conflict; Keep both, Overwrite and Ignore reach reconciliation with mandatory capability, publication authorisation and boundary safeguards intact.
- **F008b-06 — Missing empty directory falsely recognised as complete: RESOLVED.** Recovery now verifies directory presence and safely restores missing empty directories without duplicate observations or weakened identity safeguards.
- **F008b-07 — Recursive transfers discard metadata warnings: RESOLVED.** Child warnings now propagate through structured execution and persistent recovery results for copy and move; mandatory preservation requirements and best-effort warning success semantics remain unchanged.

Corrective implementation updated `src/seestar_toolkit/archive/reorganisation_observations.py`, `src/seestar_toolkit/archive/reorganisation_recovery.py`, `src/seestar_toolkit/archive/reorganisation_reconciliation.py` and `tests/unit/archive/test_reorganisation_corrections.py`. Six new permanent regression cases each failed before correction and passed afterwards; the original six failing independent cases also passed after correction.

The coordinator accepted independent revalidation on **8 December 2026**, outcome **PASS**, formally resolving F008b-05–F008b-07 and accepting E008-08–E008-17. All 27 original independent scenarios passed: all six former failures and all 21 previously passing scenarios. No material defects remain identified. Separate revalidation evidence is retained at `/private/tmp/enh008b-revalidation`. All 291 repository files and 245 original independent evidence files retained identical path sets and SHA-256 hashes during revalidation.

Final evidence: corrective module **35 passed**; combined ENH-008 focused tests **358 passed**, comprising 201 ENH-008a and 157 ENH-008b permanent tests; archive regressions **1,199 passed**; full regression **1,502 passed**, reconciling as 1,496 + 6. The 27 independent scenarios are excluded from permanent counts. Two established duplicate-ZIP warnings remained; no new warnings occurred. Ruff lint, changed-file formatting and whitespace checks passed; existing tests and assertions were preserved and specification integrity verified.

Recovery requires trustworthy records and sufficient current filesystem evidence; unproven artifacts require user intervention. Concurrent execution is unsupported; universal crash consistency and power-loss durability are not established; external filesystem compatibility remains unverified; approved best-effort metadata limitations remain applicable. ENH-008c retains CLI integration, interactive prompts, unattended authorisation options, user-facing reporting, index rebuilding integration, `_copied` recognition compatibility and user documentation. ENH-008b completion does not constitute overall ENH-008 completion.

## 10. Formal closure requirements

ENH-008 completion requires all acceptance criteria passed; all implementation stages formally closed; independent validation completed; the full regression suite passed; existing archive, conversion and index rebuilding behaviour preserved; user documentation and CHANGELOG updated; formal closure recorded in this specification; integration into `main`; successful remote CI across supported Python versions; and a clean working tree.

## 11. Approval and closure record

| Item | Status |
|---|---|
| Design decisions and stage plan | APPROVED — 3 December 2026 |
| Specification | Revision 9; D13, D14 and D15 design approved 7 December 2026 |
| ENH-008a | COMPLETE — formally accepted by the development coordinator on 4 December 2026 |
| ENH-008b overall | COMPLETE — formally accepted by the development coordinator on 8 December 2026 |
| ENH-008b Step 1 | COMPLETE — coordinator accepted 7 December 2026 |
| ENH-008b Step 2 | COMPLETE — coordinator accepted 8 December 2026 |
| ENH-008b Step 3 | COMPLETE — coordinator accepted 8 December 2026 |
| ENH-008b Step 4 | COMPLETE — coordinator accepted 8 December 2026 |
| ENH-008c | NOT STARTED; separate authorisation required |
| F008b-01–F008b-07 | RESOLVED |
| D13, D14 and D15 | IMPLEMENTED and VALIDATED within Step 1 scope |
| Acceptance criteria E008-01–E008-07 | PASS |
| Acceptance criteria E008-08–E008-17 | PASS — formally accepted 8 December 2026 |
| Acceptance criteria E008-18–E008-25 | PENDING |
| ENH-008a implementation and closure-record commit | COMPLETE — 4 December 2026; `e9ded99` — ENH-008a: implement and validate archive recognition and planning; coordinator review PASS |
| ENH-008b implementation and closure-record commit | PENDING |
| Final independent ENH-008 validation and overall closure | PENDING |
| Integration and remote CI | PENDING |

No Git operation or implementation stage is authorised by this specification. Record actual stage closure, validation, commit, integration and CI evidence when separately authorised and completed.

End of specification.
