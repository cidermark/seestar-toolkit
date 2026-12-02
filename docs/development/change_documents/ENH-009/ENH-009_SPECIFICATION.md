# ENH-009 — Standalone Archive Index Rebuilding

## 1. Document control

| Item | Value |
|---|---|
| Enhancement | ENH-009 |
| Title | Standalone Archive Index Rebuilding |
| Revision | 4 |
| Status | COMPLETE — coordinator accepted 2 December 2026; final closure documentation commit and publication pending |
| Repository | cidermark/seestar-toolkit |
| Baseline branch | main |
| Last verified baseline | d13dd95 |
| Implementation authorised | ENH-009a, ENH-009b and ENH-009c complete and committed; overall development acceptance complete |

### Related enhancements

- ENH-007 — Configurable Telescope Identity in Archive Hierarchy.
- ENH-008 — Existing-Archive Reorganisation.
- ENH-010 — FITS Metadata Extraction Optimisation.
- Future enhancement — Master Archive Index Generation.

The Seestar Toolkit Controlled Change Playbook governs the development workflow.

## 2. Objective

Provide a standalone capability to regenerate indexes within an existing Seestar Toolkit archive without reimporting, relocating or modifying archived observations.

Refactor existing index generation functionality into a reusable component that can be used by the existing archive command, the standalone index rebuilding command and future archive reorganisation functionality.

### Guiding principle

Index files are regenerable informational documents intended for the convenience of the user.

They are not authoritative archive records, are not required for image processing and are not a prerequisite for normal Seestar Toolkit archive processing.

## 3. Current behaviour

Index generation is currently associated with archive processing.

The existing implementation:

- Generates indexes following archive operations.
- Uses archive planning and execution information.
- Extracts metadata from archived FITS files.
- Places indexes according to the ENH-007 target-based placement rules.
- Provides safe index file replacement.
- Does not provide a standalone archive index rebuilding command.

## 4. Expected behaviour

The user shall be able to rebuild indexes throughout an existing Seestar Toolkit archive using a dedicated CLI command.

The rebuild shall:

- Discover existing archived observations.
- Identify the existing archive hierarchy.
- Extract observation metadata.
- Apply current configuration settings where applicable.
- Generate indexes at the first hierarchy level.
- Record observations that cannot be indexed.
- Replace existing indexes and remove obsolete indexes.
- Preserve all archived observation contents.

## 5. Scope

### Included

- Shared index generation functionality.
- Standalone archive discovery and recognition.
- Archive hierarchy identification.
- Historical archive compatibility.
- Observation metadata extraction and resolution.
- Revised index placement.
- Observation-level failure reporting.
- Index replacement and obsolete index removal.
- CLI integration.
- Dry-run and verbose reporting.
- Automated tests and user documentation.

### Excluded

- Archive reorganisation or relocation.
- Modification of observation boundaries or numbering.
- FITS header or image data modification.
- TIFF conversion.
- Configuration modification.
- General FITS metadata extraction optimisation.
- Master archive index generation.
- Unrelated code refactoring.
- Support for arbitrary third-party archive structures.

## 6. Approved design decisions

### D01 — Command syntax and operating modes

Provide the command:

`seestar-toolkit index rebuild <archive-root>`

Support:

- `--dry-run`
- `--hierarchy`
- Existing global `--verbose`

The index command shall support a subcommand structure to accommodate future index-related functionality.

The `--hierarchy` option provides an explicit hierarchy definition when automatic identification is ambiguous. The supplied hierarchy must be validated against the existing archive.

### D02 — Supported archive structures

Support existing Seestar Toolkit archive structures, including:

- Historical and current archive layouts.
- Archives created before ENH-007.
- All supported non-empty hierarchy token combinations and orderings.
- Observations containing lights, stacks or both.
- Observations with or without TIFF images.
- Archives with missing, damaged or obsolete indexes.

Support established historical and current FITS light directory layouts.

Existing indexes shall not generally be required for archive recognition or rebuilding.

### D03 — Archive hierarchy identification

