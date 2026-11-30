"""Shared pieces: downloading, reading Census files, and the Dataset type."""

from __future__ import annotations

import csv
import io
import re
import time
import urllib.request
import zipfile
from dataclasses import dataclass, field
from typing import Callable, Iterator

USER_AGENT = "public-datasets-builder"
GAZETTEER = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"

# A download function: fetch(url, headers=None, data=None, info=None, method=None) -> bytes.
# Builds receive it as an argument, so tests can hand them saved files instead.
Fetch = Callable[..., bytes]


def fetch(
    url: str,
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
    info: dict[str, str] | None = None,
    method: str | None = None,
    tries: int = 4,
) -> bytes:
    """Downloads a URL, retrying on a failed connection or a server error.

    With data it sends a POST request, and method="HEAD" asks for the headers
    alone. With info it stores the response's Last-Modified header in
    info["last-modified"] when the server sends one.
    """
    request = urllib.request.Request(
        url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})}, method=method
    )
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = response.read()
                if info is not None and response.headers.get("Last-Modified"):
                    info["last-modified"] = response.headers["Last-Modified"]
                return body
        except Exception as error:  # noqa: BLE001 - every failure gets the same retry
            status = getattr(error, "code", None)
            if attempt == tries or (status is not None and status < 500 and status != 429):
                raise RuntimeError(f"could not download {url}: {error}") from error
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


@dataclass
class Column:
    name: str
    description: str
    # A regular expression every value must match in full. None accepts any text.
    pattern: str | None = None
    # Whether an empty value is allowed.
    optional: bool = False


@dataclass
class Result:
    edition: str
    # A list, or for a release dataset an iterator that yields one row at a
    # time, so the build never holds every row at once.
    rows: list[dict[str, str]] | Iterator[dict[str, str]]
    # The files this edition was built from, for the catalog and the dataset page.
    source_files: list[str] = field(default_factory=list)


@dataclass
class Dataset:
    name: str
    title: str
    summary: str
    source: str
    source_url: str
    license: str
    cadence: str
    key: list[str]
    columns: list[Column]
    build: Callable[[Fetch], Result]
    # The row count must stay inside this range. It catches a truncated download
    # and a source that changed shape.
    min_rows: int = 1
    max_rows: int = 10_000_000
    # The row count may move this far from the published edition in one update.
    max_change: float = 0.10
    # column -> (dataset, column): every value must exist in the other dataset.
    references: dict[str, tuple[str, str]] = field(default_factory=dict)
    # column -> how many distinct values may be absent from the dataset it refers
    # to. For sources that cover places the other dataset leaves out.
    allowed_missing: dict[str, int] = field(default_factory=dict)
    # Environment variables the build needs. A build is skipped while one is unset.
    secrets: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # "repo" keeps the CSV in the repository. "release" is for a CSV over
    # GitHub's 100 MB file limit: the build writes it gzip-compressed to dist/,
    # each GitHub release attaches it, and the repository keeps its checksum,
    # row count and page.
    storage: str = "repo"

    @property
    def path(self) -> str:
        return f"datasets/{self.name}/{self.name}.csv"

    @property
    def file(self) -> str:
        """The name of a release dataset's file in dist/ and on each release."""
        return f"{self.name}.csv.gz"


def latest_gazetteer(fetch_url: Fetch, kind: str) -> tuple[str, str]:
    """Finds the newest Census Gazetteer edition that has a national file of this kind.

    Returns the year and the file's URL. The Census Bureau adds a folder each
    year, so the monthly job picks up a new edition without a code change.
    """
    listing = fetch_url(GAZETTEER).decode("utf-8", "replace")
    years = sorted(set(re.findall(r'href="(20\d\d)_Gazetteer/"', listing)), reverse=True)
    for year in years:
        folder = f"{GAZETTEER}{year}_Gazetteer/"
        name = f"{year}_Gaz_{kind}_national.zip"
        if name in fetch_url(folder).decode("utf-8", "replace"):
            return year, folder + name
    raise RuntimeError(f"no Gazetteer edition lists a national {kind} file")


def read_gazetteer(archive: bytes) -> list[dict[str, str]]:
    """Reads the one text file inside a Gazetteer zip into rows.

    Editions through 2024 are tab-delimited and later ones use "|". Every value
    stays text, which keeps the leading zeros on codes such as 01001.
    """
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        names = [n for n in bundle.namelist() if n.lower().endswith(".txt")]
        if len(names) != 1:
            raise RuntimeError(f"expected one text file in the Gazetteer zip, found {names}")
        raw = bundle.read(names[0])
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    delimiter = "|" if "|" in text.splitlines()[0] else "\t"
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = [h.strip() for h in next(reader)]
    return [dict(zip(header, (value.strip() for value in line))) for line in reader if line]


def decimal(value: str) -> str:
    """Normalizes a number's text so that 30.50 and 30.5 compare equal between editions."""
    if value == "":
        return ""
    text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
