# MAINT-001 — Repository Maintenance and Standards Review


## 1. Document control and status

| Item | Value |
|---|---|
| Identifier | MAINT-001 |
| Revision | 1 |
| Status | CLOSURE READY — FINAL COORDINATOR APPROVAL PENDING |
| Specification | `docs/development/change_documents/MAINT-001/MAINT-001_SPECIFICATION.md` |
| Repository | `cidermark/seestar-toolkit` |
| Baseline | `main` at `dba15f09106add021fde69229dae2f0ea6405395` |
| Proposed change branch | `maint/MAINT-001-repository-maintenance` |
| Governing workflow | `docs/development/SEESTAR_TOOLKIT_CONTROLLED_CHANGE_PLAYBOOK.md` |
| Formal approval date | 21 December 2026 |
| Authorisation | M01–M06 and M07a–M07f accepted; M07g closure documentation authorised; final Git operations and coordinator approval remain separately controlled. |

Revision 1 was approved; M01–M06 and M07a–M07f are accepted, subject to five approved acceptance exceptions. Integration, exact-commit CI and approved housekeeping have been recorded. M07g closure documentation is prepared; final coordinator approval and post-commit/push baseline verification remain pending. The approved requirements and decisions below are retained as the historical authority for implementation.


## 2. Background and repository baseline

MAINT-001 reconciles repository standards, documentation, housekeeping and evidence management following coordinator-led reconnaissance and approved design. M04a verified the repository root, origin, clean working tree, 304 tracked files, `main` at the baseline above and locally recorded `origin/main` with zero divergence. The intended specification and maintenance branch were absent at that check. No fetch or independent remote verification was undertaken.

Previously supplied historical evidence, not newly verified in M04a: ENH-001–ENH-009 and BUG-001–BUG-004 COMPLETE; full regression 1,824 passed; remote CI run 49812619791 successful; ENH-010–ENH-012 PROPOSED; no registered outstanding bugs before proposed BUG-005 registration. These statements do not substitute for later gate evidence.


## 3. Objectives, scope and exclusions

Approved scope:

A. Repository naming and reference standardisation.
B. Operational documentation corrections.
C. Project status and development changelog reconciliation.
D. Controlled Change Playbook amendments.
E. Tracked repository housekeeping.
F. Development storage establishment.
G. Historical evidence preservation.
H. Separately approved local filesystem housekeeping.
I. Separately controlled Git branch housekeeping.
J. Separate BUG-005 registration.

Explicit exclusions:

- Application functionality changes.
- Refactoring and performance optimisation.
- Public CLI changes.
- BUG-005 implementation.
- Archive hierarchy behaviour changes.
- FITS interpretation changes.
- Python dependency changes.
- Supported Python version changes.
- Public interface or import path changes.
- Retrospective rewriting of historical evidence.
- Unnecessary documentation PDF regeneration.
- Release preparation or release management.
- User backup arrangements, including their documentation,
  operation, enforcement and verification.
- Unauthorised filesystem removal.
- Unauthorised Git operations.
- Implementation of outstanding enhancements or bugs.


## 4. Reconnaissance findings and agreed dispositions

The following are the 21 approved findings, not a fresh external workspace inventory. New material findings require coordinator review.

| Finding | Approved disposition and evidence | Decisions | Implementation or closure | Acceptance criteria |
|---|---|---|---|---|
| MAINT-001-F001 | Naming and reference inconsistencies. Disposition: Approved rename and reference schedule. | D04,D52,D55,D62 | M05a | AC01–AC06 |
| MAINT-001-F002 | Historical development evidence. Disposition: Preserve historical records and organisation. | D05,D18,D36,D49,D67 | M05a,M05f | AC04,AC05,AC22,AC27 |
| MAINT-001-F003 | Project status and ownership. Disposition: Reconcile current status and documentation responsibilities. | D14,D15,D35,D51,D65 | M05b,M07b | AC09,AC10,AC37 |
| MAINT-001-F004 | Outdated operational documentation. Disposition: Correct index placement and guide edition statements. | D51,D63,D64 | M05b | AC07,AC08 |
| MAINT-001-F005 | Outdated CLI help. Disposition: Separate BUG-005 registration. | D10,D16,D84 | M07 | AC38 |
| MAINT-001-F006 | Previously approved branch governance amendment. Disposition: Incorporate all nine requirements. | D07,D68,D69 | M05c | AC11,AC16,AC18 |
| MAINT-001-F007 | Additional Playbook improvements. Disposition: Incorporate approved governance standards. | D12–D14,D39,D42,D68–D72 | M05c | AC12–AC18 |
| MAINT-001-F008 | Generated documentation and retained artefacts. Disposition: Preserve and verify. | D17,D49,D54,D66 | M05a,M06c | AC06,AC22,AC33 |
| MAINT-001-F009 | Redundant tracked placeholders. Disposition: Remove two approved files. | D43,D80 | M05d | AC19 |
| MAINT-001-F010 | Duplicate gitignore rules. Disposition: Consolidate approved duplicate entries. | D44,D80 | M05d | AC21 |
| MAINT-001-F011 | Unexplained `_pycache__/` rule: user-supplied inspection found no non-standard pycache directories and the tracked-content search found only this entry. Remove it under D97 in M05d; preserve `__pycache__/`. Original purpose remains unconfirmed; universal absence of dynamic or external dependencies is not established. | D45,D80,D97 | M05d | AC21 |
| MAINT-001-F012 | Reproducible local caches. Disposition: Eligible for approved post-validation cleanup. | D21,D25,D50,D81 | M07f | AC28,AC42 |
| MAINT-001-F013 | Local configuration. Disposition: Protect established configuration. | D50 | M07f | AC28,AC29 |
| MAINT-001-F014 | Integrated ENH-008 branch. Disposition: Separate user-controlled deletion following fresh ancestry verification. | D47,D83 | M07f | AC41 |
| MAINT-001-F015 | Independent historical master branch. Disposition: Retain and protect. | D48 | M07f | AC41 |
| MAINT-001-F016 | Development utilities. Disposition: Retain. | D49 | M05d | AC22 |
| MAINT-001-F017 | Reserved images directory. Disposition: Retain placeholder and directory. | D46 | M05d | AC20 |
| MAINT-001-F018 | External evidence. Disposition: Preserve required evidence through controlled migration. | D23,D24,D26,D37,D73–D78 | M05e,M05f | AC23–AC28 |
| MAINT-001-F019 | Fixtures and protected user material. Disposition: Preserve required fixtures and protect user datasets. | D29,D49,D50 | M05f,M07f | AC22,AC28,AC29 |
| MAINT-001-F020 | Unlocated evidence and empty directories. Disposition: Reassess, record gaps and obtain separate approval for any removal. | D21,D29,D37,D76,D77,D82 | M05f,M07f | AC25–AC28,AC42 |
| MAINT-001-F021 | Python environments. Disposition: Protect primary environment and verify intended interpreter before Python-dependent work. | D27,D40–D42 | M05c,M05e | AC15,AC29 |


