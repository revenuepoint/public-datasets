"""Tests that run without a network connection.

    python -m unittest discover -s tests

Builds receive their download function as an argument, so each test hands them
a small saved file in place of the real source.
"""

import datetime
import io
import json
import pathlib
import sys
import unittest
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from pipeline import checks, docs  # noqa: E402
from pipeline.common import Column, Dataset, Result, decimal, read_gazetteer  # noqa: E402
from pipeline.datasets import ALL, hud_crosswalk, us_consumer_prices, us_counties, us_federal_holidays  # noqa: E402


def zipped(name: str, text: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as bundle:
        bundle.writestr(name, text)
    return out.getvalue()


COUNTIES = (
    "USPS|GEOID|GEOIDFQ|ANSICODE|NAME|ALAND|AWATER|ALAND_SQMI|AWATER_SQMI|INTPTLAT|INTPTLONG\n"
    "NM|35013|0500000US35013|00929109|Doña Ana County|9863137637|17594321|3808.179|6.793|32.346505|-106.835319\n"
    "AL|01001|0500000US01001|00161526|Autauga County|1539631448|25677530|594.455|9.914|32.532237|-86.64644\n"
)


def gazetteer_fetch(url, headers=None, data=None):
    if url.endswith("/gazetteer/"):
        return b'<a href="2025_Gazetteer/">x</a> <a href="2026_Gazetteer/">x</a>'
    if url.endswith("/2026_Gazetteer/"):
        return b'<a href="2026_Gaz_counties_national.zip">x</a>'
    if url.endswith("2026_Gaz_counties_national.zip"):
        return zipped("2026_Gaz_counties_national.txt", COUNTIES)
    raise AssertionError(f"unexpected download: {url}")


class Gazetteer(unittest.TestCase):
    def test_reads_the_current_pipe_format(self):
        rows = read_gazetteer(zipped("a.txt", COUNTIES))
        self.assertEqual(rows[1]["GEOID"], "01001")
        self.assertEqual(rows[0]["NAME"], "Doña Ana County")

    def test_reads_the_older_tab_format_with_padded_columns(self):
        text = "GEOID\tALAND_SQMI\tINTPTLONG   \n00601\t64.416\t-66.749961   \n"
        self.assertEqual(read_gazetteer(zipped("a.txt", text)), [{"GEOID": "00601", "ALAND_SQMI": "64.416", "INTPTLONG": "-66.749961"}])

    def test_counties_keep_leading_zeros_and_pick_the_newest_edition(self):
        result = us_counties.build(gazetteer_fetch)
        self.assertEqual(result.edition, "2026")
        self.assertEqual([r["county_fips"] for r in result.rows], ["01001", "35013"])
        self.assertEqual(result.rows[0]["state_fips"], "01")

    def test_decimal_is_stable_between_editions(self):
        self.assertEqual(decimal("30.50"), decimal("30.5"))
        self.assertEqual(decimal("1"), "1")
        self.assertEqual(decimal("-0.0"), "0")
        self.assertEqual(decimal("0.9974515800203874"), "0.997452")


class Crosswalk(unittest.TestCase):
    ROWS = [
        {"zip": "00601", "geoid": "72081", "city": "ADJUNTAS", "state": "PR", "res_ratio": 0.0025, "bus_ratio": 0, "oth_ratio": 0, "tot_ratio": 0.003},
        {"zip": "00601", "geoid": "72001", "city": "ADJUNTAS", "state": "PR", "res_ratio": 0.9975, "bus_ratio": 1, "oth_ratio": 1, "tot_ratio": 0.997},
        {"zip": "96941", "geoid": "64", "city": "POHNPEI", "state": "FM", "res_ratio": 1, "bus_ratio": 1, "oth_ratio": 1, "tot_ratio": 1},
        {"zip": "10001", "geoid": "36061", "city": "NEW YORK", "state": "NY", "res_ratio": 0.5, "bus_ratio": 0.5, "oth_ratio": 0.5, "tot_ratio": 0.5},
        {"zip": "10001", "geoid": "36047", "city": "NEW YORK", "state": "NY", "res_ratio": 0.5, "bus_ratio": 0.5, "oth_ratio": 0.5, "tot_ratio": 0.5},
    ]

    def fetch(self, url, headers=None, data=None):
        self.assertIn("Authorization", headers)
        return json.dumps({"data": {"year": "2026", "quarter": "2", "results": self.ROWS}}).encode()

    def test_county_build(self):
        result = hud_crosswalk.build_county(self.fetch)
        self.assertEqual(result.edition, "2026 Q2")
        rows = {(r["zip"], r["county_fips"]): r for r in result.rows}
        self.assertNotIn(("96941", "64"), rows, "a row without a county is dropped")
        self.assertEqual(rows[("00601", "72001")]["is_primary"], "true")
        self.assertEqual(rows[("00601", "72081")]["is_primary"], "false")
        self.assertEqual(rows[("10001", "36047")]["is_primary"], "true", "a tie goes to the lower code")
        self.assertEqual(rows[("10001", "36061")]["is_primary"], "false")

    def test_every_zip_has_one_primary(self):
        rows = hud_crosswalk.shape([r for r in self.ROWS if len(r["geoid"]) == 5], "county_fips")
        for code in {r["zip"] for r in rows}:
            self.assertEqual(sum(r["is_primary"] == "true" for r in rows if r["zip"] == code), 1)

    def test_outside_a_metro_area_is_empty(self):
        rows = hud_crosswalk.shape([{**self.ROWS[3], "geoid": "99999", "tot_ratio": 1}], "cbsa_code")
        self.assertEqual(rows[0]["cbsa_code"], "")
        self.assertEqual(rows[0]["is_primary"], "true")


class ConsumerPrices(unittest.TestCase):
    def fetch(self, url, headers=None, data=None):
        start = int(json.loads(data)["startyear"])
        points = []
        if start == us_consumer_prices.FIRST_YEAR:
            points = [
                {"year": "1913", "period": "M02", "value": "9.8"},
                {"year": "1913", "period": "M01", "value": "9.8"},
                {"year": "1913", "period": "M13", "value": "9.9"},
                {"year": "1914", "period": "M01", "value": "-"},
            ]
        return json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"data": points}]}}).encode()

    def test_monthly_and_yearly(self):
        monthly = us_consumer_prices.build_monthly(self.fetch)
        self.assertEqual(monthly.rows, [{"month": "1913-01", "cpi": "9.8"}, {"month": "1913-02", "cpi": "9.8"}])
        self.assertEqual(monthly.edition, "1913-02")
        self.assertEqual(us_consumer_prices.build_yearly(self.fetch).rows, [{"year": "1913", "cpi": "9.9"}])

    def test_a_refused_request_is_an_error(self):
        def refused(url, headers=None, data=None):
            return json.dumps({"status": "REQUEST_NOT_PROCESSED", "message": ["bad key"]}).encode()

        with self.assertRaises(RuntimeError):
            us_consumer_prices.build_monthly(refused)


