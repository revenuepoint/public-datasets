"""The IRS Exempt Organizations Business Master File Extract: every organization
the IRS recognizes as exempt from federal income tax."""

from __future__ import annotations

import csv
import email.utils
import io
import re
from typing import Iterator

from ..common import Column, Dataset, Fetch, Result

PAGE = "https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf"
# The edition the IRS links from the extract's page. An older edition stays at
# https://www.irs.gov/pub/irs-soi/eo-info.pdf.
CODES = "https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf"
# The IRS splits the file into four regions. Region 4 holds Puerto Rico, the
# island territories and nations, and military and foreign addresses.
FILES = [f"https://www.irs.gov/pub/irs-soi/eo{region}.csv" for region in (1, 2, 3, 4)]
HEADER = [
    "EIN", "NAME", "ICO", "STREET", "CITY", "STATE", "ZIP", "GROUP", "SUBSECTION", "AFFILIATION",
    "CLASSIFICATION", "RULING", "DEDUCTIBILITY", "FOUNDATION", "ACTIVITY", "ORGANIZATION", "STATUS",
    "TAX_PERIOD", "ASSET_CD", "INCOME_CD", "FILING_REQ_CD", "PF_FILING_REQ_CD", "ACCT_PD", "ASSET_AMT",
    "INCOME_AMT", "REVENUE_AMT", "NTEE_CD", "SORT_NAME",
]
# The IRS gives this ZIP code to every foreign address.
FOREIGN_ZIP = "00000-0000"
NO_RULING = "000000"

# Names and addresses take any character but a control character. Today's files
# are in ASCII capitals, and an accented or lowercase name in a later month must
# not fail the build. The code columns catch a shifted column or a lost zero.
TEXT = r"[^\x00-\x1f\x7f]+"
# A city starts with a letter of any script and holds no ASCII digit, so a street
# address or a ZIP code shifted into it fails.
CITY = r"[^\W\d_][^\x00-\x1f\x7f0-9]*"
MONTH = r"(19|20)\d\d-(0[1-9]|1[0-2])"
AMOUNT = r"0|[1-9]\d*"
SIGNED_AMOUNT = r"0|-?[1-9]\d*"


def edition(fetch: Fetch) -> tuple[str, dict[str, str]]:
    """Reads each file's Last-Modified header without downloading the file.

    Returns the newest date, which names the edition, and each file's header
    value, which the download must match.
    """
    modified = {}
    for url in FILES:
        info: dict[str, str] = {}
        fetch(url, info=info, method="HEAD")
        if not info.get("last-modified"):
            raise RuntimeError(f"{url} sent no Last-Modified header, and the edition is that date")
        modified[url] = info["last-modified"]
    try:
        newest = max(email.utils.parsedate_to_datetime(value) for value in modified.values())
    except (TypeError, ValueError) as error:
        raise RuntimeError(f"a Last-Modified header is not a date: {modified}") from error
    return newest.date().isoformat(), modified


def month(value: str) -> str:
    """Turns the IRS's YYYYMM into YYYY-MM. Any other value stays as it is, for the checks to reject."""
    return f"{value[:4]}-{value[4:]}" if re.fullmatch(r"\d{6}", value) else value


def shape(source: dict[str, str]) -> dict[str, str]:
    """Renames one source row's columns, splits the ZIP code and formats the two dates."""
    v = {name: value.strip() for name, value in source.items()}
    zip_code, zip4 = ("", "") if v["ZIP"] == FOREIGN_ZIP else v["ZIP"].partition("-")[::2]
    return {
        "ein": v["EIN"],
        "name": v["NAME"],
        "care_of_name": v["ICO"],
        "street": v["STREET"],
        "city": v["CITY"],
        "state_abbr": v["STATE"],
        "zip": zip_code,
        "zip4": zip4,
        "group_exemption_number": v["GROUP"],
        "subsection_code": v["SUBSECTION"],
        "affiliation_code": v["AFFILIATION"],
        "classification_codes": v["CLASSIFICATION"],
        "ruling_month": "" if v["RULING"] == NO_RULING else month(v["RULING"]),
        "deductibility_code": v["DEDUCTIBILITY"],
        "foundation_code": v["FOUNDATION"],
        "activity_codes": v["ACTIVITY"],
        "organization_code": v["ORGANIZATION"],
        "exempt_status_code": v["STATUS"],
        "tax_period": month(v["TAX_PERIOD"]),
        "asset_code": v["ASSET_CD"],
        "income_code": v["INCOME_CD"],
        "filing_requirement_code": v["FILING_REQ_CD"],
        "pf_filing_requirement_code": v["PF_FILING_REQ_CD"],
        "accounting_period_month": v["ACCT_PD"],
        "asset_amount": v["ASSET_AMT"],
        "income_amount": v["INCOME_AMT"],
        "revenue_amount": v["REVENUE_AMT"],
        "ntee_code": v["NTEE_CD"],
        "secondary_name": v["SORT_NAME"],
    }