## 5. Decision register

97 decisions: 90 AGREED, one SUPERSEDED, five DEFERRED and one WITHDRAWN. No unresolved material design decisions are recorded. Deferred release matters do not expand scope.

D01 — AGREED:
Identifier and title MAINT-001 — Repository Maintenance
and Standards Review.

D02 — AGREED:
Authoritative specification path as defined above.

D03 — AGREED, resolved by D86:
Exact maintenance branch name.

D04 — AGREED:
Repository naming standards.

D05 — AGREED:
Preserve historical stage directory names and evidence
organisation.

D06 — AGREED, resolved through D52-D55, D61 and D80:
Exact rename, relocation and tracked removal schedule.

D07 — AGREED, resolved through D68-D72:
Additional Playbook amendment design.

D08 — AGREED, resolved through D87:
Implementation substages.

D09 — AGREED, resolved through D88-D90:
Validation and acceptance criteria.

D10 — AGREED, resolved through D16 and D84:
Separate enhancement and bug finding disposition.

D11 — AGREED:
M01 read-only reconnaissance subdivisions.

D12 — AGREED:
Durable model selection policy with exact model and
reasoning effort specified in each launcher.

D13 — AGREED:
Extend Playbook scope explicitly to maintenance changes.
Final controlled change categories also include DOC.

D14 — AGREED:
Mandatory documentation reconciliation review at formal
closure.

D15 — AGREED:
Retain Enhancement Inventory Review chat as planning
inventory and PROJECT_NOTES as repository status summary.

D16 — AGREED:
Register BUG-005 separately.

D17 — AGREED:
Retain public user documentation and generated PDF
filenames.

D18 — AGREED:
Update navigational references while preserving historical
evidence.

D19 — AGREED:
Include project-related external housekeeping.

D20 — AGREED:
Divide M01c into repository hygiene, external inspection
and consolidation.

D21 — AGREED:
Require separate explicit approval of exact external
removal paths.

D22 — AGREED:
Use local ~/tmp storage for temporary development work.

D23 — AGREED:
Permanent evidence root is
Astro_Photography_Utilities/seestar-toolkit-private/Development/.

User backup arrangements are excluded from project
requirements.

D24 — AGREED:
Organise temporary work and permanent evidence by change,
stage and execution attempt.

D25 — AGREED:
Mandatory housekeeping review at formal stage closure;
execution is not automatic.

D26 — AGREED:
Preserve and verify required evidence before stage closure.

D27 — AGREED:
Verify intended Python interpreter before Python-dependent
work.

D28 — AGREED:
Targeted M01c.2a clarification before consolidation.

D29 — AGREED:
Assess complete workspaces rather than removing individual
empty fixture directories.

D30 — AGREED:
Seven-part M02 design structure.

D31 — AGREED:
Distinguish future naming standards from retrospective
renaming.

D32 — AGREED:
Standardise approved existing ENH and BUG directory names
and specification filenames.

D33 — AGREED:
Standardise approved current development document filenames.

D34 — AGREED:
Standardise supporting change documents where approved.

D35 — AGREED:
Adopt agreed documentation responsibilities.

D36 — AGREED:
Preserve accurate historical checkpoint statements.

D37 — AGREED:
Preserve remaining historical evidence and record gaps
without automatically reopening completed changes.

D38 — AGREED:
Dedicated temporary workspace root ~/tmp/seestar-toolkit/.

D39 — AGREED:
Playbook is authoritative for storage, access and evidence
policy; launchers specify task-specific paths and permissions.

D40 — AGREED:
Retain primary environment ~/venvs/seestar-toolkit/.

D41 — AGREED:
Temporary validation environments within approved workspaces,
isolated from the primary environment.

D42 — AGREED:
Incorporate environment management and housekeeping into
the Playbook.

D43 — AGREED:
Remove docs/user/.gitkeep and tests/integration/.gitkeep.

D44 — AGREED:
Consolidate duplicate pytest and Ruff cache ignore rules.

D45 — SUPERSEDED by D97:
Original decision was to retain the unexplained cache ignore rule unless its redundancy could be demonstrated. The original design incorrectly transcribed the rule as `_pycache_/`. D97 corrects the transcription and authorises removal of the actual `_pycache__/` rule during M05d.

D46 — AGREED:
Retain docs/images/.gitkeep.

D47 — AGREED:
Delete integrated ENH-008 branch following fresh ancestry
verification and separate user-controlled execution.

D48 — AGREED:
Retain and protect independent historical master branch.

D49 — AGREED:
Retain development utilities, historical stage evidence,
FITS fixtures and provenance, generated documentation,
checksums and independent validators and generators.

D50 — AGREED:
Targeted local cache housekeeping subject to explicit
approval; protect established local configuration and
environment resources.

D51 — AGREED:
Correct superseded operational documentation and reconcile
current project status and development history.

D52 — AGREED:
Approved change directory and specification rename schedule.

D53 — AGREED:
BUG-003 supporting report and PROJECT_NOTES filename
standardisation.

D54 — AGREED:
Preserve historical stage directories, historical snapshot
filename, public documentation filenames, Python source,
tests, utilities and identified historical documents.

D55 — AGREED:
Explicit old-to-new mapping, reference correction,
historical preservation, content preservation, case-only
rename handling and no unnecessary aliases.

D56 — DEFERRED:
Use Git tags and release assets for version-specific
release history.

D57 — DEFERRED:
Retain identifier-based change documents across releases.

D58 — DEFERRED:
Distinguish development completion, integration and
publication.

D59 — DEFERRED:
Consider release-specific records and private evidence
organisation.

D60 — DEFERRED:
Treat detailed release management as a separate activity.

D56-D60 do not expand MAINT-001 scope.

D61 — AGREED:
Retain all six ENH-001 filenames and historical content;
rename only the parent directory and correct navigation.

D62 — AGREED:
Adopt rename-related reference schedule supplemented by
repository-wide checking.

D63 — AGREED:
Correct superseded operational documentation against
current implemented behaviour.

D64 — AGREED:
Avoid unnecessary enhancement-specific edition statements
in operational guidance.

D65 — AGREED:
Reconcile Project Notes and development CHANGELOG while
preserving historical evidence.

D66 — AGREED:
Exclude public release-history changes and unnecessary
PDF regeneration.

D67 — AGREED:
Adopt historical reference handling rules.

