"""Command line for the datasets.

    python -m pipeline build [name ...]   rebuild from the sources, check, and write
    python -m pipeline check              check the files in the repository, offline
    python -m pipeline docs               rewrite the generated pages

build exits 0 when every dataset built and passed, 1 when one failed. A failed
dataset is left as it was.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import io
import json
import os
import pathlib
import sys

from . import checks, docs
from .common import Dataset, fetch
from .datasets import ALL, BY_NAME

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog.json"


def read_catalog() -> dict:
    return json.loads(CATALOG.read_text()) if CATALOG.exists() else {}


def write_catalog(catalog: dict) -> None:
    CATALOG.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n")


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


def describe_change(dataset: Dataset, old_rows: list[dict[str, str]] | None, result, previous: dict) -> str:
    """One line for the pull request: what an update changes in a dataset."""
    if old_rows is None:
        return f"- **{dataset.title}**: new, edition {result.edition}, {len(result.rows):,} rows"
    key = lambda row: tuple(row.get(name, "") for name in dataset.key)  # noqa: E731
    before = {key(row): row for row in old_rows}
    after = {key(row): row for row in result.rows}
    added = len(after.keys() - before.keys())
    removed = len(before.keys() - after.keys())
    changed = sum(1 for k in after.keys() & before.keys() if after[k] != before[k])
    return (
        f"- **{dataset.title}**: edition {previous.get('edition', '?')} to {result.edition}, "
        f"{len(old_rows):,} to {len(result.rows):,} rows ({added:,} added, {removed:,} removed, {changed:,} changed)"
    )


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
        problems = checks.validate(dataset, result.rows, others, previous.get("rows"))
        if problems:
            print(f"FAIL {dataset.name}:")
            for problem in problems:
                print(f"  {problem}")
            failed = True
            continue

        built[dataset.name] = result.rows
        data = to_csv(dataset, result.rows)
        digest = hashlib.sha256(data).hexdigest()
        changed = digest != previous.get("sha256")
        if changed:
            summary.append(describe_change(dataset, read_csv(dataset), result, previous))
            path = ROOT / dataset.path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        catalog[dataset.name] = {
            "edition": result.edition,
            "rows": len(result.rows),
            "bytes": len(data),
            "sha256": digest,
            "source_files": result.source_files,
            "checked": today,
            "changed": today if changed else previous.get("changed", today),
        }
        print(f"{'NEW ' if changed else 'SAME'} {dataset.name}: edition {result.edition}, {len(result.rows)} rows")

    write_catalog(catalog)
    docs.write(ROOT, ALL, catalog)
    if os.environ.get("SUMMARY_FILE"):
        pathlib.Path(os.environ["SUMMARY_FILE"]).write_text("\n".join(summary) + "\n" if summary else "")
    return 1 if failed else 0


def check() -> int:
    catalog = read_catalog()
    problems: list[str] = []
    loaded: dict[str, list[dict[str, str]]] = {}

    for dataset in ALL:
        rows = read_csv(dataset)
        if rows is None:
            if dataset.name in catalog:
                problems.append(f"{dataset.name}: the catalog lists it and {dataset.path} is missing")
            continue
        loaded[dataset.name] = rows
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
    print(f"{len(loaded)} datasets checked, {len(problems)} problems")
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("build", "check", "docs"):
        print(__doc__)
        return 2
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