class Holidays(unittest.TestCase):
    def setUp(self):
        self.rows = {r["date"]: r for r in us_federal_holidays.build(None).rows}

    def test_2026_matches_the_published_calendar(self):
        observed = sorted(r["observed_date"] for d, r in self.rows.items() if d.startswith("2026"))
        self.assertEqual(
            observed,
            ["2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-03",
             "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-25"],
        )

    def test_a_saturday_holiday_moves_to_friday_and_banks_stay_open(self):
        row = self.rows["2022-01-01"]
        self.assertEqual((row["weekday"], row["observed_date"], row["banks_closed_date"]), ("Saturday", "2021-12-31", ""))

    def test_a_sunday_holiday_moves_to_monday_for_offices_and_banks(self):
        row = self.rows["2021-07-04"]
        self.assertEqual((row["weekday"], row["observed_date"], row["banks_closed_date"]), ("Sunday", "2021-07-05", "2021-07-05"))

    def test_juneteenth_starts_in_2021(self):
        self.assertNotIn("2020-06-19", self.rows)
        self.assertIn("2021-06-19", self.rows)

    def test_floating_holidays(self):
        self.assertEqual(us_federal_holidays.nth_weekday(2024, 5, 0, -1), datetime.date(2024, 5, 27))
        self.assertEqual(us_federal_holidays.nth_weekday(2023, 11, 3, 4), datetime.date(2023, 11, 23))
        self.assertEqual(us_federal_holidays.nth_weekday(2025, 12, 0, -1), datetime.date(2025, 12, 29))

    def test_reaches_three_years_ahead(self):
        self.assertIn(f"{datetime.date.today().year + 3}-12-25", self.rows)