Identify the existing archive hierarchy using available FITS metadata and directory structure.

Use:

- Target metadata.
- Recognised telescope identity.
- Established observing-night date policies.
- Location directory identification by elimination.

Both supported observing-night date policies shall be considered during hierarchy identification.

Hierarchy identification shall not depend on the currently configured hierarchy, location definitions or observing-night date policy.

Where automatic identification is ambiguous, permit an explicitly supplied hierarchy to be validated.

If the hierarchy cannot be established or validated, terminate without modifying indexes.

Do not invent telescope identities or infer them from focal length.

### D04 — Observation discovery and recognition

Discover observations using established observation directory naming and structural recognition rules.

Preserve:

- Existing observation boundaries.
- Observation numbering.
- Gaps in observation numbering.
- Additional user-created files and directories.

TIFF images are not required for observation recognition.

Ignore directory structures that do not conform to the established hierarchy under D08, and do not follow symbolic links.

Report identifiable incomplete or damaged observations in accordance with D06.

Do not reconstruct or regroup archived observations.

### D05 — Metadata sources and precedence

#### D05a — FITS metadata selection

Preserve established index metadata extraction behaviour, including:

- Inspection of archived light FITS files.
- Selection of the first stack using established case-insensitive filename ordering.
- Light metadata precedence over stack metadata.
- First usable metadata value selection.
- First and last light timestamps.
- Light and stack counts.
- Existing metadata interpretation and formatting.

Additional stack metadata may be inspected where necessary for hierarchy identification or integrity validation.

Reuse extracted metadata where practical.

#### D05b — Metadata extraction optimisation

Deferred to ENH-010.

General FITS access and image loading optimisation is outside ENH-009.

#### D05c — Current configuration

Rebuilt indexes shall reflect current configuration settings where metadata is not represented by the existing archive hierarchy.

In particular:

- Resolve locations using available GPS metadata and current location definitions.
- Resolve omitted observing-night dates using the current date policy.
- Preserve existing hierarchy directory values where the corresponding token is present.

Do not reorganise archive directories to reflect changed configuration.

#### D05d — Historical metadata recovery

Preserve the existing narrow ENH-007 target recovery fallback.

Historical target recovery is a best-effort fallback. A usable FITS OBJECT value, including the literal value `Unknown`, is acceptable target metadata.

Where neither FITS metadata nor the existing hierarchy supplies a target, retain the established recovery fallback from an existing index using an exact observation path match.

Do not extend this fallback to other metadata fields.

Recover permitted historical metadata before replacing or removing existing indexes, subject to the following approved limitation. Where an observation cannot be indexed, apply D06. An index replacement following an observation failure may result in the loss of historical target information that existed only in a previous index. Recovery on a subsequent attempt is not guaranteed in these exceptional circumstances. Additional mechanisms to preserve historical target information across failed indexing attempts are not required. Do not introduce recovery fields, backup indexes, sidecar files or persistent recovery records.

**Rationale, approved 27 November 2026:** The user confirmed that Seestar normally supplies an OBJECT header value, including `Unknown` where applicable. The independently reproduced scenario requires missing usable target metadata combined with a subsequent FITS read failure and retry. The user considers this sufficiently exceptional that additional implementation complexity is not justified. Indexes remain regenerable informational documents rather than authoritative archive records.

### D06 — Metadata error handling

Use observation-level failure isolation.

Successfully identified observations shall be indexed normally.

Missing optional metadata shall use established fallback values and shall not prevent an observation from being indexed.

Examples include:

- Missing stack count.
- Missing capture mode.
- Missing individual telescope identity.
- Unresolved location.
- Missing optional timestamps or other optional metadata.

Where an observation cannot be indexed, continue processing other observations.

Record failed observations in a separate section at the end of the affected index:

`## Observations not indexed`

Include:

- Relative observation path.
- Concise failure reason.

Omit this section when there are no observation failures.

Apply this behaviour consistently to all consumers of the shared index generation component.

### D07 — Index formatting and placement

#### D07.1 — Formatting

Preserve established index formatting wherever applicable, including:

- Markdown formatting and escaping.
- Observation grouping and numbering.
- Metadata field names and ordering.
- Date and time formatting.
- Exposure formatting.
- Existing fallback values.

Use the first hierarchy directory value as the index heading, with established value formatting where applicable.

Where the index covers multiple targets, retain target grouping and identification using the existing consolidated index formatting as the basis.

Include the observation failure section agreed under D06.

#### D07.2 — Placement

Generate an `INDEX.md` file within each applicable immediate hierarchy directory beneath the archive root.

This rule applies regardless of which hierarchy token appears first.

For example:

| First hierarchy token | Example index path |
|---|---|
| Target | M 42/INDEX.md |
| Location | Warfield_Home/INDEX.md |
| Session end date | 20260104/INDEX.md |
| Telescope | S50_b90071df/INDEX.md |

Each index shall cover the observations beneath its corresponding first-level hierarchy directory.

Do not generate an archive-root `INDEX.md` under the new placement policy.

This decision supersedes the ENH-007 target-based placement rules.

Master index generation remains outside ENH-009.

#### D07.3 — Shared functionality

All consumers shall use the same index placement and formatting functionality.

### D08 — Index replacement and obsolete index removal

An explicit index rebuild authorises replacement of existing indexes and removal of obsolete indexes.

Successful hierarchy identification or explicit validation is required before any index modifications.

Once the hierarchy has been identified or validated, conformity to it is sufficient to establish whether a directory is within the scope of index rebuilding and removal. Ignore directory structures that do not conform. An observation-free conforming directory remains eligible even if it was not created by Seestar Toolkit; neither historical observation evidence nor index ownership or provenance is required.

During rebuilding:

- Regenerate correctly placed indexes with observations at the correct hierarchy level.
- Create missing indexes.
- Remove correctly placed indexes in conforming scopes where successful discovery confirms there are no observations, without generating empty replacement indexes. Take no action where such a scope has neither observations nor an `INDEX.md`.
- Remove obsolete `INDEX.md` files outside the correct hierarchy level within conforming scopes. Where corresponding observations exist, remove them only after all corresponding replacement indexes have been successfully published. Where successful discovery confirms that a conforming scope contains no corresponding observations, remove its indexes without requiring replacements.
- Remove a legacy archive-root index after successful publication of its corresponding replacement indexes, or without replacement where successful discovery confirms that the recognised archive contains no observations.
- Preserve affected indexes and report failure where discovery is incomplete or has failed. Do not treat observation discovery or metadata failure as confirmation that no observations exist. Handle identifiable incomplete or damaged observations under D06.
- Recover permitted historical metadata before replacing or removing existing indexes, subject to D05d's approved best-effort limitation.
- Reuse existing safe index replacement functionality.
- Leave existing indexes unchanged when regenerated contents are identical.
- Report filesystem failures and continue processing independent indexes.
- Restrict operations to the supplied archive root.
- Do not follow symbolic links.
- Ignore indexes accessible through symbolic links.
- Leave `MASTER_INDEX.md` and all other archive contents untouched.
- Do not delete directories, including those left empty following index removal.

No ownership identification, generator markers, persistent backup files or additional confirmation prompts are required.

For the identified hierarchy `{target}/{location}/{session_end_date}`, given `M 42/Home/20260104/observation_01/fits_images/lights/Light.fit`, `M 31/Home/20260104/INDEX.md` and `Personal/Home/20260104/INDEX.md`, index the M 42 observation at the first hierarchy level and remove both observation-free indexes. Both directories conform; the name `Personal` does not exempt it.

Obsolete index removal applies to standalone index rebuilding and subsequent ENH-008 integration.

Normal archive processing shall use the revised index placement rules but shall not perform obsolete index cleanup.

**Clarifications approved 1 December 2026:** Revision 3 defined empty index removal but left uncertainty about recognition of observation-free scopes. The user confirmed that hierarchy conformity is sufficient and historical observation evidence is unnecessary. The governing principle is: **No observations = No data = Empty index = Remove.** This clarification resolves the reported empty-scope recognition blocker.

