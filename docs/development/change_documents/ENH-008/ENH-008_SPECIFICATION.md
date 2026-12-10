# ENH-008 — Existing-Archive Reorganisation

## 1. Document control

| Item | Value |
|---|---|
| Enhancement | ENH-008 |
| Revision | 19 |
| Status | FORMAL CLOSURE, INTEGRATION AND REMOTE CI COMPLETE — completion record publication PENDING |
| Design approval date | 3 December 2026 |
| Specification | `docs/development/change_documents/ENH-008/ENH-008_SPECIFICATION.md` |
| Repository | cidermark/seestar-toolkit |
| Baseline | `main` at `884f3e0`, synchronised with `origin/main` at specification creation |
| Current authorisation | ENH-008a and ENH-008b complete; ENH-008c formally closed; final ENH-008 validation requires separate authorisation |

The Seestar Toolkit Controlled Change Playbook governs the workflow. ENH-009 provides the existing standalone index rebuilding interface and a precedent for controlled development; it does not change the requirements below.

## 2. Objective and scope

Provide controlled copying and moving of existing Seestar Toolkit archived observations between separate archive roots, optionally into a different hierarchy, without reimporting or reconstructing observations. Preserve original observation boundaries and complete observation contents, including user-created content. Source and destination may use identical or different supported hierarchies.

Included are archive recognition and validation, planning and preview, observation identity, chronological numbering, safe transfer and reconciliation, conflict handling, recovery, reporting, CLI integration, and optional direct integration with ENH-009 index rebuilding. Recognition of `_copied` observations includes standalone index rebuilding; compatibility changes shall be narrowly scoped.

Excluded are reimporting or reconstructing observations; reprocessing FITS or TIFF images; modifying FITS headers; in-place reorganisation within one archive root; reorganisation of arbitrary non-Toolkit content outside recognised observations; Master Archive Index generation; JSON Archive Index generation; ENH-010 FITS Metadata Extraction Optimisation; and unrelated refactoring.

## 3. Approved design decisions

All decisions D01–D17 are AGREED. D13, D14 and D15 were approved on 7 December 2026; D16 and D17 were approved on 8 December 2026. The approved requirements below govern implementation; implementation details must not silently change them.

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

For unattended operation, `--yes` does not authorise reduced publication guarantees. A separate explicit option, named `--allow-reduced-publication`, authorises only reduced publication guarantees; it does not disable other safety, verification or conflict-resolution safeguards.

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

### D16 — Recovery Record Management

Approved 8 December 2026. Store recovery records in a dedicated `recovery` directory within the existing Toolkit user configuration area, outside both source and destination archive roots. Automatically create a record when execution begins; dry runs must not create recovery records or recovery directories. Retain records for interrupted, failed, partial and cancelled operations; automatically remove records after fully successful reorganisation. Records must be accessible only to the current user.

When the normal reorganisation command is invoked, check for a matching incomplete operation before starting new execution. Match original source scope, destination archive root, destination hierarchy and copy or move action. Display matching operation details and offer to resume; never silently replace a matching incomplete operation with a new one.

Provide `seestar-toolkit reorganise --list-recovery` to display outstanding operations with operation identifier, source, destination, copy or move action, start time, status, available observation completion counts and the corresponding resume command. Provide `seestar-toolkit reorganise --resume <operation-id>` to recover the original settings from the persistent record without requiring them again. Cancelled operations require explicit authorisation before resumption.

Preserve all D08 recovery and execution safeguards; do not bypass content verification or conflict resolution. Ambiguous recovery requires user intervention. `--yes` does not implicitly authorise resuming cancelled operations or accepting reduced publication guarantees. Do not remove records after partial, failed or cancelled execution. Do not introduce a separate record deletion command, configurable retention periods or automatic expiry policies. Reuse the completed ENH-008b recovery interfaces.

### D17 — Reduced Publication Option Name

Approved 8 December 2026. The CLI option is `--allow-reduced-publication`, replacing the provisional `--allow-unsafe-publication` name to describe the approved D13 behaviour accurately. All mandatory D13 safeguards and explicit authorisation requirements remain unchanged. The internal `allow_reduced_publication` parameter does not require renaming.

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

