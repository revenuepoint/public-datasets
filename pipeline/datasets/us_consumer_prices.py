"""The Consumer Price Index, monthly and yearly."""

from __future__ import annotations

import datetime
import json
import os

from ..common import Column, Dataset, Fetch, Result

API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
# All items, all urban consumers, US city average, not seasonally adjusted.
SERIES = "CUUR0000SA0"
PAGE = "https://www.bls.gov/cpi/data.htm"
FIRST_YEAR = 1913
# The most years the API returns in one request.
SPAN = 20


_SEEN: dict[Fetch, list[dict]] = {}


def observations(fetch: Fetch) -> list[dict]:
    """Every observation of the series, oldest first.

    The monthly and yearly datasets share one download per run.
    """
    if fetch in _SEEN:
        return _SEEN[fetch]
    points: list[dict] = []
    this_year = datetime.date.today().year
    for start in range(FIRST_YEAR, this_year + 1, SPAN):
        end = min(start + SPAN - 1, this_year)
        body = {
            "seriesid": [SERIES],
            "startyear": str(start),
            "endyear": str(end),
            "annualaverage": True,
            "registrationkey": os.environ.get("BLS_API_KEY", ""),
        }
        raw = fetch(API, headers={"Content-Type": "application/json"}, data=json.dumps(body).encode())
        reply = json.loads(raw)
        if reply.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(f"BLS refused {start}-{end}: {reply.get('message')}")
        points += reply["Results"]["series"][0]["data"]
    points.sort(key=lambda p: (p["year"], p["period"]))
    _SEEN[fetch] = points
    return points


def is_number(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def build_monthly(fetch: Fetch) -> Result:
    points = observations(fetch)
    rows = [
        {"month": f"{p['year']}-{p['period'][1:]}", "cpi": p["value"]}
        for p in points
        # M01 to M12 are months. BLS publishes "-" for a month it did not survey.
        if p["period"] != "M13" and is_number(p["value"])
    ]
    return Result(edition=rows[-1]["month"], rows=rows, source_files=[f"{API} (series {SERIES})"])


def build_yearly(fetch: Fetch) -> Result:
    points = observations(fetch)
    rows = [{"year": p["year"], "cpi": p["value"]} for p in points if p["period"] == "M13" and is_number(p["value"])]
    return Result(edition=rows[-1]["year"], rows=rows, source_files=[f"{API} (series {SERIES})"])


NOTES = [
    "The index is 100 for the average of 1982 to 1984. To state an old amount in a later "
    "period's dollars, multiply it by the later index and divide by the old one.",
    "Series CUUR0000SA0: all items, all urban consumers, US city average, not seasonally adjusted. "
    "It is the series behind most cost-of-living adjustments.",
]

MONTHLY = Dataset(
    name="us-consumer-prices-monthly",
    title="US consumer prices by month",
    summary="The Consumer Price Index for each month since 1913, for adjusting dollar amounts for inflation.",
    source="US Bureau of Labor Statistics: Consumer Price Index",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Monthly, around the middle of the month",
    key=["month"],
    min_rows=1350,
    max_rows=3000,
    secrets=["BLS_API_KEY"],
    columns=[
        Column("month", "Year and month, such as 2026-10.", r"\d{4}-(0[1-9]|1[0-2])"),
        Column("cpi", "The index for that month.", r"\d+(\.\d+)?"),
    ],
    notes=NOTES + ["October 2025 is absent: BLS published no index for that month."],
    build=build_monthly,
)

YEARLY = Dataset(
    name="us-consumer-prices-yearly",
    title="US consumer prices by year",
    summary="The yearly average of the Consumer Price Index since 1913, for comparing dollar "
    "amounts across years.",
    source="US Bureau of Labor Statistics: Consumer Price Index",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Yearly, in January",
    key=["year"],
    min_rows=110,
    max_rows=300,
    secrets=["BLS_API_KEY"],
    columns=[
        Column("year", "Calendar year.", r"\d{4}"),
        Column("cpi", "The year's average index, as BLS publishes it.", r"\d+(\.\d+)?"),
    ],
    notes=NOTES,
    build=build_yearly,
)
