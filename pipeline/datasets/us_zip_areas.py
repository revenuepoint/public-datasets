"""ZIP Code Tabulation Areas."""

from __future__ import annotations

from ..common import Column, Dataset, Fetch, Result, decimal, latest_gazetteer, read_gazetteer


def build(fetch: Fetch) -> Result:
    year, url = latest_gazetteer(fetch, "zcta")
    rows = [
        {
            "zcta": r["GEOID"],
            "land_sq_mi": decimal(r["ALAND_SQMI"]),
            "water_sq_mi": decimal(r["AWATER_SQMI"]),
            "latitude": decimal(r["INTPTLAT"]),
            "longitude": decimal(r["INTPTLONG"]),
        }
        for r in read_gazetteer(fetch(url))
    ]
    rows.sort(key=lambda row: row["zcta"])
    return Result(edition=year, rows=rows, source_files=[url])


DATASET = Dataset(
    name="us-zip-areas",
    title="US ZIP code areas",
    summary="The Census Bureau's ZIP Code Tabulation Areas: the area each five-digit ZIP code "
    "covers, with its size and center point.",
    source="US Census Bureau: Gazetteer Files, ZIP Code Tabulation Areas",
    source_url="https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
    license="Public domain (US government work)",
    cadence="Yearly, in late summer",
    key=["zcta"],
    min_rows=33000,
    max_rows=35000,
    columns=[
        Column("zcta", "Five-digit ZIP Code Tabulation Area, matching the ZIP code it is built from.", r"\d{5}"),
        Column("land_sq_mi", "Land area in square miles.", r"\d+(\.\d+)?"),
        Column("water_sq_mi", "Water area in square miles.", r"\d+(\.\d+)?"),
        Column("latitude", "Latitude of a point inside the area, in decimal degrees.", r"-?\d+(\.\d+)?"),
        Column("longitude", "Longitude of that point.", r"-?\d+(\.\d+)?"),
    ],
    notes=[
        "The Census Bureau draws these areas once a decade. The current set comes from the 2020 "
        "census, and yearly editions revise the sizes and center points.",
        "About 5,800 ZIP codes in use have no area here, mostly those that serve only post office "
        "boxes or a single large mailer. The ZIP to county dataset lists them.",
        "Open the file with zcta as text. A spreadsheet that reads it as a number turns 00601 into 601.",
    ],
    build=build,
)
