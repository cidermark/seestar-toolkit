# Seestar Toolkit User Guide

**Development — ENH-008 / ENH-009 (unreleased)**

**Document updated:** 2026-12-09

This development edition includes the unreleased ENH-001 configuration commands,
ENH-002 observing-night date policy, ENH-003 archive light-TIFF option, and
ENH-005 FITS privacy commands, ENH-006 archive dry-run reporting, and ENH-007
optional telescope-aware archive hierarchies. It also documents ENH-008 existing-
archive reorganisation and ENH-009 standalone index rebuilding. These development
features are not included in the
published v1.1.0 wheel. The released installation
instructions and support boundaries remain as described below. No new release
number has been assigned.

## Contents

- [Organise your Seestar captures. Keep your originals safe. Get more from your images.](#organise-your-seestar-captures-keep-your-originals-safe-get-more-from-your-images)
- [What can Seestar Toolkit do?](#what-can-seestar-toolkit-do)
- [What does an archive look like?](#what-does-an-archive-look-like)
- [Before you start](#before-you-start)
  - [Supported hardware](#supported-hardware)
  - [Supported computer](#supported-computer)
  - [What capture types are supported?](#what-capture-types-are-supported)
  - [A safe way to begin](#a-safe-way-to-begin)
- [Installing Seestar Toolkit](#installing-seestar-toolkit)
  - [1. Check Homebrew and Python](#1-check-homebrew-and-python)
  - [2. Create a dedicated environment](#2-create-a-dedicated-environment)
  - [3. Install Seestar Toolkit](#3-install-seestar-toolkit)
  - [Using the Toolkit in a new Terminal session](#using-the-toolkit-in-a-new-terminal-session)
  - [Alternative: install the source distribution](#alternative-install-the-source-distribution)
- [Your first archive](#your-first-archive)
  - [Choose the source and archive folders](#choose-the-source-and-archive-folders)
  - [Preview the archive](#preview-the-archive)
  - [Inspect the proposed archive](#inspect-the-proposed-archive)
  - [Copy the captures](#copy-the-captures)
  - [Verify the result](#verify-the-result)
  - [What you've just done](#what-youve-just-done)
  - [Don't use move yet](#dont-use-move-yet)
- [Understanding your archive](#understanding-your-archive)
  - [What is an observation?](#what-is-an-observation)
  - [How is the observing night chosen?](#how-is-the-observing-night-chosen)
  - [What goes inside an observation?](#what-goes-inside-an-observation)
  - [Optional individual-light TIFFs](#optional-individual-light-tiffs)
  - [Archive indexes](#archive-indexes)
  - [When the Toolkit is not sure](#when-the-toolkit-is-not-sure)
- [Customising your archive](#customising-your-archive)
  - [Choose hierarchy components and order](#choose-hierarchy-components-and-order)
  - [Locations](#locations)
  - [Optional configuration](#optional-configuration)
  - [Using a different configuration file](#using-a-different-configuration-file)
  - [Which setting wins?](#which-setting-wins)
  - [Automatic and interactive location handling](#automatic-and-interactive-location-handling)
  - [Customise carefully, then keep it consistent](#customise-carefully-then-keep-it-consistent)
- [Managing configuration](#managing-configuration)
  - [Inspect your settings](#inspect-your-settings)
  - [Save or remove an archive preference](#save-or-remove-an-archive-preference)
  - [Inspect a capture's GPS and saved matches](#inspect-a-captures-gps-and-saved-matches)
  - [Create a saved location](#create-a-saved-location)
  - [Update a saved location](#update-a-saved-location)
  - [Rename or remove a saved location](#rename-or-remove-a-saved-location)
  - [Location names and matching areas](#location-names-and-matching-areas)
  - [Manually edited configuration files and targeted repair](#manually-edited-configuration-files-and-targeted-repair)
  - [Configuration file safety](#configuration-file-safety)
- [Existing archives, collisions and moving original files](#existing-archives-collisions-and-moving-original-files)
  - [Re-running an archive operation](#re-running-an-archive-operation)
  - [What is a collision?](#what-is-a-collision)
  - [Preview collisions before doing anything](#preview-collisions-before-doing-anything)
  - [Moving instead of copying](#moving-instead-of-copying)
  - [A move is not an all-or-nothing transaction](#a-move-is-not-an-all-or-nothing-transaction)
  - [Cross-storage operations](#cross-storage-operations)
- [Reorganising existing archives](#reorganising-existing-archives)
  - [Select and preview existing observations](#select-and-preview-existing-observations)
  - [Copy, move and resolve conflicts](#copy-move-and-resolve-conflicts)
  - [Configuration and unattended execution](#configuration-and-unattended-execution)
  - [Publication and metadata safeguards](#publication-and-metadata-safeguards)
  - [Recover an interrupted reorganisation](#recover-an-interrupted-reorganisation)
  - [Rebuild destination and source indexes](#rebuild-destination-and-source-indexes)
  - [Reorganisation reports and limitations](#reorganisation-reports-and-limitations)
- [Converting FITS images to TIFF](#converting-fits-images-to-tiff)
  - [Convert one image](#convert-one-image)
  - [What happens during conversion?](#what-happens-during-conversion)
  - [Batch conversion](#batch-conversion)
  - [Batch operations can partially succeed](#batch-operations-can-partially-succeed)
  - [Conversion and archiving are related, but different](#conversion-and-archiving-are-related-but-different)
  - [Where should I put converted TIFFs?](#where-should-i-put-converted-tiffs)
  - [Check the result](#check-the-result)
- [Storage and macOS permissions](#storage-and-macos-permissions)
  - [Internal storage](#internal-storage)
  - [External and removable storage](#external-and-removable-storage)
  - [Mounted network and NAS storage](#mounted-network-and-nas-storage)
  - [macOS privacy and permissions](#macos-privacy-and-permissions)
- [Privacy](#privacy)
  - [Information stored locally](#information-stored-locally)
  - [Create a privacy-processed header report](#create-a-privacy-processed-header-report)
  - [Create a privacy-processed FITS copy](#create-a-privacy-processed-fits-copy)
  - [Verify FITS privacy processing](#verify-fits-privacy-processing)
  - [FITS privacy boundaries](#fits-privacy-boundaries)
  - [Network storage is different from telemetry](#network-storage-is-different-from-telemetry)
- [Diagnostics and troubleshooting](#diagnostics-and-troubleshooting)
  - [Confirm that the Toolkit environment is active](#confirm-that-the-toolkit-environment-is-active)
  - [Which Python does Terminal normally use?](#which-python-does-terminal-normally-use)
  - [Get command help](#get-command-help)
  - [An archive cannot find my captures](#an-archive-cannot-find-my-captures)
  - [The archive shows `unknown` as the location](#the-archive-shows-unknown-as-the-location)
  - [The observing-night date looks wrong](#the-observing-night-date-looks-wrong)
  - [The Toolkit reports a collision](#the-toolkit-reports-a-collision)
  - [A batch conversion did not convert everything](#a-batch-conversion-did-not-convert-everything)
  - [A TIFF looks very dark](#a-tiff-looks-very-dark)
  - [A copy or move stopped part way through](#a-copy-or-move-stopped-part-way-through)
  - [An external drive or NAS is unavailable](#an-external-drive-or-nas-is-unavailable)
  - [A configuration file is rejected](#a-configuration-file-is-rejected)
  - [A saved hierarchy contains an unmatched brace](#a-saved-hierarchy-contains-an-unmatched-brace)
  - [A saved location cannot be changed](#a-saved-location-cannot-be-changed)
  - [FITS GPS extraction fails](#fits-gps-extraction-fails)
- [Command reference](#command-reference)
  - [Main command](#main-command)
  - [`convert`](#convert)
  - [`convert-batch`](#convert-batch)
  - [`archive`](#archive)
  - [`reorganise`](#reorganise)
  - [`index rebuild`](#index-rebuild)
  - [`config`](#config)
  - [`header-report`](#header-report)
  - [`pii-scrub`](#pii-scrub)
  - [Exit codes](#exit-codes)
- [Uninstalling Seestar Toolkit](#uninstalling-seestar-toolkit)
  - [Deactivate the environment](#deactivate-the-environment)
  - [Remove the installed package](#remove-the-installed-package)
  - [Remove the whole Toolkit environment](#remove-the-whole-toolkit-environment)
  - [Configuration is separate](#configuration-is-separate)
- [Current limitations and getting help](#current-limitations-and-getting-help)
  - [Supported means validated](#supported-means-validated)
  - [v1.1.0 support summary](#v110-support-summary)
  - [When asking for help](#when-asking-for-help)
  - [Check privacy before sharing diagnostics](#check-privacy-before-sharing-diagnostics)
  - [Keep the originals](#keep-the-originals)

## Organise your Seestar captures. Keep your originals safe. Get more from your images.

An evening of observing can quickly produce a growing collection of files:
individual light frames, stacked images, mosaics and captures from several
different targets. After a few nights---or a few months---it can become
increasingly difficult to remember what was captured, where it belongs and which
files should be kept together.

**Seestar Toolkit helps turn that collection into an organised and useful
astronomy archive.**

The Toolkit examines supported captures, identifies related observations and
organises them into a consistent archive based by default on **target, observing
location and observing night**. The archive hierarchy can be customised, with
an optional telescope identity component, to suit the way you prefer to
organise your images.

Before anything is copied or moved, you can preview the proposed archive and
inspect what the Toolkit intends to do. The recommended workflow keeps your
original captures safely under your control: **keep a backup, preview first,
copy first, and only move files when you are comfortable with the result.**

Seestar Toolkit can also convert supported FITS images to RGB TIFF, individually
or in batches, when TIFF is a more convenient format for your image-processing
workflow.

## What can Seestar Toolkit do?

### Organise your observing sessions

Turn supported captures into a predictable archive arranged by default by
**target, location and observing night**. A development build can select one or
more unique hierarchy components from target, location, observing night and
telescope identity, in any order.

The Toolkit uses information from the captures themselves to reconstruct related
observations rather than simply treating every directory as an observing
session.

### Keep related captures together

Individual light frames and Seestar stacked products can be kept together within
each reconstructed observation. Your original Seestar stacked images are
preserved, and their TIFF companions are generated alongside them---the Toolkit
does not create a replacement stack from the individual lights.

This gives each observing night a predictable structure instead of leaving you
to manually sort a growing collection of capture files.

### Preview before making changes

Archiving doesn't have to mean immediately moving your original files.

The Toolkit can first perform a **dry run**, showing the archive it proposes to
create without writing archive outputs. You can inspect the target, location,
observing night, observations and proposed file operations before deciding
whether to proceed.

For your first archive operations, the recommended approach is simple:

**Back up → Preview → Inspect → Copy → Verify**

Moving source files is available when you want it, but it should be a deliberate
choice after you are familiar with the archive and have suitable backups.

### Convert FITS images when TIFF suits your workflow

Seestar Toolkit can convert individual supported FITS images to RGB TIFF, or
batch-convert a folder of images in one operation.

Raw Bayer captures are demosaiced during conversion, while supported images that
already contain RGB data are handled directly as RGB. The Toolkit produces
**linear** images without automatically stretching or altering their brightness,
contrast or colour.

Conversion is an additional tool, not a requirement for using the archive. If
FITS already suits your processing workflow, you can continue using your
original FITS files.

### Keep a useful record of your archive

As your archive grows, this development edition maintains a human-readable index
inside each first hierarchy component. That is usually a target directory with
the default layout; other hierarchies can put location, date or telescope first.

We'll look at the archive structure and its indexes in more detail later in this
guide.

## What does an archive look like?

By default, Seestar Toolkit organises captures by:

**Target → Location → Observing night → Observation**

For example:

``` text
Astronomy Archive/
│
├── M 31/
│   ├── INDEX.md
│   │
│   └── Home/
│       └── 20260910/
│           └── observation_01/
│               ├── fits_images/
│               │   └── lights/
│               └── seestar_stacked/
│
└── M 57/
    └── ...
```

Here, `M 31` is the target, `Home` is the observing-location label and
`20260910` identifies the observing night. Captures belonging to the same
reconstructed observation are kept together beneath `observation_01`.

The default remains unchanged. The hierarchy is configurable; for example, if
you would rather begin with telescope identity, the same information could be
arranged as:

``` text
S50_A1B2C3D4/
└── M 31/
    └── 20260910/
        └── observation_01/
            └── ...
```

The Toolkit accepts one or more unique components chosen from `{target}`,
`{location}`, `{session_end_date}` and `{telescope}`, in any order. It does not
provide a general directory-template language or migrate an existing archive
when the setting changes.

Later in this guide we'll explain exactly how observations are reconstructed,
how an observing night is determined, what happens to each type of capture and
how to customise the hierarchy.

# Before you start

There are a few things worth knowing before installing Seestar Toolkit.

## Supported hardware

**Seestar Toolkit v1.1.0 has been developed and validated with the Seestar
S50.**

Other Seestar telescope models are not supported by this release unless they are
specifically listed as supported. In particular, v1.1.0 does not claim support
for the S50 Pro or S30/S30 Pro.

This is a **v1.1.0 support boundary**, rather than a limitation on the future
direction of Seestar Toolkit. Throughout this guide we'll therefore generally
refer simply to **Seestar**, using a specific model name only where the
distinction matters.

## Supported computer

Seestar Toolkit v1.1.0 officially supports **Mac computers with Apple silicon**,
using a supported version of macOS and Python 3.11, 3.12, 3.13 or 3.14.

Intel Macs, Windows and Linux are not validated as supported platforms for this
release. They may work in some circumstances, but they have not been
sufficiently tested for v1.1.0.

You don't need to be a Python developer to use the Toolkit. Python provides the
environment in which the application runs; once installation is complete, normal
use is through commands such as:

``` bash
seestar-toolkit archive ...
seestar-toolkit convert ...
```

The installation section will take you through setting up a dedicated
environment so that the Toolkit and its Python packages remain separate from the
rest of your Mac.

## What capture types are supported?

Version 1.1.0 supports the Seestar FIT/FITS capture structures that have been
tested and validated during development, including supported raw Bayer lights,
native RGB stacked images and mosaics.

It deliberately does **not** claim that every file produced by every Seestar
capture mode or firmware version is supported.

Some types of capture require different processing and are outside v1.1.0. In
particular, Solar, Lunar and Planetary video processing is not included in this
release. DSLR captures are also outside the v1.1.0 scope.

The supported-input boundaries are summarised later in this guide. For now, the
important point is that the Toolkit will report captures it cannot safely
classify or process rather than assuming that every FITS file should be treated
the same way.

## A safe way to begin

If you're primarily interested in organising your existing captures, **don't
start by moving them**.

Keep your existing capture collection and backup intact while you learn how the
Toolkit interprets it.

A good first experiment is:

1.  Choose a small, backed-up Seestar observing session.
2.  Ask the Toolkit to preview an archive using **dry-run**.
3.  Inspect how it has identified the target, location, observing night and
    observations.
4.  Run the same operation using **copy**, leaving the originals untouched.
5.  Examine the resulting archive.
6.  Only consider `move` later, if that better suits your workflow.

The archive chapters walk through this process step by step, including what
happens when files already exist and how to handle partial operations.

# Installing Seestar Toolkit

The recommended installation uses **Homebrew Python** and a dedicated Python
virtual environment (usually shortened to **venv**).

A venv gives Seestar Toolkit its own small Python environment. This keeps its
packages separate from macOS and from other Python software you may already use.

The basic installation is:

**Install or select Python → Create the venv → Activate it → Install Seestar
Toolkit → Check the version**

You normally do the setup only once. In future Terminal sessions, you simply
activate the existing venv before using the Toolkit.

## 1. Check Homebrew and Python

If you already use Homebrew, check that it is available:

``` bash
/opt/homebrew/bin/brew --version
```

If Homebrew is not installed, follow the official Homebrew installation
instructions before continuing.

Seestar Toolkit v1.1.0 supports Python **3.11--3.14**. The examples in this
guide use Homebrew Python 3.13.

First, see which Python your Terminal currently finds:

``` bash
/opt/homebrew/bin/brew list --formula | grep '^python'
```

Then check the appropriate supported Homebrew Python explicitly, for example:

``` bash
/opt/homebrew/bin/python3.13 --version
```

The following two commands show which Python your Terminal normally uses:

``` bash
which python3
python3 --version
```

These commands are informational. **Do not modify Apple's system Python.**

To install the Python version used in the examples:

``` bash
/opt/homebrew/bin/brew install python@3.13
/opt/homebrew/bin/python3.13 --version
```

If you already have a supported Homebrew Python 3.11, 3.12, 3.13 or 3.14, you
can use that instead.

## 2. Create a dedicated environment

The recommended location is:

``` text
~/.venvs/seestar-toolkit/
```

If that directory already exists, inspect it before continuing rather than
overwriting it.

Create the environment with your supported Python:

``` bash
/opt/homebrew/bin/python3.13 -m venv ~/.venvs/seestar-toolkit
```

Then activate it:

``` bash
source ~/.venvs/seestar-toolkit/bin/activate
```

Your Terminal prompt may change to show that the environment is active.

Check the selected Python:

``` bash
python --version
```

Activation applies only to the current Terminal session. It does not permanently
change your Mac or your normal Python setup.

## 3. Install Seestar Toolkit

These steps install the **published v1.1.0 release**, not the unreleased
development edition described above. The newer commands and ENH-007 hierarchy
behaviour require an installation containing the development changes; confirm
the relevant `--help` output in the environment you intend to use. The package
version may still report `1.1.0`, so that number alone does not identify a
development build.

Download the v1.1.0 release package from the project's GitHub Releases page.

The recommended installation file is the wheel:

``` text
seestar_toolkit-1.1.0-py3-none-any.whl
```

The Toolkit is **not distributed through PyPI for v1.1.0**, so do not substitute
any similarly named package found there.

With the venv active, install the downloaded wheel. Replace the example path
with the real location of your file:

``` bash
python -m pip install "/path/to/downloads/seestar_toolkit-1.1.0-py3-none-any.whl"
```

`pip` may download the Toolkit's Python dependencies during installation.

Now check the installation:

``` bash
python -m pip check
seestar-toolkit --version
```

The version command should report:

``` text
seestar-toolkit 1.1.0
```

Seestar Toolkit can be started in two equivalent ways. The normal and
recommended form is the `seestar-toolkit` command used throughout this guide.
You can also ask Python to start the Toolkit directly using
`python -m seestar_toolkit`.

In Python terminology these are different **entry points**---different ways of
starting the same installed application. You do not need to understand Python
modules to use the Toolkit; the alternative form is mainly useful for
installation checks and troubleshooting.

You can verify the alternative Python entry point:

``` bash
python -m seestar_toolkit --version
```

Both commands should report the same Toolkit version.

**Seestar Toolkit is now installed.**

## Using the Toolkit in a new Terminal session

When you open a new Terminal window later, activate the existing environment
before running Toolkit commands:

``` bash
source ~/.venvs/seestar-toolkit/bin/activate
```

You do **not** need to reinstall the Toolkit each time.

When you have finished:

``` bash
deactivate
```

If you prefer not to activate the environment, you can run the Toolkit using its
full path:

``` bash
~/.venvs/seestar-toolkit/bin/seestar-toolkit --version
```

For most users, activating the environment is simpler.

## Alternative: install the source distribution

The release also includes:

``` text
seestar_toolkit-1.1.0.tar.gz
```

The wheel is the recommended installation method. If you specifically want to
install the source distribution, use a fresh activated venv and run:

``` bash
python -m pip install "/path/to/downloads/seestar_toolkit-1.1.0.tar.gz"
```

`pip` builds the package in an isolated build environment and may need to
download build dependencies. After installation, perform the same `pip check`
and version checks shown above.

A development checkout, editable installation, `uv` and an installer shell
script are not required for normal v1.1.0 use.

# Your first archive

If archiving is the reason you installed Seestar Toolkit, this is the best place
to start.

For the first run, use a **small observing session that is already backed up**.
We are going to preview the proposed archive first, then copy the files. Your
source captures will remain in place.

## Choose the source and archive folders

You need two locations:

- **Source root** --- the Seestar work folder containing the captures you want
  the Toolkit to examine.
- **Archive root** --- a separate absolute path where you want the organised
  archive to be created.

Archive discovery is deliberately shallow. The Toolkit examines files in the
selected source root and files in its immediate child directories; it does not
recursively search through an entire disk or folder tree.

A typical source might look like this:

``` text
work root/                         <- select this as SOURCE_ROOT
  Example Target/
    Stacked_1_Example Target.fit
  Example Target_sub/
    Light_1_Example Target.fit
```

A real-world Seestar work folder may look more like this:

``` text
My Works/                         <- select this as SOURCE_ROOT
  IC 434/
    Stacked_195_IC 434_10.0s_LP_20260103-225603.fit
  IC 434_sub/
    Light_IC 434_10.0s_LP_20260103-220259_thn.jpg
    Light_IC 434_10.0s_LP_20260103-220259.fit
    Light_IC 434_10.0s_LP_20260103-220259.jpg
```

JPEG and thumbnail files alongside the FITS captures are normal. The archive
workflow leaves JPEGs untouched.

Select `work root` itself. If you select a folder above it, the FITS files may
be too deep for the Toolkit to discover.

Keep the archive root outside the source tree.

## Preview the archive

For this first example we'll provide an observing-location label explicitly.
Replace `Home` with the label you want to appear in your archive, and replace
both example paths with your actual paths.

Run:

``` bash
seestar-toolkit archive --dry-run --source-action copy \
--collision-policy skip-identical --location "Home" \
--non-interactive "/path/to/work root" "/absolute/path/to/archive"
```

There is a lot in that command, but the important parts for now are:

- `--dry-run` --- preview only; don't write the archive outputs.
- `--source-action copy` --- when we later perform the operation, retain the
  source FITS files.
- `--location "Home"` --- use this label as the observing location.
- the final two paths are the source and archive roots.

The collision option will make more sense once we discuss existing archives. For
this first backed-up example, keep it exactly as shown.

Normal dry-run output starts with a concise summary, then gives one clearly
separated planned-observation block for each observation. Each block shows the
effective hierarchy, resolved destination, retained telescope value, planned
light/stack FITS counts, and any warnings. Normal dry-run intentionally omits
per-file mappings to keep the preview readable. To include planned
source-to-destination mappings, put global `--verbose` before `archive`:

``` bash
seestar-toolkit --verbose archive --dry-run SOURCE_ROOT ARCHIVE_ROOT
```

## Inspect the proposed archive

Don't rush straight to the next command.

Look at what the dry run reports and ask:

**Has it found the captures I expected?**

**Is the target correct?**

**Is the observing location correct?**

**Does the observing night look right?**

**Have the captures been grouped into sensible observations?**

**Are the proposed destinations inside the archive root I intended?**

**Does the operation say `copy`, not `move`?**

If something looks wrong, stop here. A dry run is doing its job: it lets you
investigate before archive outputs are written.

A successful-looking dry run is still a preview, not a guarantee that a later
filesystem operation will succeed. Storage availability and permissions can
still change.

## Copy the captures

When you are satisfied with the preview, use the same command and remove only
**`--dry-run`**:

``` bash
seestar-toolkit archive --source-action copy \
--collision-policy skip-identical --location "Home" \
--non-interactive "/path/to/work root" "/absolute/path/to/archive"
```

The Toolkit can now create the planned archive directories, copy eligible
original FITS files, create the Seestar stack TIFF companion where appropriate
and maintain the applicable archive index.

Because we explicitly selected `copy`, the source FITS files remain in their
original location.

JPEGs are left untouched by the archive workflow.

## Verify the result

When the command finishes, inspect both sides.

Check that:

1.  your original source captures are still present;
2.  the expected target/location/night directories exist beneath the archive
    root;
3.  the expected observation directories and files are present;
4.  any expected Seestar stack TIFF companion and archive index are where you
    expect them;
5.  the command did not report unresolved observations, collisions or other
    failures.

Do not delete the original source files simply because the archive command
completed.

For now, keep both your backup and your source captures. Use the archive for a
while and make sure its organisation suits you.

## What you've just done

Without manually sorting the individual capture files, you've asked Seestar
Toolkit to:

**discover → interpret → group → plan → copy → organise**

The default result is arranged as:

``` text
target/
└── location/
    └── observing-night/
        └── observation_01/
```

The Toolkit may also create `observation_02`, `observation_03` and so on when
the captures represent separate observations.

In the next part of the guide we'll look inside that structure properly: how the
Toolkit decides what belongs together, how the observing-night date is
determined, where lights and stacked products go, what the archive index
contains, and how the hierarchy can be customised.

## Don't use move yet

The Toolkit also supports:

``` text
--source-action move
```

but there is no need to use it while learning the archive workflow.

Move is intentionally a later topic because files may already have been moved
from the source before all the archive processing has finished. If a later step,
such as creating a TIFF or updating the index fails, the Toolkit does not
automatically undo the work that has already completed.

This is why you should always have a backup, perform a dry run first, and
carefully verify the archive after using move.

Once you understand the archive, its collision behaviour and repeated-run
behaviour, the guide will show how to preview and perform a move deliberately
and safely.

For now:

**Back up → Dry-run → Copy → Verify.**

# Understanding your archive

Once you have created and checked your first archive, the directory structure
becomes much more useful if you understand why the Toolkit has arranged it that
way.

The Toolkit is not simply copying one Seestar folder into another. It examines
supported files and metadata, works out which captures belong together, and
reconstructs them as **observations**. Those observations then sit inside the
target, location and observing-night structure you saw earlier.

## What is an observation?

An observation is a related group of captures that the Toolkit has enough
evidence to treat as belonging together. In a straightforward session this might
mean a collection of individual light frames plus the Seestar stacked result for
the same target.

The grouping is based on capture information rather than just filenames or the
folder in which a file happens to be stored. This matters because a directory
can contain files from more than one observation, and files with superficially
similar names are not automatically safe to combine.

When the evidence supports more than one observation for the same target,
location and observing night, the Toolkit keeps them separate:

``` text
20260910/
├── observation_01/
└── observation_02/
```

Existing observations already present in an archive can influence the next
observation number, so do not assume a new run will always create
`observation_01`.

## How is the observing night chosen?

Astronomy does not fit neatly around midnight. A session that begins late on one
calendar day and continues into the early hours of the next is normally still
thought of as one observing night.

Seestar Toolkit v1.1.0 handles this with a fixed **12-hour rollover rule**. It
takes the selected capture timestamp for the observation, adds 12 hours, and
uses the resulting calendar date as the observing-night directory in `YYYYMMDD`
form.

For example:

``` text
Capture time                  Archive observing night
2000-01-01 22:00     ->       20000102
2000-01-02 02:00     ->       20000102
```

Both captures therefore fall under the same night directory. This is a fixed
v1.1.0 rule, not a sunset calculation or a time-zone preference.

The capture timestamp comes from the image metadata used by the Toolkit; the
modification date of the surrounding folder does not decide the observing night.

## What goes inside an observation?

Depending on the captures available, an observation can contain directories such
as:

``` text
observation_01/
├── fits_images/
│   └── lights/
└── seestar_stacked/
```

### `fits_images/lights/`

This contains the preserved original FITS light frames belonging to the
observation.

### `seestar_stacked/`

This contains an original Seestar stacked FITS product when one is available.
The Toolkit preserves that stack and creates its required TIFF companion in the
same directory. It does **not** recreate a new astronomical stack from the
individual light frames.

Normal archive operations preserve individual light FITS files but do not create
individual-light TIFF derivatives. Stack-TIFF behaviour remains independent.

Not every observation will necessarily contain every directory. The contents
depend on what was present in the source material and what could be safely
reconstructed.

### Optional individual-light TIFFs

Use `--convert-lights` only when you want the archive operation to create or
verify TIFF derivatives for eligible individual lights:

``` bash
seestar-toolkit archive --convert-lights SOURCE_ROOT ARCHIVE_ROOT
```

The archived FITS remains authoritative at `fits_images/lights/`. Successful
individual-light derivatives are placed at `tiff_images/lights/`; that directory
is created only when at least one TIFF is successfully finalised. This option is
for the current invocation only—it is not a saved configuration preference.

The archive generates each candidate from its archived FITS, not from the source
work folder. If a TIFF with the primary name already exists, the Toolkit compares
the generated candidate with it instead of trusting its filename. An identical
TIFF is retained. For a different TIFF, interactive use offers **Keep both**,
**Replace existing** or **Skip**; when a `.tiff.duplicate` already exists, the
choices are **Replace duplicate** or **Skip**. Skip is the safe default. The
Toolkit never makes a numbered duplicate chain. `--non-interactive` safely skips
these differing-TIFF collisions.

When the current archive operation encounters identical FITS already archived by
that operation, it presents one aggregate prompt, defaulting to Yes. Declining
leaves those existing FITS and TIFFs unchanged. With `--non-interactive`, the
applicable current-operation set is processed automatically. This is not a
recursive archive-maintenance or verification command.

For a preview of this work without any conversion or comparison, use:

``` bash
seestar-toolkit archive --dry-run --convert-lights SOURCE_ROOT ARCHIVE_ROOT
```

Dry-run reports intended derivative work but creates or changes nothing: it does
not generate a candidate, compare TIFF bytes or prompt. In a real run, archived
FITS is established before derivative conversion. A derivative failure preserves
that FITS, leaves existing TIFFs safe, continues with other eligible lights and
causes a non-zero result; verified existing TIFFs and safe skips do not by
themselves fail the command.

### What about the JPEGs?

A normal Seestar work folder can contain JPEGs and thumbnails alongside the FITS
files. The archive workflow leaves those JPEG files untouched in the source
location; it does not copy or move them into the reconstructed archive.

## Archive indexes

In this development edition, all index consumers place `INDEX.md` directly
inside each first hierarchy component. With `{target}/{location}/{session_end_date}`,
that is each target directory. With `{location}/{target}`, it is each location
directory, even though target is the second component. Indexes are derived
information; they do not establish observation identity.

For example:

``` text
M 31/
├── INDEX.md
└── Home/
    └── 20260910/
        └── observation_01/
```

The index is part of the archive, but it is not a substitute for the FITS files
or a backup. Because it can contain information derived from your
captures---including location and capture information---you should review it
before sharing it publicly.

Older root-level or deeper indexes can be regenerated and safely cleaned up with
`index rebuild`. A target-free hierarchy does not cause the Toolkit to invent a
target directory. Historical targets may be recovered from FITS metadata or an
exact observation-path match in an existing index. This is best effort: missing,
ambiguous or unreadable evidence can leave observations in an **Observations not
indexed** section. A failed rebuild can lose historical information that was
available only in a replaced index, so keep backups of useful older indexes.

See [standalone index rebuilding](INDEX_REBUILDING.md) for the detailed workflow,
and [destination and source index maintenance](#rebuild-destination-and-source-indexes)
for reorganisation.

## When the Toolkit is not sure

One of the most important archive behaviours is what happens when the Toolkit
**cannot** confidently reconstruct an observation.

It does not simply force every readable FITS file into whichever directory looks
most plausible. Ambiguous, unresolved or otherwise incompatible material can be
reported as a problem instead of being placed automatically.

That can make an archive operation appear more cautious than a manual
file-copying script, but the caution is intentional: with original astronomical
data, a reported uncertainty is preferable to silently putting captures in the
wrong observation.

When a dry run reports a problem, inspect the affected files and the source
structure before proceeding. Do not treat a nonzero result as an instruction to
bypass the check.

# Customising your archive

The default archive hierarchy is designed to be useful without any
configuration:

``` text
{target}/{location}/{session_end_date}
```

In the guide we normally describe `session_end_date` as the **observing night**
because that is what the directory represents to the user.

The default therefore reads naturally as:

**Target → Location → Observing night**

For example: **M 42/Home/20260915**

You do not have to use that order.

## Choose hierarchy components and order

Choose one or more unique components from `{target}`, `{location}`,
`{session_end_date}` and `{telescope}`. They may appear in any order. For
example:

``` text
{telescope}/{target}/{session_end_date}
```

would give you:

**S50_A1B2C3D4/M 42/20260915**

This can be useful when captures from more than one telescope share an archive.

Each selected token must be a complete path component and may appear only once.
Empty hierarchies, repeated or unsupported tokens, literal components,
combined/formatted tokens, absolute paths, traversal and backslash-separated
forms are rejected. The published v1.1.0 release does not contain this ENH-007
grammar.

For a one-off operation, supply the hierarchy explicitly:

``` bash
seestar-toolkit archive --dry-run --source-action copy \
--hierarchy "{telescope}/{target}/{session_end_date}" \
--location "Home" --non-interactive \
"/path/to/work root" "/absolute/path/to/archive"
```

As always, preview a changed hierarchy with `--dry-run` before writing archive
outputs.

Recognised device-specific values are canonicalised as `S50_<eight-hex-id>` or
`S50_Pro_<eight-hex-id>`, with the hexadecimal identifier uppercased. Missing,
generic and unrecognised values use
`unidentified` when `{telescope}` is selected. Identity is resolved across all
lights and the stack in an observation: one recognised identity is adopted even
when other files are generic or missing it. Conflicting recognised identities
are an integrity error. The diagnostic identifies the affected observation and
lists all conflicting recognised values. That observation is skipped, unrelated
safe observations may continue, and the archive command exits with status `1`.
Dry-run reports the same outcome without mutation.

Observation numbering and reconciliation occur inside the fully resolved
hierarchy directory. Telescope-scoped directories therefore number
independently, while filename collisions remain conservatively reported and do
not silently overwrite or associate unrelated captures. Copy, move,
`--convert-lights`, stack TIFF creation and archive-aware standalone conversion
remain compatible; archive recognition is structural at `observation_NN`, so
arbitrary hierarchy depth and ordering do not change inferred TIFF placement.

Changing a saved hierarchy affects later planning only. The Toolkit does not
rewrite saved configuration, migrate or reorganise an existing archive, or
rewrite source files solely because of ENH-007. To explicitly copy or move
existing observations into another archive hierarchy, use
[reorganise](#reorganising-existing-archives).

Identity recognition is limited to the approved complete S50 and S50 Pro device
forms. It does not infer a telescope from model text, focal length, gain, focus,
image dimensions or other capture properties, and it does not qualify S30/S30
Pro. This development behaviour also does not change the published v1.1.0
support boundary described earlier in this guide.

## Locations

Location is one of the supported archive hierarchy components. You do not
necessarily need to specify it every time you create an archive.

If supported Seestar captures contain usable location coordinates, the Toolkit
can compare them locally with locations saved in its configuration file. If a
capture falls within a saved location's matching radius, the Toolkit can use
that site's name automatically. If older saved areas overlap, the nearest
containing site is selected. No external geocoder is used.

**This is another important reason to start every new archive operation with
`--dry-run`.**

Look at the proposed destination paths in the dry-run output. If the location
has been resolved as expected, you should see its name in the proposed archive
structure:

``` text
M 42/Home/20260915/...
```

If you instead see:

``` text
M 42/unknown/20260915/...
```

The Toolkit has not resolved the capture to one of your saved locations. Because
this is a dry run, nothing has yet been copied or moved, so you can correct the
location before proceeding.

If you already know the label you want to use, you can bypass automatic matching
by specifying it explicitly:

``` text
--location "Home"
```

An explicit `--location` takes precedence over saved matching. Run the
`--dry-run` again and check the proposed archive paths before performing the
actual copy.

## Optional configuration

You do **not** need a configuration file to use Seestar Toolkit.

Without one, archive operations use the built-in defaults, including copy,
`skip-identical`, and the default target/location/observing-night hierarchy.

Persistent archive preferences and saved observing sites use a configuration file at:

``` text
~/.config/seestar-toolkit/config.toml
```

This default location is fixed. The Toolkit does not use `XDG_CONFIG_HOME`
to select another directory. Use `--config PATH` to select an existing
alternative file for an individual command.

The published v1.1.0 release only reads configuration you create manually.
**ENH-001 adds `config show`, `config set` and `config unset`** so you can inspect
and manage saved entries explicitly. See [Managing configuration](#managing-configuration).
Archive-location prompt answers still apply only to the current run.

A simple configuration might look like this:

``` toml
[archive]
hierarchy = "{target}/{location}/{session_end_date}"
source_action = "copy"
collision_policy = "skip-identical"

[[locations]]
name = "Home"
latitude = 51.0000
longitude = -1.0000
radius_m = 100.0
```

The double brackets in `[[locations]]` are intentional. They allow repeated
saved observing-site entries in the configuration file. Each needs a name, latitude, longitude
and radius. You can maintain the file manually, or use ENH-001's location
commands to add and check entries for you.

The coordinates above are illustrative only. Replace them with your own
observing-site values if you choose to use location matching, and remember that
a configuration containing real coordinates is personal data that should be
reviewed before sharing.

If you do not want saved coordinate matching, omit the `[[locations]]`
entries or remove them individually with `config unset --location NAME`.

## Using a different configuration file

You can tell an archive operation to read a particular configuration file:

``` bash
seestar-toolkit archive --dry-run --source-action copy \
--config "/path/to/config.toml" --non-interactive \
"/path/to/work root" "/absolute/path/to/archive"
```

An explicit `--config` path must refer to an existing valid file. If it is
missing or malformed, the archive operation reports an error rather than
silently falling back to another configuration.

## Which setting wins?

When the same setting is supplied in more than one place, the practical rule is:

**Command line → Configuration file → Built-in default**

So, for example, an explicit `--source-action copy` on the command line
overrides a different source action in the configuration file. An explicit
`--location` likewise overrides saved location matching.

This is one reason the beginner examples deliberately spell out `copy` and the
location rather than relying on hidden defaults: the command itself tells you
what the important behaviour will be.

## Automatic and interactive location handling

If you omit `--location`, saved-location matching can use capture coordinates as
described above. In an interactive Terminal session, the Toolkit can ask you to
confirm a saved match or enter a location label manually. A blank manual
response means `unknown`. Neither confirmation nor a manually entered label
adds or updates saved configuration; use the `config` commands when you want
to save a site.

For scripted or unattended use, `--non-interactive` prevents prompting. If no
saved location matches, or the capture has no usable coordinates, the location
can therefore appear as `unknown` in the proposed archive path.

Treat that `unknown` as useful information rather than something to ignore.
Check it during `--dry-run`, resolve the location if necessary, and run the
dry-run again before copying or moving files.

## Customise carefully, then keep it consistent

The hierarchy and location features are intended to let the archive reflect the
way **you** think about your observing collection. They are most useful when you
choose a structure and naming convention that you will recognise months or years
later.

Before adopting a new hierarchy for important captures, test it with a small
backed-up session and `--dry-run`. Once an archive contains many observations,
changing your filing convention manually can become a substantial task.

The next chapter deals with the situations that deserve even more care:
**existing destinations, repeated archive runs, collisions and moving original
files.**

# Managing configuration

**Development — ENH-001 (unreleased).** The commands in this chapter require an
installation containing ENH-001. They are not available in the published
v1.1.0 wheel. Check `seestar-toolkit config --help` in the environment you intend
to use.

Saved configuration settings make archive preferences and observing sites
persistent between runs. You can inspect, save and remove them explicitly.
An archive command's options still apply to that run only; answers to
archive-location prompts are not automatically saved.

The examples below are optional; configuration is not required to use the
Toolkit. Choose the examples that suit your needs rather than running them all
in sequence. Replace quoted paths and site names with your own. Manual
coordinates are illustrative only.

## Inspect your settings

Start with:

```bash
seestar-toolkit config show
```

The command displays the configuration file name and one value for each
configurable archive setting. Each value is labelled **saved** or **default**.
A saved value overrides the default in this view, even when both values happen
to be equal. Saved locations are included.

These settings apply when you run an archive command without overriding them
on the command line. For example, `archive --source-action copy` uses copy for
that run even if you have saved move as your preference. It does not change the
saved value displayed by `config show`.

| Command | What it shows |
|---|---|
| `config show` | Effective archive preferences, their saved/default labels, and saved locations. |
| `config show --saved` | Saved values in the configuration file, including locations, comments and unfamiliar entries. No missing defaults are added. |
| `config show --defaults` | Built-in values used when a setting is supplied neither on the command line nor in the configuration file. This command shows those defaults without reading the saved file. There are no default observing sites. |

Prefix each command with `seestar-toolkit`.

If the default file does not exist, inspection shows the defaults and creates
nothing. If saved values are invalid, inspection identifies the problem and
returns an error status. See [hierarchy repair](#a-saved-hierarchy-contains-an-unmatched-brace)
for an example of correcting an invalid saved value.

Choose only one of the saved-values, built-in-defaults, or FITS-extraction
inspection modes at a time. The built-in-defaults mode cannot be combined with
an explicit configuration path because those defaults are independent of a
saved file.

## Save or remove an archive preference

These are the archive preferences currently managed by the Toolkit:

| Setting | Accepted values | Built-in default |
|---|---|---|
| `archive.hierarchy` | One or more unique path components chosen from `{target}`, `{location}`, `{session_end_date}` and `{telescope}`, in any order | `{target}/{location}/{session_end_date}` |
| `archive.source_action` | `copy` or `move` | `copy` |
| `archive.collision_policy` | `skip-identical`, `error` or `overwrite` | `skip-identical` |

**Setting:** `archive.observation_date_policy`

- **Accepted values:** `start` to identify the observing night by its starting date,
  or `end` to identify it by its ending date
- **Built-in default:** `end`

For example, save copy as your preferred source action:

```bash
seestar-toolkit config set archive.source_action copy
```

Or save a different hierarchy order:

```bash
seestar-toolkit config set archive.hierarchy '{location}/{session_end_date}/{target}'
```

`set` validates the proposed configuration and reports the change after saving.
Replacing an archive preference does not ask another confirmation question.
The first successful save can create the absent default file and its directory.
Saving a preference does not itself run an archive operation.

To remove a saved preference:

```bash
seestar-toolkit config unset archive.source_action
```

Later runs use its built-in default unless overridden on the command line.
Removing an absent preference changes nothing. Setting an equivalent saved
value also avoids rewriting the file; setting an absent preference explicitly
to its default does save an entry labelled **saved**.

Saved policy values and `config set` accept different letter cases, but not
extra spaces around the value. Newly written policy values use lowercase.

Source and destination paths, `--dry-run`, prompting flags, an explicit archive
location and `--config` are choices for an individual command, not saved
preferences. There is no `--save-config` or reset-all command.

## Inspect a capture's GPS and saved matches

Use one FITS capture from the observing site:

```bash
seestar-toolkit config show --extract "/path/to/capture.fit"
```

This reads the capture's observing-site coordinates and compares them with
saved locations. It **does not save anything**.

The display includes:

- the FITS file and configuration file being checked;
- the extracted latitude and longitude;
- every matching saved site's name, coordinates and radius;
- the distance from the capture coordinates to each matching site's centre.

It distinguishes no saved locations, no match, one match or multiple matches.
When several saved areas match the GPS coordinates, matches are listed nearest
first. Archive operations still select the nearest match.

If two sites are equally close, the site whose name comes first alphabetically
is selected, ignoring capitalisation. For example, `Garden` comes before `Home`.
If the names differ only in capitalisation, their original spellings determine
a consistent order; for example, `Home` comes before `home`.

GPS is read from the observing-site `SITELAT` and `SITELONG` fields in FITS
headers. These are latitude and longitude in degrees. The target's celestial
`RA` and `DEC` coordinates are never used as a substitute.

The extractor checks all headers, including repeated site fields. Identical
numeric coordinates are acceptable. Conflicting values, incomplete pairs or
invalid coordinates produce an error rather than a guessed location. Headers
with no site fields are ignored. Extraction reads headers without loading the
image data and does not need an image that can be converted to TIFF.

There is no online lookup or coordinate-format conversion. If extraction
fails, choose a capture with consistent site coordinates or enter your site's
coordinates manually.

## Create a saved location

To save the site coordinates from a FITS file as `Home`:

```bash
seestar-toolkit config set --location "Home" --extract "/path/to/capture.fit"
```

A **new** location defaults to a matching radius of **100 metres**. You can
choose a different radius with `--radius-m`:

```bash
seestar-toolkit config set --location "Home" \
  --extract "/path/to/capture.fit" --radius-m 150
```

The radius defines the circle within which capture coordinates match the saved
site. It is not a distance from the target in the sky.

You can instead enter both coordinates manually:

```bash
seestar-toolkit config set --location "Example Site" \
  --latitude 10.0 --longitude 20.0 --radius-m 100
```

Replace those illustrative numbers with your site's latitude and longitude.
New locations need both coordinates. Do not combine `--extract` with manual
latitude or longitude in one command.

A `config set` operation validates the proposed name, coordinates and radius,
and checks for conflicts with existing saved locations before saving. Creating
a new entry needs no additional confirmation. If the name already identifies
an entry, the [update rules](#update-a-saved-location) apply instead.

## Update a saved location

Change only the fields you supply. For example:

```bash
seestar-toolkit config set --location "Home" --radius-m 250
```

This retains its coordinates. You may change latitude or longitude separately
for an existing site; the other coordinate and radius remain saved.

To replace both coordinates from a new FITS file:

```bash
seestar-toolkit config set --location "Home" --extract "/path/to/new-capture.fit"
```

Its existing radius is retained unless you also supply `--radius-m`. The
100 m creation default is not reapplied to an update.

Before a changed existing entry is saved, the Toolkit shows the old and
proposed settings and asks:

```text
Update config / Skip [Skip]:
```

Enter `Update config` to save, or `Skip` to leave the file untouched. `update`
or `u`, and `s` for skip, are also accepted without regard to case. Pressing
the Enter key without an answer skips the change.

For an unattended update, authorise the replacement explicitly:

```bash
seestar-toolkit config set --location "Home" --radius-m 250 --update
```

`--update` requires an existing location and suppresses the question. It never
bypasses validation. Without an interactive terminal, a changed existing entry
cannot be replaced unless `--update` is supplied.

A valid unchanged edit needs no prompt and does not rewrite the file. Validation
still happens first: resubmitting an unchanged older entry can fail if it does
not meet the new edit rules.

## Rename or remove a saved location

Rename a uniquely identified site:

```bash
seestar-toolkit config set --location "Home" --rename "Garden"
```

Coordinates and radius are retained. A change in capitalisation alone, such as
`home` to `Home`, is allowed. A name used by another site is rejected.

Rename can be combined with coordinate or radius changes:

```bash
seestar-toolkit config set --location "Home" \
  --rename "Garden" --radius-m 150
```

The complete edit is checked and saved together, with one confirmation question.
`--update` can authorise an unattended rename or combined edit.

**Renaming changes the saved configuration only. Existing archive directories
and indexes keep their current names.**

To remove the complete saved entry:

```bash
seestar-toolkit config unset --location "Home"
```

Removal needs no additional confirmation. If the name is absent, the Toolkit
reports that and changes nothing, provided the configuration otherwise passes
the required validation. Removing a location does not create a default site or
delete archived captures.

## Location names and matching areas

Location names are matched without regard to case. Outer spaces are ignored
for lookup and removed from newly saved or explicitly renamed names. Internal
spaces and your chosen capitalisation are retained. An ordinary coordinate or
radius edit preserves an existing name's spelling.

New or edited entries must have:

- a nonblank name, not a standalone `.` or `..`;
- latitude from −90 to +90 degrees;
- longitude from −180 to +180 degrees;
- a finite radius greater than zero metres; decimal values are allowed;
- a name and matching area that do not conflict with another saved entry.

Different names must also remain distinct after the Toolkit cleans them for
archive directory use. For example, `A/B` and `a-b` conflict after unsafe
characters are replaced and case is ignored.

**Saved matching circles must not touch or overlap.** If `Home` has a 100 m
radius and another site has a 50 m radius, their centres must be more than
150 m apart. A rejected change names the conflicting sites and explains the
distance/radius problem. There is no option to force an overlapping save.

These checks apply to the complete proposed location, including rename-only
edits. Fix an existing zero radius or overlap as part of the edit if necessary.

## Manually edited configuration files and targeted repair

Older manually written configuration files may contain values that do not meet
the rules applied during `config set` operations, such as zero-radius sites,
duplicate names or overlapping areas. If they satisfy the original required-field,
type and range rules, archive operations continue to use them with their existing
matching behaviour. Configuration inspection warns about the conflicts.

Unrelated older conflicts do not block a valid preference change or removal.
You can repair sites one at a time, but any site you add or edit must pass the
new rules. If several old entries have the same trimmed, case-insensitive name,
the Toolkit cannot identify one safely: edit the configuration file manually to distinguish
them first.

Readable invalid values can be inspected with `config show --saved`
and corrected with `set` or `unset`. Another invalid required value may still
prevent saving; the proposed document must satisfy its required schema and
hierarchy rules, apart from the allowed untouched legacy-location conflicts.
An invalid configuration file format requires manual correction.

An omitted radius in an existing configuration-file entry remains an error. The new-location
100 m default does not fill missing values in a hand-written file.

A saved hierarchy with unmatched braces is rejected with a validation message.
You can replace it with a valid hierarchy or remove the saved entry to use the
built-in default. See [troubleshooting](#a-saved-hierarchy-contains-an-unmatched-brace).

## Observing-night date policy

`archive.observation_date_policy` controls the date used in the existing
`{session_end_date}` hierarchy token. Its built-in value is `end`, preserving
the established `capture time + 12 hours` rule. Set it to `start` to use
`capture time - 12 hours` instead:

```bash
seestar-toolkit config set archive.observation_date_policy start
```

The fixed boundary is noon: captures from noon through the following morning
before noon share one observing night. `start` names it for the first calendar
date; `end` names it for the second. Values are case-insensitive when saved and
are stored in lowercase. Remove a saved value to restore `end`:

```bash
seestar-toolkit config unset archive.observation_date_policy
```

There is no per-run archive override. Changing this preference affects later
plans only; it does not scan, rename, move, or reorganise existing archives.

## Configuration file safety

`--config PATH` selects one existing file instead of the default; the two are
not merged. Place it after the `show`, `set` or `unset` verb:

```bash
seestar-toolkit config show --config "/path/to/existing/config.toml"
seestar-toolkit config set archive.source_action copy \
  --config "/path/to/existing/config.toml"
```

An explicitly selected file must already exist, including for `set`. A missing
or unreadable file is an error, not permission to create a replacement or use
defaults silently. `show --defaults` remains available without reading a
damaged saved file.

When the configuration file is edited:

- Unrelated settings, unfamiliar sections and comments are preserved.
- Formatting around an edited value may change.
- Removing an entry removes its fields and attached inline comments.
- Standalone notes are retained but may move.

If the configuration is a symbolic link—a shortcut to another file—the Toolkit
shows the actual destination and updates that target while retaining the link.
A broken link or link loop produces an error. Existing file permissions are
retained; new default files are readable/writable only by their owner.

The updated file is prepared separately and then replaces the original in one
operation. A detected change since reading stops the save and asks you to retry.
This protects against accidental edits during a prompt; it is not a multi-user
locking system. The Toolkit reports success only after saving completes.

Configuration-save protection is separate from archive execution: an archive
copy or move still does not have whole-operation rollback.

# Existing archives, collisions and moving original files

Once you have used the archive in copy mode and are comfortable with its
structure, the next questions are usually what happens when you run it again,
what happens when a file already exists, and whether you should eventually let
the Toolkit move the originals.

These are related questions because they all affect existing data. The safest
habit remains the same:

**Back up → Dry-run → Inspect → Copy or Move → Verify**

## Re-running an archive operation

You can run the archive command against material that overlaps an archive you
have already created. The Toolkit plans the operation against the archive as it
exists at that time rather than assuming every run starts with an empty
destination.

That means a repeated run may encounter files or observation directories that
already exist. Existing observations can also affect numbering: a later
operation may create `observation_02` rather than starting again at
`observation_01`.

Always inspect the dry-run output before repeating an operation. In particular,
check that the proposed target, location, observing night and observation
numbering still mean what you expect.

## What is a collision?

A collision occurs when the Toolkit wants to write a destination file but
something already exists at that path.

For archive operations, the collision policy controls what the Toolkit is
allowed to do. Version 1.1.0 provides three policies:

``` text
skip-identical
error
overwrite
```

### `skip-identical`

This is the recommended starting policy and the one used throughout the beginner
examples.

If the existing destination is identical to the source that would be written
there, the Toolkit can leave the existing file in place and continue. If it is
not identical, the operation reports the collision rather than silently
replacing different data.

This makes `skip-identical` particularly useful when re-running a previously
successful copy operation.

### `error`

With `error`, an existing destination is treated as a collision error rather
than something the Toolkit should resolve automatically.

Use this when you want an existing destination to stop the affected operation
and make the conflict explicit.

### `overwrite`

`overwrite` permits an existing destination to be replaced.

That can be useful in a deliberately controlled workflow, but it deserves more
care than `skip-identical`. Preview the operation first and make sure you
understand exactly which destinations will be affected before allowing existing
archive files to be replaced.

## Preview collisions before doing anything

A dry run is not only for checking a new hierarchy or an automatically detected
location. It is also where you can discover that the destination already
contains material that will affect the operation.

For example:

``` bash
seestar-toolkit archive --dry-run --source-action copy \
--collision-policy skip-identical --location "Home" --non-interactive \
"/path/to/work root" "/absolute/path/to/archive"
```

Read the proposed actions rather than treating a successful command as
permission to continue automatically. If the output shows an unexpected
destination, observation number, unresolved item or collision, investigate it
while the operation is still only a preview.

## Moving instead of copying

After you have used the archive successfully for a while, you may decide that
keeping both the original work directory and the archive copy is unnecessary.

The Toolkit supports:

``` text
--source-action move
```

A move operation transfers eligible source files into the archive instead of
deliberately leaving those source FITS files in their original locations.

This is why `move` is not used in the first-archive tutorial. A mistake in a
copy operation still leaves the original captures where you started. A move
operation changes that safety equation.

Before using `move`, make sure the captures are independently backed up, run the
exact intended operation with `--dry-run`, inspect the proposed structure and
collision behaviour, and only then repeat the command without `--dry-run`.

For example:

``` bash
seestar-toolkit archive --source-action move \
--collision-policy skip-identical --location "Home" --non-interactive \
"/path/to/work root" "/absolute/path/to/archive"
```

Verify the completed archive before removing any remaining source material
yourself.

## A move is not an all-or-nothing transaction

It is important to understand one limitation before using `move`.

The archive workflow is not a whole-operation transaction with automatic
rollback. Source removal can occur before every later TIFF or index operation
has completed. If a later part of the operation fails, the Toolkit does not
promise to put every earlier filesystem change back exactly as it was.

That is why the Guide keeps returning to backups, dry runs and verification.

If an archive operation reports a failure, inspect both the source and archive
before running another command. Do not assume either that nothing happened or
that everything completed.

## Cross-storage operations

Your source and archive do not have to be on the same storage device. The
Toolkit has been validated with local storage, removable/external storage and
mounted network/NAS storage, including operations between different storage
locations.

A mounted network filesystem naturally generates network traffic to that
storage. That is different from the Toolkit sending your captures or metadata to
an online service.

Storage can disappear, become read-only or suffer an I/O error independently of
the Toolkit. This is another reason a successful dry run cannot guarantee that a
later filesystem operation will complete.

# Reorganising existing archives

Use `reorganise` to copy or move observations from an existing Toolkit archive
to a separate archive, optionally changing the hierarchy. It transfers complete
observations, including your processing folders and finished images. It does not
reimport captures, reconstruct observation boundaries, convert images, stretch
data or alter FITS headers.

Keep a backup and inspect a dry run before executing a move. Source and
destination archive roots must be different and must not contain one another.
In-place reorganisation within one root is not supported. Each root must have
one consistent, recognisable hierarchy; ambiguous or mixed structures are
reported rather than guessed. Unrelated files outside recognised observations
are not general-purpose input to this command.

## Select and preview existing observations

Select a whole source archive, a hierarchy subdirectory, or one observation:

``` bash
seestar-toolkit reorganise "/Volumes/Archive A" "/Volumes/Archive B" --dry-run

seestar-toolkit reorganise "/Volumes/Archive A/M 42" "/Volumes/Archive B" \
  --hierarchy '{location}/{session_end_date}/{target}' --dry-run

seestar-toolkit reorganise \
  "/Volumes/Archive A/M 42/Home/20260104/observation_01" \
  "/Volumes/Archive B" --hierarchy '{target}/{location}/{session_end_date}' --dry-run
```

The source archive root must be unambiguously identifiable from the selection.
An incorrectly selected parent containing nested archives, a selection inside
an observation, or missing required metadata can be rejected. Follow the
path-specific diagnostic rather than rearranging files to force recognition.

The destination hierarchy can contain one to four distinct components selected
from `{target}`, `{location}`, `{session_end_date}` and `{telescope}`, in any
order: 64 supported arrangements. Existing hierarchy values are retained where
available. Components required by the destination hierarchy but absent from the
source hierarchy are resolved using established metadata and configuration rules.
Missing required values are failures. Changing saved configuration alone does not
move existing observations or rewrite capture times.

The preview shows the source scope, destination, copy/move action, proposed
placements, transfers, identical content, genuine conflicts, renumberings and
blocked work. `--dry-run` performs planning only: no transfers, recovery records,
capability probes or index rebuilding. Use global `--verbose` **before**
`reorganise` for per-item details, including individual identical filenames.

## Copy, move and resolve conflicts

``` bash
seestar-toolkit reorganise "/Volumes/Archive A" "/Volumes/Archive B" \
  --source-action copy --hierarchy '{location}/{target}'
```

Normal interactive execution displays the preview and asks for confirmation.
Declining leaves both archives unchanged and creates no recovery record.
Observation boundaries are preserved. Incoming and existing observations within
each destination hierarchy group are ordered chronologically using established
capture-time evidence; existing observations may be safely renumbered. Inspect
these proposed renumberings before confirming.

Copy retains the source and, after a successful observation, renames its folder
to `observation_NN_copied`. Move removes source content only after required
destination verification and preservation checks, except explicitly ignored
conflicts as described below. Fully successful moves remove the source
observation. Neither operation provides whole-operation rollback: completed
observations remain completed if later work fails.

The complete observation contents are included: raw lights, Seestar stacks,
TIFFs, `siril_processed`, `finals`, empty directories and other user-created
content. Source-only items transfer and destination-only items remain. Regular
files are compared by SHA-256. Verified identical files do not prompt: copies
retain the source, while moves may remove it after verification.

Observation identity uses original light and Seestar stack FITS filenames and
SHA-256 contents. Partial matches or matching names with differing contents are
ambiguous and are not automatically merged. Processing files and observation
numbers do not establish identity.

For genuine conflicts, choose:

- **Keep both** — retain the destination and place the incoming item at the next
  available `_vNN` name, such as `final_v01.tif` or `siril_processed_v01`.
- **Overwrite** — explicitly replace the conflicting destination content.
- **Ignore** — retain the destination item without transferring the conflicting
  source item.
- **Keep both all**, **Overwrite all**, or **Ignore all** — apply that choice to
  remaining conflicts in this observation only. The choice resets for the next
  observation.
- **Cancel** — stop further execution and preserve completed work for recovery.

**During a move, Ignore and Ignore all authorise deletion of the ignored source
items even when their contents differ from the destination.** The prompt explains
this consequence before accepting a choice. During a copy, ignored source items
remain. Explicitly ignored conflicts count as successful resolutions, so a
successful copy with ignored items still receives `_copied`.

A `_copied` marker is not proof of transfer to another destination. Reorganisation
verifies destination evidence rather than trusting the marker. Marked observations
remain recognisable for standalone index rebuilding and archive-aware conversion.
No additional marker suffixes are used.

## Configuration and unattended execution

Hierarchy and source action use command-line values first, then the selected
TOML configuration, then built-in defaults: copy and
`{target}/{location}/{session_end_date}`. The default configuration is
`~/.config/seestar-toolkit/config.toml`; `--config FILE` selects an explicit
existing file. Saved location and observing-night preferences apply where
relevant to metadata resolution. An archive `collision_policy` preference does
not authorise overwriting or ignoring reorganisation conflicts.

``` bash
seestar-toolkit reorganise "/Volumes/Archive A" "/Volumes/Archive B" \
  --config "/path/to/archive preferences.toml" --source-action copy \
  --hierarchy '{target}/{location}/{session_end_date}/{telescope}' --yes
```

`--yes` selects unattended execution and bypasses only initial confirmation.
It does not authorise destructive conflict choices, reduced publication or
resuming cancelled work. Unresolved unattended conflicts fail the affected
observation; independent work continues where safe. Unattended invocations do
not wait for missing interactive authorisation. Review failures and recovery
instructions before retrying.

## Publication and metadata safeguards

Before observation changes, the Toolkit assesses publication requirements across
remaining executable work. It also retains per-group capability checks. If the
destination lacks supported staged exclusive publication, the available fallback
requires separate authorisation. The prompt lists affected locations and actual
limitations. Declining or lacking authorisation prevents observation changes
for that invocation and retains its recovery record.

The reduced-guarantee fallback exclusively creates the destination file and then
streams its contents. Incomplete bytes may therefore be visible at the final
name during copying or after interruption. SHA-256 verification, mandatory
metadata checks, path boundaries and protection against unauthorised overwriting
remain required. For moves, verified source removal is still conditional on
those checks. Explicit unattended authorisation uses:

``` bash
seestar-toolkit reorganise "/Volumes/Archive A" "/Volumes/Archive B" \
  --yes --allow-reduced-publication
```

Mandatory preservation includes contents, unchanged FITS headers, representable
regular-file modification times, and exact symbolic-link target text. Directory
modification times are preserved where practical; file and directory permissions
are preserved where supported and safe. Access and creation times, extended
attributes and access control lists have best-effort or platform/security limits.
Ownership retains destination defaults; filesystem change time is not preserved.
Best-effort failures are warnings, while mandatory preservation failures fail
the transfer and protect the source.

For an existing SHA-256-identical destination file, destination metadata wins.
Copies retain each side's metadata; moves can remove the verified identical
source without copying its original modification time. Metadata differences are
reported separately and do not create content-conflict prompts. Existing merged
directory metadata also takes precedence.

Symbolic links are recreated without following their targets; stored absolute
and relative target strings are preserved. A relative link can change meaning
after relocation, so review the warnings. Link targets are never rewritten or
removed. Unsupported special files and unreadable content fail safely.

## Recover an interrupted reorganisation

Recovery records are owner-only JSON files in
`~/.config/seestar-toolkit/recovery/`, outside both archive roots. The recovery
directory uses mode `0700` and records use `0600`. Records are created when
execution begins and retained for interrupted, failed, partial or cancelled work.
They are removed after fully successful reorganisation. There is no automatic
expiry or separate Toolkit record-deletion command.

A normal invocation checks for an incomplete operation matching its original
source scope, destination root, hierarchy and copy/move action. It displays the
recorded progress and offers resumption rather than silently starting again.
Explicit resumption recovers the original transfer settings without positional
source/destination arguments:

``` bash
seestar-toolkit reorganise --list-recovery
seestar-toolkit reorganise --resume OPERATION_ID
seestar-toolkit reorganise --resume OPERATION_ID --yes --rebuild-index
```

Replace `OPERATION_ID` with the 32-character identifier shown by listing.
Cancelled operations require a separate interactive authorisation; rerun without
`--yes` in an interactive terminal. Reduced publication also requires its own
authorisation, even during recovery. Accepting publication authorisation continues
the same record rather than creating a duplicate operation.

Recovery uses recorded original manifests, hashes and placements even when a
partial move has removed source FITS files or a copy has renamed the source.
Changed content, unproven temporary artifacts, ambiguous identities and invalid
or unreadable records may require intervention. Preserve the source, destination
and record, and follow the diagnostics; do not delete artifacts or edit recovery
records merely to make a retry proceed.

## Rebuild destination and source indexes

After fully successful interactive reorganisation, the Toolkit offers:

``` text
Would you like to rebuild the destination archive indexes? [y/N]
```

`--rebuild-index` explicitly authorises this action and suppresses that prompt.
Unattended execution skips rebuilding unless this option is present. The same
rules apply after successful resumption. Failed, incomplete or cancelled work
and dry runs never offer or perform rebuilding.

``` bash
seestar-toolkit reorganise "/Volumes/Archive A" "/Volumes/Archive B" \
  --source-action copy --hierarchy '{location}/{target}' \
  --config "/path/to/archive preferences.toml" --yes --rebuild-index

seestar-toolkit index rebuild "/Volumes/Archive B" \
  --hierarchy '{location}/{target}' --config "/path/to/archive preferences.toml"
```

The existing index rebuilder places `INDEX.md` at the first hierarchy level,
including when that level is location or telescope rather than target. It can
replace changed indexes and remove obsolete indexes in validated scopes. Review
reported observation failures and the historical-metadata limitation described
under [archive indexes](#archive-indexes).

If rebuilding is declined, skipped or unsuccessful, the output provides a
shell-quoted standalone command with the relevant hierarchy and explicit
configuration selection. **Index failure does not undo successful reorganisation,
change its successful exit status, or recreate its completed recovery record.**
The standalone `index rebuild` command itself returns `1` on operational failure.

Index rebuilding uses the configuration loaded for a new invocation. On resume,
new records retain the original configuration-file selection and rebuilding
reads its current values. Older records without that selection use the default
configuration. A now-unavailable explicit configuration can fail index rebuilding
independently of the successful transfer. Older records can also lack a source
hierarchy hint; supply a reviewed `--hierarchy` if their manual source rebuild
command reports ambiguity.

The source archive's indexes may also need maintenance after `_copied` renaming
or moves. The Toolkit displays a separate source command; it never automatically
rebuilds source indexes or asks an additional source-index question. For partial
work, complete recovery before manually rebuilding the destination indexes.

## Reorganisation reports and limitations

Reports distinguish proposed changes, current execution, previously completed
observations, recovered work, identical content, conflicts, versioned/overwritten
or ignored items, source removals and markers, and failed or cancelled work.
Directory content counts describe result entries; a transferred directory can
represent a complete subtree. Historical transfer evidence is not counted as a
new transfer. Additional filenames and index detail use global `--verbose`.

Exit status is `0` for fully successful reorganisation, valid dry runs and listing;
`1` for refusal, cancellation, incomplete execution or operational failure; and
`2` for invalid command syntax. A successful reorganisation remains `0` if optional
index rebuilding fails. A nonzero status does not imply rollback of completed work.

Do not modify either archive concurrently, including from another Toolkit process
or processing application. Capability assessments are snapshots and filesystems
can change afterwards. Reorganisation compatibility with external filesystems is
unverified; earlier archive-command storage validation does not establish support
for every reorganisation destination. The fallback's reduced publication risks,
metadata limitations and intervention requirements still apply. Recovery is not
guaranteed for every interruption, and universal crash consistency or power-loss
durability has not been established.

# Converting FITS images to TIFF

Archiving is useful even if you never convert an image. Conversion is a separate
tool for occasions when an RGB TIFF is more convenient for your processing
workflow.

The Toolkit can convert one supported FITS image at a time or batch-convert the
supported images in a directory.

It does not stretch the image for display. The output remains **linear**,
preserving the image for later processing rather than automatically changing
brightness, contrast or colour to make it look finished.

## Convert one image

The basic command is:

``` bash
seestar-toolkit convert INPUT_FITS [OUTPUT_TIFF]
```

For example:

``` bash
seestar-toolkit convert \
"/path/to/Light_M 42_10.0s_LP_20260915-220000.fit" \
"/path/to/output/M 42.tiff"
```

The input and output filenames are explicit, so you decide where the TIFF is
created and what it is called.

When the input is a `.fit` or `.fits` file directly inside the recognised
current archive lights directory, you may omit `OUTPUT_TIFF`. That directory is:

``` text
observation_NN/fits_images/lights/
```

``` bash
seestar-toolkit convert \
"/path/to/archive/M 42/Home/20260915/observation_01/fits_images/lights/Light_M42.fit"
```

The Toolkit preserves the input stem and infers
`observation_01/tiff_images/lights/Light_M42.tiff`. A stack, historical
`observation_NN/lights/` path, non-FIT/FITS input, unsafe symbolic-link path or
file outside a recognised observation cannot use inference; supply an explicit
output instead.

The original FITS file is not replaced by the conversion.

## What happens during conversion?

Supported raw Bayer captures are demosaiced into RGB during conversion.
Supported FITS images that already contain RGB data are handled directly as RGB
rather than being demosaiced again.

The resulting TIFF is intended as a faithful linear derivative of the supported
FITS input, not as an automatically processed final photograph.

For the normal Seestar integer-image path, the Toolkit produces 16-bit RGB TIFF
data. Some supported RGB FITS inputs from other validated processing paths,
including supported Siril float data, can result in floating-point TIFF output.
For that reason it would be misleading to describe every TIFF produced by the
Toolkit as universally 16-bit.

Your FITS file remains the authoritative original capture.

## Batch conversion

To convert the supported FITS images in a directory:

``` bash
seestar-toolkit convert-batch INPUT_DIR [OUTPUT_DIR]
```

For example:

``` bash
seestar-toolkit convert-batch \
"/path/to/fits" \
"/path/to/tiff"
```

Batch conversion is deliberately directory-oriented rather than a recursive
search of an entire storage tree. Give it the input directory containing the
FITS images you intend to process and a separate output directory for the TIFF
files.

For a recognised current archive, `INPUT_DIR` may be any of these three levels:

``` text
observation_NN/
observation_NN/fits_images/
observation_NN/fits_images/lights/
```

Each resolves to the canonical `fits_images/lights/` directory, even when an
explicit `OUTPUT_DIR` is supplied. If `OUTPUT_DIR` is omitted, the Toolkit
infers `observation_NN/tiff_images/lights/`:

``` bash
seestar-toolkit convert-batch \
"/path/to/archive/M 42/Home/20260915/observation_01"
```

The scan remains flat, case-insensitive for `.fit`/`.fits`, and filename
ordered. It does not traverse stacks, other observations or unrelated
directories. An ordinary directory still works with an explicit output; when
its output is omitted, the command reports that `OUTPUT_DIR` is required.
A recognised observation with no canonical lights directory is an error. An
existing but empty canonical lights directory is a failed empty batch and does
not create a TIFF destination.

## Batch operations can partially succeed

A batch contains a series of individual conversions. If one input cannot be
converted, do not assume that all earlier successful outputs have been removed
or that every later file necessarily failed in the same way.

Read the command output, inspect the TIFF directory and investigate the affected
input before deciding whether to repeat the batch.

## Conversion and archiving are related, but different

It is useful to keep the two jobs conceptually separate:

**Archive** reconstructs supported captures into observations and organises
them.

**Convert** creates an RGB TIFF derivative from a supported FITS image.

**Convert-batch** performs that conversion for a directory of supported inputs.

You do not need to convert your existing FITS collection before archiving it,
and you do not need to archive a FITS image before converting it.

The archive workflow creates the TIFF companion for a Seestar-created stacked
FITS where appropriate. It preserves individual lights without TIFF derivatives
unless the archive invocation explicitly includes `--convert-lights`.

## Where should I put converted TIFFs?

For recognised archived lights, standalone `convert` and `convert-batch` can
place inferred outputs in the current archive location:

``` text
observation_01/
├── fits_images/lights/
├── seestar_stacked/
└── tiff_images/lights/   <- inferred standalone light TIFFs
```

The inferred directory is lazy: it is created only when a valid conversion
needs it, not for inference failures, invalid or unsupported FITS, or empty
batches. A pre-existing destination directory is accepted, including one that
already contains TIFFs.

If you convert your FITS files **before** creating the archive, the archive
operation will organise the supported FITS captures but will not discover and
move your separately created TIFF files into the archive. If you want to keep
those TIFFs with the archived observation, you will need to move them there
yourself.

This is separate from the Seestar stack TIFF companion that the archive workflow
creates in `seestar_stacked/`, and it does not change archive execution or
`archive --convert-lights`. Outside recognised current archive structure, you
choose the standalone TIFF destination explicitly.

Standalone conversion always retains exclusive-create collision protection.
An existing TIFF—whether identical or different—and a destination occupied by
a directory fail rather than being overwritten, skipped, renamed or replaced.
In a batch, each failure is reported and independent later inputs continue.
The final status is `SUCCESS` for one or more conversions and no failures,
`PARTIAL SUCCESS` for a mixture of conversions and failures, or `FAILED` when
nothing converted. Only `SUCCESS` returns exit code `0`; partial, failed and
empty batches return `1`.

## Check the result

After conversion, open or inspect the TIFF using the tools you normally trust
for astronomical image work.

Remember that a linear astronomical image can initially look very dark. That
does not by itself indicate a failed conversion; the Toolkit has deliberately
not applied a display stretch.

Keep the original FITS capture. TIFF conversion gives you an additional image
format, not a replacement for the source data.

The remaining chapters cover storage and macOS permissions, privacy, diagnostics
and troubleshooting, the command reference, uninstalling the Toolkit and the
current limitations of v1.1.0.

# Storage and macOS permissions

Seestar Toolkit works with ordinary filesystem paths. Your captures and archive
can be on your Mac's internal storage, on removable or external storage, or on a
mounted network/NAS filesystem.

Version 1.1.0 has been validated with these storage arrangements, including
operations where the source and destination are on different storage devices.

The important requirement is that macOS and your user account allow the Toolkit
to read the source and perform the requested operation at the destination.

## Internal storage

For files beneath folders you normally use from your account, no special Toolkit
configuration is required.

If a command reports that a source cannot be read or a destination cannot be
written, check the path first. Also check that the destination exists where you
expect it to and that your account has permission to use it.

Do not respond to a permissions problem by changing ownership or permissions
across a large part of your Mac. Identify the specific path involved and correct
only the underlying access problem.

## External and removable storage

An external drive can be used for either the source captures or the archive.

Before starting an archive operation, make sure the drive is mounted and visible
in Finder. A path beneath a mounted volume normally begins with:

``` text
/Volumes/
```

For example:

``` text
/Volumes/Astronomy/Seestar Archive
```

A dry run can confirm that the Toolkit understands the paths and proposed
archive structure, but it cannot guarantee that a device will remain connected
or writable during the real operation.

If an external device disconnects or reports an I/O error during a copy or move,
inspect both the source and destination before trying again. As discussed
earlier, archive execution is not a whole-operation transaction with automatic
rollback.

## Mounted network and NAS storage

A mounted network share or NAS can also be used as filesystem storage. Mount it
in macOS first, then give the Toolkit the mounted path just as you would for
another folder.

Network storage naturally involves network traffic between your Mac and that
storage. This does **not** mean Seestar Toolkit is uploading your captures to an
online service.

A network share can become unavailable during an operation. If that happens,
inspect the archive and source before retrying rather than assuming that either
the whole operation succeeded or nothing was written.

## macOS privacy and permissions

macOS can restrict access to particular folders, removable volumes or network
locations. The exact prompts and controls you see can vary with your macOS
version and the way your files are stored.

Seestar Toolkit v1.1.0 does **not** require Full Disk Access as a general
installation requirement.

If macOS denies access to a location you deliberately selected, review the
relevant macOS privacy or filesystem permission for your Terminal application
and that location. Grant only the access needed for the files you intend to
process.

# Privacy

Seestar Toolkit is designed as a local command-line application. Your
astronomical images are processed on your Mac using paths you select.

Version 1.1.0 has no telemetry, analytics, automatic update checks or service
that sends your FITS images or their metadata to an external server.

The Toolkit also does not use an online geocoder for location matching. Saved
observing locations are compared locally with coordinates available to the
Toolkit.

## Information stored locally

Local processing does not mean that every generated file is free of personal
information.

Your FITS files can contain capture metadata. A configuration file can contain
the coordinates of your observing sites, and archive indexes or diagnostics can
contain information derived from your captures.

Before sharing any of these publicly, review them for information you do not
want to publish. In particular, consider FITS headers and capture metadata, your
`config.toml` if it contains real observing coordinates, archive `INDEX.md`
files, and diagnostic output copied into an issue or support request.

The Toolkit does not automatically remove private metadata simply because a file
has been placed in an archive. The ENH-005 development commands below provide
explicit reporting, copying, and verification workflows.

## Create a privacy-processed header report

`header-report` reads every HDU header without loading image pixels and creates a
text report. Recognised sensitive values are replaced, unknown values and
unapproved descriptions are shown as `WITHHELD`, and standalone `COMMENT` and
`HISTORY` contents are withheld. Recognised technical metadata, including
telescope identifiers, timestamps, and astronomical coordinates, can remain.

``` bash
seestar-toolkit header-report --noprompt "/path/to/capture.fit"
seestar-toolkit header-report --output "/path/to/report.txt" \
  "/path/to/capture.fit"
```

Without `--output`, an archive light or stack is reported to its observation's
`pii-scrubbed/` directory. An ordinary FITS uses a `pii-scrubbed/` directory
beside the input. The default filename is `<input_stem>_header.txt`. An
interactive Terminal can offer View / Finder / Quit after success; `--noprompt`
suppresses this convenience menu.

## Create a privacy-processed FITS copy

`pii-scrub` creates a separate FITS file and never modifies, moves, or deletes
the source. In an interactive Terminal, every unknown metadata occurrence asks:

``` text
(A)nonymise  (P)reserve  (Q)uit
```

`A` replaces that occurrence, `P` keeps it and produces an explicit REVIEW
REQUIRED warning, and `Q` cancels without publishing an output. When either
standard input or standard output is not a TTY, the command does not prompt and
anonymises unresolved unknown metadata.

``` bash
seestar-toolkit pii-scrub "/path/to/capture.fit"
seestar-toolkit pii-scrub --output "/path/to/shared-copy.fit" \
  "/path/to/capture.fit"
```

By default, recognised archive lights and stacks are copied directly to their
observation's `pii-scrubbed/` directory with the original filename. Ordinary
inputs use `pii-scrubbed/` beside the input. `--output` is always an exact
filename, not a directory.

## Verify FITS privacy processing

Verification is read-only and never prompts:

``` bash
seestar-toolkit pii-scrub --verify "/path/to/shared-copy.fit"
seestar-toolkit pii-scrub --verify --output "/path/to/verification.txt" \
  "/path/to/shared-copy.fit"
```

The result is `PASS` when no violation or unresolved item remains, `FAIL` when a
recognised sensitive field is non-compliant, and `REVIEW REQUIRED` when unknown
metadata remains. `PASS` returns exit code `0`; `FAIL` and `REVIEW REQUIRED`
return `1`. The optional report contains safe keyword names, counts, and status,
not sensitive original values.

## FITS privacy boundaries

These commands implement the Toolkit's conservative privacy policy; they do not
guarantee anonymity. Preserved device identifiers, timestamps, astronomical
coordinates, image data, and other technical metadata may still allow
correlation. Review any result before sharing it.

Processing is limited to one supported `.fit` or `.fits` file per invocation;
there is no batch or recursive mode. Supported HDUs and data blocks are
preserved, malformed or unsupported structures are rejected, and an existing
destination is never overwritten. Output is validated before publication and
temporary output is removed after failure or cancellation. Keep the source FITS
and an independent backup.

## Network storage is different from telemetry

If your source or archive is on a mounted NAS or other network filesystem, macOS
must send filesystem data across your network in order to read or write that
storage.

That traffic is a consequence of the storage location you chose. It is distinct
from the Toolkit transmitting captures or metadata to an external application
service.

# Diagnostics and troubleshooting

When something does not behave as expected, start with the simplest checks
before changing files, permissions or configuration.

## Confirm that the Toolkit environment is active

Open Terminal and activate the environment:

``` bash
source ~/.venvs/seestar-toolkit/bin/activate
```

Then check:

``` bash
seestar-toolkit --version
python -m seestar_toolkit --version
python --version
```

The two Toolkit commands should report version `1.1.0`, and Python should be one
of the supported v1.1.0 versions: 3.11, 3.12, 3.13 or 3.14.

If `seestar-toolkit` is not found but you believe the venv is active, check:

``` bash
which seestar-toolkit
which python
```

With the recommended installation, both should resolve beneath:

``` text
~/.venvs/seestar-toolkit/
```

You can also check the installed package:

``` bash
python -m pip check
```

## Which Python does Terminal normally use?

Outside the activated Toolkit environment:

``` bash
which python3
python3 --version
```

These show which `python3` your shell normally finds. They are not instructions
to modify Apple's system Python.

To see installed Homebrew Python formulae:

``` bash
/opt/homebrew/bin/brew list --formula | grep '^python'
```

## Get command help

``` bash
seestar-toolkit --help
seestar-toolkit convert --help
seestar-toolkit convert-batch --help
seestar-toolkit archive --help
```

For an ENH-001 installation, also use `seestar-toolkit config --help`.

Use the installed help pages to confirm the exact options accepted by your
installed version.

## An archive cannot find my captures

Check the source root first. Archive discovery is deliberately shallow: the
Toolkit examines the selected source root and its immediate child directories.
It does not recursively search an arbitrary folder tree.

If your FITS files are another directory level down, select the appropriate
Seestar work folder rather than a directory above it. JPEGs and thumbnails are
not archive inputs; their presence beside FITS captures is normal.

## The archive shows `unknown` as the location

Use `--dry-run` and inspect the proposed destination. If you see:

``` text
M 42/unknown/20260915/...
```

the location has not been resolved to the label you expected.

Check the coordinates and matching radius in your configuration. In an
ENH-001 build, inspect a capture without saving anything:

```bash
seestar-toolkit config show --extract "/path/to/capture.fit"
```

This identifies any saved sites containing that capture's coordinates.
Alternatively, supply the intended label explicitly for the archive run:

``` text
--location "Home"
```

Then run the dry-run again before writing the archive.

## The observing-night date looks wrong

Remember that v1.1.0 uses the fixed 12-hour rollover rule described earlier. The
Toolkit takes the selected capture timestamp, adds 12 hours and uses the
resulting calendar date for the observing-night directory.

This is not a sunset calculation and is not based on the modification time of
the surrounding directory.

## The Toolkit reports a collision

Do not immediately switch to `overwrite`.

First determine what already exists at the proposed destination and why. If you
are re-running an operation, `skip-identical` is normally the safer starting
policy because an identical existing destination can be left in place while
different data is not silently replaced.

Use `--dry-run` before deciding whether another collision policy is appropriate.

## A batch conversion did not convert everything

Batch conversion is not recursive and can partially succeed.

Check that the FITS files you intended to convert are directly in the input
directory, then inspect the command output and TIFF output directory. Do not
assume that a failure affecting one input removed earlier successful TIFFs.

## A TIFF looks very dark

The Toolkit creates **linear** image data. It does not automatically apply a
display stretch. A linear astronomical TIFF can therefore look very dark when
first opened. This does not, by itself, indicate a failed conversion.

## A copy or move stopped part way through

Do not immediately repeat the command.

Inspect both the source and archive. Some operations may already have completed
before the failure occurred, and the archive workflow does not automatically
roll back the whole operation.

Once you understand the state of both sides, use `--dry-run` again before
deciding what to do next.

## An external drive or NAS is unavailable

Confirm that macOS has mounted the storage and that you can access the intended
folder outside the Toolkit.

If the storage disappeared during an archive operation, inspect both source and
destination after it becomes available again.

## A configuration file is rejected

An explicit `--config` path must name an existing, valid configuration file. If the file
is missing or malformed, the Toolkit reports an operational error rather than
silently substituting another configuration.

Check the path and configuration-file format. Repeatable saved observing locations use double
brackets:

``` toml
[[locations]]
name = "Home"
latitude = 51.0000
longitude = -1.0000
radius_m = 100.0
```

In an ENH-001 build, inspect readable saved entries with:

```bash
seestar-toolkit config show --saved
```

Correct a recognised invalid preference with `config set` or remove it with
`config unset`. The resulting file must pass the required validation before it
can be saved. Missing required fields or another invalid value may still need
attention. An invalid configuration-file format must be corrected manually.

To inspect built-in defaults without reading a damaged file:

```bash
seestar-toolkit config show --defaults
```

This does not repair the file or make an archive run ignore it.

## A saved hierarchy contains an unmatched brace

The hierarchy must contain one or more unique path components chosen from
`{target}`, `{location}`, `{session_end_date}` and `{telescope}`. Each
placeholder needs both an opening `{` and a closing `}` and must occupy the
whole component.

For example, a saved value such as `{target` is an invalid hierarchy, even
though the quoted string can be stored in a correctly formatted configuration
file. The Toolkit reports the validation error rather than using that value.

Inspect the saved entries with:

```bash
seestar-toolkit config show --saved
```

Then replace the invalid hierarchy with a complete valid value:

```bash
seestar-toolkit config set archive.hierarchy '{target}/{location}/{session_end_date}'
```

Alternatively, remove the saved preference so the built-in default applies:

```bash
seestar-toolkit config unset archive.hierarchy
```

These are alternative repairs. If another required value is invalid, correct
that problem too before the proposed configuration can be saved. Broken
configuration-file syntax, such as an unclosed quotation mark, still requires
manual correction.

A valid `archive --hierarchy` override applies to that run only; it does not
repair the saved value.

## A saved location cannot be changed

Read the reported name, coordinate or overlap problem first. A new or edited
entry must have a positive radius and a distinct name/matching area. Older
conflicts may remain usable for archiving, but do not bypass the edit rules.

If several entries share the requested name after outer spaces and case are
ignored, distinguish them manually in the configuration file before using a name-based command.
For an intended unattended replacement, use `--update`; it cannot bypass
validation and requires an existing entry.

## FITS GPS extraction fails

The file needs a consistent observing-site `SITELAT`/`SITELONG` pair. Target
`RA`/`DEC` does not identify the site. Choose another suitable capture or enter
both site coordinates manually. Conflicting, incomplete or invalid site fields
are rejected rather than guessed.

# Command reference

This section covers the development command-line interface documented through
ENH-008 and ENH-009. The earlier chapters explain the workflows and safety considerations
in more detail.

For the exact syntax accepted by the version installed on your Mac, use the
relevant `--help` command.

## Main command

``` text
seestar-toolkit [-h] [--version] [--verbose]
                {convert,convert-batch,archive,reorganise,index,config,header-report,pii-scrub} ...
```

The global `--version` and `--verbose` options belong before the subcommand.

The equivalent Python entry point is:

``` bash
python -m seestar_toolkit
```

## `convert`

``` text
seestar-toolkit convert INPUT_FITS [OUTPUT_TIFF]
```

Example:

``` bash
seestar-toolkit convert \
  "/path/to/input.fit" \
  "/path/to/output.tiff"
```

The source FITS is not replaced.

Omit `OUTPUT_TIFF` only for a FIT/FITS light directly under a recognised
current `observation_NN/fits_images/lights/` directory. Its same-stem TIFF is
inferred under `observation_NN/tiff_images/lights/`.

## `convert-batch`

``` text
seestar-toolkit convert-batch INPUT_DIR [OUTPUT_DIR]
```

Example:

``` bash
seestar-toolkit convert-batch \
  "/path/to/fits" \
  "/path/to/tiff"
```

Batch discovery is non-recursive.

For current archives, `INPUT_DIR` may be `observation_NN`, `fits_images` or
`fits_images/lights`; each resolves to canonical lights with either inferred or
explicit output. Ordinary directories require an explicit `OUTPUT_DIR`.

## `archive`

``` text
seestar-toolkit archive [OPTIONS] SOURCE_ROOT ARCHIVE_ROOT
```

The development archive options include:

``` text
--dry-run
--location LOCATION
--hierarchy HIERARCHY
--source-action {copy,move}
--collision-policy {skip-identical,error,overwrite}
--non-interactive
--convert-lights
--config PATH
```

A safe explicit first-run pattern is:

``` bash
seestar-toolkit archive --dry-run --source-action copy \
  --collision-policy skip-identical --location "Home" \
  --non-interactive "/path/to/work root" "/absolute/path/to/archive"
```

After inspecting the dry run, repeat the same command without `--dry-run` to
perform the copy.

Representative archive invocations:

``` bash
seestar-toolkit archive SOURCE_ROOT ARCHIVE_ROOT
seestar-toolkit archive --convert-lights SOURCE_ROOT ARCHIVE_ROOT
seestar-toolkit archive --dry-run --convert-lights SOURCE_ROOT ARCHIVE_ROOT
seestar-toolkit archive --convert-lights --non-interactive SOURCE_ROOT ARCHIVE_ROOT
```

## `reorganise`

``` text
seestar-toolkit reorganise SOURCE DESTINATION [--source-action {copy,move}]
    [--hierarchy TEMPLATE] [--config FILE] [--dry-run] [--yes]
    [--allow-reduced-publication] [--rebuild-index]
seestar-toolkit reorganise --list-recovery
seestar-toolkit reorganise --resume OPERATION_ID [--yes]
    [--allow-reduced-publication] [--rebuild-index]
```

Recovery forms do not accept positional roots or hierarchy/configuration/action
overrides; listing cannot combine with execution options. See
[reorganisation](#reorganising-existing-archives) for the confirmation, conflict,
publication, recovery and index-maintenance safeguards.

## `index rebuild`

``` text
seestar-toolkit index rebuild ARCHIVE_ROOT [--hierarchy TEMPLATE]
    [--config FILE] [--dry-run]
```

Rebuild derived Markdown indexes without relocating observations or processing
images. The existing hierarchy is identified independently of saved hierarchy
preferences; `--hierarchy` validates an explicit interpretation. Current saved
metadata preferences apply where hierarchy/FITS evidence does not supply values.
`--dry-run` performs no writes. See [standalone index rebuilding](INDEX_REBUILDING.md).

## `config`

**ENH-001 development build required.** Prefix these forms with
`seestar-toolkit`. Square brackets indicate optional arguments and are not typed.

```text
config show [--config PATH]
config show --saved [--config PATH]
config show --defaults
config show --extract FILE [--config PATH]
config set PREF VALUE [--config PATH]
config unset PREF [--config PATH]
config set --location NAME [CHANGE FIELDS] [--update] [--config PATH]
config unset --location NAME [--config PATH]
```

`PREF` is `archive.hierarchy`, `archive.source_action`,
`archive.collision_policy` or `archive.observation_date_policy`. An explicitly
selected `PATH` must exist.

Location change fields are `--latitude`, `--longitude`, `--extract FILE`,
`--radius-m` and `--rename`. At least one change is required. A new site needs
both coordinates, supplied manually or from FITS; an existing site permits
partial edits. Its radius is retained unless changed explicitly.

| Combination | Behaviour |
|---|---|
| Rename with coordinate/radius edits | Supported for an existing location, as one checked save. |
| `--update` with an existing-location edit | Supported; skips the question, not validation. |
| `--extract` with either manual coordinate | Rejected. |
| Two inspection modes, or `--defaults --config PATH` | Rejected. |
| Scalar and location forms mixed | Rejected. |
| `set --location NAME` with no change fields | Rejected. |
| Update/rename/coordinate flags on `unset` | Rejected. |

`show` does not save, `set` saves an explicitly requested preference/location,
and `unset` removes a saved entry. There is no `config location` subcommand or
top-level `config --extract` shorthand.

See [Managing configuration](#managing-configuration) for examples and
compatibility/repair rules. Command help is available with:

```bash
seestar-toolkit config --help
seestar-toolkit config show --help
seestar-toolkit config set --help
seestar-toolkit config unset --help
```

## `header-report`

``` text
seestar-toolkit header-report [--output FILE] [--noprompt] INPUT
```

Options may appear before or after `INPUT`. The command creates a
privacy-processed text report, never overwrites an existing destination, and
returns `0` after successful report creation even when unknown metadata was
withheld.

## `pii-scrub`

``` text
seestar-toolkit pii-scrub [--output FILE] INPUT
seestar-toolkit pii-scrub --verify [--output FILE] INPUT
```

Options may appear before or after `INPUT`. Without `--verify`, `--output` is an
exact FITS-copy filename. With `--verify`, it is an exact optional text-report
filename. Existing destinations are refused in both modes.

## Exit codes

``` text
0    success
1    operational or processing failure
2    command-line usage error
```

An exit code of `1` can represent an invalid input, unreadable or unwritable
path, conversion failure, archive/configuration problem or another operational
error.

For `convert-batch`, `SUCCESS` returns `0`; `PARTIAL SUCCESS`, `FAILED`, an
empty batch and archive-inference failure return `1`. Omitting an output is
valid command syntax, so an unavailable inference is operational failure `1`,
not usage error `2`.

An exit code of `2` normally means the command itself was not formed correctly,
such as missing required arguments or an unrecognised option.

For `header-report`, successful report publication returns `0`; an input,
destination, FITS, or publication failure returns `1`. For `pii-scrub`, a
successfully created copy returns `0`, including a copy with an explicit REVIEW
REQUIRED warning after interactive preservation; cancellation and operational
failure return `1`. For `pii-scrub --verify`, PASS returns `0`, while FAIL,
REVIEW REQUIRED, and operational failure return `1`.

For `config`, successful Skip and valid no-op operations also return `0`.
Handled configuration, extraction, write and unattended-authorisation failures
return `1`; unsupported preferences or invalid argument combinations return `2`.
Legacy-location warnings alone do not make inspection fail. Normal output goes
to standard output; warnings and errors go to standard error.

For `reorganise`, refusal, cancellation and partial execution return `1`, while
failure of an optional index rebuild after successful transfer still returns `0`.
Standalone `index rebuild` returns `1` for operational failures or observations
not indexed, including detectable dry-run failures.

For batch or archive workflows, a nonzero result does not imply that every
earlier filesystem action has been rolled back.

# Uninstalling Seestar Toolkit

The recommended installation keeps the Toolkit inside its own venv, so removal
is straightforward.

Uninstalling the application does **not** mean deleting your captures, generated
TIFFs or archive.

## Deactivate the environment

If the Toolkit environment is active:

``` bash
deactivate
```

Deactivation only changes the current shell environment. It does not uninstall
anything.

## Remove the installed package

If you want to uninstall the package while retaining the venv, activate the
environment and run:

``` bash
python -m pip uninstall seestar-toolkit
```

After package removal, the `seestar-toolkit` command and
`python -m seestar_toolkit` module entry point will no longer be available from
that environment.

## Remove the whole Toolkit environment

If the venv is dedicated to Seestar Toolkit and you no longer need it,
deactivate it and remove:

``` text
~/.venvs/seestar-toolkit/
```

Deleting the venv removes that Python environment. It does not remove your
source captures, TIFF outputs, archive or Toolkit configuration.

## Configuration is separate

The default configuration location is:

``` text
~/.config/seestar-toolkit/config.toml
```

Uninstalling the package or deleting the venv does not delete this file.

If you no longer want the configuration, review it and remove it separately.
Generated TIFFs and archive directories likewise remain where you created them
unless **you** remove them.

# Current limitations and getting help

Version 1.1.0 deliberately has a defined support boundary. That makes it
possible to say what has actually been tested and validated rather than implying
support for every similar-looking capture or computer.

## Supported means validated

Throughout this guide, **supported** means a combination that has been tested
and validated for this release.

Seestar Toolkit may work with other telescope models, macOS versions, Python
versions, operating systems or computer architectures. Unless specifically
listed as supported, those combinations have not been sufficiently tested and
validated for v1.1.0, and their behaviour is not guaranteed.

Unsupported therefore does **not** necessarily mean "will not work". It means
that the combination is outside the validated support boundary for this release.

## v1.1.0 support summary

The principal v1.1.0 boundaries are:

- **Telescope:** Seestar S50 is the validated Seestar model for this release.
- **Computer:** Apple-silicon Mac.
- **macOS:** an Apple-supported macOS version within the release's validated
  platform envelope.
- **Python:** 3.11, 3.12, 3.13 or 3.14.
- **Capture data:** supported Seestar FIT/FITS structures validated for this
  release, including supported raw Bayer lights, native RGB stacked images and
  mosaics.

Solar, Lunar and Planetary video processing is not part of v1.1.0. DSLR capture
processing is also outside this release.

Other Seestar models, including the S50 Pro and S30/S30 Pro, are not claimed as
supported by v1.1.0 unless the release documentation is explicitly updated to
say otherwise.

Intel Macs, Windows and Linux are likewise outside the officially supported
v1.1.0 platforms.

## When asking for help

Before reporting a problem, reproduce it with the safest practical operation.
For an archive issue, that usually means `--dry-run` rather than repeating a
copy or move.

Useful information can include:

``` text
seestar-toolkit --version
python --version
```

along with the command you ran, the error or diagnostic output, and a
description of what you expected to happen.

For installation or command-line problems, the relevant help output can also be
useful:

``` bash
seestar-toolkit --help
seestar-toolkit archive --help
seestar-toolkit convert --help
seestar-toolkit convert-batch --help
```

For an ENH-001 installation, also use `seestar-toolkit config --help`.

## Check privacy before sharing diagnostics

Do **not** upload astronomical captures, FITS headers, configuration files or
archive indexes without first checking what they contain.

They may reveal observing coordinates, capture times or other information you
consider private.

When possible, begin with the command, Toolkit version, Python version and the
relevant error text. Provide image files or metadata only when genuinely needed
and you are comfortable sharing them.

## Keep the originals

Even after you are comfortable with Seestar Toolkit, your original FITS captures
remain valuable source data.

The archive and conversion tools are intended to help you organise and use that
data, not to make backups unnecessary.

For important captures, keep an independent backup and verify the archive before
making decisions about removing source files.

------------------------------------------------------------------------

This development guide retains the released v1.1.0 workflows and documents the
unreleased enhancements through ENH-007. ENH-007 implementation and validation
have supporting evidence, but formal closure, release and integration into
`main` are not claimed. For a shorter
installation and first-use path, see the [Seestar Toolkit Quick Start](SEESTAR_TOOLKIT_QUICK_START.md).
