"""ZIP code to county and ZIP code to metro area, from HUD's USPS crosswalk."""

from __future__ import annotations

import json
import os
from collections import defaultdict

from ..common import Column, Dataset, Fetch, Result, decimal

API = "https://www.huduser.gov/hudapi/public/usps?type={type}&query=All"
PAGE = "https://www.huduser.gov/portal/datasets/usps_crosswalk.html"
NO_METRO = "99999"


def crosswalk(fetch: Fetch, kind: int) -> tuple[str, list[dict]]:
    """Downloads one national crosswalk file. Returns its edition and rows."""
    url = API.format(type=kind)
    raw = fetch(url, headers={"Authorization": f"Bearer {os.environ.get('HUD_API_TOKEN', '')}"})
    data = json.loads(raw)["data"]
    return f"{data['year']} Q{data['quarter']}", data["results"]


def shape(rows: list[dict], code_column: str) -> list[dict[str, str]]:
    """Renames HUD's columns and marks each ZIP code's primary area."""
    shaped = [
        {
            "zip": r["zip"],
            code_column: "" if r["geoid"] == NO_METRO else r["geoid"],
            "city": r["city"],
            "state_abbr": r["state"],
            "is_primary": "false",
            "residential_share": decimal(str(r["res_ratio"])),
            "business_share": decimal(str(r["bus_ratio"])),
            "other_share": decimal(str(r["oth_ratio"])),
            "total_share": decimal(str(r["tot_ratio"])),
        }
        for r in rows
    ]
    by_zip = defaultdict(list)
    for row in shaped:
        by_zip[row["zip"]].append(row)
    for group in by_zip.values():
        # The area with the most addresses. Ties go to the one with more homes,
        # then to the lower code, so the choice is the same on every build.
        best = max(group, key=lambda r: (float(r["total_share"]), float(r["residential_share"]), _inverse(r[code_column])))
        best["is_primary"] = "true"
    shaped.sort(key=lambda r: (r["zip"], r[code_column]))
    return shaped


def _inverse(code: str) -> int:
    return -int(code) if code else 0


def build_county(fetch: Fetch) -> Result:
    edition, rows = crosswalk(fetch, 2)
    # HUD gives a two-digit state code where it could not place a ZIP code in a
    # county: a handful of rows, mostly in the Pacific island nations.
    rows = [r for r in rows if len(r["geoid"]) == 5]
    return Result(edition=edition, rows=shape(rows, "county_fips"), source_files=[API.format(type=2)])


def build_metro(fetch: Fetch) -> Result:
    edition, rows = crosswalk(fetch, 3)
    return Result(edition=edition, rows=shape(rows, "cbsa_code"), source_files=[API.format(type=3)])


SHARES = [
    Column("residential_share", "Share of the ZIP code's home addresses in this area, from 0 to 1.", r"[01](\.\d+)?"),
    Column("business_share", "Share of its business addresses in this area.", r"[01](\.\d+)?"),
    Column("other_share", "Share of its other addresses in this area.", r"[01](\.\d+)?"),
    Column("total_share", "Share of all its addresses in this area. A ZIP code's rows add up to 1.", r"[01](\.\d+)?"),
]
NOTES = [
    "A ZIP code is a set of mail routes, and thousands of them cross a county or metro boundary. For one "
    "area per ZIP code, keep the rows where `is_primary` is `true`. To split amounts across "
    "areas, multiply by a share.",
    "Built from the Postal Service's address counts, which HUD refreshes each quarter.",
    "This product uses the HUD User Data API but is not endorsed or certified by HUD User.",
    "Open the file with the code columns as text. A spreadsheet that reads them as numbers "
    "turns 00601 into 601.",
]

COUNTY = Dataset(
    name="us-zip-to-county",
    title="US ZIP code to county",
    summary="The county or counties each ZIP code falls in, with the share of its addresses in each.",
    source="US Department of Housing and Urban Development: USPS ZIP Code Crosswalk Files",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Quarterly",
    key=["zip", "county_fips"],
    min_rows=50000,
    max_rows=60000,
    references={"county_fips": ("us-counties", "county_fips"), "state_abbr": ("us-states", "state_abbr")},
    # HUD covers Guam, the Virgin Islands, American Samoa and the Northern
    # Marianas, whose counties the Census Gazetteer leaves out.
    allowed_missing={"county_fips": 20},
    secrets=["HUD_API_TOKEN"],
    columns=[
        Column("zip", "Five-digit ZIP code.", r"\d{5}"),
        Column("county_fips", "Five-digit FIPS code of a county the ZIP code reaches into.", r"\d{5}"),
        Column("city", "The Postal Service's preferred city name for the ZIP code, in capitals."),
        Column("state_abbr", "The Postal Service's state for the ZIP code.", r"[A-Z]{2}"),
        Column("is_primary", "true for the county with the most of the ZIP code's addresses.", r"true|false"),
        *SHARES,
    ],
    notes=NOTES,
    build=build_county,
)

METRO = Dataset(
    name="us-zip-to-metro",
    title="US ZIP code to metro area",
    summary="The metropolitan or micropolitan area each ZIP code falls in, with the share of its "
    "addresses in each.",
    source="US Department of Housing and Urban Development: USPS ZIP Code Crosswalk Files",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Quarterly",
    key=["zip", "cbsa_code"],
    min_rows=42000,
    max_rows=55000,
    references={"cbsa_code": ("us-metro-areas", "cbsa_code")},
    secrets=["HUD_API_TOKEN"],
    columns=[
        Column("zip", "Five-digit ZIP code.", r"\d{5}"),
        Column(
            "cbsa_code",
            "Five-digit code of the metro area. Empty for addresses outside every metro area.",
            r"\d{5}",
            optional=True,
        ),
        Column("city", "The Postal Service's preferred city name for the ZIP code, in capitals."),
        Column("state_abbr", "The Postal Service's state for the ZIP code.", r"[A-Z]{2}"),
        Column("is_primary", "true for the area with the most of the ZIP code's addresses.", r"true|false"),
        *SHARES,
    ],
    notes=NOTES,
    build=build_metro,
)
