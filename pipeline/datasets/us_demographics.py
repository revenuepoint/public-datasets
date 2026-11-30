"""Population and income by ZIP Code Tabulation Area and by county, from the
American Community Survey's five-year estimates."""

from __future__ import annotations

import io
import re

from ..common import Column, Dataset, Fetch, Result

SUMMARY_FILE = "https://www2.census.gov/programs-surveys/acs/summary_file/"
PAGE = "https://www.census.gov/programs-surveys/acs/data/summary-file.html"
# A folder that answers one of these holds no released edition yet: in November
# 2026 the 2025 five-year folder answers 401.
NOT_RELEASED = (401, 403, 404)
# The start of a GEO_ID names its geography type, and five digits follow.
GEOGRAPHIES = {"860Z200US": "zcta", "0500000US": "county_fips"}
# The Census's estimate codes for no estimate: too few sample cases to compute one
# (or a five-year median whose margin of error exceeds it), not applicable, and
# too few to display for the geography.
NO_ESTIMATE = {"-666666666", "-888888888", "-999999999"}
NUMBER = r"\d+(\.\d+)?"

# column -> the table and the estimates it is built from. Two or more are added together.
SOURCES = {
    "population": ("B01003", ["B01003_E001"]),
    "households": ("B11001", ["B11001_E001"]),
    "median_household_income": ("B19013", ["B19013_E001"]),
    "per_capita_income": ("B19301", ["B19301_E001"]),
    "median_age": ("B01002", ["B01002_E001"]),
    "median_home_value": ("B25077", ["B25077_E001"]),
    "poverty_status_population": ("B17001", ["B17001_E001"]),
    "population_below_poverty": ("B17001", ["B17001_E002"]),
    "adults_25_and_over": ("B15003", ["B15003_E001"]),
    # Bachelor's, master's, professional school and doctorate degrees.
    "adults_with_bachelors_or_higher": ("B15003", ["B15003_E022", "B15003_E023", "B15003_E024", "B15003_E025"]),
}
# Every geography in a table must also be in this one, which lists the rows.
BASE = "B01003"
# (table, key column) -> the share of BASE's codes the table may lack. Every
# other table must hold every code. The per capita income table leaves out some
# small ZIP areas: 475 of 33,772 in 2019-2023 and 469 in 2020-2024.
MAY_LACK = {("B19301", "zcta"): 0.02}
TABLES: dict[str, list[str]] = {}
for _table, _variables in SOURCES.values():
    TABLES.setdefault(_table, []).extend(_variables)


def folder(year: str) -> str:
    return f"{SUMMARY_FILE}{year}/table-based-SF/data/5YRData/"


def file_name(year: str, table: str) -> str:
    return f"acsdt5y{year}-{table.lower()}.dat"


def http_status(error: BaseException) -> int | None:
    """The HTTP status behind a failed download, which the pipeline's fetch keeps as the cause."""
    while error is not None:
        if isinstance(getattr(error, "code", None), int):
            return error.code
        error = error.__cause__
    return None


def latest_year(fetch: Fetch) -> str:
    """Finds the newest year whose five-year folder is released and lists every table.

    The Census adds a folder each year to the summary file listing, and the
    five-year folder in it stays closed until the release, so the monthly job
    picks up a new edition without a code change. A released year whose folder
    later answers 403 or 404 is skipped as well, and the build then returns
    the edition before it. The update's pull request then shows the edition
    going back, such as "edition 2020-2024 to 2019-2023".
    """
    listing = fetch(SUMMARY_FILE).decode("utf-8", "replace")
    years = sorted(set(re.findall(r'href="((?:19|20)\d\d)/"', listing)), reverse=True)
    if not years:
        raise RuntimeError(f"no year folders on {SUMMARY_FILE}")
    passed = []
    for year in years:
        try:
            page = fetch(folder(year)).decode("utf-8", "replace")
        except Exception as error:  # noqa: BLE001 - only a closed or absent folder is skipped
            status = http_status(error)
            if status not in NOT_RELEASED:
                raise
            passed.append(f"{year} answers {status}")
            continue
        missing = [table for table in TABLES if f'href="{file_name(year, table)}"' not in page]
        if not missing:
            return year
        passed.append(f"{year} lacks {', '.join(missing)}")
    raise RuntimeError(
        f"no year on {SUMMARY_FILE} has a released five-year folder with the tables {', '.join(TABLES)}: "
        + "; ".join(passed)
    )


