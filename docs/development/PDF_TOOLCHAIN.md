# PDF documentation toolchain

This toolchain is for maintainers generating the committed User Guide and Quick
Start PDFs. It is not required to install or run Seestar Toolkit.

## Tested environment

The approved ENH-007 documentation toolchain uses the following packages on
macOS arm64:

- Pandoc 3.14 at `/opt/homebrew/bin/pandoc`;
- TeX Live 2026/Homebrew (`texlive` 20260301), providing XeTeX
  0.999998 and the TeX Gyre Heros and DejaVu Sans Mono fonts; and
- Poppler 26.09.0, providing `pdfinfo`, `pdftotext`, `pdffonts`,
  `pdftoppm` and `pdftohtml`; and
- MuPDF tools 1.28.4, providing `mutool` for independent bookmark-outline
  inspection that Poppler's command-line tools do not expose.

Install the tested commands without changing shell startup files:

```bash
brew install pandoc poppler texlive mupdf-tools
```

The smaller Homebrew BasicTeX cask was considered first, but its macOS package
installer requires an interactive administrator password. The Homebrew TeX Live
formula was therefore used for the validated non-interactive environment. Do not
add these tools to `pyproject.toml`: they are development/release dependencies.

## Generate and validate

From the repository root, regenerate only the approved User Guide and its
manifest, then validate the installed artifact independently:

```bash
python tools/generate_documentation_pdfs.py --user-guide
python tools/validate_documentation_pdfs.py --user-guide
```

`--user-guide` does not generate, rewrite or change the Quick Start artifacts.
Both tools retain `--all` for processing both documents:

```bash
python tools/generate_documentation_pdfs.py --all
python tools/validate_documentation_pdfs.py --all
```

The generator has fixed source/output mappings. It performs two clean builds,
requires byte-identical PDFs, validates candidates, installs each PDF atomically,
synchronises its mtime to its Markdown source, writes its two-entry SHA-256
manifest, and then runs final independent validation for the selected documents.
The validator also retains `--candidate MARKDOWN PDF` for temporary candidates
and release ZIP validation; candidate mode does not require an installed manifest.

## Approved document baselines and controlled updates

The User Guide is approved at SHA-256
`a3fb54e735356ed763cdeeee0f8d2099dde6712e3620751b80df92969599daf9`,
labelled `Development — ENH-008 / ENH-009 (unreleased)` and dated 2026-12-09.
Its PDF subject and keywords reflect ENH-008 and ENH-009. The Quick Start remains
at SHA-256 `a9ad6207ba7d07d1ca40c737c020ff2ae8a307112dbd1e5cbb3f0b26269d9710`,
labelled `Development — ENH-007 (unreleased)` and dated 2026-11-19. These are
per-document baselines, not a Toolkit package version or a release declaration.
Historical ENH-007 toolchain provenance below remains applicable.

For a future controlled documentation update:

1. Obtain approval for the exact Markdown bytes and document label/date before
   changing either tool's approved baseline. Never alter a source merely to make
   a rendering or integrity check pass.
2. Record the approved SHA-256 and matching metadata independently in both
   `tools/generate_documentation_pdfs.py` and `tools/validate_documentation_pdfs.py`.
   The validator must not import approval values from the generator or accept a
   source merely because its manifest matches. Leave other document baselines
   unchanged unless their updates are separately approved.
3. Check mode selection and rejection safeguards with temporary fixtures, then
   use the approved generation mode. Preserve the Pandoc/XeLaTeX versions,
   templates, fonts, two-build comparison and independent content/structure checks.
4. Validate the generated PDF and manifest independently and review rendered
   pages. Capture hashes before and after to confirm the authorised file boundary.

Manifest names and their two LF-terminated lines are unchanged: the first records
Markdown SHA-256 and basename, the second PDF SHA-256 and basename. The generator
creates the selected document's manifest; the independent validator recomputes
both hashes and checks PDF/source mtime equality. A further read-only check is:

```bash
(cd docs/user && shasum -a 256 -c SEESTAR_TOOLKIT_USER_GUIDE.sha256)
```

The Quick Start manifest is preserved during guide-only work. `--all` validation
retains strict timestamp checks for both documents. Git does not preserve file
mtimes, so unchanged Quick Start bytes may have mismatched source/PDF timestamps
after checkout or copying; guide-only validation avoids touching that unrelated
artifact. Repairing or regenerating Quick Start requires its own authorisation.

The validator is read-only. To create temporary visual-review images outside the
repository:

```bash
python tools/validate_documentation_pdfs.py --user-guide \
  --render-dir /private/tmp/seestar-toolkit-pdf-review
```

Review every rendered page and the generated contact sheets before accepting the
PDFs. Temporary review images are not repository or release artifacts.

## Artifact boundary

Markdown remains authoritative. Never edit a generated PDF as a documentation
source. The PDFs and repository `.sha256` manifests are committed. The later
release ZIP contains the two PDFs, but excludes the Markdown guides, manifests,
generation tools and this development toolchain.

## Provenance and reproducibility details

The failed automated BasicTeX cask installation did not install the cask: it
required interactive administrator authentication. Homebrew `texlive` 20260301
was subsequently installed successfully and generated the accepted PDFs.
The maintainer also installed BasicTeX manually at system level. Its executable
is `/Library/TeX/texbin/xelatex` and reports TeX Live 2026, kpathsea 6.4.2.
The accepted-generation and revalidation logs instead identify TeX Live
2026/Homebrew, selected through `/opt/homebrew/bin/xelatex`. These are distinct
installations; matching XeTeX version numbers do not make their output equivalent.

The generator invokes the approved `/opt/homebrew/bin/pandoc` directly and
rejects any version other than Pandoc 3.14. It also retains strict XeTeX version
checking. This is deliberately not support for arbitrary Pandoc versions and
does not alter shell startup files, PATH, or Homebrew links. Font files are
resolved through TeX Live: TeX Gyre Heros 2.004 and DejaVu Sans Mono 2.34, with
regular/bold variants embedded. No font binary is copied into this repository.

The ENH-007 D-PDF-01 comparison used the same Markdown sources, ENH-007
metadata, Lua filter, LaTeX header, source timestamps, XeTeX engine and render
settings with Pandoc 3.12 and 3.14. All eight clean builds were reproducible.
For both documents, the two versions produced byte-identical PDFs: matching
text, links, bookmarks, fonts, metadata and PDF structure. All 45 rendered
pages were identical, with zero differing pixels. This evidence approves
Pandoc 3.14 for this strict toolchain only; it is not formal ENH-007 closure.

Generation fixes UTC, C.UTF-8, SOURCE_DATE_EPOCH, FORCE_SOURCE_DATE and
SOURCE_DATE_EPOCH_TEX_PRIMITIVES from the source mtime. Pandoc writes TeX to a
stable basename and XeLaTeX runs twice in each clean temporary directory with
shell escape disabled. Stable filenames prevent font-subset identifier drift.
Git does not preserve mtimes: identical PDF bytes are required between builds
with identical source mtimes and this declared toolchain, not across arbitrary
fresh checkouts with different filesystem timestamps.

Optional ImageMagick 7.1.2-31 `montage` creates contact sheets when available;
`pdftoppm` alone supplies all required 150-dpi page images. It was installed as a
Homebrew TeX Live dependency. Current page counts are recorded by final
validation after generation. Temporary review images are removed after
acceptance; rerendering for a later review is optional and does not replace the
PDFs.