D68 — AGREED:
Retain five existing principal Playbook sections and add
Sections 6-8.

D69 — AGREED:
Adopt proposed placement of amendments within existing
Playbook sections.

D70 — AGREED:
Dedicated sections for naming, evidence management,
Python environments and housekeeping.

D71 — AGREED:
Preserve historical ENH-005 rationale and update reusable
new-change-chat prompt.

D72 — AGREED:
Avoid duplicated policy requirements; use cross-references.

D73 — AGREED:
Sequential zero-padded execution-attempt names.

D74 — AGREED:
Matching relative structures for temporary workspaces
and permanent evidence.

D75 — AGREED:
Detailed evidence retention policy.

D76 — AGREED:
Copy-first, verify-before-removal historical evidence
migration.

D77 — AGREED:
Preserve original workspace names where provenance cannot
be established.

D78 — AGREED:
Verify storage readiness before migration or creation.

D79 — WITHDRAWN:
User backup arrangements are entirely outside Seestar
Toolkit scope.

Do not convert the withdrawn decision into an operational
backup requirement.

D80 — AGREED:
Exact tracked repository housekeeping schedule.

D81 — AGREED:
Approved local cache housekeeping after validation.

D82 — AGREED:
Assess historical workspace removal only after evidence
preservation and verification.

D83 — AGREED:
ENH-008 branch deletion during final housekeeping, subject
to fresh ancestry verification.

D84 — AGREED:
Register BUG-005 separately without commencing its design
or implementation.

D85 — AGREED:
M04 specification and branch establishment sequence.

D86 — AGREED:
Branch maint/MAINT-001-repository-maintenance.

D87 — AGREED:
Six M05 implementation substages.

D88 — AGREED:
Five M06 independent validation substages.

D89 — AGREED:
Acceptance criteria AC01-AC43.

D90 — AGREED:
Targeted implementation checks followed by final full
regression testing.

D91 — AGREED:
Seven M07 closure and integration substages.

D92 — AGREED:
Proportionate Codex resource management approach.

D93 — AGREED:
Sixteen-section authoritative specification structure.

D94 — AGREED:
Complete decision register preserving agreed, deferred and
withdrawn dispositions.

D95 — AGREED:
Traceability between all 21 findings, approved actions,
implementation stages and acceptance criteria.

D96 — AGREED:
Consolidated design review accepted and progression to
M04a authorised.

D97 — AGREED:
Correct the transcription and supersede D45. Remove the apparently erroneous `_pycache__/` rule during M05d based on the additional directory and dependency inspection evidence; preserve the conventional `__pycache__/` rule. Its original purpose is unconfirmed, and the evidence does not disprove every dynamically generated or external dependency.


## 6. Repository naming standards

Python source, packages and utilities:
lowercase_snake_case

Python test modules:
test_lowercase_snake_case.py

Controlled change categories:

ENH-xxx — Functional enhancements.
BUG-xxx — Defect corrections.
DOC-xxx — Documentation-specific changes.
MAINT-xxx — Controlled maintenance activities.

Change directories:
Exact change identifier.

Specification filenames:
`<ID>_SPECIFICATION.md`

Supporting change documents:
`<ID>_DESCRIPTIVE_UPPERCASE_SUFFIX.md`

General development documentation:
UPPERCASE_SNAKE_CASE.md

Retain conventional root documentation filenames.

Tool configuration filenames must follow the applicable
tool conventions.

These standards do not constitute automatic authorisation
to rename existing files.

Preserve public interfaces, Python imports, historical stage
directory names and established evidence organisation.


## 7. Exact rename and reference correction schedule

All paths below are relative to the repository root.

Directory renames:

docs/development/change_documents/ENH_001/
->
docs/development/change_documents/ENH-001/

docs/development/change_documents/BUG_003/
->
docs/development/change_documents/BUG-003/

Specification renames:

docs/development/change_documents/ENH-002/ENH-002.md
->
docs/development/change_documents/ENH-002/ENH-002_SPECIFICATION.md

docs/development/change_documents/ENH-003/ENH-003.md
->
docs/development/change_documents/ENH-003/ENH-003_SPECIFICATION.md

docs/development/change_documents/ENH-004/ENH-004.md
->
docs/development/change_documents/ENH-004/ENH-004_SPECIFICATION.md

docs/development/change_documents/ENH-005/ENH-005_FITS_PRIVACY_PROCESSING.md
->
docs/development/change_documents/ENH-005/ENH-005_SPECIFICATION.md

docs/development/change_documents/ENH-006/ENH-006.md
->
docs/development/change_documents/ENH-006/ENH-006_SPECIFICATION.md

docs/development/change_documents/BUG-003/BUG_003.md
->
docs/development/change_documents/BUG-003/BUG-003_SPECIFICATION.md

Supporting report rename:

docs/development/change_documents/BUG-003/BUG_003_REPORT.md
->
docs/development/change_documents/BUG-003/BUG-003_REPORT.md

General development document rename:

docs/development/PROJECT_Notes.md
->
docs/development/PROJECT_NOTES.md

The BUG-003 file rename paths above assume its parent
directory rename has already occurred.

Provide an unambiguous original-to-final tracked file
mapping, accounting for this dependency.

Expected schedule:

- Ten conceptual rename operations.
- Fourteen affected tracked file paths.

M04a verified the 14 original tracked files and ten conceptual operations against the local index.

The six ENH-001 filenames must remain unchanged:

ENH-001_SPECIFICATION.md
ENH-001_CHECKPOINT_1_REPORT.md
ENH-001_CHECKPOINT_2_REPORT.md
ENH-001_CHECKPOINT_3_REPORT.md
ENH-001_DOCUMENTATION_SOURCE.md
ENH-001_HIERARCHY_FIX_REPORT.md

Preserve their historical content.

Only the parent directory and affected navigational
references are to change.

Preserve:

- Historical STAGE_2 through STAGE_9 directories.
- PROJECT_Notes_HISTORICAL_SNAPSHOT.md filename.
- TOOLS/TOOLS_1.0.md.
- DOC_REVIEW_2026_10_23.md.
- Public User Guide and Quick Start filenames.
- Existing generated PDFs and checksum filenames.
- Python source, test and utility filenames.

Account for case-only rename behaviour on macOS and Git.

Do not introduce aliases or duplicate copies merely to
accommodate superseded internal filenames.

### Original-to-final tracked file mapping