def estimate(value: str, where: str) -> str:
    """Keeps a published estimate as its text and turns a no-estimate code into an empty value."""
    if value in NO_ESTIMATE:
        return ""
    if not re.fullmatch(NUMBER, value):
        raise RuntimeError(f"{where}: {value!r} is neither a number nor a code for a missing estimate")
    return value


def read_table(raw: bytes, url: str, variables: list[str]) -> dict[str, dict[str, dict[str, str]]]:
    """Reads one table's file and keeps the ZIP areas and counties.

    Returns {key column: {code: {variable: estimate}}}. The file holds every
    geography the Census tabulates, and rows of other types are skipped.
    """
    text = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline="")
    header = text.readline().rstrip("\r\n").split("|")
    absent = [name for name in variables if name not in header]
    if header[0] != "GEO_ID" or absent:
        raise RuntimeError(f"{url}: the header is {header[:8]}, and the build expects GEO_ID first and {variables}")
    positions = [header.index(name) for name in variables]
    found: dict[str, dict[str, dict[str, str]]] = {key: {} for key in GEOGRAPHIES.values()}
    for number, line in enumerate(text, 2):
        values = line.rstrip("\r\n").split("|")
        key = GEOGRAPHIES.get(values[0][:9])
        if key is None:
            continue
        if len(values) != len(header):
            raise RuntimeError(f"{url} line {number}: {len(values)} values, expected {len(header)}")
        code = values[0][9:]
        if not re.fullmatch(r"\d{5}", code):
            raise RuntimeError(f"{url} line {number}: GEO_ID {values[0]} does not end in five digits")
        if code in found[key]:
            raise RuntimeError(f"{url} line {number}: GEO_ID {values[0]} appears twice")
        found[key][code] = {
            name: estimate(values[i], f"{url} line {number}, {name}") for name, i in zip(variables, positions)
        }
    return found


def total(parts: list[str]) -> str:
    """Adds counts. The sum is empty when any part is."""
    if any(part == "" for part in parts):
        return ""
    if not all(re.fullmatch(r"\d+", part) for part in parts):
        raise RuntimeError(f"cannot add {parts}: a count is not a whole number")
    return str(sum(int(part) for part in parts))


_SEEN: dict[Fetch, tuple[str, list[str], dict[str, list[dict[str, str]]]]] = {}


def download(fetch: Fetch) -> tuple[str, list[str], dict[str, list[dict[str, str]]]]:
    """Downloads each table once and shapes the rows of both datasets.

    Returns the year, the files read and {key column: rows}. The two datasets
    share one download per run. One table's file is in memory at a time: the
    largest, B17001, is about 120 MB.
    """
    if fetch in _SEEN:
        return _SEEN[fetch]
    year = latest_year(fetch)
    urls = []
    tables = {}
    for table, variables in TABLES.items():
        url = folder(year) + file_name(year, table)
        urls.append(url)
        raw = fetch(url)
        tables[table] = read_table(raw, url, variables)
        # Let the file go before the next one downloads.
        del raw

    shaped = {}
    for key in GEOGRAPHIES.values():
        listed = tables[BASE][key]
        for table, found in tables.items():
            extra = sorted(found[key].keys() - listed.keys())
            if extra:
                raise RuntimeError(f"{table} has {len(extra)} {key} codes that {BASE} lacks, such as {extra[:5]}")
            absent = sorted(listed.keys() - found[key].keys())
            if len(absent) > MAY_LACK.get((table, key), 0) * len(listed):
                raise RuntimeError(
                    f"{table} lacks {len(absent)} of the {len(listed)} {key} codes in {BASE}, such as {absent[:5]}"
                )
        rows = []
        for code in sorted(listed):
            row = {key: code}
            for column, (table, variables) in SOURCES.items():
                values = tables[table][key].get(code)
                if values is None:
                    row[column] = ""
                elif len(variables) == 1:
                    row[column] = values[variables[0]]
                else:
                    row[column] = total([values[name] for name in variables])
            rows.append(row)
        shaped[key] = rows
    _SEEN[fetch] = (year, urls, shaped)
    return _SEEN[fetch]