def read(fetch: Fetch, modified: dict[str, str]) -> Iterator[dict[str, str]]:
    """Downloads the four files in order and yields their rows one at a time.

    One file is in memory at a time: the largest is about 170 MB.
    """
    for url, stamp in modified.items():
        info: dict[str, str] = {}
        raw = fetch(url, info=info)
        if info.get("last-modified") != stamp:
            raise RuntimeError(
                f"{url} changed during the build: its Last-Modified was {stamp} and is now "
                f"{info.get('last-modified')}. Run the build again."
            )
        text = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline="")
        reader = csv.reader(text)
        header = next(reader, None)
        if header != HEADER:
            raise RuntimeError(f"{url}: the columns are {header}, and the build expects the {len(HEADER)} columns {HEADER}")
        for values in reader:
            if len(values) != len(HEADER):
                raise RuntimeError(f"{url} line {reader.line_num}: {len(values)} values, expected {len(HEADER)}")
            yield shape(dict(zip(HEADER, values)))
        # Let the file go before the next one downloads.
        del raw, text, reader


def build(fetch: Fetch) -> Result:
    date, modified = edition(fetch)
    return Result(edition=date, rows=read(fetch, modified), source_files=list(FILES))


def code(name: str, description: str, digits: int) -> Column:
    return Column(name, description, rf"\d{{{digits}}}")