| Original | Final |
|---|---|
| `docs/development/change_documents/ENH_001/ENH-001_SPECIFICATION.md` | `docs/development/change_documents/ENH-001/ENH-001_SPECIFICATION.md` |
| `docs/development/change_documents/ENH_001/ENH-001_CHECKPOINT_1_REPORT.md` | `docs/development/change_documents/ENH-001/ENH-001_CHECKPOINT_1_REPORT.md` |
| `docs/development/change_documents/ENH_001/ENH-001_CHECKPOINT_2_REPORT.md` | `docs/development/change_documents/ENH-001/ENH-001_CHECKPOINT_2_REPORT.md` |
| `docs/development/change_documents/ENH_001/ENH-001_CHECKPOINT_3_REPORT.md` | `docs/development/change_documents/ENH-001/ENH-001_CHECKPOINT_3_REPORT.md` |
| `docs/development/change_documents/ENH_001/ENH-001_DOCUMENTATION_SOURCE.md` | `docs/development/change_documents/ENH-001/ENH-001_DOCUMENTATION_SOURCE.md` |
| `docs/development/change_documents/ENH_001/ENH-001_HIERARCHY_FIX_REPORT.md` | `docs/development/change_documents/ENH-001/ENH-001_HIERARCHY_FIX_REPORT.md` |
| `docs/development/change_documents/BUG_003/BUG_003.md` | `docs/development/change_documents/BUG-003/BUG-003_SPECIFICATION.md` |
| `docs/development/change_documents/BUG_003/BUG_003_REPORT.md` | `docs/development/change_documents/BUG-003/BUG-003_REPORT.md` |
| `docs/development/change_documents/ENH-002/ENH-002.md` | `docs/development/change_documents/ENH-002/ENH-002_SPECIFICATION.md` |
| `docs/development/change_documents/ENH-003/ENH-003.md` | `docs/development/change_documents/ENH-003/ENH-003_SPECIFICATION.md` |
| `docs/development/change_documents/ENH-004/ENH-004.md` | `docs/development/change_documents/ENH-004/ENH-004_SPECIFICATION.md` |
| `docs/development/change_documents/ENH-005/ENH-005_FITS_PRIVACY_PROCESSING.md` | `docs/development/change_documents/ENH-005/ENH-005_SPECIFICATION.md` |
| `docs/development/change_documents/ENH-006/ENH-006.md` | `docs/development/change_documents/ENH-006/ENH-006_SPECIFICATION.md` |
| `docs/development/PROJECT_Notes.md` | `docs/development/PROJECT_NOTES.md` |

### Reference corrections

Include a repository-wide reference review requirement.

Known affected areas include:

- AGENTS.md.
- ARCHITECTURE.md.
- Controlled Change Playbook.
- PROJECT_NOTES.md.
- S50_PRO_QUALIFICATION.md.
- BUG-003 specification references to its report.
- ENH-005 specification self-reference.
- ENH-006 specification self-reference.
- Historical snapshot navigational links.

Distinguish current operational references, navigational
references and historical evidence.

Update current operational and navigational references.

Preserve recorded historical commands, paths, commit IDs,
measurements, test results and checkpoint statements.

Update historical snapshot navigation where required,
without rewriting the historical narrative.

Record potential external reference impacts.

Do not claim that external references have been verified
unless appropriate evidence exists.


## 8. Documentation reconciliation

Correct superseded archive index placement guidance in:

docs/development/DEV_README.md
docs/development/ARCHITECTURE.md

The replacement guidance must describe the current
implemented first-configured-hierarchy-level index placement
rule, verified against ENH-009 and current source code.

Correct the outdated User Guide edition statement in:

docs/user/INDEX_REBUILDING.md

Avoid unnecessary enhancement-specific edition statements
in current operational guidance.

Reconcile PROJECT_NOTES.md with:

- ENH-001 through ENH-009 COMPLETE.
- BUG-001 through BUG-004 COMPLETE.
- ENH-010 through ENH-012 PROPOSED.
- BUG-005 proposed registration.
- MAINT-001 active.
- Current architecture, roadmap and governance.

Do not describe BUG-005 registration as completed until
registration evidence has been returned.

Reconcile the development CHANGELOG without rewriting
accurate historical checkpoint statements.

Preserve the public CHANGELOG as published release history.

Documentation responsibilities:

README.md:
Public introduction and navigation.

Root CHANGELOG.md:
Published release history.

Development CHANGELOG.md:
Chronological development history.

PROJECT_NOTES.md:
Current project status, roadmap and outstanding work.

ARCHITECTURE.md:
Current architecture.

DEV_README.md:
Current development guidance and procedures.

Controlled Change Playbook:
Development governance.

Individual change specifications:
Approved requirements, decisions, validation and closure.

Enhancement Inventory Review chat:
Registration, prioritisation and planning inventory.

User Guide:
Authoritative detailed user guidance.

Quick Start:
Introductory user guidance.

No unnecessary PDF regeneration is authorised.

Preserve existing User Guide and Quick Start Markdown
sources, PDFs, checksum files, generator and validator.

If an authoritative PDF source requires a material
correction, stop and seek separate approval before changing
that source or regenerating its PDF.


## 9. Controlled Change Playbook amendments

These are future amendments, not current Playbook provisions.

Retain the existing five principal sections.

Add:

Section 6:
Repository naming and documentation standards.

Section 7:
Development workspaces and evidence management.

Section 8:
Python environments and housekeeping.

Preserve the historical ENH-005 rationale.

Update the reusable new-change-chat prompt.

Extend the Playbook explicitly to ENH, BUG, DOC and MAINT.

Incorporate all nine approved branch governance requirements:

P01:
A dedicated change branch is mandatory unless an explicit
exception is agreed and recorded.

P02:
Verify the repository baseline before branch creation.

P03:
Agree the exact branch name before creation.

P04:
Git operations remain user-controlled unless the user
explicitly delegates the exact operation.

P05:
Verify the new branch and repository state before issuing
an implementation launcher.

P06:
Every implementation launcher must verify its expected
branch and stop on mismatch.

P07:
An approved specification may be committed to main before
branch creation where that sequence is explicitly agreed.

P08:
Implementation and validation commits belong on the
approved change branch.

P09:
If implementation begins on the wrong branch, stop,
preserve existing changes and obtain approval for a safe
recovery procedure.

Integrate these requirements into the existing specification,
launcher, review and Git governance sections.

Avoid duplication of already-covered requirements.

Replace obsolete fixed model recommendations with a
durable selection policy:

- Least expensive capable model for documentation and
  simple inspection.
- Suitable general coding model for normal implementation
  and testing.
- Higher reasoning capability where complexity justifies it.
- Independent validation capability proportionate to risk.

Every launcher must still identify the exact recommended
model and reasoning effort.

IDE Context remains Off unless specifically required.

Preserve the two-part launcher format, seven mandatory
launcher sections and existing approval gates.

At formal stage closure, require:

- Evidence preservation review.
- Evidence integrity verification where applicable.
- Housekeeping review.
- Recording of limitations and evidence gaps.

