"""USDA's Rural-Urban Continuum Codes for US counties."""

from __future__ import annotations

import csv
import io
import re
import urllib.parse

from ..common import Column, Dataset, Fetch, Result

PAGE = "https://www.ers.usda.gov/data-products/rural-urban-continuum-codes"
# The file names the census year of its population counts. A new edition that
# counts a later census needs this and the population_2020 column renamed.
POPULATION = "Population_2020"
DESCRIPTION = "Description"
NOT_APPLICABLE = "Not Applicable"
HEADER = ["FIPS", "State", "County_Name", "Attribute", "Value"]


def latest_file(fetch: Fetch) -> str:
    """Finds the newest edition's CSV on the product page.

    USDA lists every edition's file on one page with the edition's year at the
    start of its name, and the highest year wins.
    """
    page = fetch(PAGE).decode("utf-8", "replace")
    links = re.findall(r'href="([^"?]*/((?:19|20)\d\d)-rural-urban-continuum-codes\.csv)', page)
    if not links:
        raise RuntimeError(f"no rural-urban-continuum-codes.csv link on {PAGE}")
    href, _ = max(links, key=lambda link: link[1])
    return urllib.parse.urljoin(PAGE, href)


def pivot(text: str) -> tuple[str, list[dict[str, str]]]:
    """Turns USDA's long file, one row per county and attribute, into one row per county.

    Returns the edition, the year in the RUCC_<year> attribute, and the rows.
    """
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != HEADER:
        raise RuntimeError(f"the file's columns are {reader.fieldnames}, expected {HEADER}")
    counties: dict[str, dict] = {}
    for line in reader:
        county = counties.setdefault(
            line["FIPS"], {"name": line["County_Name"].strip(), "state": line["State"].strip(), "values": {}}
        )
        if line["Attribute"] in county["values"]:
            raise RuntimeError(f"county {line['FIPS']} lists {line['Attribute']} twice")
        county["values"][line["Attribute"]] = line["Value"].strip()

    attributes = {name for county in counties.values() for name in county["values"]}
    years = sorted(m.group(1) for name in attributes if (m := re.fullmatch(r"RUCC_(\d{4})", name)))
    if len(years) != 1:
        raise RuntimeError(f"expected one RUCC_<year> attribute, found {sorted(attributes)}")
    edition = years[0]
    code_attribute = f"RUCC_{edition}"
    expected = {POPULATION, code_attribute, DESCRIPTION}
    if attributes != expected:
        message = f"the {edition} file's attributes are {sorted(attributes)}, and the build expects {sorted(expected)}."
        if any(re.fullmatch(r"Population_\d{4}", name) and name != POPULATION for name in attributes):
            message += f" Check the new edition and rename {POPULATION} and the population_2020 column to match it."
        raise RuntimeError(message)

    rows = []
    for fips, county in counties.items():
        values = county["values"]
        code = values.get(code_attribute, "")
        status, description = "", ""
        if code:
            status, _, description = values.get(DESCRIPTION, "").partition(" - ")
            if status not in ("Metro", "Nonmetro") or not description:
                raise RuntimeError(f"county {fips}: unexpected description {values.get(DESCRIPTION)!r}")
            if (code in ("1", "2", "3")) != (status == "Metro"):
                raise RuntimeError(f"county {fips}: code {code} is marked {status}")
        elif values.get(DESCRIPTION) != NOT_APPLICABLE:
            raise RuntimeError(f"county {fips} has no {code_attribute} and is not marked {NOT_APPLICABLE}")
        rows.append(
            {
                "county_fips": fips,
                "county_name": county["name"],
                "state_abbr": county["state"],
                "rural_urban_code": code,
                "metro_status": status,
                "description": description,
                "population_2020": values.get(POPULATION, ""),
            }
        )
    rows.sort(key=lambda row: row["county_fips"])
    return edition, rows


def build(fetch: Fetch) -> Result:
    url = latest_file(fetch)
    # USDA writes the file in Latin-1: UTF-8 decoding fails on names such as Doña Ana County.
    edition, rows = pivot(fetch(url).decode("latin-1"))
    return Result(edition=edition, rows=rows, source_files=[url])


DATASET = Dataset(
    name="us-rural-urban-codes",
    title="US rural-urban codes by county",
    summary="USDA's rural-urban continuum code for every county and county equivalent in the 50 states, "
    "the District of Columbia, Puerto Rico and the island territories, with its 2020 population. The codes "
    "run from 1, a county in a metro area of 1 million people or more, to 9, a county outside every metro "
    "area with an urban population under 5,000 that is not adjacent to one.",
    source="US Department of Agriculture, Economic Research Service: Rural-Urban Continuum Codes",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Once a decade, after each census",
    key=["county_fips"],
    min_rows=3200,
    max_rows=3300,
    references={"county_fips": ("us-counties", "county_fips"), "state_abbr": ("us-states", "state_abbr")},
    # USDA covers the counties of American Samoa, Guam, the Northern Marianas
    # and the Virgin Islands, which the Census Gazetteer leaves out.
    allowed_missing={"county_fips": 15},
    columns=[
        Column("county_fips", "Five-digit FIPS code: the state's two digits, then the county's three.", r"\d{5}"),
        Column("county_name", "Name with its type, such as Autauga County or Añasco Municipio."),
        Column("state_abbr", "Two-letter postal abbreviation of the state or territory.", r"[A-Z]{2}"),
        Column(
            "rural_urban_code",
            "USDA's code from 1 to 9. Codes 1 to 3 rank metro counties by the population of their metro area, "
            "and 4 to 9 rank the others by urban population and by whether they are adjacent to a metro area. "
            "Empty for the counties USDA marks Not Applicable.",
            r"[1-9]",
            optional=True,
        ),
        Column(
            "metro_status",
            "Metro for codes 1 to 3 and Nonmetro for 4 to 9. Empty when the code is empty.",
            r"Metro|Nonmetro",
            optional=True,
        ),
        Column(
            "description",
            "USDA's meaning of the code, such as Counties in metro areas of 250,000 to 1 million population. "
            "Empty when the code is empty.",
            optional=True,
        ),
        Column("population_2020", "Population in the 2020 census.", r"\d+"),
    ],
    notes=[
        "Connecticut is listed by its nine planning regions (codes 09110 to 09190), as in "
        "[us-counties](../us-counties/).",
        "The counties of American Samoa, Guam, the Northern Mariana Islands and the US Virgin Islands appear "
        "here and are absent from [us-counties](../us-counties/), which follows the Census Gazetteer.",
        "USDA cautions that codes from different decades compare poorly, because the definitions of urban "
        "areas and metro areas changed between censuses.",
        "Open the file with `county_fips` as text. A spreadsheet that reads it as a number turns 01001 into 1001.",
    ],
    build=build,
)
