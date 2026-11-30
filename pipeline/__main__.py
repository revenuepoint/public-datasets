"""Command line for the datasets.

    python -m pipeline build [name ...]   rebuild from the sources, check, and write
    python -m pipeline check              check the files in the repository, offline
    python -m pipeline docs               rewrite the generated pages
    python -m pipeline files [--dir DIR]  verify the release datasets' files in DIR (default dist)
    python -m pipeline files --key        print the key that names this catalog's set of release files
    python -m pipeline files --dir DIR --rebuild
                                          rebuild a missing or different file from its source into DIR

build exits 0 when every dataset built and passed, 1 when one failed. A failed
dataset is left as it was. A release dataset's file goes to dist/, which git
ignores; files exits 0 only when every release file matches the catalog.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import gzip
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import tempfile

from . import checks, docs
from .common import Dataset, fetch
from .datasets import ALL, BY_NAME

# Every function reads ROOT when it runs, so a test can point it at a temporary directory.
ROOT = pathlib.Path(__file__).resolve().parent.parent
# The zlib level for release files. With a fixed level, no file name and an
# mtime of 0 in the header, two builds from the same source write the same bytes.
GZIP_LEVEL = 6
CHUNK = 1 << 20


def read_catalog() -> dict:
    path = ROOT / "catalog.json"
    return json.loads(path.read_text()) if path.exists() else {}


def write_catalog(catalog: dict) -> None:
    (ROOT / "catalog.json").write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n")


def to_csv(dataset: Dataset, rows: list[dict[str, str]]) -> bytes:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=[c.name for c in dataset.columns], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def read_csv(dataset: Dataset) -> list[dict[str, str]] | None:
    path = ROOT / dataset.path
    if not path.exists():
        return None
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def describe_change(dataset: Dataset, old_rows: list[dict[str, str]] | None, result, previous: dict, rows=None) -> str:
    """One line for the pull request: what an update changes in a dataset.

    A release dataset passes its row count as rows. Its line gives the edition
    and the row counts only, because the repository holds no earlier file to compare.
    """
    count = len(result.rows) if rows is None else rows
    if dataset.storage == "release":
        if not previous:
            return f"- **{dataset.title}**: new, edition {result.edition}, {count:,} rows"
        return (
            f"- **{dataset.title}**: edition {previous.get('edition', '?')} to {result.edition}, "
            f"{previous.get('rows', 0):,} to {count:,} rows"
        )
    if old_rows is None:
        return f"- **{dataset.title}**: new, edition {result.edition}, {count:,} rows"
    key = lambda row: tuple(row.get(name, "") for name in dataset.key)  # noqa: E731
    before = {key(row): row for row in old_rows}
    after = {key(row): row for row in result.rows}
    added = len(after.keys() - before.keys())
    removed = len(before.keys() - after.keys())
    changed = sum(1 for k in after.keys() & before.keys() if after[k] != before[k])
    return (
        f"- **{dataset.title}**: edition {previous.get('edition', '?')} to {result.edition}, "
        f"{len(old_rows):,} to {count:,} rows ({added:,} added, {removed:,} removed, {changed:,} changed)"
    )


class _Sink:
    """Takes the CSV text of a release file: hashes and counts its bytes, then compresses them."""

    def __init__(self, stream) -> None:
        self.stream = stream
        self.sha256 = hashlib.sha256()
        self.bytes = 0
        self.parts: list[bytes] = []
        self.pending = 0

    def write(self, text: str) -> None:
        data = text.encode("utf-8")
        self.sha256.update(data)
        self.bytes += len(data)
        self.parts.append(data)
        self.pending += len(data)
        if self.pending >= CHUNK:
            self.flush()

    def flush(self) -> None:
        self.stream.write(b"".join(self.parts))
        self.parts, self.pending = [], 0


def write_release(
    dataset: Dataset, result, others: dict, previous_rows: int | None, directory: pathlib.Path
) -> tuple[list[str], dict | None]:
    """Streams a release dataset's rows through the checks into directory/<name>.csv.gz.

    Returns the problems, and when there are none, the rows, bytes and sha256 of
    the uncompressed CSV. The file is written under a temporary name and takes
    its real name only when every check passes. On a failure the temporary file
    is deleted and an earlier file of the same name stays as it was.
    """
    directory.mkdir(parents=True, exist_ok=True)
    names = [column.name for column in dataset.columns]
    validator = checks.Validator(dataset, others, previous_rows)
    handle = tempfile.NamedTemporaryFile(dir=directory, prefix=f".{dataset.file}.", suffix=".tmp", delete=False)
    temporary = pathlib.Path(handle.name)
    try:
        # A temporary file starts readable by its owner alone. The published file is readable by all.
        os.chmod(temporary, 0o644)
        with handle, gzip.GzipFile(filename="", mode="wb", fileobj=handle, compresslevel=GZIP_LEVEL, mtime=0) as packed:
            sink = _Sink(packed)
            # The same dialect as to_csv, so a release file reads like every other CSV here.
            writer = csv.writer(sink, lineterminator="\n")
            writer.writerow(names)
            for row in result.rows:
                validator.add(row)
                writer.writerow([row.get(name, "") for name in names])
            sink.flush()
        problems = validator.finish()
        if problems:
            temporary.unlink()
            return problems, None
        os.replace(temporary, directory / dataset.file)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return [], {"rows": validator.count, "bytes": sink.bytes, "sha256": sink.sha256.hexdigest()}


class _Tap(io.RawIOBase):
    """Reads a decompressed release file and hashes and counts the bytes on the way."""

    def __init__(self, stream) -> None:
        self.stream = stream
        self.sha256 = hashlib.sha256()
        self.bytes = 0
        self.lines = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        data = self.stream.read(len(buffer))
        buffer[: len(data)] = data
        self.sha256.update(data)
        self.bytes += len(data)
        self.lines += data.count(b"\n")
        return len(data)


def verify(dataset: Dataset, entry: dict, path: pathlib.Path, others: dict | None = None) -> list[str]:
    """Compares a release file with its catalog entry, decompressing it as a stream.

    Returns one reason per difference. With others, the rows also go through the checks.
    """
    try:
        with gzip.open(path, "rb") as packed:
            tap = _Tap(packed)
            if others is None:
                while tap.read(CHUNK):
                    pass
                problems = []
            else:
                text = io.TextIOWrapper(io.BufferedReader(tap, CHUNK), encoding="utf-8", newline="")
                problems = checks.validate(dataset, csv.DictReader(text), others)
    except (OSError, EOFError, UnicodeDecodeError, csv.Error) as error:
        return [f"{path} cannot be read: {error}"]
    # The checks allow no line break inside a value, so every line is one row.
    rows = tap.lines - 1
    reasons = []
    if tap.sha256.hexdigest() != entry.get("sha256"):
        reasons.append(f"sha256 {tap.sha256.hexdigest()}, and the catalog says {entry.get('sha256')}")
    if tap.bytes != entry.get("bytes"):
        reasons.append(f"{tap.bytes:,} bytes uncompressed, and the catalog says {entry.get('bytes', 0):,}")
    if rows != entry.get("rows"):
        reasons.append(f"{rows:,} rows, and the catalog says {entry.get('rows', 0):,}")
    return reasons + problems


def build(names: list[str]) -> int:
    today = datetime.date.today().isoformat()
    catalog = read_catalog()
    failed = False
    built: dict[str, list[dict[str, str]]] = {}
    summary: list[str] = []

    for dataset in ALL:
        if names and dataset.name not in names:
            continue
        missing = [name for name in dataset.secrets if not os.environ.get(name)]
        if missing:
            print(f"SKIP {dataset.name}: {', '.join(missing)} is not set")
            continue
        release = dataset.storage == "release"
        try:
            result = dataset.build(fetch)
        except Exception as error:  # noqa: BLE001 - one source failing must not stop the others
            print(f"FAIL {dataset.name}: {error}")
            failed = True
            continue

        others = {}
        for other, _ in dataset.references.values():
            others[other] = built.get(other) or read_csv(BY_NAME[other]) or []
        previous = catalog.get(dataset.name, {})
        if release:
            # The rows arrive one at a time and are checked as the file is written.
            # A source that breaks partway raises here, and the file is not kept.
            try:
                problems, written = write_release(dataset, result, others, previous.get("rows"), ROOT / "dist")
            except Exception as error:  # noqa: BLE001 - one source failing must not stop the others
                print(f"FAIL {dataset.name}: {error}")
                failed = True
                continue
        else:
            problems = checks.validate(dataset, result.rows, others, previous.get("rows"))
        if problems:
            print(f"FAIL {dataset.name}:")
            for problem in problems:
                print(f"  {problem}")
            failed = True
            continue

        if release:
            count, size, digest = written["rows"], written["bytes"], written["sha256"]
        else:
            built[dataset.name] = result.rows
            data = to_csv(dataset, result.rows)
            count, size, digest = len(result.rows), len(data), hashlib.sha256(data).hexdigest()
        changed = digest != previous.get("sha256")
        if changed:
            summary.append(describe_change(dataset, None if release else read_csv(dataset), result, previous, count))
            if not release:
                path = ROOT / dataset.path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        catalog[dataset.name] = {
            "edition": result.edition,
            "rows": count,
            "bytes": size,
            "sha256": digest,
            "source_files": result.source_files,
            "checked": today,
            "changed": today if changed else previous.get("changed", today),
        }
        if release:
            catalog[dataset.name].update(storage="release", file=dataset.file)
        where = f", written to dist/{dataset.file}" if release else ""
        print(f"{'NEW ' if changed else 'SAME'} {dataset.name}: edition {result.edition}, {count} rows{where}")

    write_catalog(catalog)
    docs.write(ROOT, ALL, catalog)
    if os.environ.get("SUMMARY_FILE"):
        pathlib.Path(os.environ["SUMMARY_FILE"]).write_text("\n".join(summary) + "\n" if summary else "")
    return 1 if failed else 0


def check_release(dataset: Dataset, entry: dict | None, loaded: dict) -> list[str]:
    """Checks a release dataset's catalog entry, and its file when dist/ holds it."""
    problems = []
    if (ROOT / dataset.path).exists():
        problems.append(f"{dataset.path} exists, and this dataset's file belongs in dist/{dataset.file}")
    if entry is None:
        return problems
    fields = ("edition", "rows", "bytes", "sha256", "source_files", "checked", "changed")
    absent = [name for name in fields if name not in entry]
    if absent:
        return problems + [f"the catalog entry has no {', '.join(absent)}"]
    if entry.get("storage") != "release" or entry.get("file") != dataset.file:
        problems.append(f"the catalog entry should say storage release and file {dataset.file}")
    if not re.fullmatch(r"[0-9a-f]{64}", str(entry["sha256"])):
        problems.append(f"the catalog's sha256 {entry['sha256']!r} is not a sha256")
    if not dataset.min_rows <= entry["rows"] <= dataset.max_rows:
        problems.append(f"the catalog says {entry['rows']} rows, outside the expected {dataset.min_rows} to {dataset.max_rows}")
    path = ROOT / "dist" / dataset.file
    if path.exists():
        problems += verify(dataset, entry, path, loaded)
    else:
        print(f"INFO {dataset.name}: dist/{dataset.file} is not here, so only its catalog entry and page were checked")
    return problems


