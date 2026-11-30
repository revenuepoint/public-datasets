# US exempt organization codes

The meaning of each code the IRS defines for the code columns of [US tax-exempt organizations](../us-exempt-organizations/), one row per code, from the IRS's description of its Exempt Organizations Business Master File Extract: the affiliation, deductibility, foundation, organization, exempt status, asset, income, filing requirement, classification, activity and NTEE codes.

| | |
|---|---|
| File | [us-exempt-organization-codes.csv](us-exempt-organization-codes.csv) |
| Rows | 1,063 |
| Edition | 2026-01 |
| Source | [US Internal Revenue Service: Exempt Organizations Business Master File Extract, code descriptions](https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf) |
| License | Public domain (US government work) |
| Source updates | Irregular. Last revised in January 2026 |
| Last checked | 2026-11-29 |
| Key | `column`, `scope`, `code` |

## Columns

| Column | Meaning |
|---|---|
| `column` | Name of the code column in [us-exempt-organizations](../us-exempt-organizations/) that the code belongs to, such as foundation_code. |
| `scope` | For column classification_codes, the subsection_code under which the classification code has this meaning. Empty for every other column. |
| `code` | One code with its leading zeros, as the column holds it: one digit of classification_codes, one three-digit code of activity_codes, and for ntee_code a major group's letter or the first three characters of a code. |
| `meaning` | The IRS's description of the code, word for word from the PDF. For asset_code and income_code it is a range in dollars. |

## Notes

- Each meaning is the text of the PDF word for word, with the line breaks and repeated spaces of its page layout removed. The capitalization, punctuation and typos are the IRS's, such as "Thrift ship, retail outlet, etc." for activity code 917 and "Recreational l Clubs" for NTEE code N50.
- The table is transcribed from the edition dated January 2026. Each monthly build downloads the PDF and compares its sha256 with that edition's, and a revised PDF fails the build until a person transcribes it, so the dataset changes only when the IRS revises the document.
- To decode a column, join its value to `code` on `column`. The value is the code itself in affiliation_code, deductibility_code, foundation_code, organization_code, exempt_status_code, asset_code, income_code, filing_requirement_code and pf_filing_requirement_code. classification_codes holds up to four codes, one per digit, where 0 holds none, and each one joins on `scope` = subsection_code as well. activity_codes holds up to three codes, at characters 1, 4 and 7, where 000 holds none. For ntee_code, the first three characters join to the code and the first character to the major group.
- With the two files loaded as tables `orgs` and `codes`, every column read as text, this decodes the foundation code: `select o.ein, o.foundation_code, c.meaning from orgs o left join codes c on c."column" = 'foundation_code' and c.code = o.foundation_code`. `column` is a reserved word in SQL, hence the quotes.
- This decodes the first classification digit, and positions 2 to 4 of `substr` give the others: `select o.ein, o.subsection_code, o.classification_codes, c.meaning from orgs o left join codes c on c."column" = 'classification_codes' and c.scope = o.subsection_code and c.code = substr(o.classification_codes, 1, 1)`.
- The PDF describes a subsection only together with a classification code, so subsection_code has no rows of its own and its values appear as `scope`. Under subsection 03, classification code 1 is "Charitable Organization" and 7 is "Religious Organization".
- The activity codes come from the PDF's list on pages 7 to 14, which says they became obsolete with the adoption of the NTEE in January 1995 and remain on organizations found exempt before then. The NTEE codes come from its list "NATIONAL TAXONOMY OF EXEMPT ENTITIES - CORE CODES" on pages 14 to 26. Neither the PDF nor the IRS's page for the file names a longer list of either, and the IRS uses codes of both that these lists lack, which a note below counts. The PDF prints the activity codes below 100 with two digits, such as 01 for "Church, synagogue, etc", and the rows pad them to three, as activity_codes stores them. Codes 510 to 559 are topics under the PDF's heading "Advocacy Attempt to influence public opinion concerning:", such as 510 "Firearms control". The list's cross-references, such as "Book store (use 918)", carry no code and are left out.
- The ntee_code rows are the 26 major groups of the PDF's table "Common Codes (first digit)" and the 645 three-character codes of its list of core codes. The PDF leaves the fourth character undefined. The list's headings word some major groups differently from the table, such as "Civil Rights, Social Action, Advocacy" for R, and the rows keep the table's wording.
- Values that the IRS uses and the PDF leaves out, in the 2026-11-09 edition of [us-exempt-organizations](../us-exempt-organizations/): subsection_code 91 (620 rows), 00 (30) and 82 (9); classification_codes 32 pairs of subsection and digit on 1,157 rows, most often 1 under subsection 91 (619 rows) and 9 under 03 (187); affiliation_code 0 (5,526 rows); deductibility_code 0 (33,236); foundation_code 07 (2) and 06 (1); organization_code 0 (10,400) and 6 (2,639); pf_filing_requirement_code 3 (188) and 2 (27); activity_codes 99 codes on 5,105 rows, most often 999 (4,652), 076 (232) and 074 (159); ntee_code 549 codes by their first three characters on 11,234 rows, most often B29 (2,981), B71 (752) and P83 (663), with 205 rows of two characters such as X2, and 25 rows whose first character is a digit or a lowercase c, which name no major group. Every value of exempt_status_code, asset_code, income_code and filing_requirement_code has a meaning.
- Open the file with `code` and `scope` as text. A reader that guesses types turns the foundation code 04 into 4.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-exempt-organization-codes/us-exempt-organization-codes.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf

The build is in [`pipeline/datasets/us_exempt_organization_codes.py`](../../pipeline/datasets/us_exempt_organization_codes.py). Rebuild it with `python -m pipeline build us-exempt-organization-codes`.