### D09 — Safe replacement and recovery

Merged into D08.

The identifier is retained for decision traceability.

### D10 — Reporting, validation and exit codes

Provide concise standard reporting covering:

- Archive root.
- Identified hierarchy.
- Observations discovered.
- Observations indexed.
- Observations not indexed.
- Indexes created.
- Indexes updated.
- Indexes unchanged.
- Obsolete indexes removed.
- Filesystem failures.

Report individual failures with paths and concise reasons.

Use the existing global verbose option for additional index-level detail.

Dry-run shall perform discovery, hierarchy identification, metadata extraction and index generation without writing or removing files.

Dry-run reporting shall clearly identify proposed rather than completed actions.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | Successful completion without failures |
| 1 | Observation, index or filesystem failures, or inability to complete the rebuild |

Apply the same exit code rules to dry-run for detectable failures.

### D11 — Reuse and ENH-008 integration

Provide a reusable Python index generation and rebuilding component within Seestar Toolkit.

The component shall support:

- Existing archive processing.
- Standalone index rebuilding.
- Subsequent ENH-008 integration.

Avoid duplicate index generation implementations.

Do not require internal invocation of a CLI command to access the rebuilding capability.

Provide the obsolete index cleanup functionality required by ENH-008 without implementing archive reorganisation itself.

## 7. Implementation stages

### ENH-009a — Shared index generation

- Refactor existing index generation into reusable functionality.
- Implement revised index placement and formatting.
- Implement observation-level failure reporting.
- Integrate the shared functionality into the existing archive command.
- Preserve unrelated archive behaviour.
- Validate the existing archive integration.

### ENH-009b — Standalone index rebuilding

- Implement archive discovery and recognition.
- Implement hierarchy identification and explicit hierarchy validation.
- Resolve metadata using agreed sources and current configuration.
- Generate indexes using the shared functionality.
- Implement obsolete index removal.
- Preserve all non-index archive contents.
- Validate historical and current archive structures.

### ENH-009c — CLI integration and validation

- Introduce the index command and rebuild subcommand.
- Integrate hierarchy override, dry-run and verbose options.
- Implement standard reporting and exit codes.
- Update relevant user documentation.
- Perform end-to-end validation.
- Perform full regression testing.

Each stage requires separate authorisation and evidence review.

## 8. Acceptance criteria

### Shared index generation — ENH-009a

| ID | Acceptance criterion |
|---|---|
| E009-01 | Existing archive processing uses shared index generation functionality. |
| E009-02 | Indexes are placed at the first hierarchy level for every supported hierarchy. |
| E009-03 | Target-specific indexes retain established formatting. |
| E009-04 | Multi-target indexes retain target grouping and identification. |
| E009-05 | Missing optional metadata uses established fallback values. |
| E009-06 | Failed observations are reported within indexes without preventing valid observations from being indexed. |
| E009-07 | Normal archive processing does not remove obsolete indexes. |
| E009-08 | Unrelated archive behaviour remains unchanged. |

### Standalone rebuilding — ENH-009b

| ID | Acceptance criterion |
|---|---|
| E009-09 | Existing supported historical and current archive structures are recognised. |
| E009-10 | All supported hierarchy combinations and orderings are covered by automated tests. |
| E009-11 | Both observing-night date policies are considered during hierarchy identification. |
| E009-12 | A valid explicit hierarchy resolves automatic identification ambiguity. |
| E009-13 | An invalid or unresolved hierarchy causes termination without index modifications. |
| E009-14 | Observation boundaries and numbering are preserved. |
| E009-15 | Current configuration is applied where metadata is not represented by the existing hierarchy. |
| E009-16 | Permitted historical target metadata is recovered before existing indexes are replaced or removed, subject to D05d's approved best-effort limitation. |
| E009-17 | Missing, outdated and manually created indexes at valid destinations are regenerated as appropriate. Empty indexes are not generated for conforming scopes containing no observations. |
| E009-18 | Obsolete indexes are removed following successful replacement. Existing indexes within confirmed empty conforming scopes are removed without replacement or historical observation evidence. |
| E009-19 | Failed index replacement preserves the existing index and corresponding obsolete indexes. Affected existing indexes are preserved when discovery is incomplete or has failed. |
| E009-20 | Identical regenerated indexes remain unchanged. |
| E009-21 | Independent indexes continue processing following filesystem failures. |
| E009-22 | Symbolic links are not followed and operations remain within the archive root. |
| E009-23 | MASTER_INDEX.md and non-index archive contents remain unchanged. Indexes within non-conforming directory structures remain unchanged. |
| E009-24 | The rebuilding capability is directly reusable by future ENH-008 functionality. |