def check() -> int:
    catalog = read_catalog()
    problems: list[str] = []
    loaded: dict[str, list[dict[str, str]]] = {}
    checked = 0

    for dataset in ALL:
        if dataset.storage == "release":
            problems += [f"{dataset.name}: {p}" for p in check_release(dataset, catalog.get(dataset.name), loaded)]
            checked += dataset.name in catalog
            continue
        rows = read_csv(dataset)
        if rows is None:
            if dataset.name in catalog:
                problems.append(f"{dataset.name}: the catalog lists it and {dataset.path} is missing")
            continue
        loaded[dataset.name] = rows
        checked += 1
        entry = catalog.get(dataset.name)
        if entry is None:
            problems.append(f"{dataset.name}: {dataset.path} exists and the catalog has no entry for it")
            continue
        data = (ROOT / dataset.path).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            problems.append(f"{dataset.name}: the file differs from the catalog's checksum (edited by hand?)")
        if data != to_csv(dataset, rows):
            problems.append(f"{dataset.name}: the file is not in the format the pipeline writes")
        if len(rows) != entry["rows"]:
            problems.append(f"{dataset.name}: {len(rows)} rows, and the catalog says {entry['rows']}")
        for problem in checks.validate(dataset, rows, loaded):
            problems.append(f"{dataset.name}: {problem}")

    for path, expected in docs.render(ROOT, ALL, catalog).items():
        if not path.exists() or path.read_text(encoding="utf-8") != expected:
            problems.append(f"{path.relative_to(ROOT)} is out of date: run python -m pipeline docs")

    for problem in problems:
        print(f"FAIL {problem}")
    print(f"{checked} datasets checked, {len(problems)} problems")
    return 1 if problems else 0