Options: `--source-action copy`, `--source-action move`, `--hierarchy`, `--dry-run`, `--yes`, `--rebuild-index` and the `--allow-reduced-publication` for explicit unattended authorisation of reduced publication guarantees under D13. Reuse the existing global `--verbose` option and existing configuration and CLI precedence rules wherever applicable. `--yes` does not implicitly authorise overwriting or ignoring conflicting content or reduced publication guarantees. The separate publication option does not bypass mandatory safeguards. Recovery discovery, listing and explicit resumption follow D16 using `--list-recovery` and `--resume <operation-id>`; these forms do not require supplying the original operation settings again. CLI implementation requires separate stage authorisation.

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

Implement CLI integration, interactive and unattended operation, reporting, ENH-009 integration, narrowly scoped `_copied` recognition compatibility, user guide and CHANGELOG. Include the separate `--allow-reduced-publication` option and D13 authorisation behaviour. Closure requires reviewed evidence for E008-18–E008-23 and applicable regression checks. D16 recovery management and D17 option naming apply. Design and the following structure were approved on 8 December 2026; implementation of each step requires separate authorisation.

1. **Step 1 — CLI Integration and Configuration: COMPLETE.** Primary criterion E008-18. Implement the `reorganise` command and options, configuration and precedence, planning and execution interfaces, dry-run behaviour, and recovery record management, discovery, listing and invocation.
2. **Step 2 — User Interaction and Reporting: COMPLETE.** Primary criteria E008-19 and E008-20. Implement preview and confirmation, individual and bulk conflict prompts, cancellation and unattended operation, reduced-publication authorisation, recovery interaction, and execution summaries, warnings and diagnostics.
3. **Step 3 — Index Integration, Compatibility and Documentation: COMPLETE.** Primary criteria E008-21–E008-23. Implement ENH-009 index rebuilding integration and failure isolation, manual rebuild command reminders, `_copied` recognition compatibility, user guide and CHANGELOG.

Each step requires focused implementation testing and development coordinator review. Independent ENH-008c acceptance validation and formal closure follow all three steps. Final independent ENH-008 validation, overall closure, Git integration and remote CI are separate activities.

### Independent validation and formal closure

Perform independent acceptance validation, full regression testing, formal closure, Git integration and remote CI verification under separate authorisation. Closure requires reviewed evidence for E008-24 and E008-25 and all requirements in section 10.

## 8. Acceptance criteria

E008-01–E008-07 were previously accepted as PASS. E008-08–E008-17 were formally accepted as PASS on 8 December 2026. E008-18–E008-23 were formally accepted as PASS on 9 December 2026. E008-24–E008-25 were accepted as PASS on 9 December 2026. Detailed test scenarios may be developed during authorised implementation stages.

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
| E008-18 | CLI and configuration integration, including D16 recovery record management, discovery, listing and resume, and D17 publication authorisation option | c — PASS (accepted 9 December 2026) |
| E008-19 | Confirmation, cancellation and unattended operation, including D13/D17 reduced-publication authorisation and D16 recovery interaction and cancelled-operation authorisation | c — PASS (accepted 9 December 2026) |
| E008-20 | Directory, observation and overall reporting, including D16 recovery listing details, D13 limitations, D14 warnings and D15 metadata differences separately from content conflicts | c — PASS (accepted 9 December 2026) |
| E008-21 | ENH-009 index rebuilding integration | c — PASS (accepted 9 December 2026) |
| E008-22 | `_copied` observation recognition compatibility | c — PASS (accepted 9 December 2026) |
| E008-23 | User documentation and CHANGELOG | c — PASS (accepted 9 December 2026) |
| E008-24 | Existing Toolkit behaviour preserved | Final — PASS (accepted 9 December 2026) |
| E008-25 | Independent validation and full regression suite | Final — PASS (accepted 9 December 2026) |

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

### ENH-008c Step 1 implementation review and closure record

The development coordinator reviewed and accepted Step 1 implementation and focused validation on **8 December 2026**, outcome **PASS**. Step 1 is COMPLETE; this does not constitute formal acceptance of E008-18, which remains pending independent ENH-008c acceptance validation.

Implementation covers CLI command registration, argument validation, configuration and precedence; integration with existing planning, execution and recovery interfaces; non-destructive dry-run; D16 recovery record management, discovery, listing and resumption; and the D17 reduced publication option. Mandatory safeguards apply to interactions deferred to Step 2. Index execution is deferred to Step 3. Recovery records are stored in the Toolkit configuration area's `recovery` directory, with directory mode 0700 and record mode 0600. The existing record format is extended with optional CLI context; records lacking required CLI context are rejected diagnostically rather than guessing original settings.