### CLI integration and validation — ENH-009c

| ID | Acceptance criterion |
|---|---|
| E009-25 | The index rebuild command is available with the agreed syntax and options. |
| E009-26 | Standard reporting provides accurate operation totals and failure details. |
| E009-27 | Verbose reporting provides additional index-level information. |
| E009-28 | Dry-run performs the required processing without modifying files. |
| E009-29 | Successful operations return exit code 0. |
| E009-30 | Observation, index and filesystem failures return exit code 1. |
| E009-31 | Repeated rebuilding of an unchanged archive produces identical index contents. |
| E009-32 | Relevant user documentation is updated. |
| E009-33 | Full regression tests and established code quality checks pass. |

## 9. Historical firmware validation

Include synthetic FITS test observations representing historical and modern Seestar firmware metadata.

The historical example shall include:

- Model-only telescope description: Seestar S50.
- Stack filename without an embedded frame count.
- Missing capture mode.
- Available GPS metadata.

The modern example shall include:

- Recognised individual telescope identity.
- Stack filename containing an embedded frame count.
- Available capture mode.
- Available GPS metadata.

Verify that:

- Both observations are successfully indexed.
- The original model-only telescope description is preserved.
- No individual telescope identity is invented.
- Missing stack count and capture mode are represented as unknown.
- Available modern metadata is correctly reported.
- Historical and modern observations can coexist within an index.
- Current location configuration is applied where appropriate.

Original user FITS files and identifying GPS coordinates are not required in the automated test fixtures.

## 10. Validation requirements

Validation shall include:

- Focused automated tests for each implementation stage.
- Historical archive compatibility tests.
- Supported hierarchy combination tests.
- Metadata resolution and failure handling tests.
- Index placement and formatting tests.
- Safe replacement and obsolete index removal tests.
- CLI and dry-run tests.
- Archive regression tests.
- Full test suite and established code quality checks.

Validation evidence shall be reviewed against the acceptance criteria before formal stage completion.

ENH-009b validation shall additionally cover correctly placed and obsolete indexes with no observations; the D08 M 42, M 31 and Personal example; conforming observation-free directories and non-conforming directory structures; legacy archive-root indexes; incomplete or failed observation discovery; identifiable damaged observations; preservation of directories after index removal; replacement dependencies; and archive-root containment and symbolic link safeguards.

### ENH-009a implementation, independent validation and closure evidence

The feature branch checkpoint was completed and ENH-009a implementation was authorised and completed. Its Git commit remains pending.

Independent validation originally returned **FOLLOW-UP REQUIRED**, identifying a historical target recovery limitation after an observation read failure and retry. On 27 November 2026 the user approved the limitation recorded in D05d. Following review of the implementation and independent validation evidence, the development coordinator's revised acceptance disposition is:

| Criterion | Disposition |
|---|---|
| E009-01 | PASS |
| E009-02 | PASS |
| E009-03 | PASS |
| E009-04 | PASS |
| E009-05 | PASS |
| E009-06 | PASS — approved limitation |
| E009-07 | PASS |
| E009-08 | PASS — approved limitation |

Independent validation recorded 184 focused tests passed; the full regression suite passed 943 tests with two warnings; Ruff and `git diff --check` passed. All 64 supported hierarchy combinations and orderings were independently exercised through complete archive workflows. Synthetic FITS fixtures verified historical and modern firmware compatibility. Safe index replacement and preservation of obsolete indexes were verified. No unrelated regression coverage was removed. Both warnings were confirmed as pre-existing duplicate-member release-validation fixtures. Independent validation made no repository changes.

