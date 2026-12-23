# Seestar Toolkit — Project Notes

> **Status date:** 21 December 2026<br>
> **Purpose:** Current project state, architectural decisions, roadmap and outstanding work.<br>
> **Historical detail:** The source notes contain a chronological development diary. The original notes are preserved in `docs/development/history/PROJECT_Notes_HISTORICAL_SNAPSHOT.md` to avoid losing prior checkpoint evidence.

## 1. Project overview

Seestar Toolkit is a Python command-line toolkit for inspecting Seestar FIT/FITS files, converting raw Bayer or stacked RGB data into linear RGB TIFFs, and organising source captures into a structured archive.

**Public release:** v1.1.0 (release commit 23 September 2026; annotated tag created 24 September 2026). Subsequent enhancements and bug fixes have been developed without a separately evidenced new public release. Do not label the published v1.1.0 build as containing all later work.

**Development:** Python 3.13 locally; published package support validated for Python 3.11–3.14 on macOS arm64. The repository uses pytest, Ruff, an editable installation and GitHub Actions.

## 2. Current roadmap

The numbered Stages 1–9 below refer to the original development and release programme. **S50 Pro qualification Stage 3** is a separate qualification exercise and must not be confused with the original **Stage 3 Bayer demosaicing**.

| Item | Scope | Status |
|---|---|---|
| Stage 1 | Development foundations | Complete |
| Stage 2 | FITS inspection and classification | Complete |
| Stage 3 (original) | Bayer demosaicing | Complete |
| Stage 4 | RGB FITS processing | Complete |
| Stage 5 | TIFF writer | Complete |
| Stage 6 | Single-file and batch CLI conversion | Complete |
| Stage 7 | Archive organisation | Complete |
| Stage 8 | Real-data qualification | Complete |
| Stage 9 | Packaging, documentation and v1.1.0 release | Complete |
| BUG-001 | Prevent automatic light-TIFF generation during normal archive runs | Complete |
| BUG-002 | Telescope-aware observation reconstruction and incremental reconciliation | Complete |
| ENH-001 | Configuration management | Complete |
| ENH-002 | Configurable observing-night date policy | Complete |
| ENH-003 | Optional archive light-TIFF conversion | Complete |
| BUG-003 | S50 Pro telescope identity recognition | Complete |
| ENH-004 | Archive-aware standalone conversion | Complete and integrated; real-world archive testing has not yet been performed. |
| ENH-005a | FITS privacy metadata reconnaissance | Complete |
| ENH-005b | Shared privacy policy and FITS header reporting | Complete; implementation commit `f1de3eb` on `enh/ENH-005-fits-privacy-processing`. |
| ENH-005c | FITS privacy processing and verification | Complete; implementation commits `c2f0226`, `f347677`, and `c690248`. |
| ENH-005d | FITS privacy integration, regression, and release readiness | Complete; authorised at `aa905af` and implemented at `2e8c2e1`. |
| ENH-005 | FITS privacy processing | Complete; formal closure approved 10 November 2026. Delivered `header-report`, `pii-scrub`, and `pii-scrub --verify`; existing implementation and validation evidence is retained. |
| ENH-006 | Archive dry-run reporting | Complete; formal closure approved 13 November 2026 and integrated into `main`. Delivered concise observation-level dry-run summaries by default, with detailed per-file mappings in global `--verbose`; implementation evidence is retained at `96bfa75` and `a9f0938`. Post-integration formatter-only commit `25911b4` and GitHub Actions run `43433956734` passed the complete Distribution matrix on `main`. |
| ENH-007 | Optional telescope-aware archive hierarchy | Complete and integrated; the integration-evidence record is `d13dd95`. Earlier local distribution validation was inconclusive; remote validation of `17147d7` passed. Release remains separate. |
| ENH-008 | Existing archive reorganisation | Complete and integrated; recovery and filesystem limitations remain documented in its specification. |
| ENH-009 | Standalone archive index rebuilding | Complete and integrated; its historical-target recovery limitation remains documented in its specification. |
| BUG-004 | Excessive Archive Reorganisation Checksum Processing | Complete and integrated; the corrected remote CI result is recorded in its specification. |
| MAINT-001 | Repository Maintenance and Standards Review | CLOSURE READY — FINAL COORDINATOR APPROVAL PENDING. M01–M06 and M07a–M07f accepted with five approved exceptions; integrated at `a91353a` with exact-commit CI successful. AC43 awaits post-commit/push baseline verification. |
| ENH-010 | FITS Metadata Extraction Optimisation | Proposed — design not started; next planned enhancement after maintenance; no outstanding dependencies. |
| ENH-011 | Master Archive Index Generation | Proposed — design not started; priority not agreed; ENH-009 dependency satisfied. |
| ENH-012 | JSON Archive Index Generation | Proposed — design not started; priority not agreed; ENH-009 dependency satisfied. |
| BUG-005 | Outdated Archive Hierarchy CLI Help | PROPOSED — DESIGN NOT STARTED; separate inventory registration confirmed by user on 23 December 2026; priority unagreed and implementation not authorised. |
| S50 Pro qualification — Stage 3 | Technical qualification T01–T06 | Technical PASS; closure readiness PASS; T01–T06 user acceptance APPROVED 26 October 2026; administrative closure APPROVED, subject to documentation and Git workflow completion |

