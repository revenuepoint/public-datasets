"""US federal holidays, worked out from the law that sets them."""

from __future__ import annotations

import datetime

from ..common import Column, Dataset, Fetch, Result

FIRST_YEAR = 2000
# How many years past the current one to list, for forecasts and schedules.
YEARS_AHEAD = 3
LAW = "https://www.law.cornell.edu/uscode/text/5/6103"
PAGE = "https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/"

MONDAY, THURSDAY, SATURDAY, SUNDAY = 0, 3, 5, 6


def nth_weekday(year: int, month: int, weekday: int, n: int) -> datetime.date:
    """The nth given weekday of a month. n = -1 is the last one."""
    if n > 0:
        first = datetime.date(year, month, 1)
        return first + datetime.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    next_month = datetime.date(year + (month == 12), month % 12 + 1, 1)
    last = next_month - datetime.timedelta(days=1)
    return last - datetime.timedelta(days=(last.weekday() - weekday) % 7)


def holidays(year: int) -> list[tuple[datetime.date, str]]:
    """The year's holidays as 5 U.S.C. 6103 names them."""
    days = [
        (datetime.date(year, 1, 1), "New Year's Day"),
        (nth_weekday(year, 1, MONDAY, 3), "Birthday of Martin Luther King, Jr."),
        (nth_weekday(year, 2, MONDAY, 3), "Washington's Birthday"),
        (nth_weekday(year, 5, MONDAY, -1), "Memorial Day"),
        (datetime.date(year, 7, 4), "Independence Day"),
        (nth_weekday(year, 9, MONDAY, 1), "Labor Day"),
        (nth_weekday(year, 10, MONDAY, 2), "Columbus Day"),
        (datetime.date(year, 11, 11), "Veterans Day"),
        (nth_weekday(year, 11, THURSDAY, 4), "Thanksgiving Day"),
        (datetime.date(year, 12, 25), "Christmas Day"),
    ]
    if year >= 2021:  # signed into law on June 17, 2021
        days.append((datetime.date(year, 6, 19), "Juneteenth National Independence Day"))
    return sorted(days)


def build(fetch: Fetch) -> Result:
    last_year = datetime.date.today().year + YEARS_AHEAD
    one_day = datetime.timedelta(days=1)
    rows = []
    for year in range(FIRST_YEAR, last_year + 1):
        for day, name in holidays(year):
            weekday = day.weekday()
            # Federal offices close on the Friday before a Saturday holiday and
            # the Monday after a Sunday one. Federal Reserve Banks close on the
            # Monday too, and stay open on that Friday.
            observed = day - one_day if weekday == SATURDAY else day + one_day if weekday == SUNDAY else day
            banks = "" if weekday == SATURDAY else observed.isoformat()
            rows.append(
                {
                    "date": day.isoformat(),
                    "holiday": name,
                    "weekday": day.strftime("%A"),
                    "observed_date": observed.isoformat(),
                    "banks_closed_date": banks,
                }
            )
    return Result(edition=f"{FIRST_YEAR} to {last_year}", rows=rows, source_files=[LAW, PAGE])


DATASET = Dataset(
    name="us-federal-holidays",
    title="US federal holidays",
    summary="Every federal holiday from 2000 to three years ahead, with the day federal offices "
    "observe it and the day banks close for it.",
    source="US Code, title 5, section 6103: computed from the rules the law sets",
    source_url=LAW,
    license="Public domain (US government work)",
    cadence="Set by law. One more year is added each January",
    key=["date"],
    min_rows=250,
    max_rows=2000,
    columns=[
        Column("date", "The holiday's date under the law.", r"\d{4}-\d{2}-\d{2}"),
        Column("holiday", "Its legal name."),
        Column("weekday", "The day of the week it falls on.", r"(Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day"),
        Column(
            "observed_date",
            "The day federal offices close: the Friday before a Saturday holiday, the Monday after a Sunday one.",
            r"\d{4}-\d{2}-\d{2}",
        ),
        Column(
            "banks_closed_date",
            "The day Federal Reserve Banks close, which stops ACH and wire settlement. Empty for a "
            "Saturday holiday, when they stay open the Friday before.",
            r"\d{4}-\d{2}-\d{2}",
            optional=True,
        ),
    ],
    notes=[
        "Card payouts and bank transfers do not settle on a day in `banks_closed_date`, which is why "
        "deposits arrive a day late around a holiday.",
        "One-time closures ordered by a president, such as a day added beside Christmas, are left "
        "out, as is Inauguration Day, which applies to the Washington, DC area only.",
        "Juneteenth appears from 2021, the year it became a holiday.",
    ],
    build=build,
)
