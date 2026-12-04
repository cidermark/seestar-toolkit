# ENH-008 — Existing-Archive Reorganisation

## 1. Document control

| Item | Value |
|---|---|
| Enhancement | ENH-008 |
| Revision | 2 |
| Status | IN PROGRESS — ENH-008a COMPLETE |
| Design approval date | 3 December 2026 |
| Specification | `docs/development/change_documents/ENH-008/ENH-008_SPECIFICATION.md` |
| Repository | cidermark/seestar-toolkit |
| Baseline | `main` at `884f3e0`, synchronised with `origin/main` at specification creation |
| Current authorisation | ENH-008a complete; ENH-008b and ENH-008c require separate authorisation |

The Seestar Toolkit Controlled Change Playbook governs the workflow. ENH-009 provides the existing standalone index rebuilding interface and a precedent for controlled development; it does not change the requirements below.

## 2. Objective and scope

Provide controlled copying and moving of existing Seestar Toolkit archived observations between separate archive roots, optionally into a different hierarchy, without reimporting or reconstructing observations. Preserve original observation boundaries and complete observation contents, including user-created content. Source and destination may use identical or different supported hierarchies.

Included are archive recognition and validation, planning and preview, observation identity, chronological numbering, safe transfer and reconciliation, conflict handling, recovery, reporting, CLI integration, and optional direct integration with ENH-009 index rebuilding. Recognition of `_copied` observations includes standalone index rebuilding; compatibility changes shall be narrowly scoped.

Excluded are reimporting or reconstructing observations; reprocessing FITS or TIFF images; modifying FITS headers; in-place reorganisation within one archive root; reorganisation of arbitrary non-Toolkit content outside recognised observations; Master Archive Index generation; JSON Archive Index generation; ENH-010 FITS Metadata Extraction Optimisation; and unrelated refactoring.

## 3. Approved design decisions

All decisions D01–D12 are AGREED. The approved requirements below govern implementation; implementation details must not silently change them.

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

Options: `--source-action copy`, `--source-action move`, `--hierarchy`, `--dry-run`, `--yes` and `--rebuild-index`. Reuse the existing global `--verbose` option and existing configuration and CLI precedence rules wherever applicable. `--yes` does not implicitly authorise overwriting or ignoring conflicting content. CLI implementation requires separate stage authorisation.

## 6. Deferred enhancement

Enhanced observation status markers are a potential future enhancement. An additional `_ignored` suffix, potentially producing `observation_01_copied_ignored`, could distinguish successful copies containing explicitly ignored items. This functionality is excluded from ENH-008 and has no assigned enhancement identifier. The `_copied` marker includes successful copy operations containing explicitly resolved Ignore decisions.

## 7. Implementation stages and control

Each stage requires separate authorisation and closure. Stage evidence shall address its allocated acceptance criteria, focused tests and relevant regressions; the coordinator reviews evidence before closure. No stage is authorised by this specification creation.

### ENH-008a — Recognition, Planning and Preview

Implement archive recognition, hierarchy validation, observation identity, chronological numbering, content inventory and non-destructive dry-run planning. Closure requires reviewed evidence for E008-01–E008-07, including ambiguity, all hierarchy arrangements and preview safety. Execution and later-stage CLI integration are excluded.

### ENH-008b — Execution, Reconciliation and Recovery

Implement safe copying and moving, directory merging, conflict resolution, versioning, renumbering, symbolic links, source markers and interrupted-operation recovery. Closure requires reviewed evidence for E008-08–E008-17, including failures, verification and preservation of contents. CLI integration and documentation remain in stage c.

### ENH-008c — CLI Integration and Documentation

Implement CLI integration, interactive and unattended operation, reporting, ENH-009 integration, narrowly scoped `_copied` recognition compatibility, user guide and CHANGELOG. Closure requires reviewed evidence for E008-18–E008-23 and applicable regression checks.

### Independent validation and formal closure

Perform independent acceptance validation, full regression testing, formal closure, Git integration and remote CI verification under separate authorisation. Closure requires reviewed evidence for E008-24 and E008-25 and all requirements in section 10.

## 8. Acceptance criteria

E008-01–E008-07 are accepted as PASS. All remaining criteria are pending. Detailed test scenarios may be developed during authorised implementation stages.

| ID | Requirement | Stage |
|---|---|---|
| E008-01 | Source selection and observation recognition | a |
| E008-02 | Archive root and hierarchy validation | a |
| E008-03 | Support for all 64 hierarchy arrangements | a |
| E008-04 | Observation identity and ambiguity detection | a |
| E008-05 | Preservation of observation boundaries | a |
| E008-06 | Chronological numbering and renumbering planning | a |
| E008-07 | Complete, non-destructive dry-run preview | a |
| E008-08 | Verified copy and `_copied` marking | b |
| E008-09 | Verified move and source removal | b |
| E008-10 | Automatic merging and identical-file handling | b |
| E008-11 | Individual conflict resolution | b |
| E008-12 | Bulk conflict resolution and versioning | b |
| E008-13 | Successful handling of ignored conflicts | b |
| E008-14 | Safe execution of observation renumbering | b |
| E008-15 | Symbolic link preservation and special-file handling | b |
| E008-16 | Interrupted-operation recovery and safe retries | b |
| E008-17 | Failure isolation and filesystem safety | b |
| E008-18 | CLI and configuration integration | c |
| E008-19 | Confirmation, cancellation and unattended operation | c |
| E008-20 | Directory, observation and overall reporting | c |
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

## 10. Formal closure requirements

ENH-008 completion requires all acceptance criteria passed; all implementation stages formally closed; independent validation completed; the full regression suite passed; existing archive, conversion and index rebuilding behaviour preserved; user documentation and CHANGELOG updated; formal closure recorded in this specification; integration into `main`; successful remote CI across supported Python versions; and a clean working tree.

## 11. Approval and closure record

| Item | Status |
|---|---|
| Design decisions and stage plan | APPROVED — 3 December 2026 |
| Specification | Revision 2; design approved |
| ENH-008a | COMPLETE — formally accepted by the development coordinator on 4 December 2026 |
| ENH-008b and ENH-008c | NOT STARTED; separate authorisation required |
| Acceptance criteria E008-01–E008-07 | PASS |
| Acceptance criteria E008-08–E008-25 | PENDING |
| ENH-008a implementation and closure-record commit | PENDING |
| Final independent ENH-008 validation and overall closure | PENDING |
| Integration and remote CI | PENDING |

No Git operation or implementation stage is authorised by this specification. Record actual stage closure, validation, commit, integration and CI evidence when separately authorised and completed.

End of specification.