No corrective implementation was required after approval of the limitation. ENH-009a formal stage closure evidence is recorded here. At that checkpoint ENH-009b and ENH-009c implementation authorisation and overall ENH-009 formal closure remained pending.

### ENH-009b implementation, independent validation and closure evidence

ENH-009b implementation is **COMPLETE**; its Git commit is pending. The implementation adds `src/seestar_toolkit/archive/index_rebuilding.py` and its tests in `tests/unit/archive/test_index_rebuilding.py`, and updates `archive/__init__.py`, `archive/index_models.py`, `archive/indexing.py` and `tests/unit/archive/test_indexing.py`. The reusable Python interface `rebuild_archive_indexes` supports direct rebuilding without invoking a CLI.

Original independent validation identified two metadata precedence defects: D05a selected a target lexically rather than the first usable light-before-stack value, and D05c could replace an existing hierarchy target with FITS metadata. Corrective implementation addressed both. Targeted independent revalidation passed: `Z Light Target` won over `A Stack Target`; `Home/Archived Target/observation_07` retained `Archived Target` over `Changed FITS Target`. Filename ordering, first usable values, first-stack and historical fallback behaviour were verified. The approved D05d best-effort limitation remains in effect.

The development coordinator reviewed and accepted implementation, corrections and independent validation on **1 December 2026**. The acceptance dispositions are:

| Criterion | Disposition | Evidence |
|---|---|---|
| E009-09 | PASS | Historical and current archive structures recognised. |
| E009-10 | PASS | All 64 supported hierarchy combinations and orderings validated. |
| E009-11 | PASS | Both observing-night date policies considered. |
| E009-12 | PASS | Valid explicit hierarchy resolves ambiguity. |
| E009-13 | PASS | Invalid or unresolved hierarchy leaves indexes unchanged. |
| E009-14 | PASS | Observation boundaries and numbering preserved. |
| E009-15 | PASS | Current configuration applies to omitted metadata; hierarchy values take precedence. |
| E009-16 | PASS | Historical target recovery precedes replacement or removal, subject to approved D05d limitation. |
| E009-17 | PASS | Applicable indexes regenerated; empty conforming scopes do not receive empty indexes. |
| E009-18 | PASS | Obsolete indexes removed with replacement dependencies; confirmed empty conforming scopes require no historical evidence. |
| E009-19 | PASS | Replacement and incomplete discovery failures preserve affected indexes. |
| E009-20 | PASS | Identical regenerated indexes remain unchanged. |
| E009-21 | PASS | Independent indexes continue after filesystem failures. |
| E009-22 | PASS | Root containment and symbolic link safeguards verified. |
| E009-23 | PASS | Master index, non-index contents and non-conforming structures preserved. |
| E009-24 | PASS | Rebuilding is directly reusable for future ENH-008 integration. |

Revision 4 D08 compliance was validated, including the M 42, M 31 and Personal example, observation-free conforming scopes, non-conforming structures, root indexes, incomplete discovery, damaged observations and replacement dependencies. ENH-009a normal archive regression compatibility was retained.

Final targeted independent revalidation recorded **291 focused tests passed**, **1050 full-suite tests passed** with two established duplicate-ZIP fixture warnings, independent diagnostics passed, Ruff passed, formatting passed for 52 files, and `git diff --check` passed. Earlier accepted independent evidence remains applicable to unchanged functionality. ENH-009c is **NOT STARTED**; overall ENH-009 remains open.


### ENH-009c implementation, independent validation and closure evidence

The development coordinator accepted ENH-009c implementation and independent validation on **2 December 2026**. ENH-009c is **COMPLETE**; its Git commit is pending. The command `seestar-toolkit index rebuild ARCHIVE_ROOT` supports `--hierarchy`, `--dry-run`, `--config` and the existing global `--verbose` option. It uses the existing configuration loader and shared rebuilding and index rendering functionality. Standard reporting provides observation and index totals, removal and filesystem failure counts, and path-specific diagnostics; verbose reporting adds index-level actions. Exit codes are 0 for success, 1 for operational failures, and the established argument parsing code 2 for invalid usage.