## 3. Current behaviour and architectural decisions

### 3.1 FITS inspection and image conversion

- The FITS reader classifies two-dimensional raw Bayer images and channels-first `(3, height, width)` RGB FITS.
- Demosaicing supports `RGGB`, `GRBG`, `GBRG` and `BGGR` and produces `(height, width, 3)` RGB `uint16` data.
- RGB layout normalisation preserves channel order, values and dtype. Seestar `uint16` and Siril `float32` are validated cases.
- TIFF writing preserves linear `uint16` or `float32` data; it does not implicitly stretch, scale, clip or white-balance.
- `convert INPUT_FITS [OUTPUT_TIFF]` converts one file. An omitted output is
  inferred only for a direct light under a recognised current
  `observation_NN/fits_images/lights/` path.
- `convert-batch INPUT_DIR [OUTPUT_DIR]` remains flat and non-recursive. Current
  archive inputs at the observation, `fits_images` or canonical lights level
  resolve to canonical lights with either inferred or explicit output; ordinary
  directories require explicit output.
- Inferred standalone derivatives use lazy
  `observation_NN/tiff_images/lights/` creation and retain the conversion
  writer's exclusive-create collision policy. This does not alter archive
  execution or `archive --convert-lights`.

### 3.2 Archive organisation

- Archive hierarchy is configurable; the unchanged default is
  `{target}/{location}/{session_end_date}`. ENH-007 accepts one or more unique
  components from `{target}`, `{location}`, `{session_end_date}` and
  `{telescope}`, in any order, and performs no automatic migration.
- Observation directories are numbered `observation_01`, `observation_02`, etc.
- **Current post-ENH-003 observation layout:**

```text
observation_NN/
├── fits_images/
│   └── lights/
├── seestar_stacked/
│   ├── stacked.fit
│   └── stacked.tiff
└── tiff_images/                 # created only when light TIFFs are produced
    └── lights/
```

The stacked filenames are illustrative; the source stack basename is preserved. Normal archiving preserves light FITS without creating light TIFFs. `archive --convert-lights` enables optional light-TIFF conversion from verified archived FITS. Earlier Stage 7 notes described an older `lights/` and `tiff/` layout; those are historical, **not** the current contract.

- Copy is the safe default. Move requires explicit selection and verified file operations.
- Identical content and differing-content filename collisions are handled conservatively; no silent overwrite.
- Archive dry-run uses the planning path without mutating source or destination.
  Normal output gives a concise summary and separate per-observation blocks with
  the effective hierarchy, resolved destination, retained telescope metadata,
  and planned light/stack FITS counts. Global `--verbose` adds planned
  source-to-destination mappings. With `--convert-lights`, dry-run reports only
  conservative established facts; it does not claim conversion outcomes.
- Derived `INDEX.md` files are placed in applicable first-level hierarchy
  directories. Non-target-first indexes group targets and include observation
  paths. Standalone rebuilding handles eligible obsolete indexes; historical
  target recovery has the best-effort limitation recorded in ENH-009.
- `reorganise` supports controlled transfer between separate existing archives;
  its recovery, publication and filesystem limitations are recorded in ENH-008.
- Location handling supports configured saved locations, GPS matching and interactive workflows where applicable.

### 3.3 Configuration and observing-night policy

- ENH-001 added inspection and persistent editing of supported TOML preferences, including saved locations and FITS GPS extraction.
- ENH-002 added `archive.observation_date_policy` with `end` as the default and `start` as the alternative. It is persisted through configuration, not a per-run archive override.
- The observing-night date is a grouping label; source FITS timestamps are not rewritten. Existing archives are not automatically reorganised when the policy changes.
- Older notes describing configuration as *read-only* or date policy as permanently fixed reflect earlier stages and are superseded.

### 3.4 Telescope identity

