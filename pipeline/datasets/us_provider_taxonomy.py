"""NUCC's Health Care Provider Taxonomy Code Set."""

from __future__ import annotations

import csv
import io
import re
import urllib.parse

from ..common import Column, Dataset, Fetch, Result

CODE_SET = "https://www.nucc.org/index.php/code-sets-mainmenu-41/provider-taxonomy-mainmenu-40"
PAGE = f"{CODE_SET}/csv-mainmenu-57"
HEADER = ["Code", "Grouping", "Classification", "Specialization", "Definition", "Notes", "Display Name", "Section"]
NAMES = ["code", "grouping", "classification", "specialization", "definition", "notes", "display_name", "section"]
LINE_BREAK = re.compile(r"\r\n|\r|\n")


def edition(number: str) -> str:
    """Turns the version in a file name into NUCC's version: 261 is 26.1 and 100 is 10.0."""
    return f"{int(number[:-1])}.{number[-1]}"


def latest_file(fetch: Fetch) -> tuple[str, str]:
    """Finds the newest version's CSV on NUCC's CSV page.

    The page links every version as nucc_taxonomy_<version without its dot>.csv.
    Returns the edition and the file's URL. The numbers compare as integers, so
    261 (version 26.1) beats 91 (version 9.1).
    """
    page = fetch(PAGE).decode("utf-8", "replace")
    links = re.findall(r'href="([^"?]*/nucc_taxonomy_(\d{2,})\.csv)"', page)
    if not links:
        raise RuntimeError(f"no nucc_taxonomy_<version>.csv link on {PAGE}")
    href, number = max(links, key=lambda link: int(link[1]))
    return edition(number), urllib.parse.urljoin(PAGE, href)


def clean(value: str) -> str:
    """Strips a value and turns each line break inside it into one space."""
    return LINE_BREAK.sub(" ", value).strip()


def read(url: str, raw: bytes) -> list[dict[str, str]]:
    """Reads NUCC's file into rows in code order.

    The file is UTF-8. A byte-order mark at its start is dropped.
    """
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise RuntimeError(f"{url} is not UTF-8: {error}") from error
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if header != HEADER:
        raise RuntimeError(f"{url}: the columns are {header}, and the build expects the {len(HEADER)} columns {HEADER}")
    rows = []
    for values in reader:
        if not values:
            continue
        if len(values) != len(HEADER):
            raise RuntimeError(f"{url} line {reader.line_num}: {len(values)} values, expected {len(HEADER)}")
        rows.append(dict(zip(NAMES, (clean(value) for value in values))))
    rows.sort(key=lambda row: row["code"])
    return rows


def build(fetch: Fetch) -> Result:
    version, url = latest_file(fetch)
    return Result(edition=version, rows=read(url, fetch(url)), source_files=[url])


DATASET = Dataset(
    name="us-provider-taxonomy",
    title="US health care provider taxonomy codes",
    summary="The Health Care Provider Taxonomy Code Set that the National Uniform Claim Committee (NUCC) "
    "maintains: one row for each 10-character code that names a provider's type and area of practice, with "
    "its grouping, classification, specialization, definition and display name.",
    source="National Uniform Claim Committee: Health Care Provider Taxonomy Code Set",
    source_url=CODE_SET,
    license="Copyright American Medical Association. Commercial use, including sales or licensing, "
    "needs a license from nucc.org",
    cadence="Twice a year, effective January 1 and July 1",
    key=["code"],
    min_rows=800,
    max_rows=1100,
    columns=[
        Column("code", "Ten-character taxonomy code: nine digits or capital letters, then X.", r"[0-9A-Z]{9}X"),
        Column("grouping", "The broadest level of the code set, such as Allopathic & Osteopathic Physicians or Hospitals."),
        Column("classification", "The provider type within the grouping, such as Internal Medicine."),
        Column(
            "specialization",
            "The area of practice within the classification, such as Cardiovascular Disease. Empty for a code "
            "that stands for the whole classification.",
            optional=True,
        ),
        Column(
            "definition",
            "NUCC's definition of the provider type. Paragraphs in a few definitions are separated by the "
            "HTML tag `<br/>`, as in the source. Empty for a few codes.",
            optional=True,
        ),
        Column(
            "notes",
            "NUCC's sources for the definition and its dated history of changes. Paragraphs are separated by "
            "the HTML tag `<br/>`, as in the source. Empty for many codes.",
            optional=True,
        ),
        Column("display_name", "NUCC's short name for the code, such as Cardiovascular Disease Physician."),
        Column(
            "section",
            "Individual or Non-Individual. Non-Individual holds organizations such as hospitals, agencies, "
            "laboratories and suppliers. The group practice codes 193200000X Multi-Specialty and 193400000X "
            "Single Specialty are filed under Individual.",
            r"Individual|Non-Individual",
        ),
    ],
    notes=[
        "Every provider's record in NPPES, the National Plan and Provider Enumeration System that issues "
        "National Provider Identifiers (NPIs), lists one or more of these codes in its taxonomy field. Health "
        "care claims carry them to name the billing, rendering or referring provider's specialty.",
        "A code stands for a grouping, a classification within it and, when the specialization is filled, a "
        "specialization within that. 207RC0000X is the grouping Allopathic & Osteopathic Physicians, the "
        "classification Internal Medicine and the specialization Cardiovascular Disease, with the display name "
        "Cardiovascular Disease Physician. 207R00000X is Internal Medicine with no specialization.",
        "Definitions run to about 2,000 characters and notes to about 1,400, so a spreadsheet may show a long "
        "cell cut short. A CSV reader gets every character.",
        "The American Medical Association holds the copyright to the code set. NUCC's CSV page states that "
        "commercial use, including sales or licensing, needs a license obtained from nucc.org. This dataset "
        "is not in the public domain, unlike the government datasets in this repository.",
        "A version's number names the year and half in which it takes effect: 25.0 took effect January 1, "
        "2025 and 26.1 July 1, 2026. NUCC sometimes keeps one version in effect for two periods: 25.1 covered "
        "July 2025 and January 2026, so there is no version 26.0.",
        "Rows are in code order. NUCC's file lists them by grouping.",
    ],
    build=build,
)