def sample(**changes) -> Dataset:
    settings = dict(
        name="sample", title="Sample", summary="s", source="Agency: file", source_url="https://example.gov",
        license="Public domain", cadence="Yearly", key=["code"], min_rows=1, max_rows=10,
        columns=[Column("code", "Code.", r"\d{5}"), Column("name", "Name."), Column("note", "Note.", optional=True)],
        build=lambda fetch: Result("2026", []),
    )
    return Dataset(**{**settings, **changes})


def row(code="01001", name="Autauga", note=""):
    return {"code": code, "name": name, "note": note}


class Checks(unittest.TestCase):
    def test_good_rows_pass(self):
        self.assertEqual(checks.validate(sample(), [row(), row("01003", "Baldwin")], {}), [])

    def test_a_lost_leading_zero_fails(self):
        problems = checks.validate(sample(), [row("1001")], {})
        self.assertTrue(any("code: 1 bad values" in p for p in problems), problems)

    def test_an_empty_required_value_fails_and_an_optional_one_passes(self):
        self.assertTrue(checks.validate(sample(), [row(name="")], {}))
        self.assertEqual(checks.validate(sample(), [row(note="")], {}), [])

    def test_a_repeated_key_fails(self):
        self.assertTrue(any("repeat the key" in p for p in checks.validate(sample(), [row(), row()], {})))

    def test_wrong_columns_fail(self):
        self.assertTrue(checks.validate(sample(), [{"code": "01001"}], {}))

    def test_no_rows_fails(self):
        self.assertEqual(checks.validate(sample(), [], {}), ["no rows"])

    def test_row_count_outside_the_range_fails(self):
        self.assertTrue(any("outside the expected" in p for p in checks.validate(sample(max_rows=1), [row(), row("01003")], {})))

    def test_a_large_swing_from_the_published_count_fails(self):
        rows = [row(f"{n:05d}") for n in range(1, 9)]
        self.assertEqual(checks.validate(sample(), rows, {}, previous_rows=8), [])
        self.assertTrue(any("away from" in p for p in checks.validate(sample(), rows, {}, previous_rows=10)))

    def test_references(self):
        dataset = sample(references={"code": ("other", "id")})
        self.assertEqual(checks.validate(dataset, [row()], {"other": [{"id": "01001"}]}), [])
        self.assertTrue(checks.validate(dataset, [row()], {"other": [{"id": "99999"}]}))
        self.assertTrue(checks.validate(dataset, [row()], {}))
        tolerant = sample(references={"code": ("other", "id")}, allowed_missing={"code": 1})
        self.assertEqual(checks.validate(tolerant, [row()], {"other": [{"id": "99999"}]}), [])


class Definitions(unittest.TestCase):
    def test_every_dataset_is_fully_described(self):
        names = [d.name for d in ALL]
        self.assertEqual(len(names), len(set(names)))
        for dataset in ALL:
            with self.subTest(dataset=dataset.name):
                columns = [c.name for c in dataset.columns]
                self.assertTrue(set(dataset.key) <= set(columns))
                self.assertTrue(set(dataset.references) <= set(columns))
                self.assertTrue(all(c.description.endswith(".") for c in dataset.columns))
                for other, _ in dataset.references.values():
                    self.assertLess(names.index(other), names.index(dataset.name), "built after what it refers to")

    def test_pages_render_from_the_definitions(self):
        entry = {"rows": 2, "edition": "2026", "checked": "2026-11-29", "source_files": ["https://example.gov/a.zip"]}
        page = docs.dataset_page(sample(notes=["A note."]), entry)
        for expected in ("# Sample", "| `code` | Code. |", "- A note.", "https://example.gov/a.zip", "| Edition | 2026 |"):
            self.assertIn(expected, page)
        table = docs.catalog_table([sample()], {"sample": entry})
        self.assertIn("| [Sample](datasets/sample/) | 2 | 2026 | Agency | Yearly | 2026-11-29 |", table)


if __name__ == "__main__":
    unittest.main()