def edition(year: str) -> str:
    """Names a five-year edition by its period: 2024 is 2020-2024."""
    return f"{int(year) - 4}-{year}"


def build_zip_areas(fetch: Fetch) -> Result:
    year, urls, shaped = download(fetch)
    return Result(edition=edition(year), rows=shaped["zcta"], source_files=urls)


def build_counties(fetch: Fetch) -> Result:
    year, urls, shaped = download(fetch)
    return Result(edition=edition(year), rows=shaped["county_fips"], source_files=urls)


COUNT = r"0|[1-9]\d*"
DOLLARS = r"[1-9]\d*"
NO_VALUE = "Empty when the Census publishes no estimate."


def columns(key: Column, where: str, per_capita_empty: str) -> list[Column]:
    """The columns after the key, the same in both datasets. where names a row,
    such as "ZIP area", and per_capita_empty says when per_capita_income is empty."""
    return [
        key,
        Column("population", "Total population.", COUNT),
        Column("households", "Number of households. A household is everyone who occupies one housing unit.", COUNT),
        Column(
            "median_household_income",
            "Median household income in the past 12 months, in dollars adjusted for inflation to the last "
            "year of the period. 250001 stands for $250,000 or more and 2499 for less than $2,500. " + NO_VALUE,
            DOLLARS,
            optional=True,
        ),
        Column(
            "per_capita_income",
            "Per capita income in the past 12 months, in dollars adjusted for inflation to the last year of "
            f"the period: the total income of the {where}'s residents, including those in group quarters, "
            "divided by its population. " + per_capita_empty,
            COUNT,
            optional=True,
        ),
        Column(
            "median_age",
            "Median age of the population, to the nearest tenth of a year. " + NO_VALUE,
            r"\d{1,3}(\.\d)?",
            optional=True,
        ),
        Column(
            "median_home_value",
            "Median value of owner-occupied homes in dollars: what the owner estimates the home would sell for. "
            "2000001 stands for $2,000,000 or more and 9999 for less than $10,000. " + NO_VALUE,
            DOLLARS,
            optional=True,
        ),
        Column(
            "poverty_status_population",
            "People for whom poverty status is determined: everyone except people in institutions, military "
            "group quarters and college dormitories, and unrelated individuals under 15.",
            COUNT,
        ),
        Column(
            "population_below_poverty",
            "Of poverty_status_population, the people whose income in the past 12 months was below the "
            "poverty level.",
            COUNT,
        ),
        Column("adults_25_and_over", "Population 25 years and over.", COUNT),
        Column(
            "adults_with_bachelors_or_higher",
            "Of adults_25_and_over, the people whose highest degree is a bachelor's, master's, professional "
            "school or doctorate degree: the sum of four estimates, empty when the Census publishes no "
            "estimate for one of them.",
            COUNT,
            optional=True,
        ),
    ]


def notes(rows: str, margins: str) -> list[str]:
    """The notes both datasets share. rows names the rows, such as "ZIP areas"."""
    return [
        "Each value is a five-year estimate: it comes from survey responses collected over the five years "
        "the edition names, such as 2020-2024, and describes the average over that period rather than any "
        "single year. A five-year edition shares four of its years with the one before it.",
        "The file holds counts and no rates. The poverty rate is population_below_poverty divided by "
        "poverty_status_population, and the share of adults with a bachelor's degree or higher is "
        "adults_with_bachelors_or_higher divided by adults_25_and_over. For a group of "
        f"{rows}, add up each count first and divide the sums. Medians and per capita income cannot be "
        "combined that way.",
        "The Census reports a median in the open top or bottom bracket of its distribution as a fixed value: "
        "median_household_income is 250001 for $250,000 or more and 2499 for less than $2,500, and "
        "median_home_value is 2000001 for $2,000,000 or more and 9999 for less than $10,000.",
        "An empty value means the Census published no estimate. It codes -666666666 when too few people "
        "were sampled to compute one or, for a median, when the median's margin of error is larger than "
        "the median itself. It codes -999999999 when too few were sampled to show one for the geography "
        "and -888888888 when an estimate is not applicable or not available. The build turns each of the "
        "three codes into an empty value.",
        f"Margins of error are left out. The estimates come from a sample, and the margin grows as the sample "
        f"shrinks: {margins} Each estimate's margin is in the source file listed under Built from, in the "
        "column whose name has M in place of E, such as B19013_M001 for B19013_E001, median household income.",
    ]


