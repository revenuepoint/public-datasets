"""Tests that run without a network connection.

    python -m unittest discover -s tests

Builds receive their download function as an argument, so each test hands them
a small saved file in place of the real source.
"""

import contextlib
import csv
import dataclasses
import datetime
import gzip
import hashlib
import io
import json
import os
import pathlib
import struct
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from unittest import mock
from xml.sax.saxutils import escape

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from pipeline import __main__ as cli  # noqa: E402
from pipeline import checks, docs  # noqa: E402
from pipeline.common import Column, Dataset, Result, decimal, read_gazetteer  # noqa: E402
from pipeline.datasets import (  # noqa: E402
    ALL,
    hud_crosswalk,
    us_consumer_prices,
    us_counties,
    us_demographics,
    us_county_to_metro,
    us_county_time_zones,
    us_exempt_organization_codes,
    us_exempt_organizations,
    us_federal_holidays,
    us_provider_taxonomy,
    us_rural_urban_codes,
)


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


RUCC_PAGE = (
    '<a href="/media/5767/2023-rural-urban-continuum-codes.xlsx?v=56566">x</a> '
    '<a href="/media/5760/2013-rural-urban-continuum-codes.csv?v=11111">x</a> '
    '<a href="/media/5768/2023-rural-urban-continuum-codes.csv?v=36818">x</a> '
    '<a href="/media/5773/1983-and-1993-rural-urban-continuum-codes.xls?v=73266">x</a>'
)

RUCC = (
    "FIPS,State,County_Name,Attribute,Value\n"
    '35013,NM,Doña Ana County,Population_2020,219561\n'
    '35013,NM,Doña Ana County,RUCC_2023,3\n'
    '35013,NM,Doña Ana County,Description,"Metro - Counties in metro areas of fewer than 250,000 population"\n'
    "01001,AL,Autauga County,Population_2020,58805\n"
    "01001,AL,Autauga County,RUCC_2023,2\n"
    '01001,AL,Autauga County,Description,"Metro - Counties in metro areas of 250,000 to 1 million population"\n'
    "60030,AS,Rose Island,Population_2020,0\n"
    "60030,AS,Rose Island,Description,Not Applicable\n"
    "02013,AK,Aleutians East Borough,Population_2020,3420\n"
    "02013,AK,Aleutians East Borough,RUCC_2023,9\n"
    '02013,AK,Aleutians East Borough,Description,"Nonmetro - Urban population of fewer than 5,000, not adjacent to a metro area"\n'
)


class RuralUrbanCodes(unittest.TestCase):
    CSV_URL = "https://www.ers.usda.gov/media/5768/2023-rural-urban-continuum-codes.csv"

    def fetcher(self, text):
        def fetch(url, headers=None, data=None):
            if url == us_rural_urban_codes.PAGE:
                return RUCC_PAGE.encode()
            if url == self.CSV_URL:
                return text.encode("latin-1")
            raise AssertionError(f"unexpected download: {url}")

        return fetch

    def setUp(self):
        self.result = us_rural_urban_codes.build(self.fetcher(RUCC))
        self.rows = {r["county_fips"]: r for r in self.result.rows}

    def test_picks_the_newest_file_and_reads_the_edition(self):
        self.assertEqual(self.result.edition, "2023")
        self.assertEqual(self.result.source_files, [self.CSV_URL])

    def test_one_row_per_county_in_code_order(self):
        self.assertEqual([r["county_fips"] for r in self.result.rows], ["01001", "02013", "35013", "60030"])
        self.assertEqual(
            self.rows["02013"],
            {
                "county_fips": "02013",
                "county_name": "Aleutians East Borough",
                "state_abbr": "AK",
                "rural_urban_code": "9",
                "metro_status": "Nonmetro",
                "description": "Urban population of fewer than 5,000, not adjacent to a metro area",
                "population_2020": "3420",
            },
        )
        self.assertEqual(self.rows["01001"]["metro_status"], "Metro")
        self.assertEqual(self.rows["01001"]["description"], "Counties in metro areas of 250,000 to 1 million population")

    def test_a_not_applicable_county_has_no_code(self):
        row = self.rows["60030"]
        self.assertEqual((row["rural_urban_code"], row["metro_status"], row["description"]), ("", "", ""))
        self.assertEqual(row["population_2020"], "0")

    def test_reads_latin_1_names(self):
        self.assertEqual(self.rows["35013"]["county_name"], "Doña Ana County")

    def test_passes_the_checks(self):
        others = {"us-counties": [{"county_fips": f} for f in ("01001", "02013", "35013")],
                  "us-states": [{"state_abbr": s} for s in ("AL", "AK", "AS", "NM")]}
        dataset = dataclasses.replace(us_rural_urban_codes.DATASET, min_rows=1)
        self.assertEqual(checks.validate(dataset, self.result.rows, others), [])

    def test_unexpected_attributes_fail_clearly(self):
        next_decade = RUCC.replace("Population_2020", "Population_2030").replace("RUCC_2023", "RUCC_2033")
        with self.assertRaisesRegex(RuntimeError, r"2033 file's attributes are .*Population_2030.*rename Population_2020"):
            us_rural_urban_codes.build(self.fetcher(next_decade))

    def test_a_missing_attribute_fails_without_rename_advice(self):
        without_descriptions = "".join(line + "\n" for line in RUCC.splitlines() if ",Description," not in line)
        with self.assertRaises(RuntimeError) as caught:
            us_rural_urban_codes.build(self.fetcher(without_descriptions))
        self.assertIn("2023 file's attributes are ['Population_2020', 'RUCC_2023']", str(caught.exception))
        self.assertNotIn("rename", str(caught.exception))

    def test_a_code_that_contradicts_its_metro_status_fails(self):
        contradiction = RUCC.replace("01001,AL,Autauga County,RUCC_2023,2", "01001,AL,Autauga County,RUCC_2023,5")
        with self.assertRaisesRegex(RuntimeError, r"county 01001: code 5 is marked Metro"):
            us_rural_urban_codes.build(self.fetcher(contradiction))

    def test_a_county_without_a_code_must_be_marked_not_applicable(self):
        unmarked = RUCC.replace("02013,AK,Aleutians East Borough,RUCC_2023,9\n", "")
        with self.assertRaisesRegex(RuntimeError, r"county 02013 has no RUCC_2023 and is not marked Not Applicable"):
            us_rural_urban_codes.build(self.fetcher(unmarked))


