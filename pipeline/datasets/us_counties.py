"""US counties and their equivalents."""

from __future__ import annotations

from ..common import Column, Dataset, Fetch, Result, decimal, latest_gazetteer, read_gazetteer


def build(fetch: Fetch) -> Result:
    year, url = latest_gazetteer(fetch, "counties")
    rows = [
        {
            "county_fips": r["GEOID"],
            "county_name": r["NAME"],
            "state_abbr": r["USPS"],
            "state_fips": r["GEOID"][:2],
            "land_sq_mi": decimal(r["ALAND_SQMI"]),
            "water_sq_mi": decimal(r["AWATER_SQMI"]),
            "latitude": decimal(r["INTPTLAT"]),
            "longitude": decimal(r["INTPTLONG"]),
        }
        for r in read_gazetteer(fetch(url))
    ]
    rows.sort(key=lambda row: row["county_fips"])
    return Result(edition=year, rows=rows, source_files=[url])


DATASET = Dataset(
    name="us-counties",
    title="US counties",
    summary="Every county and county equivalent in the 50 states, the District of Columbia and "
    "Puerto Rico, with its code, size and center point.",
    source="US Census Bureau: Gazetteer Files, counties",
    source_url="https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
    license="Public domain (US government work)",
    cadence="Yearly, in late summer",
    key=["county_fips"],
    min_rows=3100,
    max_rows=3400,
    references={"state_fips": ("us-states", "state_fips"), "state_abbr": ("us-states", "state_abbr")},
    columns=[
        Column("county_fips", "Five-digit FIPS code: the state's two digits, then the county's three.", r"\d{5}"),
        Column("county_name", "Name with its type, such as Autauga County or Orleans Parish."),
        Column("state_abbr", "Two-letter postal abbreviation of the state.", r"[A-Z]{2}"),
        Column("state_fips", "Two-digit FIPS code of the state.", r"\d{2}"),
        Column("land_sq_mi", "Land area in square miles.", r"\d+(\.\d+)?"),
        Column("water_sq_mi", "Water area in square miles.", r"\d+(\.\d+)?"),
        Column("latitude", "Latitude of a point inside the county, in decimal degrees.", r"-?\d+(\.\d+)?"),
        Column("longitude", "Longitude of that point.", r"-?\d+(\.\d+)?"),
    ],
    notes=[
        "Connecticut is listed by its nine planning regions (codes 09110 to 09190), which replaced "
        "its eight counties in Census data in 2022.",
        "Open the file with the code columns as text. A spreadsheet that reads them as numbers "
        "turns 01001 into 1001.",
    ],
    build=build,
)
