# BUG-003 — S50 Pro Telescope Identity Recognition

**Classification:** Product defect — S50 Pro compatibility
**Status:** STARTED

## Objective

Correct the identity-recognition limitation that permits cross-telescope light
association during archive reconstruction.

## Confirmed metadata and root cause

| Telescope | TELESCOP | INSTRUME |
|---|---|---|
| S50 | `S50_99643794` | `Seestar S50` |
| S50 Pro | `S50 Pro_edfe7fb2` | Absent |

Existing recognition accepts only `S50_[0-9a-f]{8}`. S50 Pro identities are
therefore treated as unknown, and the existing compatibility rules permit unknown
identities to associate with recognised identities.

## Required behaviour

Recognise complete telescope identities matching:

- `S50_[0-9a-f]{8}`
- `S50 Pro_[0-9a-f]{8}`

Matching must be case-insensitive. The telescope model must remain part of the
identity. Different recognised telescope identities must never cross-associate
lights and stacks.

Preserve existing behaviour for missing, malformed, and unrecognised identities.

## Scope

In scope:

1. S50 Pro recognition.
2. Existing S50 recognition.
3. Case-insensitive matching.
4. Model-aware identity comparison.
5. Existing unknown-identity compatibility.
6. Focused regression tests.
7. Original twelve-file M27 validation.
8. Relevant development documentation.

Out of scope:

- S30 and S30 Pro.
- Arbitrary telescope-model recognition.
- Archive hierarchy changes.
- FITS classification changes.
- `INSTRUME` handling changes.
- FITS conversion changes.
- Archive dry-run output improvements.
- Unrelated reconstruction changes.
- Historical BUG-001/BUG-002 documentation reconstruction.

## Development stages

- **BUG-003a:** Specification preparation and approval.
- **BUG-003b:** Implementation and automated regression testing.
- **BUG-003c:** Original dataset and actual archive validation.
- **BUG-003d:** Documentation and formal closure review.

## Closure criteria

| ID | Criterion |
|---|---|
| B003-01 | Existing S50 format remains recognised. |
| B003-02 | S50 Pro format is recognised. |
| B003-03 | Matching remains case-insensitive. |
| B003-04 | Telescope model participates in identity comparison. |
| B003-05 | Malformed and unsupported formats remain unrecognised. |
| B003-06 | S50 lights cannot associate with a different recognised S50 Pro identity. |
| B003-07 | S50 Pro lights cannot associate with a different recognised S50 identity. |
| B003-08 | Different recognised physical telescopes remain separate. |
| B003-09 | Unknown-identity compatibility is preserved. |
| B003-10 | Unrelated reconstruction behaviour remains unchanged. |
| B003-11 | Focused recognition tests cover both models and cases. |
| B003-12 | Regression tests cover overlapping observations. |
| B003-13 | Existing relevant tests pass. |
| B003-14 | Original twelve-file dry-run succeeds. |
| B003-15 | Six observations reconstructed, three per telescope. |
| B003-16 | Correct telescope-specific light membership, including previously stack-only S50 observations. |
| B003-17 | Relevant development documentation is updated. |
| B003-18 | Completion evidence addresses all closure criteria. |
| B003-19 | Actual archive validation passes using a separate destination while preserving original source data. |

## Validation requirements

Automated tests must cover S50 and S50 Pro recognition, case variations, complete
identity matching, the same hexadecimal suffix across different models, different
recognised devices, malformed and unsupported identities, unknown-identity
compatibility, and overlapping S50/S50 Pro observations.

Original dataset validation must establish six complete observations, three per
telescope, no mixed telescope membership, no incorrectly stack-only S50
observations, and preservation of source data.

## Documentation requirements

The completion report is
`docs/development/change_documents/BUG-003/BUG-003_REPORT.md`.

Formal closure requires ChatGPT review and user approval.