ZIP_AREAS = Dataset(
    name="us-zip-area-demographics",
    title="US ZIP code area population and income",
    summary="Population, households, income, age, home value, poverty and education for each ZIP Code "
    "Tabulation Area, from the Census Bureau's American Community Survey five-year estimates.",
    source="US Census Bureau: American Community Survey, five-year estimates",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Yearly, usually in December",
    key=["zcta"],
    min_rows=33000,
    max_rows=35000,
    references={"zcta": ("us-zip-areas", "zcta")},
    columns=columns(
        Column("zcta", "Five-digit ZIP Code Tabulation Area, matching the ZIP code it is built from.", r"\d{5}"),
        "ZIP area",
        "Empty when the Census publishes no estimate or its per capita income table leaves the ZIP area out.",
    ),
    notes=[
        "A ZIP Code Tabulation Area is the Census Bureau's approximation of the area a ZIP code covers. "
        "About 5,800 ZIP codes in use have no area, mostly those that serve only post office boxes or a "
        "single large mailer. [us-zip-areas](../us-zip-areas/) has each area's size and center point.",
        "The 2020-2024 file covers 33,772 of the 33,791 areas in us-zip-areas. The 19 it lacks are the "
        "areas in the US Virgin Islands, Guam, the Northern Mariana Islands and American Samoa, which the "
        "survey does not cover, and 11717 and 11798 in Suffolk County, New York.",
        *notes(
            "ZIP areas",
            "in 2020-2024, the margin on median household income has a median of 35% of the estimate across "
            "the ZIP areas of fewer than 1,000 people and 7.5% across those of 20,000 or more. "
            "The Census marks the population of 13 ZIP areas as controlled, with no sampling error.",
        ),
        "In 2020-2024, median_household_income is empty for 3,225 ZIP areas, median_home_value for 3,512 "
        "and median_age for 952. per_capita_income is empty for 1,082: 613 with no estimate and 469 that "
        "the per capita income table leaves out. 118 ZIP areas have the top median household income value "
        "and 15 the bottom one, and 100 have the top median home value and 22 the bottom one.",
        "In 2020-2024, 598 ZIP areas have a population of 0, and their medians and per capita income are empty.",
        "Open the file with zcta as text. A spreadsheet that reads it as a number turns 00601 into 601.",
    ],
    build=build_zip_areas,
)

COUNTIES = Dataset(
    name="us-county-demographics",
    title="US county population and income",
    summary="Population, households, income, age, home value, poverty and education for every county and "
    "county equivalent in the 50 states, the District of Columbia and Puerto Rico, from the Census Bureau's "
    "American Community Survey five-year estimates.",
    source="US Census Bureau: American Community Survey, five-year estimates",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Yearly, usually in December",
    key=["county_fips"],
    min_rows=3100,
    max_rows=3400,
    references={"county_fips": ("us-counties", "county_fips")},
    columns=columns(
        Column("county_fips", "Five-digit FIPS code: the state's two digits, then the county's three.", r"\d{5}"),
        "county",
        NO_VALUE,
    ),
    notes=[
        "Connecticut is listed by its nine planning regions (codes 09110 to 09190), as in "
        "[us-counties](../us-counties/).",
        *notes(
            "counties",
            "in 2020-2024, the margin on median household income has a median of 26% of the estimate across "
            "the counties of fewer than 1,000 people and 4.8% across those of 20,000 or more. "
            "The Census marks the population of 3,090 counties as controlled, with no sampling error.",
        ),
        "In 2020-2024, median_household_income is empty for De Baca County, New Mexico, and "
        "median_home_value for 5 counties: Kalawao County, Hawaii, and Crockett, Edwards, Kenedy and Loving "
        "counties, Texas. Every county has a per capita income, a median age and all four degree counts, "
        "and no county has a capped median.",
        "Open the file with county_fips as text. A spreadsheet that reads it as a number turns 01001 into 1001.",
    ],
    build=build_counties,
)