Validation recorded **48 new focused tests passed**, **589 relevant regression tests passed**, and **1,550 full regression tests passed**, an increase of 48 over the 1,502 baseline. Two established duplicate-ZIP warnings remained. Ruff lint, changed-file formatting and whitespace checks passed; the specification was preserved during implementation. The standalone `pytest` invocation encountered a collection/import issue; the full suite passed using `python -m pytest`, which shall be used for subsequent validation.

### F008b-08 — Operation-Wide Publication Preflight: formal resolution

Discovered during ENH-008c Step 2 integration, F008b-08 was a confirmed material defect in the previously completed ENH-008b recovery engine affecting D13, E008-17 and E008-19. Group-by-group preflight permitted observation changes before a later destination group was found to require reduced-publication authorisation.

The correction assesses publication capabilities operation-wide before transfers, renumbering or retained-artifact recovery, for new and resumed operations. Unauthorised reduced publication prevents observation-changing execution. Structured `authorisation_required` outcomes and `RecoveryResult.publication_requirements` supply affected locations, capability details and publication limitations. Existing per-group capability checks, mandatory safeguards and independent failure isolation remain; directory timestamps are preserved around capability probes.

The initial pre-correction selection recorded seven failures and four passes; the original reproduction was corrected. Corrective validation passed 16 permanent regression tests, 605 relevant regressions and the full suite of 1,566 tests, an increase of 16 over 1,550. Two established duplicate-ZIP warnings remained. Ruff lint, changed-file formatting and whitespace checks passed.

Targeted independent revalidation passed six isolated fixture scenarios and the 16 focused corrective regression tests. It verified copy and move authorisation gates, explicitly authorised execution, recovery and preservation of previously completed work, mandatory safeguards and independent failure isolation. Structured authorisation-required information was accepted as sufficient for CLI integration. All seven working-tree file hashes were unchanged, and original and corrective evidence was preserved. Broader regression suites were not repeated during targeted independent revalidation.

Evidence: original `/private/tmp/enh008c-step2-preflight-1slfrwcd/evidence.json` (SHA-256 `6b5c4d0d5b81cf86b5e22102aec701149b90b2c4d8ff97923d64df46d789c138`); corrective `/private/tmp/f008b08-revalidation-uvkwdokf/evidence.json` (SHA-256 `22e8601f6dd4b6891a06465ae92718f72f9c2ff30ed2276d480f1d9ceedb3d31`); independent `/private/tmp/f008b08-independent/evidence.json`, script `/private/tmp/f008b08-independent/validate.py`, and focused regression log `/private/tmp/f008b08-independent/focused.log`.

The development coordinator reviewed the correction and independent revalidation: **PASS**. F008b-08 is **RESOLVED — 8 December 2026**; E008-17 acceptance is reaffirmed and E008-19 formal acceptance remains pending. No additional material defects were identified. Filesystem capability assessments are snapshots and capabilities may subsequently change; concurrent modification limitations remain, and external filesystem compatibility remains unverified.

### ENH-008c Step 2 implementation and focused validation

The development coordinator accepted Step 2 implementation and focused validation on **8 December 2026**, review outcome **PASS**. Step 2 is COMPLETE; formal acceptance of E008-19 and E008-20 remains pending independent ENH-008c validation.

Implementation covers preview and initial confirmation; all approved individual and bulk conflict choices with observation-local bulk decision scope; cancellation and unattended operation; explicit reduced publication authorisation; recovery discovery, listing and resumption interaction; cancelled-operation authorisation; directory, observation and overall reporting; D14 metadata preservation warnings and D15 metadata differences separately from content conflicts; normal and verbose output; operational diagnostics and exit statuses. Production CLI execution and resumption are enabled. `--yes` selects unattended execution but does not implicitly authorise destructive conflicts, cancelled-operation resumption or reduced publication. Integration with the corrected F008b-08 operation-wide authorisation gate reuses the same recovery record following explicit authorisation and preserves observations when authorisation is declined. Step 3 index execution remains gated.

The eight Python files changed during Step 2 and their purposes are:

- `src/seestar_toolkit/cli.py` — CLI integration.
- `src/seestar_toolkit/archive/reorganisation_cli.py` — command execution and resumption orchestration.
- `src/seestar_toolkit/archive/reorganisation_interaction.py` — confirmations, conflict and recovery interactions.
- `src/seestar_toolkit/archive/reorganisation_reporting.py` — summaries, warnings and diagnostics.
- `src/seestar_toolkit/archive/reorganisation_observations.py` — observation execution integration.
- `src/seestar_toolkit/archive/reorganisation_recovery.py` — recovery and authorisation integration.
- `tests/unit/archive/test_reorganisation_cli.py` — CLI integration tests.
- `tests/unit/archive/test_reorganisation_interaction.py` — interaction and reporting tests.

The existing F008b-08 permanent regression tests were preserved. Validation recorded 61 new permanent interaction and reporting tests, 48 existing Step 1 tests and 16 existing F008b-08 tests: **125 focused CLI and publication tests passed**. Relevant regressions passed **666**; the full suite passed **1,627**, an increase of 61 over the 1,566 baseline. Four existing Step 1 expectations were updated without changing test counts. Two established duplicate-ZIP warnings remained. Ruff lint, changed-file formatting, and tracked and untracked whitespace checks passed.

Representative CLI transcripts: `/private/tmp/enh008c-step2-final-o7tcikp9/preview.log`, `/private/tmp/enh008c-step2-final-o7tcikp9/conflict-and-success.log` and `/private/tmp/enh008c-step2-final-o7tcikp9/recovery.log`. Previously documented filesystem compatibility, capability snapshot and concurrency limitations remain applicable. No additional material defects or unresolved design decisions were identified.

### ENH-008c Step 3 implementation and focused validation

The coordinator accepted Step 3 implementation and focused and regression validation on **9 December 2026**. Step 3 is COMPLETE; ENH-008c remains IN PROGRESS pending independent acceptance validation and formal closure. E008-18–E008-23 remain pending formal acceptance; E008-24 and E008-25 remain pending final ENH-008 validation.

Index integration calls `rebuild_archive_indexes()` directly after successful reorganisation and recovery cleanup. Interactive runs offer destination rebuilding; `--rebuild-index` explicitly authorises it, while unattended runs otherwise skip it. Failed, partial, cancelled and dry-run operations never rebuild indexes. Index failure preserves successful transfers, exit status 0 and completed recovery cleanup. Declined, skipped and unsuccessful rebuilding prints shell-quoted manual commands; source index maintenance receives a separate command without automatic rebuilding or an additional prompt. ENH-009 remains responsible for discovery, hierarchy validation, generation and cleanup. Actual integration tests verified `{location}/{target}` produces `Home/INDEX.md` with applicable configuration passed through.

Compatibility tests covered marked and unmarked observations, historical, current and stack layouts, conversion inference, symbolic-link boundaries, and verification of a second destination despite an existing `_copied` marker. Step 3 changed:

- `src/seestar_toolkit/archive/recognition.py` — recognise one `_copied` suffix while preserving numbering rules.
- `src/seestar_toolkit/archive/reorganisation_recognition.py` — reuse shared recognition and reject repeated suffixes.
- `src/seestar_toolkit/archive/reorganisation_cli.py` — enable index options and retain configuration and source-hierarchy context.
- `src/seestar_toolkit/archive/reorganisation_interaction.py` — invoke post-execution index handling.
- `src/seestar_toolkit/archive/reorganisation_indexes.py` — new ENH-009 integration, failure isolation and manual commands.
- `tests/unit/archive/test_reorganisation_indexes.py` — 39 new permanent cases.
- `tests/unit/archive/test_reorganisation_cli.py` — replace the superseded index-gate expectation.
- `tests/unit/archive/test_reorganisation_interaction.py` — enable index integration expectations and decline optional rebuilding in existing cases.
- `docs/user/SEESTAR_TOOLKIT_USER_GUIDE.md` — document reorganisation, recovery, indexing and limitations.
- `docs/development/CHANGELOG.md` — add an unreleased ENH-008 entry without declaring release or completion.

Accepted focused validation passed **164**; relevant regressions passed **990**; the full suite passed **1,666**, with two established duplicate-ZIP warnings. The total reconciles as 1,627 previous tests plus 39 new permanent cases; existing test counts were unchanged. New coverage addresses E008-21 integration and failure isolation and E008-22 compatibility. E008-23 implementation review checked the guide against CLI help, validated five representative command forms and verified ten navigation anchors. Ruff lint, formatting checks for all eight changed Python files, `git diff --check` and whitespace checks for every untracked file passed. All 16 F008b-08 tests remained intact, existing independent evidence was preserved, and Revision 14 remained unchanged during implementation.