- BUG-002 separated observations where positively recognised S50 device identities conflict, including sequential archive reconciliation.
- BUG-003 added recognition of S50 Pro device-specific `TELESCOP` values such as `S50 Pro_edfe7fb2`.
- The observed S50 Pro qualification FITS lacked `INSTRUME`; absence of that field must not invalidate otherwise supported files.
- Unknown or generic telescope identities retain conservative compatibility behaviour; recognition does not establish the origin of otherwise unidentified captures.
- With `{telescope}` configured, complete recognised S50 and S50 Pro identities
  become canonical hierarchy components; observations without one use
  `unidentified`. Conflicting recognised identities skip the affected
  observation, permit independently safe work to continue and return exit
  status `1`, including in mutation-free dry-run reporting.
- Observation numbering and incremental reconciliation are scoped to the fully
  resolved hierarchy directory, so telescope directories number independently.
- ENH-007 identity recognition is deliberately limited to complete S50 and S50
  Pro device forms. It does not infer identity from model, focal length, gain,
  focus, image dimensions or other capture properties; S30/S30 Pro remain
  outside the qualified scope. Historical index recovery is not a general
  index parser or repair facility.

### 3.5 FITS privacy processing

- ENH-005b provides `header-report`, a standalone, read-only, header-only FITS reporting command. It supports every HDU and preserves approved technical metadata while withholding sensitive and unknown values.
- Its shared policy uses approved metadata classifications and replacements, preserves only approved technical descriptions, and withholds standalone `COMMENT` and `HISTORY` contents and unapproved descriptions.
- Default reports use archive-aware destination inference for recognised light and stacked FITS, otherwise a local `pii-scrubbed/` directory. Output publication is safe and does not overwrite an existing destination.
- A TTY-only post-generation View / Finder / Quit menu is available. The temporary development-only `--noscrub` comparison path has been removed during ENH-005d.
- ENH-005c provides `pii-scrub`, with occurrence-level interactive A/P/Q review and non-interactive anonymisation, plus read-only `pii-scrub --verify` PASS, FAIL, and REVIEW REQUIRED classification. FITS data blocks and source files remain unchanged; destinations use safe no-overwrite publication.
- ENH-005d completed final integration, user and development documentation, and regression and safety validation at `2e8c2e1`, following authorisation at `aa905af`. ENH-005 formal closure was approved on 10 November 2026; its closure commit is in the current main history.

## 4. Validation and release history

The entries below retain the status and evidence recorded at their respective
checkpoints. The current roadmap above supersedes their pending-status wording.