def release_key(catalog: dict) -> str:
    """Names a build's set of release files: the first 16 hex characters of the
    sha256 over the sorted lines "<name>:<sha256>" of the catalog's release datasets."""
    lines = sorted(f"{name}:{entry['sha256']}\n" for name, entry in catalog.items() if entry.get("storage") == "release")
    if not lines:
        return "none"
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()[:16]


def verify_files(datasets: list[Dataset], catalog: dict, directory: pathlib.Path) -> dict[str, list[str]]:
    """Prints OK, MISSING or MISMATCH for each release file. Returns the reasons of those that are not OK."""
    failures = {}
    for dataset in datasets:
        entry = catalog[dataset.name]
        path = directory / dataset.file
        if not path.exists():
            failures[dataset.name] = [f"{path} does not exist"]
            print(f"MISSING {dataset.name}: {path} does not exist")
            continue
        reasons = verify(dataset, entry, path)
        if reasons:
            failures[dataset.name] = reasons
            print(f"MISMATCH {dataset.name}: {'; '.join(reasons)}")
        else:
            print(f"OK {dataset.name}: {path}, {entry['rows']:,} rows, sha256 {entry['sha256']}")
    return failures


def rebuild(dataset: Dataset, catalog: dict, directory: pathlib.Path) -> bool:
    """Builds a release file from its source into directory, leaving the catalog and the pages alone."""
    missing = [name for name in dataset.secrets if not os.environ.get(name)]
    if missing:
        print(f"SKIP {dataset.name}: {', '.join(missing)} is not set")
        return False
    others = {other: read_csv(BY_NAME[other]) or [] for other, _ in dataset.references.values()}
    try:
        result = dataset.build(fetch)
        problems, _ = write_release(dataset, result, others, catalog[dataset.name].get("rows"), directory)
    except Exception as error:  # noqa: BLE001 - reported, and the file stays missing
        print(f"FAIL {dataset.name}: {error}")
        return False
    for problem in problems:
        print(f"FAIL {dataset.name}: {problem}")
    if not problems:
        print(f"REBUILT {dataset.name}: edition {result.edition}, written to {directory / dataset.file}")
    return not problems