Dry-run shares discovery, hierarchy identification, metadata resolution, rendering and comparison with rebuilding, and assesses removal without modifying files. It cannot predict failures arising only during actual filesystem writes or removals. The approved D05d best-effort historical target recovery limitation remains in effect. README, the new user guide `docs/user/INDEX_REBUILDING.md`, and the development CHANGELOG document the user-facing changes; frozen historical documentation editions remain preserved.

| Criterion | Disposition | Evidence |
|---|---|---|
| E009-25 | PASS | Command syntax, options, hierarchy and configuration verified. |
| E009-26 | PASS | Operation totals and path-specific failure details verified, including mixed observations. |
| E009-27 | PASS | Verbose index actions and removals verified. |
| E009-28 | PASS | Shared dry-run processing, predictions and filesystem preservation verified. |
| E009-29 | PASS | Successful actual and dry-run operations returned 0. |
| E009-30 | PASS | Observation, index and filesystem failures returned 1; parsing errors returned 2. |
| E009-31 | PASS | Repeated rebuilding preserved index contents and modification times. |
| E009-32 | PASS | User documentation and CHANGELOG reviewed. |
| E009-33 | PASS | Full regression, Ruff lint, applicable formatting and whitespace checks passed; coordinator accepted the pre-existing formatting result below. |

Implementation focused tests passed **416**; independent focused tests passed **285**; the full regression suite passed **1,144** with two established duplicate-ZIP fixture warnings. Independent diagnostic checks passed, including mixed successes and failures, dry-run predictions, obsolete index dependencies, observation-free conforming scopes and preservation of nonconforming scopes. Ruff lint, applicable formatting checks and whitespace checks passed. All 273 baseline file content hashes were unchanged during independent validation.

An additional repository-wide Ruff formatting check reported **16 pre-existing formatting failures**; all affected files were verified byte-identical to HEAD. All changed and new Python files passed formatting checks. No formatting corrections were authorised. The coordinator accepted E009-33 as **PASS** on 2 December 2026.

Overall ENH-009 formal closure, integration and remote CI verification remain pending.


### Overall ENH-009 development acceptance

The coordinator accepted overall ENH-009 development on **2 December 2026**. All three stages are complete, independently validated and committed: ENH-009a at `04ec655`, ENH-009b at `8de264d`, and ENH-009c at `aeffe21`. All acceptance criteria **E009-01 through E009-33 are accepted as PASS**, as recorded in the stage evidence above. All 64 supported hierarchy arrangements were validated.

The final regression suite passed **1,144 tests**, with two established duplicate-ZIP fixture warnings. All applicable code quality checks passed. User documentation and the development CHANGELOG were updated. The additional repository-wide Ruff formatting check identified 16 pre-existing failures, verified unchanged from HEAD and accepted as outside ENH-009 scope.

The approved D05d best-effort historical target recovery limitation remains in effect: a failed observation followed by index replacement can lose target information present only in the previous index. Dry-run cannot predict failures that arise only during actual filesystem writes or removals.

Overall development acceptance is complete. The overall closure documentation commit, integration into main, push to origin, remote CI verification, and final integration and CI evidence recording remain pending. The enhancement is not finally complete until the remaining formal closure requirements are satisfied. Earlier stage records retain the status known at their respective checkpoints; the stage commit references above supersede their historical pending statements.


### Final integration, remote CI and enhancement closure

On **2 December 2026**, `main` was fast-forwarded from `d13dd95` to `fa043f3dc6f77df4b6cd005ec339e7126839b449`, preserving all seven feature branch commits. The integration changed 14 files with 2,503 insertions and 110 deletions, had no merge conflicts, passed the post-merge whitespace check, and was successfully pushed to `origin/main`.