Actual CLI evidence in `/private/tmp/enh008c-step3-evidence-bdvgkhy4/` covers accepted, declined and unsuccessful rebuilding. All three returned exit status 0, retained the successful source marker and destination FITS content, and left zero recovery records. The coordinator's targeted User Guide review passed with one approved clarification concerning destination hierarchy components; it covered the ENH-008 sections but was not complete proofreading of historical sections and did not independently execute the documented commands. The clarification has been applied.

Older recovery records without index context use current default configuration and may require a manually supplied source hierarchy. Existing filesystem, concurrency, metadata preservation and recovery limitations remain applicable. No material defects or outstanding design decisions were identified.

### ENH-008c independent acceptance and formal closure

Earlier stage evidence records the status at each historical checkpoint; the acceptance below supersedes their then-pending dispositions.

The development coordinator accepted independent ENH-008c validation on **9 December 2026**, outcome **PASS**, formally accepting E008-18–E008-23 and closing ENH-008c. All three implementation steps remain complete; the ENH-008c commit is pending. No material implementation defects or outstanding design decisions were identified. E008-24 and E008-25, final independent ENH-008 validation, overall closure, integration and remote CI remain pending.

Independent dispositions and evidence:

- **E008-18 — PASS:** built-in, saved-default, explicit-config and CLI precedence; dry-run snapshots and absence of writes; invalid-argument exit codes; recovery listing, matching and explicit resume; original move settings; recovery directory mode 0700 and record mode 0600; successful record cleanup.
- **E008-19 — PASS:** initial refusal without archive changes; individual Keep both, Overwrite and Ignore move outcomes; observation-local bulk choices and destructive Ignore warning; cancellation preserving completed work; separate cancelled-resume authorisation; unattended conflict protection; and the operation-wide publication gate through the CLI.
- **E008-20 — PASS:** preview and actual renumbering agreement; normal and verbose identical-filename reporting; metadata differences separate from conflicts; copy markers, source removal, relative-link and preservation warnings; and previously recorded results distinguished from new execution.
- **E008-21 — PASS:** interactive index acceptance and decline, runnable manual command, unattended opt-in and skip, successful resumed reorganisation, no rebuild after unsuccessful, cancelled or dry-run execution, telescope-first placement, isolated index failure and successful recovery cleanup, source maintenance reminders without automatic rebuilding, and direct ENH-009 Python interface reuse by source review.
- **E008-22 — PASS:** marked sources verified into a new destination, standalone index rebuilding of marked observations, actual inferred TIFF conversion, unchanged original FITS hashes, and rejection of symbolic-link inference and selections inside observations.
- **E008-23 — PASS:** User Guide and CHANGELOG accurately describe supported commands, conflict consequences, recovery, index integration and approved limitations; representative syntax and quoted manual commands exercised; documentation of original configuration-file selection and current values on resume agrees with implementation.

Nineteen representative synthetic FITS scenarios passed using actual filesystem operations and separate CLI processes; interactive runs used real pseudo-terminals. A driver redirected only the default configuration location to each fixture; controlled faults simulated reduced publication capability and index rebuilding failure. Dry-run and initial refusal preserved archive and configuration snapshots without recovery records. Unattended conflicts preserved differing source and destination content while independent observations completed. Cancellation preserved completed work and recovery state; unauthorised resumption preserved source, destination and record bytes. The publication gate prevented destination observations and `_copied` markers before authorisation; explicit authorisation resumed the same record. Move choices produced expected retained, versioned, overwritten or ignored content; renumbering preserved complete existing payload; index failure preserved transfer, exit status 0 and recovery cleanup.

An initial conversion fixture lacked required `IMAGETYP` classification metadata; a correctly classified synthetic light passed on repetition. The coordinator accepted this as a fixture correction, not an implementation finding, and preliminary evidence was retained.

Independent focused validation passed **164 tests in 8.86 seconds**. Repository Ruff lint, formatting for all 13 changed/new Python files, tracked whitespace and individual checks for all eight untracked files passed. The full suite was deliberately not rerun during independent validation. The accepted Step 3 baseline remains **164 focused**, **990 relevant regression** and **1,666 full-suite tests**, with two established duplicate-ZIP warnings; 1,627 plus 39 new permanent cases reconciles to 1,666. Final full regression validation remains pending.

