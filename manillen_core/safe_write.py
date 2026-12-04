"""Validated, all-or-nothing replacement of datastore CSV files.

Every write of the beheer-app goes through ``replace_csv_files``:

1. the new content of every changed file is rendered in memory;
2. in an ID version the complete new combination is validated first, on a
   temporary copy of the version, so an invalid change never reaches the
   datastore;
3. each file is written to a temporary file next to it, flushed to disk, and
   then swapped in with ``os.replace``, so a crash never leaves a truncated CSV;
4. if a replacement fails half-way, the files already replaced are restored.

The swap of several files is not one atomic operation, but every file is
always complete and the window between the swaps is a few milliseconds.
"""

import csv
import io
import os
import shutil
import tempfile
from pathlib import Path

from versioned_data import OPTIONAL_SCHEMAS, VERSIONED_SCHEMAS, validate_version_directory


class DataWriteError(RuntimeError):
    """A change was refused; nothing was written. The message is Dutch."""


def _render(fieldnames, rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(fieldnames)
    for row in rows:
        if isinstance(row, dict):
            writer.writerow([row.get(field, "") for field in fieldnames])
        else:
            writer.writerow(list(row))
    return buffer.getvalue().encode("utf-8")


def version_directory(path):
    """Return the ID-version directory that holds ``path``, or None (legacy)."""
    directory = Path(path).resolve().parent
    if directory.parent.name != "versions":
        return None
    if not all((directory / name).is_file() for name in VERSIONED_SCHEMAS):
        return None
    return directory


def _validate_combination(directory, contents):
    """Validate the version as it would be after the change, on a copy."""
    staging = Path(tempfile.mkdtemp(prefix="manillen-validate-"))
    optional = [
        name for name in OPTIONAL_SCHEMAS
        if name in contents or (directory / name).is_file()
    ]
    try:
        for name in [*VERSIONED_SCHEMAS, *optional]:
            target = staging / name
            if name in contents:
                target.write_bytes(contents[name])
            else:
                shutil.copyfile(directory / name, target)
        validate_version_directory(staging)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _write_file(path, content):
    handle, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def replace_csv_files(changes, validate=True):
    """Replace CSV files all-or-nothing.

    ``changes`` maps a path to ``(fieldnames, rows)``; rows are dicts or
    sequences in field order. Raises ValueError (from the validator) without
    writing anything when the resulting ID version would be invalid.
    """
    rendered = {Path(path).resolve(): _render(fields, rows) for path, (fields, rows) in changes.items()}
    if not rendered:
        return
    if validate:
        directories = {version_directory(path) for path in rendered}
        if len(directories) > 1:
            raise ValueError("Een wijziging mag maar één gegevensversie raken.")
        directory = directories.pop()
        if directory is not None:
            _validate_combination(
                directory, {path.name: content for path, content in rendered.items()}
            )

    previous = {path: path.read_bytes() if path.exists() else None for path in rendered}
    replaced = []
    try:
        for path, content in rendered.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            _write_file(path, content)
            replaced.append(path)
    except Exception:
        for path in replaced:
            if previous[path] is None:
                path.unlink(missing_ok=True)
            else:
                _write_file(path, previous[path])
        raise


def read_csv_rows(path):
    """Return (fieldnames, rows as dicts) of a CSV file; ([], []) when missing."""
    path = Path(path)
    if not path.exists():
        return [], []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        return list(reader.fieldnames or []), rows