The **Distribution validation** workflow, [run 46888842129](https://github.com/cidermark/seestar-toolkit/actions/runs/46888842129), was triggered by a push to `main` and validated `fa043f3dc6f77df4b6cd005ec339e7126839b449`. In the initial attempt Python 3.11 passed; Python 3.12, 3.13 and 3.14 were cancelled without executing steps. The precise cancellation cause is unconfirmed. Unsuccessful jobs were rerun without repository changes. Attempt 2 completed successfully; the final workflow conclusion was **success**, with Python 3.11, 3.12, 3.13 and 3.14 all successful on macOS arm64.

The coordinator accepted overall development, integration and remote CI on **2 December 2026**. All three development stages are complete; all 33 acceptance criteria are PASS; independent validation is complete; the final local regression suite passed 1,144 tests; and documentation and CHANGELOG are complete. All formal closure requirements in section 12 are satisfied. **ENH-009 is COMPLETE**, with the final closure documentation commit and publication pending. Feature branch cleanup and the Enhancement Inventory update remain outstanding administrative activities.

The earlier overall development acceptance record describes its checkpoint; its then-pending integration and CI statements are superseded by the evidence above. The approved D05d best-effort limitation, dry-run write-time limitation, and accepted pre-existing formatting failures remain unchanged.

## 11. Repository and change control

The last verified repository baseline is main at d13dd95.

Verify the actual repository state before repository work begins.

Preserve pre-existing changes.

Create a dedicated ENH-009 feature branch before implementation, in accordance with the Controlled Change Playbook.

Implementation, validation, Git operations, formal closure, integration and remote CI verification shall remain distinct activities.

No Git operation is authorised by this specification. ENH-009a, ENH-009b and ENH-009c were separately authorised, completed and committed. Overall development acceptance, integration and remote CI were accepted; final closure documentation commit and publication remain pending.

## 12. Formal closure criteria

ENH-009 may be formally completed only when:

- The specification has been approved.
- All implementation stages have been completed and reviewed.
- All applicable acceptance criteria have been satisfied.
- Required validation has passed.
- User documentation has been updated.
- Formal closure evidence has been recorded.
- Changes have been integrated into main.
- Remote GitHub Actions verification has succeeded.

## 13. Approval record

| Item | Status |
|---|---|
| Design decisions D01–D11 | AGREED |
| Formal specification | APPROVED |
| Implementation stage plan | APPROVED |
| Feature branch checkpoint | COMPLETE |
| ENH-009a implementation | AUTHORISED and COMPLETE |
| ENH-009a independent validation | REVIEWED |
| Historical recovery limitation | APPROVED — 27 November 2026 |
| ENH-009a formal stage closure | Evidence recorded |
| ENH-009a Git commit | COMPLETE — `04ec655` |
| D08 hierarchy-conformity clarification | APPROVED — 1 December 2026; empty-scope recognition blocker resolved |
| ENH-009b implementation authorisation | GRANTED; implementation COMPLETE |
| ENH-009b independent validation and formal closure | ACCEPTED — 1 December 2026; COMPLETE |
| ENH-009b Git commit | COMPLETE — `8de264d` |
| ENH-009c implementation authorisation | GRANTED; implementation COMPLETE |
| ENH-009c independent validation and formal closure | ACCEPTED — 2 December 2026; COMPLETE |
| ENH-009c Git commit | COMPLETE — `aeffe21` |
| Overall development acceptance | COMPLETE — 2 December 2026 |
| Overall closure documentation commit | COMPLETE — `fa043f3` |
| Integration into main | COMPLETE — `fa043f3`, 2 December 2026 |
| Push to origin | COMPLETE — `fa043f3` |
| Remote CI verification | COMPLETE — run `46888842129`, attempt 2 success |
| Final integration and CI evidence recording | COMPLETE — recorded above |
| Overall ENH-009 formal closure | COMPLETE — accepted 2 December 2026 |
| Final closure documentation commit and publication | PENDING |
| Feature branch cleanup | PENDING |
| Enhancement Inventory update | PENDING |

End of specification.