All 299 repository file hashes, including untracked files, matched before and after independent validation; all 62 previously captured independent-evidence files remained unchanged. The validator made no repository modifications, Git mutations or formal acceptance actions and used no real user archives or recovery records. Evidence is retained in `/private/tmp/enh008c-independent-20261209/`: `acceptance-results.json`, `fixture-final-state.json` (486 entries including hashes, modes, modification times and stored link targets), `cli-final-007.txt`, `cli-final-022.txt`, `cli-final-023.txt`, `cli-final-024.txt`, `focused.log`, `quality.log`, `repository-before.json`, `repository-after.json`, `validate.py`, `additional.py` and `non_target.py`.

Approved limitations remain: no whole-operation rollback; capability assessments are snapshots; concurrent archive modification is unsupported; external filesystem compatibility is unverified; best-effort metadata preservation limits; reduced-publication visibility risks; no universal crash-consistency or power-loss guarantee; and previously documented recovery and historical configuration limitations.

### ENH-008c commit checkpoint

The development coordinator accepted the user-executed ENH-008c commit checkpoint as **COMPLETE on 9 December 2026**: `0870b4b ENH-008c: complete CLI integration, interaction, indexing and documentation`. The commit changed 16 files: eight new and eight modified, with 3,521 insertions and 123 deletions. Staged whitespace checks passed, no unexpected files were staged, and the post-commit working tree was clean. The earlier independent acceptance record's pending commit status describes its historical checkpoint.

E008-01–E008-23 remain PASS; E008-24–E008-25, final independent ENH-008 validation, overall formal closure, integration into main and remote CI verification remain PENDING.

### Final independent ENH-008 validation and formal closure

The coordinator accepted final independent validation and all 25 acceptance criteria on **9 December 2026**, review **PASS**, and formally closed ENH-008. E008-01–E008-23 were previously accepted; E008-24 and E008-25 are now PASS. All material implementation findings were resolved and independently revalidated; no outstanding material application defects were identified. Earlier records describe their historical checkpoints. The final documentation and toolchain commit, integration into main, remote CI verification, integration completion record and branch cleanup remain pending separately controlled activities.

E008-24 verified existing archive creation and incremental processing, repeat import without duplicate observations, standalone uint16 RGB TIFF conversion, archive-aware batch conversion with unchanged FITS hashes, existing configuration behaviour, current and historical-layout indexing, and CLI version and invalid usage. A 20:00 capture imported before a 19:00 capture confirmed original archive processing retained arrival numbering while reorganisation applied approved chronological ordering.

E008-25 verified integrated copy into a different hierarchy preserving complete payloads, empty directories, symbolic-link text and observation boundaries, with source markers and destination index rebuilding; integrated move with chronological renumbering, identical-content reconciliation, destination-only content preservation, verified source removal and recovery cleanup; and controlled interruption and successful resume preserving content, recognising completed work and avoiding duplication.

The full independent regression command `PYTHONDONTWRITEBYTECODE=1 /Users/mark/venvs/seestar-toolkit/bin/python -m pytest -p no:cacheprovider` passed **1,666 tests in 32.86 seconds**, with two established duplicate-ZIP warnings and zero discrepancy from the accepted baseline. Repository-wide Ruff lint, formatting for all 27 Python files added or modified by ENH-008 at that checkpoint, and cumulative and working-tree whitespace checks passed. All 299 repository file hashes and all 720 captured prior-evidence files and path sets remained unchanged during validation. Evidence resides in `/private/tmp/enh008-final-independent-20261209/`: `final-acceptance.json`, `workflow-final.json`, `recovery-recheck/recovery-confirmed.json`, `fixture-final-state.json`, `full.log`, `quality.log`, `repository-before.json` and `repository-after.json`.

### PDF toolchain maintenance and User Guide acceptance

The separately approved bounded toolchain maintenance, corrective validation and final User Guide acceptance are COMPLETE. The generator and independent validator use the approved ENH-008 User Guide baseline and support independent generation and validation with `--user-guide`; existing modes, approved-source integrity safeguards and Quick Start baseline and artifacts were preserved. PDF toolchain documentation was updated. A table layout defect was corrected by moving a long configuration key below its table without functional content changes; the independent validator was corrected to preserve literal inline-code characters, including the recovery-path tilde.