def files(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline files", description="Verify the release datasets' files.")
    parser.add_argument("--dir", help="the folder that holds the files (default: dist)")
    parser.add_argument("--key", action="store_true", help="print the key that names this catalog's release files")
    parser.add_argument("--rebuild", action="store_true", help="rebuild a missing or different file from its source")
    args = parser.parse_args(argv)
    catalog = read_catalog()
    if args.key:
        print(release_key(catalog))
        return 0

    directory = pathlib.Path(args.dir) if args.dir else ROOT / "dist"
    datasets = [d for d in ALL if catalog.get(d.name, {}).get("storage") == "release"]
    if not datasets:
        print("The catalog lists no release datasets, so there are no files to verify.")
        return 0
    failures = verify_files(datasets, catalog, directory)
    if not failures or not args.rebuild:
        return 1 if failures else 0

    unbuilt = [d.name for d in datasets if d.name in failures and not rebuild(d, catalog, directory)]
    failures = verify_files(datasets, catalog, directory)
    if unbuilt:
        print(f"{', '.join(unbuilt)} could not be rebuilt: see the FAIL or SKIP line above.")
    moved = [name for name in failures if name not in unbuilt]
    if moved:
        print(
            f"{', '.join(moved)} still differs from catalog.json after a rebuild: the source has changed since "
            "the catalog was written. Run the Update workflow to publish the new edition."
        )
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("build", "check", "docs", "files"):
        print(__doc__)
        return 2
    if argv[0] == "files":
        return files(argv[1:])
    command, names = argv[0], argv[1:]
    unknown = [name for name in names if name not in BY_NAME]
    if unknown:
        print(f"unknown dataset: {', '.join(unknown)}. Known: {', '.join(BY_NAME)}")
        return 2
    if command == "build":
        return build(names)
    if command == "check":
        return check()
    docs.write(ROOT, ALL, read_catalog())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
