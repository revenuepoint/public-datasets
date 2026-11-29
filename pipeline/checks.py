"""Checks a dataset's rows before they are written and again in CI."""

from __future__ import annotations

import re

from .common import Dataset

Rows = list[dict[str, str]]


def validate(dataset: Dataset, rows: Rows, others: dict[str, Rows], previous_rows: int | None = None) -> list[str]:
    """Returns one message per problem. An empty list means the rows may be published."""
    problems: list[str] = []
    names = [column.name for column in dataset.columns]

    if not rows:
        return ["no rows"]
    if list(rows[0].keys()) != names:
        return [f"columns are {list(rows[0].keys())}, expected {names}"]

    if not dataset.min_rows <= len(rows) <= dataset.max_rows:
        problems.append(f"{len(rows)} rows, outside the expected {dataset.min_rows} to {dataset.max_rows}")
    if previous_rows and abs(len(rows) - previous_rows) > previous_rows * dataset.max_change:
        problems.append(
            f"{len(rows)} rows, more than {dataset.max_change:.0%} away from the {previous_rows} published now"
        )

    for column in dataset.columns:
        pattern = re.compile(column.pattern) if column.pattern else None
        bad = []
        for number, row in enumerate(rows, start=2):
            value = row[column.name]
            if value == "":
                if not column.optional:
                    bad.append((number, value))
            elif pattern and not pattern.fullmatch(value):
                bad.append((number, value))
            elif value != value.strip() or "\n" in value:
                bad.append((number, value))
        if bad:
            line, value = bad[0]
            problems.append(f"{column.name}: {len(bad)} bad values, first on line {line}: {value!r}")

    seen: set[tuple[str, ...]] = set()
    duplicates = 0
    for row in rows:
        key = tuple(row[name] for name in dataset.key)
        duplicates += key in seen
        seen.add(key)
    if duplicates:
        problems.append(f"{duplicates} rows repeat the key {dataset.key}")

    for column, (other, other_column) in dataset.references.items():
        if other not in others:
            problems.append(f"{column}: the dataset {other} it refers to is not available")
            continue
        known = {row[other_column] for row in others[other]}
        missing = sorted({row[column] for row in rows if row[column] and row[column] not in known})
        if len(missing) > dataset.allowed_missing.get(column, 0):
            problems.append(f"{column}: {len(missing)} values are not in {other}.{other_column}, such as {missing[:5]}")

    return problems