Positive and negative corrective validation and all 17 targeted toolchain checks passed, as did syntax, scoped Ruff lint and formatting, and whitespace checks. Two clean builds were byte-identical; candidate validation, installation and independent installed-artifact validation passed, and both manifest entries were verified. Generation used `PYTHONDONTWRITEBYTECODE=1 /Users/mark/venvs/seestar-toolkit/bin/python tools/generate_documentation_pdfs.py --user-guide`; independent validation used `PYTHONDONTWRITEBYTECODE=1 /Users/mark/venvs/seestar-toolkit/bin/python tools/validate_documentation_pdfs.py --user-guide --render-dir /private/tmp/enh008-pdf-validator-qrsxipp_/render`. Both exited successfully.

The final User Guide Markdown SHA-256 is `a3fb54e735356ed763cdeeee0f8d2099dde6712e3620751b80df92969599daf9`; the PDF SHA-256 is `431a7f6d8fd0cb997700d7d721a500e158c07236e21a2197d5392a1e97334bc6`. The PDF has 43 pages and 188,619 bytes; `docs/user/SEESTAR_TOOLKIT_USER_GUIDE.sha256` contains the coordinator-verified entries. Full-size visual inspection covered pages 1–3, 18–20, 25–29 and 40, including every table-containing page; all 43 pages received overview inspection. The original page 19 overlap was resolved; no material rendering, content or pagination defects remained.

Evidence: `/private/tmp/enh008-pdf-toolchain-t8m04btp/completion-evidence.json`, `/private/tmp/enh008-pdf-render-fix-62uzw4ba/failure-evidence.json`, `/private/tmp/enh008-pdf-validator-qrsxipp_/completion-evidence.json` and `/private/tmp/enh008-pdf-validator-qrsxipp_/validator.diff`. The final correction preserved all 84 captured previous evidence files. Application code and permanent application tests remained unchanged during PDF maintenance; the accepted 1,666-test baseline was retained without rerunning the full suite.

The reported pre-existing Quick Start PDF/source timestamp discrepancy remains outstanding, outside ENH-008 scope and not a closure blocker; existing validation safeguards remain applicable. Unchanged Quick Start SHA-256 values: Markdown `a9ad6207ba7d07d1ca40c737c020ff2ae8a307112dbd1e5cbb3f0b26269d9710`, PDF `a846baaed22ed1284c4d5b6b1a1b5b2ec830e3819d99ade5e11beeea0bd86b13`, manifest `027e9cf25f60d9717c4c9c514fb97c7584919d18a913ba728d0d13ded072bacc`.

### Integration and remote CI completion record

The coordinator accepted the final documentation and toolchain commit, integration, remote push and remote CI evidence. Overall ENH-008 formal closure remains dated **9 December 2026**, with all 25 acceptance criteria PASS. Earlier records describe their historical pending checkpoints.

The final commit `354a20f docs: complete ENH-008 formal closure and regenerate User Guide PDF` changed seven files, with 161 insertions and 39 deletions. Staged whitespace checks passed and the post-commit working tree was clean. The five ENH-008 commits in chronological order are `c566092` (approved specification), `e9ded99` (ENH-008a recognition and planning), `1ba83a4` (ENH-008b execution, reconciliation and recovery), `0870b4b` (ENH-008c CLI integration, interaction, indexing and documentation), and `354a20f` (formal closure and User Guide PDF regeneration).

On **9 December 2026**, main was fast-forwarded from `884f3e0` to `354a20f`, integrating all five commits. The integration changed 35 files with 9,972 insertions and 58 deletions, had no merge conflicts, and left a clean working tree. Push to `origin/main` succeeded. The feature branch remains intact pending cleanup.

