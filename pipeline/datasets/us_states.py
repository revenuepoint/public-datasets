"""US states, the District of Columbia and the territories."""

from __future__ import annotations

import csv
import io
import re

from ..common import Column, Dataset, Fetch, Result

STATE_CODES = "https://www2.census.gov/geo/docs/reference/state.txt"
ESTIMATES = "https://www2.census.gov/programs-surveys/popest/datasets/"

TERRITORIES = {"AS", "GU", "MP", "PR", "UM", "VI"}


def latest_estimates(fetch: Fetch) -> tuple[str, str]:
    """Finds the newest state population estimates. Returns the year and the URL."""
    listing = fetch(ESTIMATES).decode("utf-8", "replace")
    spans = sorted(set(re.findall(r'href="(20\d\d-20\d\d)/"', listing)), reverse=True)
    for span in spans:
        year = span[-4:]
        folder = f"{ESTIMATES}{span}/state/totals/"
        name = f"NST-EST{year}-ALLDATA.csv"
        try:
            if name in fetch(folder).decode("utf-8", "replace"):
                return year, folder + name
        except RuntimeError:
            continue
    raise RuntimeError("no state population estimates file found")


def build(fetch: Fetch) -> Result:
    codes = csv.DictReader(io.StringIO(fetch(STATE_CODES).decode("utf-8")), delimiter="|")
    year, url = latest_estimates(fetch)
    estimates = list(csv.DictReader(io.StringIO(fetch(url).decode("latin-1"))))

    regions = {r["REGION"]: r["NAME"].removesuffix(" Region") for r in estimates if r["SUMLEV"] == "020"}
    divisions = {r["DIVISION"]: r["NAME"] for r in estimates if r["SUMLEV"] == "030"}
    by_fips = {r["STATE"]: r for r in estimates if r["SUMLEV"] == "040"}

    rows = []
    for code in codes:
        fips, abbr = code["STATE"], code["STUSAB"]
        estimate = by_fips.get(fips, {})
        kind = "territory" if abbr in TERRITORIES else "district" if abbr == "DC" else "state"
        rows.append(
            {
                "state_fips": fips,
                "state_abbr": abbr,
                "state_name": code["STATE_NAME"],
                "kind": kind,
                "census_region": regions.get(estimate.get("REGION", ""), ""),
                "census_division": divisions.get(estimate.get("DIVISION", ""), ""),
                "population": estimate.get(f"POPESTIMATE{year}", ""),
            }
        )
    rows.sort(key=lambda row: row["state_fips"])
    return Result(edition=year, rows=rows, source_files=[STATE_CODES, url])


DATASET = Dataset(
    name="us-states",
    title="US states and territories",
    summary="The 50 states, the District of Columbia and six territories, with their codes, "
    "Census region and division, and latest population estimate.",
    source="US Census Bureau: state code list and annual population estimates",
    source_url="https://www.census.gov/programs-surveys/popest/data/data-sets.html",
    license="Public domain (US government work)",
    cadence="Yearly, in December",
    key=["state_fips"],
    min_rows=57,
    max_rows=57,
    columns=[
        Column("state_fips", "Two-digit FIPS code, such as 06 for California.", r"\d{2}"),
        Column("state_abbr", "Two-letter postal abbreviation.", r"[A-Z]{2}"),
        Column("state_name", "Full name."),
        Column("kind", "state, district or territory.", r"state|district|territory"),
        Column("census_region", "Northeast, Midwest, South or West. Empty for territories.", optional=True),
        Column("census_division", "One of the nine Census divisions, such as Pacific. Empty for territories.", optional=True),
        Column(
            "population",
            "Resident population estimate for July 1 of the edition year. Empty for the territories "
            "other than Puerto Rico.",
            r"\d+",
            optional=True,
        ),
    ],
    build=build,
)
