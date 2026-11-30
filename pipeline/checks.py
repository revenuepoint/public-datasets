"""Checks a dataset's rows before they are written and again in CI."""

from __future__ import annotations

import re
from typing import Iterable

from .common import Dataset

Rows = list[dict[str, str]]


class Validator:
    """Checks rows one at a time, so a dataset too large to hold in memory can be
    checked as it is written.

    Feed it every row with add(), then call finish(). Its memory grows only with
    the set of keys it has seen and the distinct values missing from a dataset
    the rows refer to.
    """

    def __init__(self, dataset: Dataset, others: dict[str, Rows], previous_rows: int | None = None) -> None:
        self.dataset = dataset
        self.previous_rows = previous_rows
        self.names = [column.name for column in dataset.columns]
        self.columns = [
            (column.name, re.compile(column.pattern).fullmatch if column.pattern else None, column.optional)
            for column in dataset.columns
        ]
        self.count = 0
        self.wrong_columns: str | None = None
        # column -> [how many bad values, the first one's line, the first one's value]
        self.bad: dict[str, list] = {name: [0, 0, ""] for name in self.names}
        self.seen: set = set()
        self.duplicates = 0
        # (column, other, other_column, the other's values or None when it is unavailable, missing values)
        self.references: list[tuple[str, str, str, set[str] | None, set[str]]] = []
        for column, (other, other_column) in dataset.references.items():
            known = {row[other_column] for row in others[other]} if other in others else None
            self.references.append((column, other, other_column, known, set()))

    def add(self, row: dict[str, str]) -> None:
        if self.wrong_columns is not None:
            return
        if self.count == 0 and list(row.keys()) != self.names:
            self.wrong_columns = f"columns are {list(row.keys())}, expected {self.names}"
            return
        self.count += 1
        line = self.count + 1
        for name, matches, optional in self.columns:
            value = row[name]
            if value == "":
                good = optional
            elif matches and not matches(value):
                good = False
            else:
                good = value == value.strip() and "\n" not in value
            if not good:
                bad = self.bad[name]
                if not bad[0]:
                    bad[1], bad[2] = line, value
                bad[0] += 1

        key = self.dataset.key
        # A one-column key is kept as its value: a tuple per row would double the memory.
        value = row[key[0]] if len(key) == 1 else tuple(row[name] for name in key)
        if value in self.seen:
            self.duplicates += 1
        else:
            self.seen.add(value)

        for column, _, _, known, missing in self.references:
            if known is not None and row[column] and row[column] not in known:
                missing.add(row[column])

    def finish(self) -> list[str]:
        """Returns one message per problem. An empty list means the rows may be published."""
        if self.wrong_columns is not None:
            return [self.wrong_columns]
        if not self.count:
            return ["no rows"]
        dataset, count, previous_rows = self.dataset, self.count, self.previous_rows
        problems: list[str] = []

        if not dataset.min_rows <= count <= dataset.max_rows:
            problems.append(f"{count} rows, outside the expected {dataset.min_rows} to {dataset.max_rows}")
        if previous_rows and abs(count - previous_rows) > previous_rows * dataset.max_change:
            problems.append(
                f"{count} rows, more than {dataset.max_change:.0%} away from the {previous_rows} published now"
            )

        for name in self.names:
            number, line, value = self.bad[name]
            if number:
                problems.append(f"{name}: {number} bad values, first on line {line}: {value!r}")

        if self.duplicates:
            problems.append(f"{self.duplicates} rows repeat the key {dataset.key}")

        for column, other, other_column, known, missing in self.references:
            if known is None:
                problems.append(f"{column}: the dataset {other} it refers to is not available")
                continue
            if len(missing) > dataset.allowed_missing.get(column, 0):
                values = sorted(missing)
                problems.append(f"{column}: {len(values)} values are not in {other}.{other_column}, such as {values[:5]}")

        return problems


def validate(
    dataset: Dataset, rows: Iterable[dict[str, str]], others: dict[str, Rows], previous_rows: int | None = None
) -> list[str]:
    """Returns one message per problem. An empty list means the rows may be published."""
    validator = Validator(dataset, others, previous_rows)
    for row in rows:
        validator.add(row)
    return validator.finish()