The [Distribution validation workflow, run 48324305241](https://github.com/cidermark/seestar-toolkit/actions/runs/48324305241), was triggered by a push to main and validated `354a20f6b24c1c7650e15e16fd55dbc70773ad3f`. It completed successfully on 9 December 2026 in 12 minutes 9 seconds; the coordinator accepted the evidence on **10 December 2026**. All macOS arm64 candidate jobs passed: Python 3.11 job `148375090425`, Python 3.12 job `148375089849`, Python 3.13 job `148375090481`, and Python 3.14 job `148375090263`.

Every reported validation step succeeded: release-relevant runner verification, declared test and build dependency installation, public fixture and history checks, full test suite, Ruff, applicable formatting, incremental whitespace, distribution building and inspection, isolated installation smoke tests, and verification that tracked files were not modified. The coordinator reviewed the complete JSON output of `gh run view 48324305241 --repo cidermark/seestar-toolkit --json headSha,status,conclusion,jobs`. No remote test count is inferred; the separately accepted local regression result remains 1,666 passed.

Preparation of this integration completion record is COMPLETE. Its commit and push, remote CI verification of that commit, feature branch cleanup and Enhancement Inventory update remain PENDING.

## 10. Formal closure requirements

ENH-008 completion requires all acceptance criteria passed; all implementation stages formally closed; independent validation completed; the full regression suite passed; existing archive, conversion and index rebuilding behaviour preserved; user documentation and CHANGELOG updated; formal closure recorded in this specification; integration into `main`; successful remote CI across supported Python versions; and a clean working tree.

The coordinator accepted formal enhancement closure on 9 December 2026. Integration and remote verification of `354a20f` are complete; publication and remote verification of this subsequent completion record remain pending.

## 11. Approval and closure record

| Item | Status |
|---|---|
| Design decisions and stage plan | APPROVED — 3 December 2026 |
| Specification | Revision 19; D13, D14 and D15 design approved 7 December 2026; D16 and D17 approved 8 December 2026 |
| ENH-008a | COMPLETE — formally accepted by the development coordinator on 4 December 2026 |
| ENH-008b overall | COMPLETE — formally accepted by the development coordinator on 8 December 2026 |
| ENH-008b Step 1 | COMPLETE — coordinator accepted 7 December 2026 |
| ENH-008b Step 2 | COMPLETE — coordinator accepted 8 December 2026 |
| ENH-008b Step 3 | COMPLETE — coordinator accepted 8 December 2026 |
| ENH-008b Step 4 | COMPLETE — coordinator accepted 8 December 2026 |
| ENH-008c design and three-step structure | APPROVED — 8 December 2026 |
| ENH-008c | COMPLETE — formally accepted 9 December 2026 |
| ENH-008c Step 1 | COMPLETE — implementation and focused validation accepted by the development coordinator on 8 December 2026 |
| ENH-008c Step 2 | COMPLETE — implementation and focused validation accepted by the development coordinator on 8 December 2026 |
| ENH-008c Step 3 | COMPLETE — implementation and focused validation accepted on 9 December 2026 |
| F008b-01–F008b-08 | RESOLVED |
| D13, D14 and D15 | IMPLEMENTED and VALIDATED within Step 1 scope |
| Acceptance criteria E008-01–E008-07 | PASS |
| Acceptance criteria E008-08–E008-17 | PASS — formally accepted 8 December 2026 |
| Acceptance criteria E008-18–E008-23 | PASS — formally accepted 9 December 2026 |
| Acceptance criteria E008-24–E008-25 | PASS — accepted 9 December 2026 |
| Independent ENH-008c validation | COMPLETE — 9 December 2026 |
| ENH-008c commit checkpoint | COMPLETE — 9 December 2026; `0870b4b` — ENH-008c: complete CLI integration, interaction, indexing and documentation; coordinator review PASS |
| ENH-008a implementation and closure-record commit | COMPLETE — 4 December 2026; `e9ded99` — ENH-008a: implement and validate archive recognition and planning; coordinator review PASS |
| ENH-008b implementation and closure-record commit | COMPLETE — 8 December 2026; `1ba83a4` — ENH-008b: implement and validate archive execution, reconciliation and recovery; 15 files changed, 4,441 insertions, 25 deletions; staged whitespace check PASS; post-commit working tree clean; development coordinator review PASS |
| Final independent ENH-008 validation | COMPLETE — 9 December 2026 |
| PDF toolchain maintenance and User Guide acceptance | COMPLETE — 9 December 2026 |
| Overall ENH-008 formal closure | COMPLETE — 9 December 2026 |
| Final documentation and toolchain commit | COMPLETE — `354a20f`, 9 December 2026 |
| Integration into main and remote push | COMPLETE — `354a20f`, 9 December 2026 |
| Remote CI verification of `354a20f` | COMPLETE — accepted 10 December 2026 |
| Integration completion record prepared | COMPLETE |
| Integration completion record commit and push | PENDING |
| Remote CI verification of integration-record commit | PENDING |
| Feature branch cleanup | PENDING |
| Enhancement Inventory update | PENDING |

No Git operation or implementation stage is authorised by this specification. Record actual stage closure, validation, commit, integration and CI evidence when separately authorised and completed.

End of specification.