| Work | Evidence summary |
|---|---|
| Original Stage 8 | Nine datasets; 11 observations; 1,020 external files preserved; completed real-data regression |
| Original Stage 9 | v1.1.0 packaging, documentation and publication completed; GitHub Actions green |
| ENH-001 | Configuration management integrated and closed; C01–C27 accepted |
| ENH-002 | D01–D10 accepted; 568 pytest passes at closure |
| ENH-003 | L01–L36 accepted; three implementation substages and documentation closure |
| BUG-003 | Implementation and validation complete; 626 tests passed; mixed S50/S50 Pro 12-file archive verified; formally closed 21 October 2026 |
| ENH-004 | Formally approved and complete 27 October 2026. ENH-004a archive recognition completed at `ddde7c2`; ENH-004b CLI integration completed at `cc3f86a`; ENH-004c documentation and validation completed at `8a5b294`. T01–T32 coverage satisfied; 195 focused/regression tests and 664 full-suite tests passed; Ruff, changed-file formatting, CLI-help verification and Git whitespace checks passed. No implementation defects remain outstanding. Real-world testing against the user's observing archive has not yet been performed; automated validation is not presented as field testing. Git integration remains pending. |
| ENH-005b | Shared policy and `header-report` implementation completed at `f1de3eb` on `enh/ENH-005-fits-privacy-processing`. The focused validation recorded 56 passing tests, Ruff lint and formatting checks, and `git diff --check`; the full suite was intentionally not run. Four representative real-world reports (S50/S50 Pro light and stacked) were reviewed and accepted. ENH-005b.1, ENH-005b.2, and overall ENH-005b closure are complete. |
| ENH-005c | FITS privacy foundation, `pii-scrub`, and `pii-scrub --verify` completed at `c2f0226`, `f347677`, and `c690248`. Focused closure evidence records 11 foundation tests, 15 scrub CLI tests, and 14 verification tests, with relevant regressions and Ruff checks passing. Full-suite validation was deferred to ENH-005d. |
| ENH-005d | Authorised at `aa905af` and implemented at `2e8c2e1`. The temporary option is removed, user/development documentation is integrated, 738 full-suite tests and 74 focused ENH-005 regressions pass, Ruff lint and changed-file formatting pass, and PDF validation passes. The repository-wide Ruff formatting check still reports 16 pre-existing unrelated files. ENH-005d is complete. |
| ENH-005 | Formal closure approved 10 November 2026 following completed implementation, validation, final closure audit, and documentation remediation. `header-report`, `pii-scrub`, and `pii-scrub --verify` are delivered; the implementation and validation evidence above is retained. No formal closure commit identifier is recorded. |
| ENH-006 | Formal closure approved 13 November 2026 following the final closure and documentation audit. Implementation was delivered at `96bfa75` and reporting-focused test coverage completed at `a9f0938`. Nineteen reporting-focused tests and 754 full-suite tests passed, with two expected duplicate-ZIP warnings; Ruff and changed-file whitespace checks passed. Manual acceptance covered C 27, NGC 6888, their combined input, and two separately reconstructed M 42 observations. It was fast-forwarded into `main` at closure-documentation commit `a0f4ce3`. GitHub Actions run `43430158866` failed only the scoped Ruff formatter gate; formatter-only corrective commit `25911b4` was fast-forwarded into and pushed to `main`. GitHub Actions run `43433956734` passed the complete Distribution matrix on `main`, including all four macOS ARM64 Python jobs. No user-visible behaviour changed after the approved implementation; release activity and enhancement-branch deletion are not recorded. |
| ENH-007e | Complete. Checkpoint 5F final acceptance review passed all E007-01 through E007-21 criteria and confirmed D01 through D08 compliance with no outstanding product defect or acceptance-criteria gap. The combined regression state passed 941 complete-suite tests with two expected duplicate-ZIP-entry warnings; Ruff lint, formatting, public-input, PDF, manifest and whitespace checks passed. The focused ENH-007 suite previously passed 527 tests. Distribution validation is recorded separately as inconclusive because external PyPI name resolution failed; it is not presented as a product-validation failure or a successful distribution check. Checkpoint 6B commit `4b61259` was verified, and the Checkpoint 6C formal closure review returned PASS. |
| ENH-007 | Formal development closure approved 20 November 2026 following the accepted Checkpoint 6C PASS review. The accepted feature-branch commit is `4b61259`; ENH-007c, ENH-007d and ENH-007e are complete, all E007-01 through E007-21 criteria passed, D01 through D08 are compliant, and no unresolved ENH-007 product defect remains. The formal closure record `17147d7` was fast-forwarded into `main`; the integration contained five feature-branch commits beyond the previous local `main`. Local integration, push to `origin/main`, and remote verification passed with local `main`, `origin/main`, and remote `main` all at `17147d7f3ede8bd5100642d18774f41134879a1e`. GitHub Actions Distribution validation, push event on `main`, run [`44751144450`](https://github.com/cidermark/seestar-toolkit/actions/runs/44751144450), completed successfully for that exact commit. Final integration-evidence documentation is in progress. Feature-branch cleanup remains pending; release is separate scope. |

### 4.1 S50 Pro qualification — separate Stage 3

The qualification report is `docs/development/S50_PRO_QUALIFICATION.md`.

- **T01–T03:** S50 Pro raw Bayer and stacked RGB conversion, plus missing-`INSTRUME` inspection — PASS.
- **T04:** Initial mixed-device association problem led to BUG-003; the corrected 12-file mixed-device exercise passed.
- **T05a/T05b:** Individual S50 (27 FITS) and S50 Pro (36 FITS) archive reconstructions passed.
- **T05c:** Combined reconstruction passed with 63 FITS, six observations, six companion TIFFs, one index and zero failures.
- **T06a/T06b:** Sequential archiving into the same destination passed. All 30 original S50 image files were SHA-256 verified unchanged after adding S50 Pro data. Final archive: 63 FITS, six observations, six TIFFs and updated index.
- A Finder `.DS_Store` file caused a non-blocking discovery warning in a test input. No confirmed product defect was established.

**Current status:** Technical qualification and independent closure-readiness
review PASS. User acceptance of T01–T06 is **APPROVED, 26 October 2026**;
qualification limitations and the non-blocking Finder `.DS_Store` warning are
accepted. Administrative closure is **APPROVED, subject to completion of the
documentation and Git workflow**. Qualification is limited to the tested
firmware, captures and workflows; S30/S30 Pro and untested modes are not
qualified.

## 5. Future work and deferred ideas

These are candidates, not approved implementations or commitments. Proposed
identifiers and registration are tracked separately from implementation approval.

| Candidate | Description | Origin | Status |
|---|---|---|---|
| TIFF verification | Independently verify archived TIFF derivatives against authoritative FITS conversion output | ENH-003 deferred follow-up | Deferred |
| In-place archive migration | Migration within one archive root is outside the completed separate-root reorganisation scope | ENH-008 scope boundary | Deferred |
| Configuration prompt clarity | Make Enter-to-skip and `y`-to-save behaviour clearer; preserve existing accepted responses | Configuration usability observation | Deferred |
| Additional telescope qualification | S30/S30 Pro and other firmware or capture configurations, subject to representative evidence | S50 Pro qualification scope boundary | Deferred |
| Additional capture formats | Solar, Lunar, planetary video; DSLR/conventional-camera ingestion | Longer-term roadmap | Deferred |
| Distribution and UI | GUI, macOS bundle, Windows/Linux packaging, optional Siril integration | Longer-term roadmap | Deferred |
| Diagnostics and community | Privacy-conscious diagnostics, possible GitHub Discussions | Longer-term roadmap | Deferred |

## 6. Open technical questions

- Confirm planetary and Lunar capture outputs and relevant metadata.
- Continue comparing raw and stacked FITS header variants across firmware.
- Investigate why one reviewed Siril standard preprocessing script applies `mirrorx_single result` while its mosaic script does not.
- Investigate the `.DS_Store` warning only if it becomes an agreed product issue; qualification alone does not establish a defect.

## 7. Project documentation and authoritative evidence

| Document | Role |
|---|---|
| `docs/development/PROJECT_NOTES.md` | Current roadmap, architecture summary and deferred work |
| `docs/development/CHANGELOG.md` | Development commit record |
| `docs/development/history/PROJECT_Notes_HISTORICAL_SNAPSHOT.md` | Superseded historical notes retained for provenance |
| `docs/development/S50_PRO_QUALIFICATION.md` | S50 Pro qualification evidence and limits |
| `docs/development/change_documents/` | Authoritative change specifications, supporting reports and historical stage records. |
| `docs/development/ARCHITECTURE.md` | Detailed implementation architecture |
| `docs/development/SEESTAR_FITS_REFERENCE.md` | Observed FITS layouts and metadata |
| `docs/development/DEV_README.md` | Development guidance and procedures |
| `docs/development/SEESTAR_TOOLKIT_CONTROLLED_CHANGE_PLAYBOOK.md` | Controlled development governance |
| `README.md` / root `CHANGELOG.md` | Public introduction and navigation / published release history |
| `docs/development/REAL_DATA_TESTING.md` | Private capture/testing rules |
| User Guide / Quick Start | Authoritative detailed user guidance / introductory guidance |

The Enhancement Inventory Review chat remains the separate registration,
prioritisation and planning inventory; this document summarises repository status.

## 8. Maintenance and change-control conventions

1. Keep the roadmap and current-behaviour sections **current**; do not leave superseded *STARTED* or *PENDING* statements alongside closed work.
2. Record implementation history and commit IDs in `CHANGELOG.md`; do not duplicate long checkpoint diaries here.
3. Use an authoritative change document before implementation. Resolve material design decisions with the user first.
4. Separate implementation, validation, formal closure, commit, push and merge operations.
5. Preserve older technical evidence in the change documents and historical snapshot; do not reinterpret it as a current feature contract.
6. Administrative approval of S50 Pro qualification Stage 3 does not itself
   complete the documentation or Git workflow; record any completed Git action
   only after it occurs.

### MAINT-001 closure readiness — 23 December 2026

M06 recorded 1,824 passing regression tests, passing Ruff lint and isolated distribution validation. The five approved acceptance exceptions retain the actual NOT ESTABLISHED outcomes for AC05, AC22 and AC26 and FAIL outcomes for AC31 and AC33; details and historical evidence limitations are in the MAINT-001 specification and report. M07a–M07d are complete: closure commit `a91353a` was fast-forwarded into main and exact-commit Distribution validation [run 51335423619](https://github.com/cidermark/seestar-toolkit/actions/runs/51335423619) succeeded on attempt 4 for Python 3.11–3.14 on macOS arm64. M07e and M07f are complete and accepted; integration documentation was committed and pushed as `e79ece8`. M07g final documentation is prepared; AC43 post-commit/push baseline verification and final coordinator approval remain pending. The CI result applies to `a91353a`, not later documentation-only commits.

The user confirmed separate inventory registration on 23 December 2026 for BUG-005 and an unallocated Ruff formatting maintenance task. Both are PROPOSED — DESIGN NOT STARTED, priorities unagreed, with no implementation authorised. No separate PDF defect was registered.