DATASET = Dataset(
    name="us-exempt-organizations",
    title="US tax-exempt organizations",
    summary="Every organization the IRS recognizes as exempt from federal income tax, about 2 million, from "
    "the IRS's monthly extract of its Business Master File: each one's EIN, name and address, the codes that "
    "say under which section and on what terms it is exempt, and the assets, income and revenue on its latest "
    "return.",
    source="US Internal Revenue Service: Exempt Organizations Business Master File Extract",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Monthly",
    storage="release",
    key=["ein"],
    min_rows=1_700_000,
    max_rows=2_500_000,
    references={"state_abbr": ("us-states", "state_abbr")},
    # AA, AE and AP are the military's Americas, Europe and Pacific addresses.
    # FM, MH and PW are Micronesia, the Marshall Islands and Palau.
    allowed_missing={"state_abbr": 6},
    columns=[
        code(
            "ein",
            "Employer Identification Number: the nine digits the IRS assigns to the organization's account, "
            "without a hyphen. About 59,000 start with 0.",
            9,
        ),
        Column("name", "Primary name of the organization, in capitals.", TEXT),
        Column(
            "care_of_name",
            "In care of name: the person, such as an officer or director, to whose attention mail goes. "
            "Empty on about 715,000 rows.",
            TEXT,
            optional=True,
        ),
        Column("street", "Street address of the filing address.", TEXT),
        Column("city", "City of the filing address.", CITY),
        Column(
            "state_abbr",
            "Two-letter postal abbreviation of the state or territory. AA, AE and AP are military addresses, "
            "and FM, MH and PW are Micronesia, the Marshall Islands and Palau. Empty for a foreign address.",
            r"[A-Z]{2}",
            optional=True,
        ),
        Column(
            "zip",
            "Five-digit ZIP code. Empty for a foreign address, which the IRS gives the ZIP code 00000-0000.",
            r"\d{5}",
            optional=True,
        ),
        Column(
            "zip4",
            "The four digits of the ZIP+4 code after the hyphen. 0000 on about 75,000 rows, and empty for a "
            "foreign address.",
            r"\d{4}",
            optional=True,
        ),
        code(
            "group_exemption_number",
            "Group exemption number: the four-digit number the IRS assigns to a central or parent organization "
            "that holds a group exemption letter, which its subordinates carry too. 0000 on about 1.59 million "
            "rows.",
            4,
        ),
        code(
            "subsection_code",
            "The subsection of section 501(c) of the Internal Revenue Code under which the organization is "
            "exempt: 03 on 84% of rows, for an organization such as a charitable, religious or educational "
            "one, then 04 for a social welfare organization, 06 for a business league or chamber of commerce, "
            "07 for a social club and 05 for a labor, agricultural or horticultural organization. The PDF's "
            "table also has codes for other sections, such as 92 for a 4947(a)(1) private foundation that "
            "files Form 990-PF.",
            2,
        ),
        code(
            "affiliation_code",
            "The organization's place in a group: 3 for an independent organization (79% of rows), 9 for a "
            "subordinate in a group ruling (20%), 6 or 8 for the parent of a group ruling (8 when it is a "
            "church or a 501(c)(1) organization), 7 for an intermediate organization in a group exemption, "
            "and 1 or 2 for a central or intermediate organization without one. The IRS also uses 0, which "
            "its code list leaves out.",
            1,
        ),
        code(
            "classification_codes",
            "Four digits that hold one to four one-digit classification codes, which divide the subsection: "
            "1000 is code 1 alone and 1200 is codes 1 and 2. Under subsection 03, 1 is a charitable, 2 an "
            "educational and 7 a religious organization. The meaning depends on the subsection.",
            4,
        ),
        Column(
            "ruling_month",
            "Month of the ruling or determination letter that recognized the exemption, as YYYY-MM. Empty on "
            "about 11,500 rows where the IRS gives 000000. One row has month 00.",
            r"(19|20)\d\d-(0\d|1[0-2])",
            optional=True,
        ),
        code(
            "deductibility_code",
            "Whether contributions to the organization are deductible: 1 for deductible (86% of rows), 2 for "
            "not deductible and 4 for deductible by treaty, for a foreign organization. The IRS also uses 0, "
            "on about 33,000 rows, which its code list leaves out.",
            1,
        ),
        code(
            "foundation_code",
            "Foundation code, which sorts 501(c)(3) organizations into public charities and private "
            "foundations: 15 for one that receives a substantial part of its support from a governmental unit "
            "or the general public (34% of rows), 16 for a 509(a)(2) organization, 10 for a church, 04 for a "
            "private non-operating foundation, 17 and 21 to 24 for a 509(a)(3) organization (21 to 24 by "
            "type), and 00 for every organization outside 501(c)(3).",
            2,
        ),
        code(
            "activity_codes",
            "Up to three three-digit activity codes for the organization's purposes, such as 001 for a church "
            "or synagogue. The IRS stopped assigning them in January 1995, when it adopted NTEE codes, and "
            "organizations recognized before then keep the codes they were given. 000000000 on 64% of rows.",
            9,
        ),
        code(
            "organization_code",
            "Type of organization: 1 for a corporation (76% of rows), 2 for a trust, 3 for a cooperative, 4 "
            "for a partnership and 5 for an association. The IRS also uses 0 and 6, which its code list "
            "leaves out.",
            1,
        ),
        code(
            "exempt_status_code",
            "Type of exemption: 01 for an unconditional exemption (99.6% of rows), 02 for a conditional "
            "exemption, 12 for a trust described in section 4947(a)(2), and 25 for an organization "
            "terminating its private foundation status under section 507(b)(1)(B).",
            2,
        ),
        Column(
            "tax_period",
            "The period of the latest return filed, as YYYY-MM. Empty on about 437,000 rows.",
            MONTH,
            optional=True,
        ),
        code(
            "asset_code",
            "Book value of assets on the most recent Form 990 series return, as a range: 0 for $0, 1 for $1 "
            "to $9,999, 2 for $10,000 to $24,999, 3 for $25,000 to $99,999, 4 for $100,000 to $499,999, 5 for "
            "$500,000 to $999,999, 6 for $1 million to $4,999,999, 7 for $5 million to $9,999,999, 8 for $10 "
            "million to $49,999,999 and 9 for $50 million or more.",
            1,
        ),
        code("income_code", "Income on the most recent Form 990 series return, in the ranges of asset_code.", 1),
        code(
            "filing_requirement_code",
            "The primary return the organization must file: 02 for Form 990-N, for income under $50,000 a "
            "year (52% of rows), 01 for Form 990 or 990-EZ, 06 for none because it is a church, 13 for none "
            "because it is a religious organization, and 00 for none for any other reason.",
            2,
        ),
        code(
            "pf_filing_requirement_code",
            "1 when the organization must file Form 990-PF and 0 when it need not. The IRS also uses 2 and 3, "
            "on about 200 rows, which its code list leaves out.",
            1,
        ),
        Column(
            "accounting_period_month",
            "Month the organization's accounting period ends, from 01 to 12: 12 on 71% of rows and 06 on 14%. "
            "00 on 52 rows.",
            r"0\d|1[0-2]",
        ),
        Column(
            "asset_amount",
            "Book value of total assets at the end of the year on the most recent Form 990 series return, in "
            "whole dollars. Empty on about 457,000 rows.",
            AMOUNT,
            optional=True,
        ),
        Column(
            "income_amount",
            "Income on the most recent Form 990 series return, in whole dollars: the IRS computes it from "
            "total revenue and adds back expense items such as rental expenses. Negative on about 100 rows, "
            "and empty on about 457,000.",
            SIGNED_AMOUNT,
            optional=True,
        ),
        Column(
            "revenue_amount",
            "Total revenue on the most recent return, in whole dollars, from Part I, line 12 of Form 990 or "
            "line 9 of Form 990-EZ. Negative on about 1,900 rows, and empty on about 583,000.",
            SIGNED_AMOUNT,
            optional=True,
        ),
        Column(
            "ntee_code",
            "National Taxonomy of Exempt Entities code for the organization's primary exempt activity: a "
            "letter for the major group, such as X for religion-related or B for education, then two digits, "
            "and sometimes a fourth character. X20, Christianity, is the most common. About 200 rows have a "
            "letter and one digit, such as X2. About 20 rows start with a digit and 3 with a lowercase c. "
            "Empty on about 576,000 rows.",
            r"[A-Za-z0-9]{2,4}",
            optional=True,
        ),
        Column(
            "secondary_name",
            "Sort name: another name the organization does business under, such as a trade name, a chapter "
            "name or a subordinate's local number. Empty on about 1.57 million rows.",
            TEXT,
            optional=True,
        ),
    ],
    notes=[
        "An entry means the IRS recognized the organization as exempt and had not revoked that recognition "
        "when it made the extract. The IRS treats a determination letter as valid only as long as the "
        "organization complies with the provisions of its exemption, so an entry is not proof that it is "
        "in good standing today. The IRS removes an organization from this file when it revokes its "
        "exemption and lists recent revocations at "
        "https://www.irs.gov/charities-non-profits/charitable-organizations/revocations-of-501c3-determinations.",
        "Absent from the file: self-declared organizations, split-interest trusts, and churches and other "
        "organizations that the Code does not require to apply for recognition and that have not applied.",
        "`asset_amount`, `income_amount` and `revenue_amount` come from the latest return the IRS has on "
        "file, and `tax_period` gives the period that return covers. Two organizations' amounts can be years "
        "apart.",
        "The address is the filing address, which the IRS says generally locates the organization's "
        "headquarters and may differ from where it operates.",
        "The file has about 2 million rows, and a spreadsheet sheet holds 1,048,576. To open one state in "
        "Excel, filter it first, for example with DuckDB: `copy (select * from "
        "read_csv('https://github.com/revenuepoint/public-datasets/releases/latest/download/"
        "us-exempt-organizations.csv.gz', all_varchar = true) where state_abbr = 'VT') to 'vt.csv'`.",
        "Open every column as text. A reader that guesses types turns the EIN 010674605 into 10674605 and "
        "the subsection code 03 into 3. In pandas, also pass `keep_default_na=False`: about 110 values of "
        "`secondary_name` and `street` are the text NA, which pandas otherwise reads as missing.",
        f"The IRS explains every code in [eo-info.pdf]({CODES}), which lists the subsection and "
        "classification codes, the activity codes and the NTEE codes in full. The descriptions above give "
        "the most common values. Codes the PDF leaves out are kept as the IRS writes them.",
    ],
    build=build,
)