Housekeeping execution is not automatic.

At formal change closure, require reconciliation review of:

- Change specification.
- Development CHANGELOG.
- PROJECT_NOTES.
- ARCHITECTURE where affected.
- DEV_README where affected.
- User documentation where affected.
- Enhancement Inventory where applicable.
- Public CHANGELOG only under applicable release policy.

Review does not necessarily require modification.

Do not include user backup arrangements in the Playbook.


## 10. Development storage and evidence management

### Storage

Approved temporary workspace root:

~/tmp/seestar-toolkit/

Approved permanent evidence root:

Astro_Photography_Utilities/seestar-toolkit-private/Development/

The permanent evidence root is relative to the established
Astro_Photography_Utilities parent location.

Do not invent an alternative absolute path.

Verify its exact physical location during M05e.

Both locations use:

`<change_identifier>/<stage>/<execution_attempt>/`

Execution attempts use sequential zero-padded names:

attempt_01
attempt_02
attempt_03

Use matching relative directory structures for temporary
workspaces and permanent evidence.

Do not overwrite earlier execution-attempt evidence.

Permanent evidence includes:

- Required acceptance and validation reports.
- Performance measurements.
- Evidence manifests and checksums.
- Independent validation reports.
- Scripts necessary to reproduce recorded measurements.
- Relevant transcripts.
- Failed attempts relevant to decisions, corrections,
  recovery or validation.

Temporary material includes:

- Routine intermediate outputs.
- Reproducible synthetic fixtures unless required as evidence.
- Temporary Python environments.
- Build and packaging intermediates.

Preserve required evidence before formal stage closure.

System-managed temporary directories must not be relied
upon for permanent evidence retention.

The existing repository remains the VS Code workspace.

Access to external private directories must be limited to
the authorised task.

Do not broaden access to unrelated private project material.

Before migration or workspace creation, verify:

- Destination availability.
- Exact physical paths.
- Available capacity.
- Required filesystem permissions.
- Relevant synchronisation considerations.
- Current historical workspace availability.

User backup arrangements are outside scope and must not
be recorded, enforced or validated.

### Historical evidence

The reconnaissance identified 21 historical development
workspaces under /private/tmp.

These are historical observations, not a current inventory.

Known workspace names:

bug004-ci-investigation-ya6zbg
bug004-independent-correction1-5w0vcb65
bug004-integration-correction1-85alzo
bug004b-1co8c6co
bug004b2a-c2itt5rz
bug004d2-counts-y79xc09x
bug004e2a-ujyeer8d
bug004e2b-analysis-83py2kkz
bug004e3a-readiness
bug004e3a-reconstructed-7v0k7lr6
bug004e3c-outcome-e1uj22jn
enh008-final-independent-20261209
enh008a-independent
enh008a-revalidation
enh008b-acceptance
enh008b-revalidation
enh008c-independent-20261209
enh008c-step2-final-o7tcikp9
enh008c-step2-transcripts-df6cd97a
f008b08-independent
f008b08-revalidation-uvkwdokf

Record the approved migration sequence:

1. Reconfirm workspace existence.
2. Identify required evidence, scripts and dependencies.
3. Establish appropriate permanent destinations.
4. Copy required evidence without removing originals.
5. Verify copied evidence using manifests and checksums.
6. Record missing or incomplete historical evidence.
7. Review originals for separately authorised removal.

Where stage or execution-attempt provenance cannot be
established, preserve the original workspace name.

Do not invent provenance.

Known historical evidence gaps include:

- Three transcripts previously associated with
  enh008c-step2-final-o7tcikp9.
- evidence.json previously associated with
  f008b08-revalidation-uvkwdokf.
- evidence.json, validate.py and focused.log previously
  associated with f008b08-independent.
- MEASUREMENTS.txt previously associated with the
  remaining-prep-_no3qo6_/execution-analysis directory
  within bug004b2a-c2itt5rz.

These were reported as unlocated during reconnaissance.

Do not claim permanent loss or successful recovery.

Do not automatically reopen completed ENH-008 or BUG-004.

The three previously identified standalone empty workspaces
require fresh inspection and separately approved disposition.

Preserve nested empty directories within retained fixtures.

Historical workspace removal is not authorised merely
because the associated change is complete.

No external workspace inspection, migration or removal is authorised during M04a; M05e–M05f require separately bounded permissions and stop conditions.

### Python environments

Retain the established primary environment:

~/venvs/seestar-toolkit/

Do not change its location or Python version.

Verify the intended Python interpreter before
Python-dependent work.

Pure documentation work does not require interpreter
verification unless Python tooling is actually used.

Temporary validation environments belong within approved
development workspaces.

Keep clean-install and packaging validation isolated from
the primary environment.

Do not assume the Codex shell, VS Code selected interpreter
and user terminal use the same Python environment.


## 11. Repository and external housekeeping

Approved tracked changes:

Remove:

docs/user/.gitkeep
tests/integration/.gitkeep

Retain:

docs/images/.gitkeep

Consolidate duplicate .gitignore entries for:

.pytest_cache/
.ruff_cache/

Remove the apparently erroneous `_pycache__/` rule under D97; preserve the conventional `__pycache__/` rule. No other `.gitignore` changes are authorised.

Retain:

- Existing development utilities.
- Historical development records.
- FITS fixtures and provenance.
- Generated PDFs and checksums.
- Independent generators and validators.

No other tracked-file removal is approved.

Local housekeeping eligibility:

- __pycache__/ directories.
- .pytest_cache/.
- .ruff_cache/.
- Optional .DS_Store removal.

Protect:

- .vscode/.
- .treeignore.
- seestar_toolkit.egg-info/.
- Primary Python environment.
- ~/tmp/Astro_Tests/.
- Personal astrophotography datasets.

Perform approved local cache housekeeping after validation.

Require exact removal paths, justification and explicit
approval before execution.

Prohibit indiscriminate cleanup.

Git housekeeping:

Retain main.

Delete enh/ENH-008-existing-archive-reorganisation
during final housekeeping, subject to fresh ancestry
verification and explicit user-controlled execution.

Retain and protect master.

The master branch represents an independent historical
lineage and must not be merged, published or deleted.


## 12. Separate bug registration

Identifier:
BUG-005

Title:
Outdated Archive Hierarchy CLI Help

Status:
PROPOSED

Related enhancement:
ENH-007

Current behaviour:
CLI help describes the older three-token hierarchy
requirements.

Expected behaviour:
CLI help accurately describes the four supported hierarchy
tokens and permitted combinations.

Scope:
Help text correction and appropriate regression coverage.

Exclusions:
Hierarchy parsing, validation, archive behaviour and
configuration semantics.