XLSX_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def xlsx(rows) -> bytes:
    """Writes a small .xlsx workbook the way Excel does.

    A plain string becomes a shared string, ("inline", text) an inline string,
    ("runs", [part, ...]) a shared string in formatted runs, ("number", text) a
    value cell, ("shared", index) a cell pointing at shared string number index,
    "" a styled cell with no value, and None no cell at all. A row
    that is None is left out of the sheet, as Excel leaves out an empty row.
    """
    strings, lines = [], []
    for number, values in enumerate(rows, start=1):
        if values is None:
            continue
        cells = []
        for column, value in enumerate(values):
            ref = f"{chr(ord('A') + column)}{number}"
            if value is None:
                continue
            if value == "":
                cells.append(f'<c r="{ref}" s="6"/>')
            elif isinstance(value, str):
                strings.append(f"<si><t>{escape(value)}</t></si>")
                cells.append(f'<c r="{ref}" s="6" t="s"><v>{len(strings) - 1}</v></c>')
            elif value[0] == "runs":
                runs = "".join(f"<r><rPr><b/></rPr><t xml:space=\"preserve\">{escape(part)}</t></r>" for part in value[1])
                strings.append(f'<si>{runs}<rPh sb="0" eb="1"><t>x</t></rPh></si>')
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
            elif value[0] == "inline":
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(value[1])}</t></is></c>')
            elif value[0] == "shared":
                cells.append(f'<c r="{ref}" t="s"><v>{value[1]}</v></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{value[1]}</v></c>')
        lines.append(f'<row r="{number}" spans="1:12">{"".join(cells)}</row>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as bundle:
        bundle.writestr("xl/sharedStrings.xml", f'<?xml version="1.0"?><sst xmlns="{XLSX_MAIN}">{"".join(strings)}</sst>')
        bundle.writestr(
            "xl/worksheets/sheet1.xml",
            f'<?xml version="1.0"?><worksheet xmlns="{XLSX_MAIN}"><sheetData>{"".join(lines)}</sheetData></worksheet>',
        )
    return out.getvalue()


DELINEATION_TITLE = (
    "List 1. CORE BASED STATISTICAL AREAS (CBSAs), METROPOLITAN DIVISIONS, AND COMBINED STATISTICAL AREAS (CSAs), JULY 2023"
)
DELINEATION_ROWS = [
    ["Table with row headers in column A and column headers in row 3"] + [""] * 11,
    [DELINEATION_TITLE] + [""] * 11,
    list(us_county_to_metro.HEADER),
    ["10100", "", "", "Aberdeen, SD", "Micropolitan Statistical Area", "", "", "Edmunds County", "South Dakota",
     "46", "045", "Outlying"],
    [("runs", ["144", "60"]), ("inline", "14454"), "148", ("runs", ["Boston-Cambridge-", "Newton, MA-NH"]),
     "Metropolitan Statistical Area", "Boston, MA", "Boston-Worcester-Providence, MA-RI-NH", "Suffolk County",
     "Massachusetts", ("inline", "25"), ("inline", "025"), "Central"],
    ["33860", None, "388", "Montgomery, AL", "Metropolitan Statistical Area", None, "Montgomery-Selma, AL",
     "Autauga County", "Alabama", "01", ("inline", "001"), "Central"],
    ["10100", "", "", "Aberdeen, SD", "Micropolitan Statistical Area", "", "", "Brown County", "South Dakota",
     "46", "013", "Central"],
    [""] * 12,
    ["Note: The Office of Management and Budget's (OMB's) 2020 Standards are at <https://example.gov>."] + [""] * 11,
    ["Source: File prepared by U.S. Census Bureau, Population Division, based on OMB, July 2023 delineations."],
]

METRO_FILES = us_county_to_metro.FILES
DELINEATION_URL = f"{METRO_FILES}2023/delineation-files/list1_2023.xlsx"
METRO_PAGES = {
    METRO_FILES: '<a href="?C=N;O=D">Name</a> <a href="2018/">2018/</a> <a href="2020/">2020/</a> '
    '<a href="2023/">2023/</a> <a href="2026/">2026/</a> <a href="time-series/">time-series/</a>',
    # A newer year with no delineation-files folder yet, only historical ones.
    f"{METRO_FILES}2026/": '<a href="historical-delineation-files/">historical-delineation-files/</a>',
    f"{METRO_FILES}2023/": '<a href="delineation-files/">delineation-files/</a>',
    f"{METRO_FILES}2023/delineation-files/": '<a href="list1_2023.xlsx">list1_2023.xlsx</a> '
    '<a href="list2_2023.xlsx">list2_2023.xlsx</a>',
}


class CountyToMetro(unittest.TestCase):
    def fetcher(self, rows=DELINEATION_ROWS, pages=METRO_PAGES):
        def fetch(url, headers=None, data=None):
            if url in pages:
                return pages[url].encode()
            if url == DELINEATION_URL:
                return xlsx(rows)
            raise AssertionError(f"unexpected download: {url}")

        return fetch

    def setUp(self):
        self.result = us_county_to_metro.build(self.fetcher())
        self.rows = {r["county_fips"]: r for r in self.result.rows}

    def test_picks_the_newest_year_that_lists_the_xlsx_file(self):
        self.assertEqual(self.result.source_files, [DELINEATION_URL])
        older = {
            METRO_FILES: '<a href="2018/">2018/</a> <a href="2020/">2020/</a>',
            f"{METRO_FILES}2020/": '<a href="delineation-files/">x</a>',
            f"{METRO_FILES}2020/delineation-files/": '<a href="list1_2020.xls">x</a>',
            f"{METRO_FILES}2018/": '<a href="delineation-files/">x</a>',
            f"{METRO_FILES}2018/delineation-files/": '<a href="list1_Sep_2018.xls">x</a>',
        }
        with self.assertRaisesRegex(RuntimeError, r"no delineation-files folder .* lists a list1_<year>\.xlsx file"):
            us_county_to_metro.build(self.fetcher(pages=older))

    def test_reads_the_month_from_the_title_row(self):
        self.assertEqual(self.result.edition, "2023-07")
        self.assertEqual(us_county_to_metro.edition("LIST 1. CBSAs, MARCH 2020"), "2020-03")

    def test_skips_the_title_header_and_note_rows(self):
        self.assertEqual(list(self.rows), ["01001", "25025", "46013", "46045"])

    def test_reads_shared_inline_and_formatted_strings(self):
        self.assertEqual(
            self.rows["25025"],
            {
                "county_fips": "25025",
                "cbsa_code": "14460",
                "cbsa_type": "Metropolitan",
                "metro_division_code": "14454",
                "metro_division_title": "Boston, MA",
                "csa_code": "148",
                "csa_title": "Boston-Worcester-Providence, MA-RI-NH",
                "county_role": "Central",
            },
        )
        self.assertEqual(
            self.rows["46045"],
            {
                "county_fips": "46045", "cbsa_code": "10100", "cbsa_type": "Micropolitan", "metro_division_code": "",
                "metro_division_title": "", "csa_code": "", "csa_title": "", "county_role": "Outlying",
            },
        )

    def test_the_county_code_keeps_its_leading_zeros(self):
        row = self.rows["01001"]
        self.assertEqual((row["county_fips"], row["metro_division_code"], row["csa_code"]), ("01001", "", "388"))

    def test_passes_the_checks(self):
        dataset = dataclasses.replace(us_county_to_metro.DATASET, min_rows=1)
        others = {
            "us-counties": [{"county_fips": f} for f in ("01001", "25025", "46013", "46045")],
            "us-metro-areas": [{"cbsa_code": c} for c in ("10100", "14460", "33860")],
        }
        self.assertEqual(checks.validate(dataset, self.result.rows, others), [])

    def test_the_patterns_catch_a_lost_zero_and_a_shifted_column(self):
        dataset = dataclasses.replace(us_county_to_metro.DATASET, min_rows=1, references={})
        good = self.rows["25025"]
        for change, column in (
            ({"county_fips": "1001"}, "county_fips"),
            ({"csa_code": "48"}, "csa_code"),
            ({"metro_division_title": "Suffolk County"}, "metro_division_title"),
            ({"csa_title": "Massachusetts"}, "csa_title"),
            ({"cbsa_type": "Metropolitan Statistical Area"}, "cbsa_type"),
        ):
            with self.subTest(column=column):
                problems = checks.validate(dataset, [{**good, **change}], {})
                self.assertTrue(any(p.startswith(f"{column}: 1 bad values") for p in problems), problems)

    def test_a_wrong_header_fails_clearly(self):
        rows = [list(row) for row in DELINEATION_ROWS]
        rows[2][9] = "State FIPS Code"
        with self.assertRaisesRegex(RuntimeError, r"row 3 is .*State FIPS Code.*expects the header"):
            us_county_to_metro.build(self.fetcher(rows))

    def test_a_title_without_a_date_fails_clearly(self):
        rows = [list(row) for row in DELINEATION_ROWS]
        rows[1][0] = "List 1. CORE BASED STATISTICAL AREAS (CBSAs)"
        with self.assertRaisesRegex(RuntimeError, r"title row .* does not end with a month and year"):
            us_county_to_metro.build(self.fetcher(rows))

    def test_a_county_row_after_the_notes_fails_clearly(self):
        rows = DELINEATION_ROWS + [DELINEATION_ROWS[3]]
        with self.assertRaisesRegex(RuntimeError, r"row 11 follows the blank row or notes"):
            us_county_to_metro.build(self.fetcher(rows))

    def test_a_county_code_stored_as_a_number_fails_clearly(self):
        rows = [list(row) for row in DELINEATION_ROWS]
        rows[5][10] = ("number", "1")
        with self.assertRaisesRegex(RuntimeError, r"row 6: state code '01' and county code '1'"):
            us_county_to_metro.build(self.fetcher(rows))

    def test_a_row_the_sheet_leaves_out_keeps_the_rows_after_it_in_place(self):
        rows = [None] + DELINEATION_ROWS[1:]
        self.assertEqual(us_county_to_metro.build(self.fetcher(rows)).rows, self.result.rows)

    def test_spaces_around_a_value_are_stripped(self):
        rows = [list(row) for row in DELINEATION_ROWS]
        rows[3][11] = " Outlying "
        rows[3][3] = ("inline", "Aberdeen, SD ")
        self.assertEqual(us_county_to_metro.build(self.fetcher(rows)).rows, self.result.rows)

    def test_an_unknown_area_type_fails_clearly(self):
        rows = [list(row) for row in DELINEATION_ROWS]
        rows[3][4] = "Metropolitan Area"
        with self.assertRaisesRegex(RuntimeError, r"row 4: unexpected area type 'Metropolitan Area'"):
            us_county_to_metro.build(self.fetcher(rows))

    def test_a_code_without_its_title_fails_clearly(self):
        for column, message in ((5, r"Metropolitan Division Code '14454' and"), (6, r"CSA Code '148' and")):
            with self.subTest(column=column):
                rows = [list(row) for row in DELINEATION_ROWS]
                rows[4][column] = ""
                with self.assertRaisesRegex(RuntimeError, rf"row 5: {message} .* both be set or both empty"):
                    us_county_to_metro.build(self.fetcher(rows))

    def test_a_shared_string_that_is_not_in_the_list_fails_clearly(self):
        rows = [list(row) for row in DELINEATION_ROWS]
        rows[3][0] = ("shared", "999")
        with self.assertRaisesRegex(RuntimeError, r"cell A4: shared string '999' is not among the \d+ in"):
            us_county_to_metro.build(self.fetcher(rows))

    def test_a_damaged_sheet_fails_clearly(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as bundle:
            bundle.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{XLSX_MAIN}"><sheetData>')
        with self.assertRaisesRegex(RuntimeError, r"xl/worksheets/sheet1\.xml is not well-formed XML"):
            us_county_to_metro.read_sheet(out.getvalue())

    def test_a_newer_year_with_a_renamed_file_fails_clearly(self):
        pages = {
            **METRO_PAGES,
            f"{METRO_FILES}2026/": '<a href="delineation-files/">delineation-files/</a>',
            f"{METRO_FILES}2026/delineation-files/": '<a href="list1_Jul_2026.xlsx">list1_Jul_2026.xlsx</a>',
        }
        with self.assertRaisesRegex(RuntimeError, r"2026/delineation-files/ lists \['list1_Jul_2026\.xlsx'\]"):
            us_county_to_metro.build(self.fetcher(pages=pages))


# Neither the first nor the last link is the newest, and as text "91" sorts after "261".
TAXONOMY_PAGE = (
    '<a href="/images/stories/CSV/nucc_taxonomy_251.csv">Version 25.1</a> '
    '<a href="/images/stories/CSV/nucc_taxonomy_261.csv">Version 26.1</a> '
    '<a href="/images/stories/pdf/taxonomy_261_changes.pdf">changes</a> '
    '<a href="/images/stories/CSV/nucc_taxonomy_91.csv">Version 9.1</a>'
)

TAXONOMY = (
    "Code,Grouping,Classification,Specialization,Definition,Notes,Display Name,Section\r\n"
    "207RC0000X,Allopathic & Osteopathic Physicians,Internal Medicine,Cardiovascular Disease,"
    '"An internist who specializes in diseases of the heart\r\nand blood vessels.",'
    '"Source: American Osteopathic Board of Internal Medicine, 2008<br/>Additional Resources: ABIM.  ",'
    "Cardiovascular Disease Physician,Individual\r\n"
    "207R00000X,Allopathic & Osteopathic Physicians,Internal Medicine,,A physician who provides long-term care.,,"
    "Internal Medicine Physician,Individual\r\n"
    "282N00000X,Hospitals,General Acute Care Hospital,,A hospital.,,General Acute Care Hospital,Non-Individual\r\n"
    "207LP4000X,Allopathic & Osteopathic Physicians,Anesthesiology,Pain Medicine,"
    "Care of patients with acute and chronic pain.,Source: Société française.,Pain Medicine Physician,Individual\r\n"
)


class ProviderTaxonomy(unittest.TestCase):
    CSV_URL = "https://www.nucc.org/images/stories/CSV/nucc_taxonomy_261.csv"

    def fetcher(self, raw, page=TAXONOMY_PAGE):
        def fetch(url, headers=None, data=None):
            if url == us_provider_taxonomy.PAGE:
                return page.encode()
            if url == self.CSV_URL:
                return raw
            raise AssertionError(f"unexpected download: {url}")

        return fetch

    def setUp(self):
        self.result = us_provider_taxonomy.build(self.fetcher(TAXONOMY.encode("utf-8")))
        self.rows = {r["code"]: r for r in self.result.rows}

    def test_picks_the_highest_version_number(self):
        self.assertEqual(self.result.edition, "26.1")
        self.assertEqual(self.result.source_files, [self.CSV_URL])

    def test_the_edition_puts_back_the_dot(self):
        self.assertEqual(us_provider_taxonomy.edition("261"), "26.1")
        self.assertEqual(us_provider_taxonomy.edition("91"), "9.1")
        self.assertEqual(us_provider_taxonomy.edition("100"), "10.0")

    def test_every_source_column_is_kept_in_code_order(self):
        self.assertEqual(list(self.rows), ["207LP4000X", "207R00000X", "207RC0000X", "282N00000X"])
        self.assertEqual(
            self.rows["282N00000X"],
            {
                "code": "282N00000X",
                "grouping": "Hospitals",
                "classification": "General Acute Care Hospital",
                "specialization": "",
                "definition": "A hospital.",
                "notes": "",
                "display_name": "General Acute Care Hospital",
                "section": "Non-Individual",
            },
        )

    def test_a_line_break_becomes_one_space_and_values_are_stripped(self):
        row = self.rows["207RC0000X"]
        self.assertEqual(row["definition"], "An internist who specializes in diseases of the heart and blood vessels.")
        self.assertEqual(
            row["notes"], "Source: American Osteopathic Board of Internal Medicine, 2008<br/>Additional Resources: ABIM."
        )

    def test_reads_non_ascii_text_as_utf_8(self):
        self.assertEqual(self.rows["207LP4000X"]["notes"], "Source: Société française.")

    def test_a_byte_order_mark_is_dropped(self):
        result = us_provider_taxonomy.build(self.fetcher(b"\xef\xbb\xbf" + TAXONOMY.encode("utf-8")))
        self.assertEqual(result.rows, self.result.rows)

    def test_passes_the_checks(self):
        dataset = dataclasses.replace(us_provider_taxonomy.DATASET, min_rows=1)
        self.assertEqual(checks.validate(dataset, self.result.rows, {}), [])

    def test_a_wrong_header_fails_clearly(self):
        renamed = TAXONOMY.replace("Display Name", "Display_Name", 1)
        with self.assertRaisesRegex(RuntimeError, r"nucc_taxonomy_261\.csv: the columns are .*Display_Name.*expects the 8 columns"):
            us_provider_taxonomy.build(self.fetcher(renamed.encode("utf-8")))

    def test_a_page_with_no_link_fails_clearly(self):
        page = '<a href="/images/stories/pdf/taxonomy_261_changes.pdf">changes</a>'
        with self.assertRaisesRegex(RuntimeError, r"no nucc_taxonomy_<version>\.csv link"):
            us_provider_taxonomy.build(self.fetcher(TAXONOMY.encode("utf-8"), page))


def dbf(fields, records, deleted=()):
    """Writes a small dBASE III table. fields are (name, type, width) and records are tuples of text."""
    header_length = 32 + 32 * len(fields) + 1
    record_length = 1 + sum(width for _, _, width in fields)
    out = bytearray(struct.pack("<B3sIHH20x", 3, b"\x7e\x03\x02", len(records), header_length, record_length))
    for name, kind, width in fields:
        out += struct.pack("<11sc4xB15x", name.encode(), kind.encode(), width)
    out += b"\r"
    for index, values in enumerate(records):
        out += b"*" if index in deleted else b" "
        for (_, kind, width), value in zip(fields, values):
            out += (value.rjust(width) if kind == "N" else value.ljust(width)).encode("latin-1")
    return bytes(out + b"\x1a")


NWS_FIELDS = [
    ("STATE", "C", 2), ("CWA", "C", 9), ("COUNTYNAME", "C", 24), ("FIPS", "C", 5),
    ("TIME_ZONE", "C", 2), ("FE_AREA", "C", 2), ("LON", "N", 19), ("LAT", "N", 19),
]
NWS_RECORDS = [
    ("CT", "OKX", "Fairfield", "09001", "E", "sw"),
    ("CT", "BOX", "Hartford", "09003", "E", "nc"),
    ("HI", "HFO", "Honolulu", "15003", "H", ""),
    ("HI", "HFO", "Maui", "15009", "H", ""),
    ("FL", "TAE", "Gulf", "12045", "CE", "pa"),
    ("FL", "TAE", "Gulf", "12045", "CE", "pa"),
    ("FL", "JAX", "Duval", "12031", "E", "ne"),
    ("FL", "JAX", "Duval", "12031", "E", "ne"),
    ("AZ", "PSR", "Maricopa", "04013", "m", "cc"),
    ("AZ", "FGZ", "Navajo", "04017", "Mm", "ne"),
    ("FM", "PQW", "Onoun", "64001", "G", ""),
    ("FM", "PQE", "Pakin", "64001", "F", ""),
    ("FM", "PQE", "Nukuoro", "64001", "F", ""),
    ("PW", "PQW", "Koror", "70150", "J", ""),
]
# The Census Gazetteer that us-counties is built from: Connecticut's planning
# regions replace its former counties, and Kalawao County is missing from the
# Weather Service's file.
TZ_COUNTIES = "USPS|GEOID|NAME|ALAND_SQMI|AWATER_SQMI|INTPTLAT|INTPTLONG\n" + "".join(
    f"{state}|{fips}|County {fips}|1|0|1|1\n"
    for state, fips in (
        ("AZ", "04013"), ("AZ", "04017"), ("CT", "09110"), ("CT", "09120"), ("FL", "12031"),
        ("FL", "12045"), ("HI", "15003"), ("HI", "15005"), ("HI", "15009"),
    )
)
# Neither the first nor the last file is the newest: December is the highest
# month in an older year, and February comes before April.
TZ_LINKS = ("c_18mr25", "c_03de25", "c_16ap26", "c_28fe26")
COUNTY_FOLDER = "https://www.weather.gov/source/gis/Shapefiles/County/"


def nws_zip(records=NWS_RECORDS, fields=NWS_FIELDS, name="c_16ap26"):
    rows = [(*record, "-100.00000000000", "40.00000000000") for record in records]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as bundle:
        bundle.writestr(f"{name}.dbf", dbf(fields, rows))
        bundle.writestr(f"{name}.prj", "GEOGCS")
    return out.getvalue()


def nws_page(archive, names=TZ_LINKS, count=None, md5=None):
    count = len(NWS_RECORDS) if count is None else count
    md5 = hashlib.md5(archive).hexdigest() if md5 is None else md5
    cells = "".join(
        f'<td>{n}</td>\n\t<td><a href="/source/gis/Shapefiles/County/{n}.zip">{n}.zip</a></td>\n'
        f'\t<td style="text-align: center;">{count}</td>\n\t<td style="text-align: center;">{md5}<br />\n'
        for n in names
    )
    return (cells + '<a href="/source/gis/Shapefiles/County/cty_chg_log.txt">Change History</a>').encode()


class CountyTimeZones(unittest.TestCase):
    def fetcher(self, archive=None, page=None):
        archive = nws_zip() if archive is None else archive
        page = nws_page(archive) if page is None else page

        def fetch(url, headers=None, data=None):
            if url == us_county_time_zones.PAGE:
                return page
            if url == COUNTY_FOLDER + "c_16ap26.zip":
                return archive
            if url.endswith("/gazetteer/"):
                return b'<a href="2026_Gazetteer/">x</a>'
            if url.endswith("/2026_Gazetteer/"):
                return b'<a href="2026_Gaz_counties_national.zip">x</a>'
            if url.endswith("2026_Gaz_counties_national.zip"):
                return zipped("2026_Gaz_counties_national.txt", TZ_COUNTIES)
            raise AssertionError(f"unexpected download: {url}")

        return fetch

    def setUp(self):
        self.result = us_county_time_zones.build(self.fetcher())
        self.rows = {r["county_fips"]: r for r in self.result.rows}

    def records(self, *extra):
        return [{"STATE": r[0], "FIPS": r[3], "TIME_ZONE": r[4]} for r in NWS_RECORDS] + list(extra)

    def counties(self, *extra):
        return [{"county_fips": r["county_fips"], "state_abbr": r["state_abbr"]} for r in us_counties.build(self.fetcher()).rows] + [
            {"county_fips": fips, "state_abbr": state} for state, fips in extra
        ]

    def test_picks_the_newest_file_across_month_codes_and_years(self):
        self.assertEqual(self.result.edition, "2026-04-16")
        self.assertEqual(
            self.result.source_files,
            [COUNTY_FOLDER + "c_16ap26.zip", "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_counties_national.zip"],
        )

    def test_a_corrected_copy_wins_over_the_first_file_of_its_date(self):
        page = nws_page(b"", names=("c_16ap26", "c_16ap26a", "c_18mr25")).decode()
        url, edition, _ = us_county_time_zones.latest_file(lambda url: page.encode())
        self.assertEqual((url, edition), (COUNTY_FOLDER + "c_16ap26a.zip", "2026-04-16"))

    def test_an_unknown_month_code_fails_clearly(self):
        page = nws_page(b"", names=("c_16ap26", "c_16xx26"))
        with self.assertRaisesRegex(RuntimeError, r"c_16xx26\.zip: unknown month code 'xx'"):
            us_county_time_zones.latest_file(lambda url: page)

    def test_a_year_past_next_year_is_from_the_1900s(self):
        page = nws_page(b"", names=("c_17je99", "c_16ap26"))
        url, edition, _ = us_county_time_zones.latest_file(lambda url: page)
        self.assertEqual((url, edition), (COUNTY_FOLDER + "c_16ap26.zip", "2026-04-16"))
        page = nws_page(b"", names=("c_17je99",))
        self.assertEqual(us_county_time_zones.latest_file(lambda url: page)[1], "1999-06-17")

    def test_an_impossible_date_fails_clearly(self):
        page = nws_page(b"", names=("c_16ap26", "c_31fe26"))
        with self.assertRaisesRegex(RuntimeError, r"c_31fe26\.zip: 31fe26 is not a date"):
            us_county_time_zones.latest_file(lambda url: page)

    def test_the_dbase_reader(self):
        fields = [("CODE", "C", 5), ("NAME", "C", 8), ("SIZE", "N", 6)]
        data = dbf(fields, [("01001", "Autauga", "12.5"), ("99999", "gone", "0"), ("02013", "Aléut", "-3")], deleted={1})
        self.assertEqual(
            us_county_time_zones.read_dbf(data),
            (
                [("CODE", "C"), ("NAME", "C"), ("SIZE", "N")],
                [{"CODE": "01001", "NAME": "Autauga", "SIZE": "12.5"}, {"CODE": "02013", "NAME": "Aléut", "SIZE": "-3"}],
            ),
        )
        with self.assertRaisesRegex(RuntimeError, r"too short for its 3 records"):
            us_county_time_zones.read_dbf(data[:-20])
        with self.assertRaisesRegex(RuntimeError, r"the dBASE fields take 20 bytes, and the header says 21"):
            us_county_time_zones.read_dbf(data[:10] + struct.pack("<H", 21) + data[12:])
        with self.assertRaisesRegex(RuntimeError, r"the dBASE file is 40 bytes, shorter than its 129-byte header"):
            us_county_time_zones.read_dbf(data[:40])
        with self.assertRaisesRegex(RuntimeError, r"the dBASE field name at byte 32 is not ASCII"):
            us_county_time_zones.read_dbf(data[:32] + b"\xff" + data[33:])

    def test_records_that_agree_collapse_to_one_row(self):
        self.assertEqual(
            self.rows["12031"],
            {
                "county_fips": "12031", "state_abbr": "FL", "time_zone": "America/New_York", "utc_offset": "-05:00",
                "observes_dst": "true", "second_time_zone": "", "nws_code": "E",
            },
        )
        self.assertEqual(
            list(self.rows), ["04013", "04017", "09110", "09120", "12031", "12045", "15003", "15005", "15009", "64001", "70150"]
        )

    def test_a_county_that_a_boundary_divides_lists_both_zones_in_the_source_order(self):
        gulf = self.rows["12045"]
        self.assertEqual((gulf["time_zone"], gulf["utc_offset"], gulf["second_time_zone"], gulf["nws_code"]),
                         ("America/Chicago", "-06:00", "America/New_York", "CE"))
        navajo = self.rows["04017"]
        self.assertEqual((navajo["time_zone"], navajo["observes_dst"], navajo["second_time_zone"]),
                         ("America/Denver", "true", "America/Phoenix"))

    def test_a_code_without_daylight_saving_time(self):
        maricopa = self.rows["04013"]
        self.assertEqual((maricopa["time_zone"], maricopa["utc_offset"], maricopa["observes_dst"], maricopa["second_time_zone"]),
                         ("America/Phoenix", "-07:00", "false", ""))
        self.assertEqual((self.rows["70150"]["time_zone"], self.rows["70150"]["utc_offset"]), ("Pacific/Palau", "+09:00"))

    def test_records_that_disagree_become_two_zones_the_more_common_first(self):
        row = self.rows["64001"]
        self.assertEqual((row["time_zone"], row["utc_offset"], row["second_time_zone"], row["nws_code"]),
                         ("Pacific/Pohnpei", "+11:00", "Pacific/Guam", "F/G"))
        with self.assertRaisesRegex(RuntimeError, r"county 12031 has records with TIME_ZONE values \['E', 'CE'\]"):
            us_county_time_zones.shape(self.records({"STATE": "FL", "FIPS": "12031", "TIME_ZONE": "CE"}), self.counties())

    def test_a_county_of_the_states_whose_records_disagree_fails(self):
        with self.assertRaisesRegex(RuntimeError, r"county 12031 has records with TIME_ZONE values \['E', 'C'\]"):
            us_county_time_zones.shape(self.records({"STATE": "FL", "FIPS": "12031", "TIME_ZONE": "C"}), self.counties())

    def test_a_county_in_another_state_than_us_counties_fails(self):
        records = [r if r["FIPS"] != "12031" else {**r, "STATE": "GA"} for r in self.records()]
        with self.assertRaisesRegex(RuntimeError, r"county 12031 is in FL in us-counties and in GA in the source"):
            us_county_time_zones.shape(records, self.counties())

    def test_a_missing_county_takes_the_zone_of_a_uniform_state(self):
        for fips, zone in (("09110", "America/New_York"), ("09120", "America/New_York"), ("15005", "Pacific/Honolulu")):
            with self.subTest(fips=fips):
                self.assertEqual((self.rows[fips]["time_zone"], self.rows[fips]["nws_code"]), (zone, ""))

    def test_a_missing_county_in_a_state_of_several_zones_fails(self):
        with self.assertRaisesRegex(
            RuntimeError, r"county 12086 is not in the source, and the source's FL records hold the TIME_ZONE values \['CE', 'E'\]"
        ):
            us_county_time_zones.shape(self.records(), self.counties(("FL", "12086")))

    def test_the_former_connecticut_counties_are_dropped(self):
        self.assertFalse({"09001", "09003"} & set(self.rows))
        self.assertEqual(self.rows["09110"]["state_abbr"], "CT")

    def test_another_code_missing_from_us_counties_fails(self):
        with self.assertRaisesRegex(RuntimeError, r"county 12999 \(FL\) is in the source and not in us-counties"):
            us_county_time_zones.shape(self.records({"STATE": "FL", "FIPS": "12999", "TIME_ZONE": "E"}), self.counties())

    def test_an_unknown_code_fails_clearly(self):
        with self.assertRaisesRegex(RuntimeError, r"county 12031: unknown TIME_ZONE value 'X'"):
            us_county_time_zones.shape([{"STATE": "FL", "FIPS": "12031", "TIME_ZONE": "X"}], [])

    def test_a_download_that_differs_from_the_page_fails(self):
        archive = nws_zip()
        with self.assertRaisesRegex(RuntimeError, r"c_16ap26\.zip: the download's MD5 sum differs"):
            us_county_time_zones.build(self.fetcher(archive, nws_page(archive, md5="0" * 32)))
        with self.assertRaisesRegex(RuntimeError, r"c_16ap26\.zip holds 14 records, and the page lists 15"):
            us_county_time_zones.build(self.fetcher(archive, nws_page(archive, count=15)))

    def test_changed_fields_fail_clearly(self):
        fields = [("FE_AREAS" if name == "FE_AREA" else name, kind, width) for name, kind, width in NWS_FIELDS]
        archive = nws_zip(fields=fields)
        with self.assertRaisesRegex(RuntimeError, r"c_16ap26\.dbf: the fields are .*FE_AREAS.*and the build expects"):
            us_county_time_zones.build(self.fetcher(archive))

    def test_passes_the_checks(self):
        others = {"us-counties": self.counties(), "us-states": [{"state_abbr": s} for s in ("AZ", "CT", "FL", "HI")]}
        dataset = dataclasses.replace(us_county_time_zones.DATASET, min_rows=1)
        self.assertEqual(checks.validate(dataset, self.result.rows, others), [])

    def test_offsets_and_daylight_saving_match_the_time_zone_database(self):
        try:
            import zoneinfo

            zoneinfo.ZoneInfo("America/New_York")
        except Exception:  # noqa: BLE001 - no time zone data on this machine
            self.skipTest("no time zone data")
        for letter, (name, offset, daylight) in us_county_time_zones.ZONES.items():
            with self.subTest(letter=letter):
                zone = zoneinfo.ZoneInfo(name)
                january, july = (datetime.datetime(2026, month, 15, 12, tzinfo=zone).utcoffset() for month in (1, 7))
                minutes = int(min(january, july).total_seconds()) // 60
                self.assertEqual(offset, f"{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}")
                self.assertEqual(daylight, january != july)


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


ACS = us_demographics.SUMMARY_FILE
ACS_TABLES = ["b01003", "b11001", "b19013", "b19301", "b01002", "b25077", "b17001", "b15003"]
# How many estimates each saved table holds: enough for the ones the build reads.
ACS_WIDTH = {"B01003": 1, "B11001": 2, "B19013": 1, "B19301": 1, "B01002": 3, "B25077": 1, "B17001": 3, "B15003": 25}
# GEO_ID -> {estimate: value}. An estimate left out is 7. The nation and a state are other geography types.
ACS_ROWS = {
    "0100000US": {},
    "0400000US01": {},
    "0500000US01001": {"B01003_E001": "59947", "B19013_E001": "72481", "B01002_E001": "39.0",
                       "B15003_E022": "100", "B15003_E023": "20", "B15003_E024": "3", "B15003_E025": "1"},
    "860Z200US00601": {"B01003_E001": "16669", "B19013_E001": "250001", "B25077_E001": "-666666666",
                       "B01002_E001": "-999999999", "B17001_E001": "16634", "B17001_E002": "9964"},
    "860Z200US00602": {"B01003_E001": "0", "B19013_E001": "-666666666", "B15003_E024": "-666666666"},
    "795P200US0100100": {"B01003_E001": "123456"},
}


def acs_file(table: str, rows: dict = ACS_ROWS, header: list | None = None) -> str:
    names = [f"{table}_{kind}{n:03d}" for n in range(1, ACS_WIDTH[table] + 1) for kind in "EM"]
    header = header or ["GEO_ID", *names]
    lines = ["|".join(header)]
    for geo_id, values in rows.items():
        lines.append("|".join([geo_id] + [values.get(name, "7" if "_E" in name else "-555555555") for name in names]))
    return "\n".join(lines) + "\n"


def acs_listing(year: str, tables=ACS_TABLES) -> str:
    links = [f'<a href="acsdt5y{year}-{t}.dat">x</a> <a href="acsdt5y{year}-{t}a.dat">x</a>' for t in tables]
    return '<a href="?C=N;O=D">Name</a> <a href="/programs-surveys/acs/">Parent</a> ' + " ".join(links)


class FakeCensus:
    """Lists the years 2022 to 2025: 2025 answers 401, 2024 lacks B15003 and 2023 has every table."""

    def __init__(self, files=None, folders=None):
        self.files = {f"acsdt5y2023-{t}.dat": acs_file(t.upper()) for t in ACS_TABLES}
        self.files.update(files or {})
        self.folders = {"2025": 401, "2024": acs_listing("2024", ACS_TABLES[:-1]), "2023": acs_listing("2023"), "2022": 404}
        self.folders.update(folders or {})
        self.calls: list[str] = []

    def __call__(self, url, headers=None, data=None, info=None, method=None):
        self.calls.append(url)
        if url == ACS:
            return b" ".join(f'<a href="{year}/">{year}/</a>'.encode() for year in ("2022", "2023", "2024", "2025"))
        for year, answer in self.folders.items():
            if url == us_demographics.folder(year):
                if isinstance(answer, int):
                    # The pipeline's fetch raises a RuntimeError whose cause is the HTTPError.
                    error = urllib.error.HTTPError(url, answer, "Unauthorized", {}, None)
                    raise RuntimeError(f"could not download {url}: {error}") from error
                return answer.encode()
        name = url.rsplit("/", 1)[-1]
        if url == us_demographics.folder("2023") + name and name in self.files:
            return self.files[name].encode()
        raise AssertionError(f"unexpected download: {url}")


class Demographics(unittest.TestCase):
    def setUp(self):
        self.fake = FakeCensus()
        self.zips = us_demographics.build_zip_areas(self.fake)
        self.counties = us_demographics.build_counties(self.fake)
        self.zip_rows = {r["zcta"]: r for r in self.zips.rows}

    def test_picks_the_newest_released_year_with_every_table(self):
        self.assertEqual(self.zips.edition, "2019-2023")
        self.assertEqual(self.counties.edition, "2019-2023")
        self.assertEqual(
            self.zips.source_files, [us_demographics.folder("2023") + f"acsdt5y2023-{t}.dat" for t in ACS_TABLES]
        )

    def test_the_two_datasets_share_one_download_of_each_table(self):
        downloads = [url for url in self.fake.calls if url.endswith(".dat")]
        self.assertEqual(len(downloads), len(ACS_TABLES))
        self.assertEqual(len(set(downloads)), len(ACS_TABLES))

    def test_both_geography_types_come_from_one_file_and_others_are_ignored(self):
        self.assertEqual([r["zcta"] for r in self.zips.rows], ["00601", "00602"])
        self.assertEqual([r["county_fips"] for r in self.counties.rows], ["01001"])
        self.assertNotIn("123456", {r["population"] for r in self.zips.rows + self.counties.rows})

    def test_estimates_are_kept_as_published(self):
        county = self.counties.rows[0]
        self.assertEqual(list(county), [c.name for c in us_demographics.COUNTIES.columns])
        self.assertEqual(
            (county["population"], county["median_household_income"], county["median_age"], county["households"]),
            ("59947", "72481", "39.0", "7"),
        )
        self.assertEqual(self.zip_rows["00601"]["median_household_income"], "250001", "a capped median stays")
        self.assertEqual(self.zip_rows["00602"]["population"], "0")

    def test_a_no_estimate_code_becomes_empty(self):
        self.assertEqual(self.zip_rows["00601"]["median_home_value"], "")
        self.assertEqual(self.zip_rows["00601"]["median_age"], "")
        self.assertEqual(self.zip_rows["00602"]["median_household_income"], "")
        self.assertEqual(us_demographics.estimate("-888888888", "B19013_E001"), "", "not applicable")

    def test_bachelors_or_higher_adds_four_degrees_and_is_empty_when_one_is(self):
        self.assertEqual(self.counties.rows[0]["adults_with_bachelors_or_higher"], "124")
        self.assertEqual(self.zip_rows["00601"]["adults_with_bachelors_or_higher"], "28")
        self.assertEqual(self.zip_rows["00602"]["adults_with_bachelors_or_higher"], "")
        self.assertEqual(us_demographics.total(["1", "", "2"]), "")

    def test_poverty_columns(self):
        row = self.zip_rows["00601"]
        self.assertEqual((row["poverty_status_population"], row["population_below_poverty"]), ("16634", "9964"))

    def many_zip_areas(self, table: str, drop: str) -> FakeCensus:
        """Every table holds 00601, 00602 and 50 more ZIP areas, and table lacks the GEO_ID drop."""
        rows = {**ACS_ROWS, **{f"860Z200US{n:05d}": {} for n in range(1000, 1050)}}
        files = {f"acsdt5y2023-{t}.dat": acs_file(t.upper(), rows) for t in ACS_TABLES}
        files[f"acsdt5y2023-{table.lower()}.dat"] = acs_file(table, {k: v for k, v in rows.items() if k != drop})
        return FakeCensus(files)

    def test_per_capita_income_may_lack_a_few_zip_areas(self):
        fake = self.many_zip_areas("B19301", "860Z200US00602")
        row = {r["zcta"]: r for r in us_demographics.build_zip_areas(fake).rows}["00602"]
        self.assertEqual((row["per_capita_income"], row["households"]), ("", "7"))

    def test_per_capita_income_fails_when_it_lacks_more_than_2_percent_of_zip_areas(self):
        rows = {geo_id: values for geo_id, values in ACS_ROWS.items() if geo_id != "860Z200US00602"}
        fake = FakeCensus({"acsdt5y2023-b19301.dat": acs_file("B19301", rows)})
        with self.assertRaisesRegex(RuntimeError, r"B19301 lacks 1 of the 2 zcta codes in B01003, such as \['00602'\]"):
            us_demographics.build_zip_areas(fake)

    def test_another_table_that_drops_a_geography_fails(self):
        for table, drop, key in (("B19013", "860Z200US01000", "zcta"), ("B19301", "0500000US01001", "county_fips")):
            with self.subTest(table=table, key=key):
                fake = self.many_zip_areas(table, drop)
                with self.assertRaisesRegex(RuntimeError, rf"{table} lacks 1 of the \d+ {key} codes in B01003"):
                    us_demographics.build_counties(fake)

    def test_passes_the_checks(self):
        others = {"us-zip-areas": [{"zcta": "00601"}, {"zcta": "00602"}], "us-counties": [{"county_fips": "01001"}]}
        for dataset, result in ((us_demographics.ZIP_AREAS, self.zips), (us_demographics.COUNTIES, self.counties)):
            with self.subTest(dataset=dataset.name):
                self.assertEqual(checks.validate(dataclasses.replace(dataset, min_rows=1), result.rows, others), [])

    def test_the_patterns_catch_a_lost_zero_and_a_shifted_column(self):
        dataset = dataclasses.replace(us_demographics.ZIP_AREAS, min_rows=1)
        others = {"us-zip-areas": [{"zcta": "00601"}, {"zcta": "601"}]}
        good = self.zip_rows["00601"]
        for change, column in (
            ({"zcta": "601"}, "zcta"),
            ({"population": "39.0"}, "population"),
            ({"median_age": "16669"}, "median_age"),
            ({"median_household_income": "-666666666"}, "median_household_income"),
            ({"households": ""}, "households"),
        ):
            with self.subTest(column=column):
                problems = checks.validate(dataset, [{**good, **change}], others)
                self.assertTrue(any(p.startswith(f"{column}: 1 bad values") for p in problems), problems)

    def test_a_wrong_header_fails_clearly(self):
        header = ["GEO_ID", "B19013_E002", "B19013_M002"]
        fake = FakeCensus({"acsdt5y2023-b19013.dat": acs_file("B19013", header=header)})
        with self.assertRaisesRegex(RuntimeError, r"acsdt5y2023-b19013\.dat: the header is .*B19013_E002.*expects GEO_ID first and \['B19013_E001'\]"):
            us_demographics.build_zip_areas(fake)

    def test_a_short_line_fails_clearly(self):
        fake = FakeCensus({"acsdt5y2023-b01003.dat": acs_file("B01003") + "860Z200US00603|5\n"})
        with self.assertRaisesRegex(RuntimeError, r"b01003\.dat line 8: 2 values, expected 3"):
            us_demographics.build_counties(fake)

    def test_an_unknown_negative_value_fails_clearly(self):
        rows = {**ACS_ROWS, "860Z200US00601": {"B19013_E001": "-222222222"}}
        fake = FakeCensus({"acsdt5y2023-b19013.dat": acs_file("B19013", rows)})
        with self.assertRaisesRegex(RuntimeError, r"B19013_E001: '-222222222' is neither a number nor a code"):
            us_demographics.build_zip_areas(fake)

    def test_a_geography_absent_from_the_population_table_fails(self):
        rows = {**ACS_ROWS, "0500000US01003": {}}
        fake = FakeCensus({"acsdt5y2023-b11001.dat": acs_file("B11001", rows)})
        with self.assertRaisesRegex(RuntimeError, r"B11001 has 1 county_fips codes that B01003 lacks, such as \['01003'\]"):
            us_demographics.build_counties(fake)

    def test_no_released_year_fails_clearly(self):
        fake = FakeCensus(folders={"2023": 403})
        with self.assertRaisesRegex(
            RuntimeError, r"no year .* five-year folder .*: 2025 answers 401; 2024 lacks B15003; 2023 answers 403; 2022 answers 404"
        ):
            us_demographics.build_zip_areas(fake)

    def test_a_server_error_is_not_taken_for_an_unreleased_year(self):
        fake = FakeCensus(folders={"2025": 500})
        with self.assertRaisesRegex(RuntimeError, r"could not download .*2025.*HTTP Error 500"):
            us_demographics.build_zip_areas(fake)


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


class IncrementalChecks(unittest.TestCase):
    """The Validator, fed one row at a time, gives the messages validate() gave before it existed."""

    CASES = {
        "good rows": (sample(), [row(), row("01003", "Baldwin")], {}, None, []),
        "a lost leading zero": (
            sample(), [row(), row("1001"), row("1003")], {}, None, ["code: 2 bad values, first on line 3: '1001'"]
        ),
        "an empty required value": (sample(), [row(), row("01003", name="")], {}, None, ["name: 1 bad values, first on line 3: ''"]),
        "padding and a line break": (
            sample(),
            [row(name=" Autauga"), row("01003", note="a\nb")],
            {},
            None,
            ["name: 1 bad values, first on line 2: ' Autauga'", "note: 1 bad values, first on line 3: 'a\\nb'"],
        ),
        "a repeated key": (sample(), [row(), row(), row()], {}, None, ["2 rows repeat the key ['code']"]),
        "a repeated two-column key": (
            sample(key=["code", "name"]), [row(), row(name="Other"), row()], {}, None, ["1 rows repeat the key ['code', 'name']"]
        ),
        "wrong columns": (sample(), [{"code": "01001"}, row()], {}, None, ["columns are ['code'], expected ['code', 'name', 'note']"]),
        "no rows": (sample(), [], {}, None, ["no rows"]),
        "a count outside the range": (sample(max_rows=1), [row(), row("01003")], {}, None, ["2 rows, outside the expected 1 to 1"]),
        "a large swing": (
            sample(), [row(f"{n:05d}") for n in range(1, 9)], {}, 10, ["8 rows, more than 10% away from the 10 published now"]
        ),
        "missing references": (
            sample(references={"code": ("other", "id")}),
            [row(), row("01003"), row("01005", note="x")],
            {"other": [{"id": "01005"}]},
            None,
            ["code: 2 values are not in other.id, such as ['01001', '01003']"],
        ),
        "an unavailable reference": (
            sample(references={"code": ("other", "id")}), [row()], {}, None, ["code: the dataset other it refers to is not available"]
        ),
        "a tolerated reference": (
            sample(references={"code": ("other", "id")}, allowed_missing={"code": 1}), [row()], {"other": [{"id": "99999"}]}, None, []
        ),
        "every problem at once": (
            sample(max_rows=2, references={"code": ("other", "id")}),
            [row("1001", name=""), row("1001"), row("01003", note=" x")],
            {"other": []},
            30,
            [
                "3 rows, outside the expected 1 to 2",
                "3 rows, more than 10% away from the 30 published now",
                "code: 2 bad values, first on line 2: '1001'",
                "name: 1 bad values, first on line 2: ''",
                "note: 1 bad values, first on line 4: ' x'",
                "1 rows repeat the key ['code']",
                "code: 2 values are not in other.id, such as ['01003', '1001']",
            ],
        ),
    }

    def test_row_by_row_matches_the_earlier_messages(self):
        for name, (dataset, rows, others, previous, expected) in self.CASES.items():
            with self.subTest(name):
                validator = checks.Validator(dataset, others, previous)
                for line in rows:
                    validator.add(line)
                self.assertEqual(validator.finish(), expected)
                self.assertEqual(checks.validate(dataset, rows, others, previous), expected)

    def test_validate_takes_an_iterator(self):
        self.assertEqual(checks.validate(sample(), iter([row(), row()]), {}), ["1 rows repeat the key ['code']"])


EO_HEADER = us_exempt_organizations.HEADER
EO_ROW = {
    "EIN": "000019818", "NAME": "PALMER SECOND BAPTIST CHURCH", "ICO": "", "STREET": "1050 THORNDIKE ST",
    "CITY": "PALMER", "STATE": "MA", "ZIP": "01069-1507", "GROUP": "3125", "SUBSECTION": "03", "AFFILIATION": "9",
    "CLASSIFICATION": "7000", "RULING": "195504", "DEDUCTIBILITY": "1", "FOUNDATION": "10", "ACTIVITY": "001000000",
    "ORGANIZATION": "5", "STATUS": "01", "TAX_PERIOD": "", "ASSET_CD": "0", "INCOME_CD": "0", "FILING_REQ_CD": "06",
    "PF_FILING_REQ_CD": "0", "ACCT_PD": "12", "ASSET_AMT": "", "INCOME_AMT": "", "REVENUE_AMT": "", "NTEE_CD": "",
    "SORT_NAME": "5662",
}


def eo_file(*changes: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(EO_HEADER)
    for change in changes:
        writer.writerow([{**EO_ROW, **change}[name] for name in EO_HEADER])
    return out.getvalue()


EO_FILES = {
    "eo1.csv": eo_file(
        {},
        {
            "EIN": "010674605", "NAME": "SMITH, JONES & CO FOUNDATION", "CITY": "  BOSTON ", "ZIP": "02127-0000",
            "RULING": "000000", "TAX_PERIOD": "202512", "ASSET_AMT": "1234", "INCOME_AMT": "-56",
            "REVENUE_AMT": "-7", "NTEE_CD": "X20", "SORT_NAME": "", "GROUP": "0000",
        },
    ),
    "eo2.csv": eo_file({"EIN": "200000001", "CITY": "COLUMBUS", "STATE": "OH", "ZIP": "43215-4321"}),
    "eo3.csv": eo_file({"EIN": "300000001", "CITY": "LOS ANGELES", "STATE": "CA", "ZIP": "90001-1234"}),
    "eo4.csv": eo_file(
        {"EIN": "980000001", "CITY": "TORONTO", "STATE": "", "ZIP": "00000-0000"},
        {"EIN": "980000002", "CITY": "APO", "STATE": "AE", "ZIP": "09012-0001"},
    ),
}
EO_MODIFIED = {
    "eo1.csv": "Mon, 09 Nov 2026 05:10:54 GMT",
    "eo2.csv": "Mon, 09 Nov 2026 05:10:56 GMT",
    "eo3.csv": "Mon, 09 Nov 2026 05:10:59 GMT",
    "eo4.csv": "Tue, 10 Nov 2026 01:00:00 GMT",
}


class FakeIRS:
    """Hands the build four small saved files, and their Last-Modified dates through the info argument."""

    def __init__(self, files=None, modified=None):
        self.files = dict(EO_FILES if files is None else files)
        self.modified = dict(EO_MODIFIED if modified is None else modified)
        self.calls: list[tuple[str, str | None]] = []
        # Files whose download, though not their HEAD request, breaks the connection.
        self.broken: set[str] = set()

    def __call__(self, url, headers=None, data=None, info=None, method=None):
        prefix = "https://www.irs.gov/pub/irs-soi/"
        assert url.startswith(prefix), f"unexpected download: {url}"
        name = url[len(prefix):]
        self.calls.append((name, method))
        if name in self.broken and method != "HEAD":
            raise ConnectionError(f"{name}: connection reset by peer")
        if info is not None and self.modified.get(name):
            info["last-modified"] = self.modified[name]
        return b"" if method == "HEAD" else self.files[name].encode("utf-8")


class ExemptOrganizations(unittest.TestCase):
    def build(self, fake=None):
        result = us_exempt_organizations.build(fake or FakeIRS())
        return result, {r["ein"]: r for r in result.rows}

    def test_reads_the_edition_before_any_file_downloads(self):
        fake = FakeIRS()
        result = us_exempt_organizations.build(fake)
        self.assertEqual(result.edition, "2026-11-10", "the newest of the four dates")
        self.assertEqual(result.source_files, us_exempt_organizations.FILES)
        self.assertEqual({method for _, method in fake.calls}, {"HEAD"})
        next(result.rows)
        self.assertEqual(fake.calls[-1], ("eo1.csv", None))
        self.assertNotIn(("eo2.csv", None), fake.calls, "one file at a time")
        self.assertEqual([r["ein"] for r in result.rows], ["010674605", "200000001", "300000001", "980000001", "980000002"])

    def test_every_source_column_is_kept_with_zip_split_in_two(self):
        _, rows = self.build()
        self.assertEqual(
            rows["000019818"],
            {
                "ein": "000019818", "name": "PALMER SECOND BAPTIST CHURCH", "care_of_name": "",
                "street": "1050 THORNDIKE ST", "city": "PALMER", "state_abbr": "MA", "zip": "01069", "zip4": "1507",
                "group_exemption_number": "3125", "subsection_code": "03", "affiliation_code": "9",
                "classification_codes": "7000", "ruling_month": "1955-04", "deductibility_code": "1",
                "foundation_code": "10", "activity_codes": "001000000", "organization_code": "5",
                "exempt_status_code": "01", "tax_period": "", "asset_code": "0", "income_code": "0",
                "filing_requirement_code": "06", "pf_filing_requirement_code": "0", "accounting_period_month": "12",
                "asset_amount": "", "income_amount": "", "revenue_amount": "", "ntee_code": "", "secondary_name": "5662",
            },
        )
        self.assertEqual(list(rows["000019818"]), [c.name for c in us_exempt_organizations.DATASET.columns])

    def test_transformations(self):
        _, rows = self.build()
        second = rows["010674605"]
        self.assertEqual((second["zip"], second["zip4"]), ("02127", "0000"), "a real 0000 extension stays")
        self.assertEqual(second["ruling_month"], "", "RULING 000000 becomes empty")
        self.assertEqual(second["tax_period"], "2025-12")
        self.assertEqual(second["city"], "BOSTON", "surrounding spaces go")
        self.assertEqual(second["name"], "SMITH, JONES & CO FOUNDATION")
        self.assertEqual((second["income_amount"], second["revenue_amount"]), ("-56", "-7"))
        self.assertEqual(second["group_exemption_number"], "0000")
        foreign = rows["980000001"]
        self.assertEqual((foreign["state_abbr"], foreign["zip"], foreign["zip4"]), ("", "", ""), "the placeholder ZIP code")
        self.assertEqual((rows["980000002"]["zip"], rows["980000002"]["zip4"]), ("09012", "0001"))

    def test_passes_the_checks(self):
        result = us_exempt_organizations.build(FakeIRS())
        dataset = dataclasses.replace(us_exempt_organizations.DATASET, min_rows=1)
        states = {"us-states": [{"state_abbr": s} for s in ("MA", "OH", "CA")]}
        self.assertEqual(checks.validate(dataset, result.rows, states), [])

    def test_the_patterns_catch_a_lost_zero_and_a_shifted_column(self):
        dataset = dataclasses.replace(us_exempt_organizations.DATASET, min_rows=1)
        _, rows = self.build()
        good = rows["000019818"]
        for change, column in (
            ({"ein": "19818"}, "ein"),
            ({"subsection_code": "3"}, "subsection_code"),
            ({"zip": "1069"}, "zip"),
            ({"city": "01069"}, "city"),
            ({"city": "1050 THORNDIKE ST"}, "city"),
            ({"ruling_month": "195504"}, "ruling_month"),
            ({"asset_amount": "0012"}, "asset_amount"),
            ({"name": "PALMER\x1fCHURCH"}, "name"),
        ):
            with self.subTest(column=column):
                problems = checks.validate(dataset, [{**good, **change}], {"us-states": [{"state_abbr": "MA"}]})
                self.assertTrue(any(p.startswith(f"{column}: 1 bad values") for p in problems), problems)

    def test_accented_and_lowercase_names_and_cities_pass(self):
        dataset = dataclasses.replace(us_exempt_organizations.DATASET, min_rows=1)
        _, rows = self.build()
        row = {
            **rows["000019818"], "name": "Société Saint-Jean-Baptiste", "care_of_name": "José Núñez",
            "street": "12 Calle Méndez Vigo", "city": "Mayagüez", "secondary_name": "Église Évangélique",
        }
        self.assertEqual(checks.validate(dataset, [row], {"us-states": [{"state_abbr": "MA"}]}), [])

    def test_a_wrong_header_fails_clearly(self):
        files = {**EO_FILES, "eo3.csv": EO_FILES["eo3.csv"].replace("NTEE_CD,SORT_NAME", "NTEE_CD,SORT_NAME,EXTRA", 1)}
        result = us_exempt_organizations.build(FakeIRS(files))
        with self.assertRaisesRegex(RuntimeError, r"eo3\.csv: the columns are .*EXTRA.*expects the 28 columns"):
            list(result.rows)

    def test_a_short_line_fails_clearly(self):
        files = {**EO_FILES, "eo2.csv": EO_FILES["eo2.csv"] + "200000002,TOO SHORT\n"}
        with self.assertRaisesRegex(RuntimeError, r"eo2\.csv line 3: 2 values, expected 28"):
            list(us_exempt_organizations.build(FakeIRS(files)).rows)

    def test_a_missing_last_modified_fails_clearly(self):
        modified = {**EO_MODIFIED, "eo2.csv": ""}
        with self.assertRaisesRegex(RuntimeError, r"eo2\.csv sent no Last-Modified header"):
            us_exempt_organizations.build(FakeIRS(modified=modified))

    def test_a_file_replaced_during_the_build_fails(self):
        fake = FakeIRS()
        result = us_exempt_organizations.build(fake)
        fake.modified["eo2.csv"] = "Wed, 09 Dec 2026 05:00:00 GMT"
        with self.assertRaisesRegex(RuntimeError, r"eo2\.csv changed during the build"):
            list(result.rows)


class ExemptOrganizationCodes(unittest.TestCase):
    """The build checks the PDF's checksum and returns the table transcribed in the module."""

    PDF = b"%PDF-1.7 a small stand-in for eo-info.pdf"

    def fetcher(self, content):
        def fetch(url, headers=None, data=None, info=None, method=None):
            self.assertEqual(url, "https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf")
            return content

        return fetch

    def setUp(self):
        patcher = mock.patch.object(us_exempt_organization_codes, "SHA256", hashlib.sha256(self.PDF).hexdigest())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.rows = us_exempt_organization_codes.table()

    def test_returns_the_table_when_the_checksum_matches(self):
        result = us_exempt_organization_codes.build(self.fetcher(self.PDF))
        self.assertEqual(result.edition, "2026-01")
        self.assertEqual(result.source_files, ["https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf"])
        self.assertEqual(result.rows, self.rows)

    def test_a_changed_document_fails_and_names_both_checksums(self):
        changed = self.PDF + b" revised"
        expected = hashlib.sha256(self.PDF).hexdigest()
        with self.assertRaises(RuntimeError) as caught:
            us_exempt_organization_codes.build(self.fetcher(changed))
        message = str(caught.exception)
        self.assertIn(hashlib.sha256(changed).hexdigest(), message)
        self.assertIn(expected, message)
        self.assertIn("A person must compare the new document with the table", message)

    def test_a_response_that_is_no_pdf_fails_as_a_bad_download(self):
        for content in (b"", b"<html>error</html>"):
            with self.subTest(content=content):
                with self.assertRaises(RuntimeError) as caught:
                    us_exempt_organization_codes.build(self.fetcher(content))
                message = str(caught.exception)
                self.assertIn("did not return a PDF", message)
                self.assertNotIn("A person must compare", message)

    def test_no_repeated_key_and_no_empty_meaning(self):
        keys = [(r["column"], r["scope"], r["code"]) for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(r["meaning"] and r["meaning"] == r["meaning"].strip() for r in self.rows))
        self.assertTrue(all("  " not in r["meaning"] for r in self.rows), "no doubled spaces from the page layout")

    def test_every_column_is_a_code_column_of_the_organizations(self):
        organizations = {c.name for c in us_exempt_organizations.DATASET.columns}
        self.assertLessEqual({r["column"] for r in self.rows}, organizations)
        self.assertEqual({r["column"] for r in self.rows}, set(us_exempt_organization_codes.CODE))

    def test_scope_is_filled_exactly_for_classification_codes(self):
        for row in self.rows:
            with self.subTest(row=row):
                self.assertEqual(bool(row["scope"]), row["column"] == "classification_codes")
        subsections = {r["scope"] for r in self.rows if r["column"] == "classification_codes"}
        self.assertIn("03", subsections)
        self.assertIn("92", subsections)

    def test_well_known_rows_have_the_pdf_wording(self):
        meanings = {(r["column"], r["scope"], r["code"]): r["meaning"] for r in self.rows}
        for key, meaning in (
            (("classification_codes", "03", "1"), "Charitable Organization"),
            (("classification_codes", "03", "7"), "Religious Organization"),
            (("foundation_code", "", "04"), "Private non-operating foundation"),
            (("deductibility_code", "", "1"), "Contributions are deductible."),
            (("filing_requirement_code", "", "00"), "990 - Not required to file (all other)"),
            (("asset_code", "", "9"), "50,000,000 to greater"),
            (("income_code", "", "9"), "50,000,000 to greater"),
            (("activity_codes", "", "001"), "Church, synagogue, etc"),
            (("activity_codes", "", "998"), '"Unspecified"'),
            (("ntee_code", "", "X"), "Religion-Related"),
            (("ntee_code", "", "X20"), "Christianity"),
            (("ntee_code", "", "F31"), "Psychiatric, Mental Health Hospital"),
            (("ntee_code", "", "M99"), "Public Safety, Disaster Preparedness & Relief N.E.C"),
        ):
            with self.subTest(key=key):
                self.assertEqual(meanings.get(key), meaning)

    def test_passes_the_checks(self):
        self.assertEqual(checks.validate(us_exempt_organization_codes.DATASET, self.rows, {}), [])

    def test_the_patterns_catch_a_shifted_column(self):
        good = self.rows[0]
        for change, column in (
            ({"column": "Foundation_code"}, "column"),
            ({"code": "Private non-operating foundation"}, "code"),
            ({"scope": "3"}, "scope"),
            ({"meaning": ""}, "meaning"),
        ):
            with self.subTest(column=column):
                problems = checks.validate(us_exempt_organization_codes.DATASET, [{**good, **change}], {})
                self.assertTrue(any(p.startswith(f"{column}: 1 bad values") for p in problems), problems)

    def test_a_code_that_lost_its_zero_fails(self):
        foundation = [("4", "Private non-operating foundation")]
        with mock.patch.object(us_exempt_organization_codes, "SETS", [("foundation_code", foundation)]):
            with self.assertRaisesRegex(RuntimeError, r"wrong form for foundation_code"):
                us_exempt_organization_codes.table()
        with mock.patch.object(us_exempt_organization_codes, "CLASSIFICATION", [("3", "1", "Charitable Organization")]):
            with self.assertRaisesRegex(RuntimeError, r"wrong form for classification_codes"):
                us_exempt_organization_codes.table()


class ReleaseDatasets(unittest.TestCase):
    """A release dataset built, checked and verified in a temporary copy of the repository layout."""

    # Small enough for six rows, and free to grow by one row between editions.
    DATASET = dataclasses.replace(
        us_exempt_organizations.DATASET, min_rows=1, max_change=1.0, references={}, allowed_missing={}
    )
    NAME = "us-exempt-organizations"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        self.fake = FakeIRS()
        self.summary = self.root / "summary.md"
        for target, value in (
            ("ROOT", self.root),
            ("ALL", [self.DATASET]),
            ("BY_NAME", {self.NAME: self.DATASET}),
            ("fetch", self.fake),
        ):
            patcher = mock.patch.object(cli, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.dict(os.environ, {"SUMMARY_FILE": str(self.summary)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.file = self.root / "dist" / f"{self.NAME}.csv.gz"

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = cli.main(list(argv))
        return status, out.getvalue()

    def expected_csv(self) -> bytes:
        return cli.to_csv(self.DATASET, list(us_exempt_organizations.build(FakeIRS(self.fake.files, self.fake.modified)).rows))

    def catalog(self) -> dict:
        return json.loads((self.root / "catalog.json").read_text())

    def test_a_build_writes_the_compressed_file_and_a_release_entry(self):
        status, out = self.run_cli("build")
        self.assertEqual(status, 0, out)
        expected = self.expected_csv()
        self.assertEqual(gzip.decompress(self.file.read_bytes()), expected)
        entry = self.catalog()[self.NAME]
        today = datetime.date.today().isoformat()
        self.assertEqual(
            entry,
            {
                "edition": "2026-11-10", "rows": 6, "bytes": len(expected), "sha256": hashlib.sha256(expected).hexdigest(),
                "source_files": us_exempt_organizations.FILES, "checked": today, "changed": today,
                "storage": "release", "file": f"{self.NAME}.csv.gz",
            },
        )
        self.assertEqual(os.listdir(self.root / "datasets" / self.NAME), ["README.md"])
        self.assertEqual(os.listdir(self.root / "dist"), [f"{self.NAME}.csv.gz"])
        self.assertEqual(self.summary.read_text(), "- **US tax-exempt organizations**: new, edition 2026-11-10, 6 rows\n")

    def test_two_builds_from_one_source_are_byte_identical(self):
        self.run_cli("build")
        first = self.file.read_bytes()
        self.assertEqual(first[3], 0, "no file name in the gzip header")
        self.assertEqual(first[4:8], b"\0\0\0\0", "mtime 0")
        status, out = self.run_cli("build")
        self.assertEqual(status, 0)
        self.assertIn("SAME us-exempt-organizations", out)
        self.assertEqual(self.file.read_bytes(), first)
        self.assertEqual(self.summary.read_text(), "")

    def test_a_new_edition_is_described_by_its_edition_and_row_counts(self):
        self.run_cli("build")
        self.fake.files["eo2.csv"] += eo_file({"EIN": "200000002", "STATE": "OH"}).split("\n", 1)[1]
        self.fake.modified = {name: "Wed, 09 Dec 2026 05:00:00 GMT" for name in EO_MODIFIED}
        self.run_cli("build")
        self.assertEqual(
            self.summary.read_text(), "- **US tax-exempt organizations**: edition 2026-11-10 to 2026-12-09, 6 to 7 rows\n"
        )

    def test_a_failed_build_leaves_no_file_and_no_entry(self):
        self.fake.files["eo3.csv"] = eo_file({"EIN": "000019818"})
        status, out = self.run_cli("build")
        self.assertEqual(status, 1)
        self.assertIn("1 rows repeat the key ['ein']", out)
        self.assertEqual(os.listdir(self.root / "dist"), [], "the temporary file is gone")
        self.assertNotIn(self.NAME, self.catalog())

    def test_a_failed_build_keeps_the_published_file_and_entry(self):
        self.run_cli("build")
        before, entry = self.file.read_bytes(), self.catalog()[self.NAME]
        self.fake.files["eo4.csv"] = EO_FILES["eo4.csv"].replace("APO", "APO 1")
        status, out = self.run_cli("build")
        self.assertEqual(status, 1)
        self.assertIn("city: 1 bad values", out)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(self.catalog()[self.NAME], entry)
        self.assertEqual(os.listdir(self.root / "dist"), [f"{self.NAME}.csv.gz"])

    def test_a_source_that_breaks_partway_leaves_no_file(self):
        self.fake.files["eo4.csv"] = "EIN,NAME\n"
        status, out = self.run_cli("build")
        self.assertEqual(status, 1)
        self.assertIn("FAIL us-exempt-organizations: https://www.irs.gov/pub/irs-soi/eo4.csv: the columns are", out)
        self.assertEqual(os.listdir(self.root / "dist"), [])

    def test_a_download_that_breaks_after_a_published_build_changes_nothing(self):
        self.run_cli("build")
        page_path = self.root / "datasets" / self.NAME / "README.md"
        before = (self.file.read_bytes(), (self.root / "catalog.json").read_bytes(), page_path.read_bytes())
        self.fake.broken.add("eo3.csv")
        status, out = self.run_cli("build")
        self.assertEqual(status, 1)
        self.assertIn("FAIL us-exempt-organizations: eo3.csv: connection reset by peer", out)
        self.assertEqual((self.file.read_bytes(), (self.root / "catalog.json").read_bytes(), page_path.read_bytes()), before)
        self.assertEqual(os.listdir(self.root / "dist"), [f"{self.NAME}.csv.gz"], "no temporary file remains")

    def test_non_ascii_values_reach_the_file_as_utf_8(self):
        self.fake.files["eo4.csv"] = EO_FILES["eo4.csv"].replace("TORONTO", "MONTRÉAL")
        status, out = self.run_cli("build")
        self.assertEqual(status, 0, out)
        self.assertIn("MONTRÉAL".encode("utf-8"), gzip.decompress(self.file.read_bytes()))
        self.assertEqual(self.run_cli("files")[0], 0)

    def test_check_reads_the_entry_without_the_file_and_the_file_when_present(self):
        self.run_cli("build")
        status, out = self.run_cli("check")
        self.assertEqual(status, 0, out)
        self.assertIn("1 datasets checked, 0 problems", out)
        self.assertNotIn("INFO", out)
        self.file.unlink()
        status, out = self.run_cli("check")
        self.assertEqual(status, 0, out)
        self.assertIn(f"INFO {self.NAME}: dist/{self.NAME}.csv.gz is not here", out)

    def test_check_finds_a_wrong_file_and_a_csv_in_the_repository(self):
        self.run_cli("build")
        self.file.write_bytes(gzip.compress(b"ein\n"))
        (self.root / self.DATASET.path).write_text("ein\n")
        status, out = self.run_cli("check")
        self.assertEqual(status, 1)
        self.assertIn(f"FAIL {self.NAME}: {self.DATASET.path} exists", out)
        self.assertIn("rows, and the catalog says 6", out)

    def test_files_ok_missing_and_mismatch(self):
        status, out = self.run_cli("files")
        self.assertEqual((status, out.strip()), (0, "The catalog lists no release datasets, so there are no files to verify."))
        self.run_cli("build")
        status, out = self.run_cli("files")
        self.assertEqual(status, 0, out)
        self.assertTrue(out.startswith(f"OK {self.NAME}: "), out)

        elsewhere = self.root / "elsewhere"
        status, out = self.run_cli("files", "--dir", str(elsewhere))
        self.assertEqual(status, 1)
        self.assertTrue(out.startswith(f"MISSING {self.NAME}: {elsewhere / self.file.name} does not exist"), out)

        self.file.write_bytes(gzip.compress(self.expected_csv() + b"999999999\n"))
        status, out = self.run_cli("files")
        self.assertEqual(status, 1)
        self.assertIn(f"MISMATCH {self.NAME}: sha256 ", out)
        self.assertIn("7 rows, and the catalog says 6", out)

        self.file.write_bytes(b"not gzip")
        status, out = self.run_cli("files")
        self.assertEqual(status, 1)
        self.assertIn("cannot be read", out)

    def test_the_key_names_the_set_of_release_files(self):
        self.assertEqual(self.run_cli("files", "--key"), (0, "none\n"))
        (self.root / "catalog.json").write_text(json.dumps({"us-states": {"sha256": "a" * 64}}))
        self.assertEqual(self.run_cli("files", "--key"), (0, "none\n"), "repo datasets do not count")
        self.run_cli("build")
        sha = self.catalog()[self.NAME]["sha256"]
        expected = hashlib.sha256(f"{self.NAME}:{sha}\n".encode()).hexdigest()[:16]
        self.assertEqual(self.run_cli("files", "--key"), (0, expected + "\n"))
        self.assertEqual(self.run_cli("files", "--key"), (0, expected + "\n"), "stable")
        catalog = self.catalog()
        catalog["us-states"]["sha256"] = "b" * 64
        catalog[self.NAME]["checked"] = "2099-01-01"
        (self.root / "catalog.json").write_text(json.dumps(catalog))
        self.assertEqual(self.run_cli("files", "--key")[1], expected + "\n", "other fields do not count")
        catalog[self.NAME]["sha256"] = "c" * 64
        (self.root / "catalog.json").write_text(json.dumps(catalog))
        self.assertNotEqual(self.run_cli("files", "--key")[1], expected + "\n")

    def test_rebuild_restores_a_missing_file_from_the_source(self):
        self.run_cli("build")
        published = self.file.read_bytes()
        catalog = (self.root / "catalog.json").read_bytes()
        page = (self.root / "datasets" / self.NAME / "README.md").read_bytes()
        self.file.unlink()
        status, out = self.run_cli("files", "--dir", str(self.root / "dist"), "--rebuild")
        self.assertEqual(status, 0, out)
        self.assertIn(f"MISSING {self.NAME}", out)
        self.assertIn(f"REBUILT {self.NAME}", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith(f"OK {self.NAME}"), out)
        self.assertEqual(self.file.read_bytes(), published)
        self.assertEqual((self.root / "catalog.json").read_bytes(), catalog)
        self.assertEqual((self.root / "datasets" / self.NAME / "README.md").read_bytes(), page)

    def test_rebuild_fails_when_the_source_has_moved_on(self):
        self.run_cli("build")
        catalog = (self.root / "catalog.json").read_bytes()
        self.file.write_bytes(b"damaged")
        self.fake.files["eo2.csv"] += eo_file({"EIN": "200000002", "STATE": "OH"}).split("\n", 1)[1]
        status, out = self.run_cli("files", "--dir", str(self.root / "dist"), "--rebuild")
        self.assertEqual(status, 1)
        self.assertIn(f"{self.NAME} still differs from catalog.json after a rebuild", out)
        self.assertIn("Run the Update workflow", out)
        self.assertNotIn("could not be rebuilt", out)
        self.assertEqual((self.root / "catalog.json").read_bytes(), catalog)

    def test_rebuild_that_cannot_download_names_the_failure(self):
        self.run_cli("build")
        self.file.unlink()
        self.fake.broken.add("eo2.csv")
        status, out = self.run_cli("files", "--dir", str(self.root / "dist"), "--rebuild")
        self.assertEqual(status, 1)
        self.assertIn(f"FAIL {self.NAME}: eo2.csv: connection reset by peer", out)
        self.assertIn(f"{self.NAME} could not be rebuilt: see the FAIL or SKIP line above.", out)
        self.assertNotIn("Run the Update workflow", out)
        self.assertEqual(os.listdir(self.root / "dist"), [])


class Pages(unittest.TestCase):
    ENTRY = {"rows": 2, "edition": "2026", "checked": "2026-11-29", "source_files": ["https://example.gov/a.zip"]}

    def test_a_repo_dataset_page_is_unchanged(self):
        self.assertEqual(
            docs.dataset_page(sample(notes=["A note."]), self.ENTRY),
            "# Sample\n\ns\n\n| | |\n|---|---|\n| File | [sample.csv](sample.csv) |\n| Rows | 2 |\n"
            "| Edition | 2026 |\n| Source | [Agency: file](https://example.gov) |\n| License | Public domain |\n"
            "| Source updates | Yearly |\n| Last checked | 2026-11-29 |\n| Key | `code` |\n\n## Columns\n\n"
            "| Column | Meaning |\n|---|---|\n| `code` | Code. |\n| `name` | Name. |\n| `note` | Note. |\n\n"
            "## Notes\n\n- A note.\n\n## Use it\n\n```\n"
            "https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/sample/sample.csv\n```\n\n"
            "Replace `main` with a release tag to pin an edition.\n\n## Built from\n\n- https://example.gov/a.zip\n\n"
            "The build is in [`pipeline/datasets/test_pipeline.py`](../../pipeline/datasets/test_pipeline.py). "
            "Rebuild it with `python -m pipeline build sample`.\n",
        )

    def test_a_release_dataset_page_links_to_the_release_file(self):
        page = docs.dataset_page(sample(storage="release"), {**self.ENTRY, "bytes": 329_456_789})
        latest = "https://github.com/revenuepoint/public-datasets/releases/latest/download/sample.csv.gz"
        self.assertIn(f"| File | [sample.csv.gz]({latest}) |\n| Size | 329 MB uncompressed |\n| Rows | 2 |", page)
        self.assertIn(f"## Use it\n\n```\n{latest}\n```", page)
        self.assertIn("gzip-compressed CSV", page)
        self.assertIn("pandas and DuckDB read it directly", page)
        self.assertIn("https://github.com/revenuepoint/public-datasets/releases/download/<tag>/sample.csv.gz", page)
        self.assertIn("which writes `dist/sample.csv.gz`", page)
        self.assertNotIn("raw.githubusercontent.com", page)
        self.assertNotIn("Replace `main`", page)


if __name__ == "__main__":
    unittest.main()
