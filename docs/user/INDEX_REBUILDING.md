# Rebuilding archive indexes

Development — ENH-009 (unreleased), updated 2 December 2026.

This guide describes the current development implementation and supplements
the User Guide and Quick Start. Where their index placement or recovery
descriptions differ, the guidance in this document takes precedence. It does
not describe a new release.

Use an existing Seestar Toolkit archive as input:

```bash
seestar-toolkit index rebuild /path/to/archive --dry-run
seestar-toolkit index rebuild /path/to/archive
seestar-toolkit --verbose index rebuild /path/to/archive
```

The full syntax is:

```text
seestar-toolkit [--verbose] index rebuild ARCHIVE_ROOT [--dry-run]
    [--hierarchy TEMPLATE] [--config PATH]
```

The command rebuilds regenerable Markdown `INDEX.md` documents without
reimporting, moving or changing observations. Historical `lights/`, current
`fits_images/lights/`, and `seestar_stacked/` observations are supported; TIFFs
are not required. No JSON index or master archive index is generated.

## Hierarchy and configuration

The command automatically identifies the existing hierarchy using directory
structure and FITS metadata, considering both observing-night date policies.
If identification is ambiguous, supply the actual existing hierarchy:

```bash
seestar-toolkit index rebuild /path/to/archive \
    --hierarchy '{location}/{session_end_date}/{target}' --dry-run
```

Templates contain one or more unique components chosen from `{target}`,
`{location}`, `{session_end_date}` and `{telescope}`, in any order, separated by
`/`. Tokens such as `{date}` are not supported. The override is validated against
the archive; an invalid or unresolved hierarchy prevents index changes. It
does not reorganise the archive or change configuration.

The existing configuration loader reads `~/.config/seestar-toolkit/config.toml`,
or built-in defaults if that file is absent. Use `--config PATH` for an explicit
TOML file, which must exist. Current saved locations resolve available GPS
metadata, and the configured observing-night policy resolves dates omitted from
the hierarchy. Existing hierarchy values take precedence. The configured
`archive.hierarchy` does not select the existing archive's hierarchy; use
automatic identification or `--hierarchy` instead.

## Placement, replacement and removal

Both normal archiving and standalone rebuilding generate one `INDEX.md` within
each applicable immediate hierarchy directory beneath the archive root. For
example:

| Hierarchy | Index placement |
|---|---|
| `{target}/{location}/{session_end_date}` | `M 42/INDEX.md` |
| `{location}/{session_end_date}/{target}` | `Home/INDEX.md` |
| `{session_end_date}/{target}` | `20260104/INDEX.md` |
| `{telescope}/{target}` | `S50_b90071df/INDEX.md` |

Each index covers observations beneath that first-level directory, with target
grouping where applicable. Identical regenerated contents are left unchanged;
changed indexes use a temporary file in the same directory and atomic replacement.

An explicit rebuild authorises replacement and obsolete index removal without
an additional prompt. After hierarchy validation, directory conformity is
sufficient: even a manually created `INDEX.md` in a conforming scope is eligible.
Correctly placed indexes in successfully discovered observation-free scopes are
removed without empty replacements. Indexes at obsolete levels, including a
legacy archive-root `INDEX.md`, are removed after their corresponding replacement
indexes are successfully published, or without replacement when successful
discovery confirms that their conforming scopes contain no observations.

For example, under `{target}/{location}/{session_end_date}`, both
`M 31/Home/20260104/INDEX.md` and `Personal/Home/20260104/INDEX.md` are removed
when those scopes contain no observations. The name `Personal` provides no
exemption. Incomplete discovery preserves affected indexes. Failed replacement
preserves corresponding obsolete indexes; independent scopes continue.

Normal `archive` processing uses the same placement and formatting but does not
remove obsolete indexes. Rebuilding preserves directories, FITS, TIFF,
`MASTER_INDEX.md`, and all non-index contents. Nonconforming structures are
ignored. Symbolic links are not followed, and operations stay within the archive
root.

## Dry-run and reporting

`--dry-run` performs the same discovery, hierarchy validation, metadata
resolution, Markdown rendering, content comparison and removal eligibility
assessment as a normal rebuild. It does not create temporary files, replace
indexes, remove files or probe write access. Predicted actions match actual
outcomes under unchanged conditions when filesystem operations succeed.
Write-time failures, such as a full disk, failed atomic replacement or a later
removal permission error, can only be detected by an actual operation.

Standard output reports the archive root, identified or explicitly validated
hierarchy, observations discovered/indexed/not indexed, indexes
created/updated/unchanged, obsolete indexes removed, and filesystem failures.
Dry-run labels its outcomes as proposed. Observation totals include observations
blocked by failed discovery or publication; undiscovered observations cannot be
counted. An index containing an observation failure section still counts as
created, updated or unchanged when its content was successfully processed.

Individual failures go to standard error with paths and reasons. Global
`--verbose` precedes `index` and adds individual index actions and removals.
Dry-run verbose actions use phrases such as `would create`, `would update`,
`would leave unchanged` and `would remove`.

## Metadata failures and exit codes

Optional metadata uses established fallback values. An observation that cannot
be indexed appears in an `Observations not indexed` section at the end of its
index; other observations continue. A usable FITS `OBJECT`, including the literal
`Unknown`, supplies the target when it is omitted from the hierarchy. Otherwise,
the existing narrow historical target fallback requires an unambiguous exact
observation path match in an existing index. Recovery takes place before index
replacement or removal. It does not recover other fields.

Historical recovery is best effort: replacement after an observation failure can
lose target information that existed only in an older index, so recovery on a
later attempt is not guaranteed. No backup, sidecar or persistent recovery
record is generated.

| Exit code | Meaning |
|---|---|
| `0` | Completed without failures, including unchanged indexes and successful dry-runs. |
| `1` | Observation, index, filesystem or configuration failure, or inability to complete rebuilding. |
| `2` | CLI argument/usage error, such as a missing archive root or unknown option. |

The same operational status rules apply to detectable failures during dry-run.
An invalid hierarchy is an operational validation failure (`1`); malformed CLI
usage follows the established argument parser (`2`).