Registration will be undertaken separately through the
existing Enhancement Inventory Review chat.

Do not implement BUG-005 during MAINT-001.

No BUG-005 specification is authorised by M04a.

Registration is pending separately returned evidence; do not represent it as complete.


## 13. Implementation stages

Completed design stages:

- M01 — COMPLETE — Read-only reconnaissance.
- M01a — Repository baseline and inventory.
- M01b — Documentation and reference review.
- M01c — Housekeeping reconnaissance.
- M01c.1 — Repository hygiene.
- M01c.2 — External workspace inspection.
- M01c.2a — Targeted clarification.
- M01c.3 — Consolidated findings.

- M02 — COMPLETE — Naming and organisational standards.
- M02a — Naming standards.
- M02b — Documentation and historical exceptions.
- M02c — Project status and documentation ownership.
- M02d — Storage and evidence.
- M02e — Python environments and housekeeping.
- M02f — Playbook governance.
- M02g — Remaining design decisions.

- M03 — COMPLETE — Detailed design.
- M03a — Exact rename schedule.
- M03b — Documentation and reference corrections.
- M03c — Controlled Change Playbook amendments.
- M03d — Development storage and historical evidence.
- M03e — Repository housekeeping and separate bug registration.
- M03f — Implementation sequencing and acceptance criteria.
- M03g — Consolidated specification design review.

These stages were completed through coordinator-led
reconnaissance, evidence review and user-approved design.

Do not fabricate execution dates, command output or
individual historical validation results.

Current and remaining stages:

- M04 — COMPLETE — Formal specification and branch establishment.

- M04a — COMPLETE — Baseline verification and specification preparation.
- M04b — COMPLETE — Specification review and formal approval.
- M04c — COMPLETE — User-controlled specification commit and branch
establishment.

- M05 — COMPLETE — Controlled implementation; accepted by coordinator.

- M05a — File and directory renames and associated references.
- M05b — Operational documentation corrections and project
status reconciliation.
- M05c — Controlled Change Playbook amendments.
- M05d — Tracked repository housekeeping.
- M05e — Development storage readiness and establishment.
- M05f — Historical evidence preservation and migration.

M05a-M05d concern tracked repository changes.

M05e-M05f concern external filesystem activities and
require separately bounded permissions and stop conditions.

- M06 — COMPLETE — Independent validation; accepted with five approved exceptions.

- M06a — Repository structure, naming and reference integrity.
- M06b — Documentation accuracy and Playbook compliance.
- M06c — Application regression, packaging and tooling
compatibility.
- M06d — External evidence integrity and storage organisation.
- M06e — Consolidated acceptance review.

- M07 — IN PROGRESS — Formal closure, integration and housekeeping.

- M07a — COMPLETE — Closure readiness review.
- M07b — COMPLETE — Closure documentation committed as `a91353a`.
- M07c — COMPLETE — Integration readiness and fast-forward merge into main.
- M07d — COMPLETE — Exact-commit remote CI verification.
- M07e — COMPLETE — Integration documentation committed and pushed as `e79ece8`.
- M07f — COMPLETE — Approved local and Git housekeeping; protection checks accepted.
- M07g — IN PROGRESS — Pre-documentation baseline verified; final approval and post-commit/push baseline pending.

Each stage requires bounded authorisation, evidence review
and appropriate formal closure.

### Indicative resources

Approved indicative resource approach:

Specification preparation:
GPT-6.1 Terra.

Renames and reference corrections:
GPT-6.1 Terra.

Documentation corrections:
GPT-6.1 Terra.

Playbook amendments:
GPT-6.1 Terra.

Simple repository housekeeping:
GPT-6.1 Terra.

Historical evidence migration:
GPT-6.1 Sol.

Independent validation:
GPT-6.1 Sol.

Closure documentation:
GPT-6.1 Terra.

These are current recommendations, subject to availability
and task complexity when the relevant launcher is issued.

They are not permanent fixed model requirements for the
Controlled Change Playbook.

IDE Context remains Off unless specifically required.


## 14. Validation strategy and acceptance criteria

Require:

- Targeted checks during each implementation substage.
- Independent validation of the complete resulting state.
- One complete regression suite against the final
  implementation state.
- Full Ruff lint and formatting checks.
- Packaging and distribution compatibility checks.
- Existing documentation PDF and checksum verification.
- Repository reference and link integrity checks.
- Historical evidence preservation checks.
- Final changed-file and whitespace review.

Require additional regression testing if subsequent
corrections invalidate earlier validation evidence.

Do not require unnecessary PDF regeneration.

Do not require repeated full regression suites without
a technical or evidence-based justification.

Each implementation substage used targeted checks. The following status column records actual validation outcomes; approved exceptions are separately recorded below. AC37–AC43 remain subject to their M07 gates.

