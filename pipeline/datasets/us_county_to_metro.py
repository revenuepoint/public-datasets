"""The metropolitan or micropolitan area each county belongs to, from OMB's delineation files."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

from ..common import Column, Dataset, Fetch, Result

FILES = "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/"
PAGE = "https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html"
SHEET = "xl/worksheets/sheet1.xml"
STRINGS = "xl/sharedStrings.xml"
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
HEADER = [
    "CBSA Code",
    "Metropolitan Division Code",
    "CSA Code",
    "CBSA Title",
    "Metropolitan/Micropolitan Statistical Area",
    "Metropolitan Division Title",
    "CSA Title",
    "County/County Equivalent",
    "State Name",
    "FIPS State Code",
    "FIPS County Code",
    "Central/Outlying County",
]
MONTHS = [
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
    "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
]
TYPES = {"Metropolitan Statistical Area": "Metropolitan", "Micropolitan Statistical Area": "Micropolitan"}
ROLES = ("Central", "Outlying")
NOTES = ("Note:", "Source:")


def latest_file(fetch: Fetch) -> tuple[str, str]:
    """Finds the newest delineation year whose delineation-files folder lists list1_<year>.xlsx.

    The Census Bureau adds a folder for each year OMB issues delineations.
    Returns the year and the file's URL. Years whose folders hold older .xls
    files, or no delineation-files folder, are passed over. A newer year that
    names its list1 .xlsx file another way, as 2018 named list1_Sep_2018.xls,
    stops the build so the dataset does not stay on an older edition.
    """
    listing = fetch(FILES).decode("utf-8", "replace")
    years = sorted(set(re.findall(r'href="((?:19|20)\d\d)/"', listing)), reverse=True)
    for year in years:
        folder = f"{FILES}{year}/"
        if 'href="delineation-files/"' not in fetch(folder).decode("utf-8", "replace"):
            continue
        name = f"list1_{year}.xlsx"
        files = fetch(f"{folder}delineation-files/").decode("utf-8", "replace")
        if f'href="{name}"' in files:
            return year, f"{folder}delineation-files/{name}"
        others = re.findall(r'href="(list1[^"/]*\.xlsx)"', files, re.IGNORECASE)
        if others:
            raise RuntimeError(
                f"{folder}delineation-files/ lists {others} and no {name}: check the new file and the file name "
                "the build looks for"
            )
    raise RuntimeError(f"no delineation-files folder under {FILES} lists a list1_<year>.xlsx file")


def _text(node: ET.Element) -> str:
    """The text of a shared string or an inline string: one <t>, or the <t> of each formatted run.

    Phonetic hints (<rPh>) are left out.
    """
    parts = []
    for child in node:
        if child.tag == f"{MAIN}t":
            parts.append(child.text or "")
        elif child.tag == f"{MAIN}r":
            parts += [t.text or "" for t in child.findall(f"{MAIN}t")]
    return "".join(parts)


def _column(reference: str) -> int:
    """Turns a cell reference such as K12 into its zero-based column, 10."""
    letters = re.match(r"[A-Z]+", reference)
    if not letters:
        raise RuntimeError(f"unexpected cell reference {reference!r}")
    number = 0
    for letter in letters.group():
        number = number * 26 + ord(letter) - ord("A") + 1
    return number - 1


def _member(bundle: zipfile.ZipFile, name: str) -> ET.Element:
    """Reads and parses one XML file of the workbook, naming the file when it is damaged."""
    try:
        return ET.fromstring(bundle.read(name))
    except (zipfile.BadZipFile, zlib.error, EOFError) as error:
        raise RuntimeError(f"the workbook's {name} cannot be unpacked: {error}") from error
    except ET.ParseError as error:
        raise RuntimeError(f"the workbook's {name} is not well-formed XML: {error}") from error


def read_sheet(workbook: bytes) -> list[list[str]]:
    """Reads the first worksheet of an .xlsx workbook into rows of text, with surrounding spaces stripped.

    A cell holds a shared string (t="s"), an inline string (t="inlineStr") or
    its value as written. A missing cell, and a row the sheet leaves out,
    become empty values, so each value keeps its column.
    """
    try:
        bundle = zipfile.ZipFile(io.BytesIO(workbook))
    except zipfile.BadZipFile as error:
        raise RuntimeError(f"the file is not an .xlsx workbook: {error}") from error
    with bundle:
        names = bundle.namelist()
        if SHEET not in names:
            raise RuntimeError(f"the workbook has no {SHEET}, only {names}")
        strings = []
        if STRINGS in names:
            strings = [_text(item) for item in _member(bundle, STRINGS).iter(f"{MAIN}si")]
        sheet = _member(bundle, SHEET)

    rows: list[list[str]] = []
    for line in sheet.iter(f"{MAIN}row"):
        number = int(line.get("r") or len(rows) + 1)
        while len(rows) < number - 1:
            rows.append([])
        values: list[str] = []
        for cell in line.iter(f"{MAIN}c"):
            reference = cell.get("r")
            index = _column(reference) if reference else len(values)
            kind = cell.get("t")
            if kind == "inlineStr":
                inline = cell.find(f"{MAIN}is")
                value = "" if inline is None else _text(inline)
            else:
                found = cell.find(f"{MAIN}v")
                value = "" if found is None or found.text is None else found.text
                if kind == "s":
                    if not re.fullmatch(r"[0-9]+", value) or int(value) >= len(strings):
                        raise RuntimeError(
                            f"cell {reference or index}: shared string {value!r} is not among the "
                            f"{len(strings)} in {STRINGS}"
                        )
                    value = strings[int(value)]
            values += [""] * (index + 1 - len(values))
            values[index] = value.strip()
        rows.append(values)
    return rows


def edition(title: str) -> str:
    """Reads the delineation month at the end of the title row, such as JULY 2023, as 2023-07."""
    found = re.search(r"\b([A-Za-z]+),? (\d{4})\s*$", title)
    if not found or found.group(1).upper() not in MONTHS:
        raise RuntimeError(f"the title row {title!r} does not end with a month and year, such as JULY 2023")
    return f"{found.group(2)}-{MONTHS.index(found.group(1).upper()) + 1:02d}"


def shape(rows: list[list[str]]) -> tuple[str, list[dict[str, str]]]:
    """Turns the sheet's rows into one row per county. Returns the edition and the rows in code order.

    Row 1 describes the table, row 2 is its title and row 3 its header. The
    county rows run to the first blank row or note, and only blank rows and
    rows starting Note: or Source: may follow them.
    """
    if len(rows) < 3:
        raise RuntimeError(f"the sheet has {len(rows)} rows, and the build expects a description, a title and a header")
    title = rows[1][0] if rows[1] else ""
    month = edition(title)
    header = rows[2][: len(HEADER)] + [""] * (len(HEADER) - len(rows[2]))
    if header != HEADER or any(rows[2][len(HEADER):]):
        raise RuntimeError(f"row 3 is {rows[2]}, and the build expects the header {HEADER}")

    counties = []
    ended = False
    for number, values in enumerate(rows[3:], start=4):
        first = values[0] if values else ""
        if not any(values) or first.startswith(NOTES):
            ended = True
            continue
        if ended:
            raise RuntimeError(f"row {number} follows the blank row or notes that end the county rows: {values}")
        if any(values[len(HEADER):]):
            raise RuntimeError(f"row {number} has values past the {len(HEADER)} columns of the header: {values}")
        line = dict(zip(HEADER, values + [""] * (len(HEADER) - len(values))))
        state, county = line["FIPS State Code"], line["FIPS County Code"]
        if not re.fullmatch(r"\d{2}", state) or not re.fullmatch(r"\d{3}", county):
            raise RuntimeError(
                f"row {number}: state code {state!r} and county code {county!r}, expected 2 and 3 digits"
            )
        kind = line["Metropolitan/Micropolitan Statistical Area"]
        if kind not in TYPES:
            raise RuntimeError(f"row {number}: unexpected area type {kind!r}")
        if line["Central/Outlying County"] not in ROLES:
            raise RuntimeError(f"row {number}: unexpected county role {line['Central/Outlying County']!r}")
        for code, name in (("Metropolitan Division Code", "Metropolitan Division Title"), ("CSA Code", "CSA Title")):
            if bool(line[code]) != bool(line[name]):
                raise RuntimeError(
                    f"row {number}: {code} {line[code]!r} and {name} {line[name]!r} must both be set or both empty"
                )
        counties.append(
            {
                "county_fips": state + county,
                "cbsa_code": line["CBSA Code"],
                "cbsa_type": TYPES[kind],
                "metro_division_code": line["Metropolitan Division Code"],
                "metro_division_title": line["Metropolitan Division Title"],
                "csa_code": line["CSA Code"],
                "csa_title": line["CSA Title"],
                "county_role": line["Central/Outlying County"],
            }
        )
    counties.sort(key=lambda row: row["county_fips"])
    return month, counties


def build(fetch: Fetch) -> Result:
    _, url = latest_file(fetch)
    month, rows = shape(read_sheet(fetch(url)))
    return Result(edition=month, rows=rows, source_files=[url])


TITLE = r"[^,]+(, [^,]+)*, [A-Z]{2}(-[A-Z]{2})*"

DATASET = Dataset(
    name="us-county-to-metro",
    title="US county to metro area",
    summary="The metropolitan or micropolitan statistical area each county belongs to, with its metropolitan "
    "division and combined statistical area, and whether the county is central or outlying in its area.",
    source="US Census Bureau: Core-Based Statistical Area delineation files",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Every few years, when OMB revises the delineations (most recently 2018, 2020 and 2023)",
    key=["county_fips"],
    min_rows=1700,
    max_rows=2200,
    references={"county_fips": ("us-counties", "county_fips"), "cbsa_code": ("us-metro-areas", "cbsa_code")},
    columns=[
        Column("county_fips", "Five-digit FIPS code: the state's two digits, then the county's three.", r"\d{5}"),
        Column(
            "cbsa_code",
            "Five-digit code of the metropolitan or micropolitan area. Its name, size and center point are in "
            "[us-metro-areas](../us-metro-areas/).",
            r"\d{5}",
        ),
        Column(
            "cbsa_type",
            "Metropolitan or Micropolitan, written as in [us-metro-areas](../us-metro-areas/).",
            r"Metropolitan|Micropolitan",
        ),
        Column(
            "metro_division_code",
            "Five-digit code of the metropolitan division the county is in. In the 2023-07 edition, 13 "
            "metropolitan areas are split into 37 divisions that hold 139 counties. Empty for every other county.",
            r"\d{5}",
            optional=True,
        ),
        Column(
            "metro_division_title",
            "Name of that division, such as Boston, MA. Empty when the code is empty.",
            TITLE,
            optional=True,
        ),
        Column(
            "csa_code",
            "Three-digit code of the combined statistical area the county's area belongs to. Empty when it "
            "belongs to none, as for 574 of the 1,915 counties in the 2023-07 edition.",
            r"\d{3}",
            optional=True,
        ),
        Column(
            "csa_title",
            "Name of that combined statistical area, such as Boston-Worcester-Providence, MA-RI-NH. Empty when "
            "the code is empty.",
            TITLE,
            optional=True,
        ),
        Column(
            "county_role", "Central or Outlying: OMB's designation of the county within its area.", r"Central|Outlying"
        ),
    ],
    notes=[
        "The Office of Management and Budget (OMB) issues the delineations, and the Census Bureau publishes "
        "them as the file this dataset is built from.",
        "Only counties inside a metropolitan or micropolitan area have a row. A county with no row is outside "
        "every one of them. The 2023-07 edition has rows for 1,915 counties, and every other county in "
        "[us-counties](../us-counties/) has none.",
        "Join `cbsa_code` to [us-metro-areas](../us-metro-areas/) for the area's name, size and center point, "
        "and `county_fips` to [us-counties](../us-counties/) for the county's name, state and size.",
        "[us-zip-to-metro](../us-zip-to-metro/) starts from ZIP codes and splits each one across areas by "
        "HUD's shares of its addresses. Here a whole county belongs to one area, as OMB delineates it.",
        "Connecticut is listed by its nine planning regions (codes 09110 to 09190), as in "
        "[us-counties](../us-counties/).",
        "Open the file with the code columns as text. A spreadsheet that reads them as numbers turns 01001 into 1001.",
    ],
    build=build,
)
