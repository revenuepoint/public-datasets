"""US metropolitan and micropolitan areas."""

from __future__ import annotations

from ..common import Column, Dataset, Fetch, Result, decimal, latest_gazetteer, read_gazetteer

TYPES = {"1": "Metropolitan", "2": "Micropolitan"}


def build(fetch: Fetch) -> Result:
    year, url = latest_gazetteer(fetch, "cbsa")
    rows = [
        {
            "cbsa_code": r["GEOID"],
            "cbsa_name": r["NAME"].removesuffix(" Metro Area").removesuffix(" Micro Area"),
            "cbsa_type": TYPES[r["CBSA_TYPE"]],
            "csa_code": r.get("CSAFP", ""),
            "land_sq_mi": decimal(r["ALAND_SQMI"]),
            "water_sq_mi": decimal(r["AWATER_SQMI"]),
            "latitude": decimal(r["INTPTLAT"]),
            "longitude": decimal(r["INTPTLONG"]),
        }
        for r in read_gazetteer(fetch(url))
    ]
    rows.sort(key=lambda row: row["cbsa_code"])
    return Result(edition=year, rows=rows, source_files=[url])


DATASET = Dataset(
    name="us-metro-areas",
    title="US metro areas",
    summary="Metropolitan and micropolitan statistical areas (core-based statistical areas), "
    "with their codes, size and center point.",
    source="US Census Bureau: Gazetteer Files, core-based statistical areas",
    source_url="https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
    license="Public domain (US government work)",
    cadence="Yearly, in late summer",
    key=["cbsa_code"],
    min_rows=850,
    max_rows=1050,
    columns=[
        Column("cbsa_code", "Five-digit code of the area.", r"\d{5}"),
        Column("cbsa_name", "Principal cities and states, such as Worcester, MA."),
        Column(
            "cbsa_type",
            "Metropolitan (an urban core of 50,000 people or more) or Micropolitan (10,000 to 49,999).",
            r"Metropolitan|Micropolitan",
        ),
        Column("csa_code", "Three-digit code of the combined statistical area it belongs to, if any.", r"\d{3}", optional=True),
        Column("land_sq_mi", "Land area in square miles.", r"\d+(\.\d+)?"),
        Column("water_sq_mi", "Water area in square miles.", r"\d+(\.\d+)?"),
        Column("latitude", "Latitude of a point inside the area, in decimal degrees.", r"-?\d+(\.\d+)?"),
        Column("longitude", "Longitude of that point.", r"-?\d+(\.\d+)?"),
    ],
    build=build,
)
