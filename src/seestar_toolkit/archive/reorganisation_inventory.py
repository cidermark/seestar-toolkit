"""Read-only content inventory and SHA-256 identity, without following links."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from .execution import sha256_file
from .reorganisation_models import (
    ContentComparison,
    ContentItem,
    ObservationInventory,
    ReorganisationFailure,
)


def require_plain_path(path: Path) -> None:
    """Check ancestors in traversal order, stopping before any link target access."""
    if ".." in path.parts:
        raise ValueError(f"Path must not contain '..': {path}")
    for component in reversed((path, *path.parents)):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise ValueError(f"Path must not traverse a symbolic link: {component}")


def original_key(path: Path) -> str | None:
    """Identify original FITS only in established direct light/stack directories."""
    if path.suffix.casefold() not in {".fit", ".fits"}:
        return None
    parent = path.parent.as_posix()
    if parent in {"fits_images/lights", "lights"}:
        return f"lights/{path.name}"
    if parent == "seestar_stacked" and path.name.casefold().startswith("stacked_"):
        return f"seestar_stacked/{path.name}"
    return None


def inventory_observation(directory: Path) -> ObservationInventory:
    """Hash every regular file, retain empty directories, and never open special files.

    Read-only planning is a snapshot, not locking; execution must revalidate it.
    """
    items, failures, originals = [], [], []

    def visit(path: Path) -> None:
        relative = path.relative_to(directory)
        try:
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                items.append(ContentItem(relative, "symlink", link_target=os.readlink(path)))
            elif stat.S_ISDIR(info.st_mode):
                if relative.parts:
                    items.append(ContentItem(relative, "directory"))
                for child in sorted(path.iterdir()):
                    visit(child)
            elif stat.S_ISREG(info.st_mode):
                digest = sha256_file(path)
                items.append(ContentItem(relative, "file", sha256=digest, size=info.st_size))
                key = original_key(relative)
                if key is not None:
                    originals.append((relative.name, digest))
            else:
                raise ValueError("Unsupported special file")
        except (OSError, ValueError) as error:
            failures.append(ReorganisationFailure(path, str(error)))
            # Replace an enumerated directory with its failed entry, retaining children.
            items[:] = [item for item in items if item.relative_path != relative]
            items.append(
                ContentItem(
                    relative,
                    "unreadable" if isinstance(error, OSError) else "unsupported",
                    failure=str(error),
                )
            )

    try:
        require_plain_path(directory)
        visit(directory)
    except (OSError, ValueError) as error:
        failures.append(ReorganisationFailure(directory, str(error)))
    keys = [key for key, _ in originals]
    if len(keys) != len(set(keys)):
        failures.append(ReorganisationFailure(directory, "Duplicate canonical original FITS names"))
    return ObservationInventory(
        directory,
        tuple(sorted(items, key=lambda i: i.relative_path)),
        tuple(sorted(originals)),
        tuple(failures),
    )


def compare_identity(source: ObservationInventory, destination: ObservationInventory) -> str:
    """D11 identity excludes derived content and directory numbering."""
    for inventory in (source, destination):
        containers = (Path("fits_images/lights"), Path("lights"), Path("seestar_stacked"))
        for item in inventory.items:
            if item.kind == "symlink" and (
                original_key(item.relative_path)
                or any(container.is_relative_to(item.relative_path) for container in containers)
            ):
                return "unestablished"
        keys = [key for key, _ in inventory.originals]
        if len(keys) != len(set(keys)):
            return "unestablished"
        for failure in inventory.failures:
            relative = failure.path.relative_to(inventory.directory)
            if original_key(relative) or any(
                container.is_relative_to(relative) for container in containers
            ):
                # An incomplete original-file enumeration cannot establish identity.
                return "unestablished"
    if not source.originals or not destination.originals:
        return "unestablished"
    first, second = dict(source.originals), dict(destination.originals)
    if first == second:
        return "identical"
    if not first.keys() & second.keys():
        return "different"
    return "ambiguous"


def compare_contents(
    source: ObservationInventory,
    destination: ObservationInventory | None = None,
) -> tuple[ContentComparison, ...]:
    """Compare all paths; descendants of type conflicts stay blocked by that conflict."""
    first = {item.relative_path: item for item in source.items}
    second = {item.relative_path: item for item in destination.items} if destination else {}
    results, blocked = [], set()
    for path in sorted(first.keys() | second.keys()):
        a, b = first.get(path), second.get(path)
        if any(parent in blocked for parent in path.parents):
            status = "blocked"
        elif (a and a.failure) or (b and b.failure):
            status = "failure"
            blocked.add(path)
        elif a is None:
            status = "destination_only"
        elif b is None:
            status = "source_only"
        elif a.kind != b.kind:
            status = "conflict"
            blocked.add(path)
        elif a.kind == "directory":
            status = "merge_directory"
        elif a.kind == "file" and a.sha256 == b.sha256:
            status = "identical_file"
        elif a.kind == "symlink" and a.link_target == b.link_target:
            status = "identical_link"
        else:
            status = "conflict"
        relative_link = any(
            item is not None and item.kind == "symlink" and not os.path.isabs(item.link_target)
            for item in (a, b)
        )
        results.append(ContentComparison(path, status, a, b, relative_link))
    return tuple(results)