| Criterion | Approved requirement | Implementation stage | Validation or closure stage | Objective evidence | Status |
|---|---|---|---|---|---|
| AC01 | All 14 affected tracked file paths match the approved rename schedule. | M05a | M06a | 14 source-to-final paths and Git rename inventory | PASS |
| AC02 | No unintended tracked-file loss, duplication or relocation. | M05a–M05d | M06a | Git changed-file inventory and content comparison | PASS |
| AC03 | All affected operational references resolve correctly. | M05a | M06a | repository-wide reference search and link resolution | PASS |
| AC04 | Historical navigational links remain functional. | M05a | M06a,M06d | historical navigation link checks | PASS |
| AC05 | Historical evidence and recorded results remain intact. | M05a,M05f | M06a,M06d | historical content comparison and evidence manifests | NOT ESTABLISHED |
| AC06 | No unintended changes to public interfaces or filenames. | M05a–M05d | M06a,M06c | public interface and filename comparison | PASS |
| AC07 | Archive index placement guidance matches current implementation. | M05b | M06b | source and ENH-009 comparison with corrected guidance | PASS |
| AC08 | Outdated User Guide edition statements are corrected. | M05b | M06b | corrected edition text review | PASS |
| AC09 | Project Notes accurately reflects current project status. | M05b | M06b | status and inventory reconciliation evidence | PASS |
| AC10 | Development CHANGELOG is reconciled without rewriting historical checkpoints. | M05b | M06b | chronological changelog comparison | PASS |
| AC11 | All nine approved branch governance requirements are incorporated. | M05c | M06b | P01–P09 policy crosswalk | PASS |
| AC12 | Playbook covers ENH, BUG, DOC and MAINT change categories. | M05c | M06b | category coverage review | PASS |
| AC13 | Naming and documentation standards are incorporated. | M05c | M06b | standards crosswalk | PASS |
| AC14 | Development workspace and evidence retention policies are incorporated. | M05c,M05e | M06b,M06d | storage and retention policy crosswalk | PASS |
| AC15 | Python environment and housekeeping policies are incorporated. | M05c | M06b | environment and housekeeping policy crosswalk | PASS |
| AC16 | Two-part Codex launcher format and existing approval gates are preserved. | M05c | M06b | launcher format and approval gate comparison | PASS |
| AC17 | Durable model selection policy replaces obsolete fixed recommendations. | M05c | M06b | model policy and launcher requirements review | PASS |
| AC18 | No contradictory or duplicated governance requirements are introduced. | M05c | M06b | policy consistency and duplication review | PASS |
| AC19 | Both redundant .gitkeep files are removed. | M05d | M06a | tracked path inventory confirms both removals | PASS |
| AC20 | Reserved images directory is preserved. | M05d | M06a | tracked path inventory confirms placeholder | PASS |
| AC21 | Duplicate `.pytest_cache/` and `.ruff_cache/` entries are consolidated, the erroneous `_pycache__/` rule is removed, and the conventional `__pycache__/` rule is preserved. | M05d | M06a | gitignore diff confirms one `.pytest_cache/`, one `.ruff_cache/`, one `__pycache__/` and no `_pycache__/` entry; no other ignore changes | PASS |
| AC22 | All protected utilities, fixtures and historical records are retained. | M05a,M05d,M05f | M06a,M06c | tracked asset and fixture inventory | NOT ESTABLISHED |
| AC23 | Approved development storage locations are established and accessible. | M05e | M06d | verified storage paths, availability and permissions | PASS |
| AC24 | Change, stage and execution-attempt naming conventions are supported. | M05e | M06d | directory structure and attempt naming inspection | PASS |
| AC25 | Historical workspaces are reassessed and their disposition recorded. | M05f | M06d | workspace reassessment and disposition record | PASS |
| AC26 | Required migrated evidence passes integrity verification. | M05f | M06d | source and destination manifests and checksum comparison | NOT ESTABLISHED |
| AC27 | Known historical evidence gaps are recorded without inventing provenance. | M05f | M06d | gap register with provenance limitations | PASS |
| AC28 | No unauthorised external file or directory removal occurs. | M05e,M05f,M07f | M06d | authorisation and filesystem action records | PASS |
| AC29 | Primary Python environment and personal datasets remain protected. | M05c–M05f | M06d | protected paths and environment review | PASS |
| AC30 | Full regression suite passes. | M05a–M05f | M06c | final-state full pytest results | PASS |
| AC31 | Ruff lint and formatting checks pass. | M05a–M05d | M06c | full Ruff lint and formatting results | FAIL |
| AC32 | Packaging and distribution compatibility checks pass. | M05a–M05d | M06c | packaging and distribution validation results | PASS |
| AC33 | Existing generated PDFs and manifests remain valid. | M05a–M05d | M06c | existing PDF and checksum verification results | FAIL |
| AC34 | No unintended changes to application source, tests or dependencies. | M05a–M05d | M06c | source, tests, dependency and interface diff review | PASS |
| AC35 | Git diff whitespace checks pass. | M05a–M05d | M06a | git diff whitespace check | PASS |
| AC36 | Final changed-file inventory matches approved scope. | M05a–M05f | M06e | complete scoped changed-file inventory | PASS |
| AC37 | Formal closure records are complete. | M07a,M07b | M07b | approved closure records and evidence review | PASS |
| AC38 | BUG-005 is separately registered. | M07 | M07 | separate registration evidence | PASS |
| AC39 | Integration into main is verified. | M07c | M07c | integration commit and ancestry evidence | PASS |
| AC40 | Remote CI passes for the integrated commit. | M07d | M07d | CI result for exact integrated commit | PASS |
| AC41 | Approved Git branch housekeeping is completed. | M07f | M07f | fresh ancestry and user-controlled operation evidence | PASS |
| AC42 | Local housekeeping is reviewed and any approved actions completed. | M07f | M07f | housekeeping review, approvals and action results | PASS |
| AC43 | Final repository baseline is verified. | M07g | M07g | final branch, HEAD, upstream and working-tree report | PENDING M07 |


## 15. Git, integration and closure requirements

Approved branch:

maint/MAINT-001-repository-maintenance

Approved sequence:

1. Prepare Revision 1 specification.
2. Obtain formal specification approval.
3. Complete user-controlled specification commit on main.
4. User creates approved maintenance branch.
5. Verify branch, HEAD and working-tree state.
6. Obtain implementation authorisation.
7. Execute bounded implementation stages.
8. Review and independently validate.
9. Complete formal closure documentation.
10. Verify integration readiness.
11. User performs approved integration.
12. Verify remote CI for the integrated commit.
13. Reconcile integration documentation.
14. Complete approved local and Git housekeeping.
15. Verify final repository baseline.

Keep implementation, validation, formal closure, Git
operations and remote CI verification distinct.

No automatic staging, committing, pushing, merging or
branch deletion.

Use explicit user-approved Git operations.

Record final integration and CI evidence before declaring
MAINT-001 COMPLETE.


## 16. Implementation, validation and closure records

| Record | Status | Evidence |
|---|---|---|
| Revision 1 formal specification review and approval | APPROVED | Coordinator review PASS; user formal approval on 21 December 2026. |
| Specification commit and branch establishment | COMPLETE | Specification 09bcf30; approved maintenance branch at cdf7c02 for validation. |
| M05 implementation | COMPLETE | Accepted M05a–M05f; tracked commits 5820b6d, beef9e2, a7406da and cdf7c02; external storage and historical assessment evidence. |
| M06 independent validation | COMPLETE WITH APPROVED EXCEPTIONS | Coordinator accepted M06; five user-approved exceptions dated 23 December 2026, actual outcomes retained in section 14 and closure record below. |
| M07 formal closure, integration and CI | PARTIAL | M07a–M07f accepted; M07g pre-documentation baseline verified; final coordinator approval and post-commit/push baseline pending. |
| Historical evidence and housekeeping | COMPLETE WITH APPROVED EXCEPTIONS | Historical evidence limitations accepted; permanent manifests verified and approved housekeeping completed. |

### Formal approval and coordinator review

The coordinator specification review passed and the user formally approved Revision 1 on 21 December 2026. The approved design baseline contains 21 reconnaissance findings, 97 decision identifiers and 43 acceptance criteria: 90 decisions AGREED, one SUPERSEDED, five DEFERRED and one WITHDRAWN. No material design decisions remain unresolved. The original approval applied before implementation; current actual outcomes and approved exception dispositions are recorded above and below.

The following user-approved observations are future validation and verification instructions; they introduce no additional decisions or acceptance criteria:

- OBS-01: The exact physical permanent evidence path remains to be established. Disposition: M05e.
- OBS-02: Historical workspace availability may have changed since reconnaissance. Disposition: M05e–M05f.
- OBS-03: The original purpose of the `_pycache__/` rule remains unconfirmed. Disposition: accepted under D97.
- OBS-04: Current remote repository alignment has not been independently verified. Disposition: subsequent Git verification.
- OBS-05: AC28 covers external removals during M07f but lists M06d as its validation stage. Disposition: reconfirm AC28 following M07f housekeeping.
- OBS-06: AC29 protects the primary Python environment and personal datasets, including during subsequent housekeeping. Disposition: reconfirm protection following M07f.

OBS-05 and OBS-06 are additional validation sequencing instructions for the relevant future stage launchers.

At formal stage closure review preservation, integrity where applicable, housekeeping, limitations and evidence gaps. At formal change closure review the specification, development CHANGELOG, PROJECT_NOTES, and affected architecture, development and user documentation, Enhancement Inventory where applicable and public CHANGELOG only under release policy. Review does not imply modification. Execution of housekeeping is not automatic.

### M07a–M07b closure documentation record — 23 December 2026

The user authorised combined M07a–M07b and confirmed coordinator acceptance of M01–M06. Closure readiness was supported by accepted implementation and independent evidence; closure documentation was reviewed and committed as `a91353a`. No unresolved implementation defect was identified. Overall MAINT-001 remains IN PROGRESS.

M05a `5820b6d`, M05b `beef9e2`, M05c `a7406da`, and M05d `cdf7c02` are consecutive implementation commits. M05e established approved storage; M05f assessed historical workspaces. Independent M06 recorded 1,824 regression tests passing, Ruff lint passing, isolated wheel/sdist validation passing, PDF content and checksum checks passing, and repository scope and integrity checks passing. Permanent evidence is under `seestar-toolkit-private/Development/MAINT-001/M06/attempt_01/` and `attempt_02/`; their respective 64 and 25 evidence files passed checksum verification.

The user explicitly approved these five acceptance exceptions on 23 December 2026. Approval is an acceptance disposition and does not change the actual validation outcomes in the matrix.

| Criterion | Actual outcome | Approved exception and limitation |
|---|---|---|
| AC05 | NOT ESTABLISHED | Historical external evidence unavailable; tracked historical records preserved. |
| AC22 | NOT ESTABLISHED | External historical records unavailable; protected tracked assets retained. |
| AC26 | NOT ESTABLISHED | No regular historical files available to migrate; no historical content-copy integrity claim. |
| AC31 | FAIL | Ruff 0.16.0 reported the same 16 formatting failures at pre-maintenance `dba15f0`; none introduced by MAINT-001. |
| AC33 | FAIL | PDF assets, manifests and validation tools unchanged from `dba15f0`; strict timestamp validation is environment-dependent and the cause of divergence remains uncertain. |

Historical assessment covered 21 workspaces: 18 present and three absent; zero regular historical files available and no historical files migrated. Original remnants were preserved. The migration report and manifests were verified; neither successful historical migration nor permanent loss is claimed. No wider search or repeat migration was required.

At the M07b checkpoint, BUG-005 and the unallocated Ruff formatting maintenance task were proposed for separate registration without implementation. Subsequent user-confirmed registration is recorded in the M07g record below. No separate PDF defect registration is required.

At the M07b checkpoint, integration documentation review, registration, housekeeping and final baseline remained outstanding. Subsequent dispositions are recorded below.

### M07c–M07e integration and CI record

M07a–M07d are complete. Closure documentation commit `a91353a` was fast-forwarded into `main` from previous local main `09bcf30`; previous remote main was `dba15f0`. The push succeeded and local and remote main aligned at `a91353aef71eb088d734755fc93adb07e6f2bb2b`.

Distribution validation [run 51335423619](https://github.com/cidermark/seestar-toolkit/actions/runs/51335423619), successful attempt 4, completed with conclusion success on `main` for exact commit `a91353aef71eb088d734755fc93adb07e6f2bb2b`. Python 3.11, 3.12, 3.13 and 3.14 jobs all succeeded on macOS arm64. Earlier attempts included cancellations with no execution steps; subsequent targeted reruns succeeded. An infrastructure cause was not confirmed. No repository corrections were required.

At the M07e preparation checkpoint, AC37, AC39 and AC40 passed; AC38, AC28, AC29 and AC41–AC43 awaited later gates. Subsequent dispositions are recorded below. The five exceptions and actual validation outcomes remain unchanged.

### M07e–M07g final closure preparation — 23 December 2026

M07e is complete: integration documentation commit `e79ece8` was successfully pushed and main and origin/main aligned. M07f is complete and accepted. The maintenance branch was deleted at `a91353a` and the ENH-008 branch at `354a20f`, both with explicit user approval. Independent `master` was retained at `6a6ddf7`.

All 19 explicitly approved filesystem paths were removed, totalling 304,753,058 logical bytes; actual recovered disk space was not established. All 18 historical workspace remnants were retained and the three previously absent paths remained absent. The approximately 2.17 GB temporary pytest tree was retained as an accepted disposition. Permanent M05f and M06 manifests verified. The primary Python environment, personal datasets, local configuration and tracked files were protected; checks were bounded rather than forensic. AC28, AC29, AC41 and AC42 are accepted as PASS.

The user confirmed separate inventory registration on 23 December 2026: BUG-005 — Outdated Archive Hierarchy CLI Help — and an unallocated Ruff formatting maintenance task are both PROPOSED — DESIGN NOT STARTED. Both priorities remain unagreed and neither implementation is authorised. No separate PDF defect was registered. AC38 is accepted as PASS.

M07g pre-documentation baseline: `main` and locally recorded `origin/main` at `e79ece8214799b3cf1fa8491d8a706a856841b11`; only local branches `main` and `master`, with `master` at `6a6ddf7408be6b2d60d555e8822603db83dd94f9`; 304 tracked files, clean working tree and empty staging. The specification SHA-256 before these edits was `b63e56d3ffb44c89033ea03ad911ff457b2f2bc095f76352c50b0dace60c225b`. AC43 remains pending final post-commit and push baseline verification.

The five approved exceptions retain actual outcomes AC05, AC22 and AC26 NOT ESTABLISHED, and AC31 and AC33 FAIL. Exact-commit Distribution validation run `51335423619`, attempt 4, succeeded for Python 3.11–3.14 on integrated commit `a91353a`; that result is not attributed to later documentation-only commits.

**CLOSURE READY — FINAL COORDINATOR APPROVAL PENDING.** Final documentation review, user-controlled commit and push, AC43 verification and coordinator approval remain. Overall completion is not independently declared.
