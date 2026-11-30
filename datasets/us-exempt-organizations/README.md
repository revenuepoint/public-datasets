# US tax-exempt organizations

Every organization the IRS recognizes as exempt from federal income tax, about 2 million, from the IRS's monthly extract of its Business Master File: each one's EIN, name and address, the codes that say under which section and on what terms it is exempt, and the assets, income and revenue on its latest return.

| | |
|---|---|
| File | [us-exempt-organizations.csv.gz](https://github.com/revenuepoint/public-datasets/releases/latest/download/us-exempt-organizations.csv.gz) |
| Size | 346 MB uncompressed |
| Rows | 1,984,891 |
| Edition | 2026-11-09 |
| Source | [US Internal Revenue Service: Exempt Organizations Business Master File Extract](https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf) |
| License | Public domain (US government work) |
| Source updates | Monthly |
| Last checked | 2026-11-29 |
| Key | `ein` |

## Columns

| Column | Meaning |
|---|---|
| `ein` | Employer Identification Number: the nine digits the IRS assigns to the organization's account, without a hyphen. About 59,000 start with 0. |
| `name` | Primary name of the organization, in capitals. |
| `care_of_name` | In care of name: the person, such as an officer or director, to whose attention mail goes. Empty on about 715,000 rows. |
| `street` | Street address of the filing address. |
| `city` | City of the filing address. |
| `state_abbr` | Two-letter postal abbreviation of the state or territory. AA, AE and AP are military addresses, and FM, MH and PW are Micronesia, the Marshall Islands and Palau. Empty for a foreign address. |
| `zip` | Five-digit ZIP code. Empty for a foreign address, which the IRS gives the ZIP code 00000-0000. |
| `zip4` | The four digits of the ZIP+4 code after the hyphen. 0000 on about 75,000 rows, and empty for a foreign address. |
| `group_exemption_number` | Group exemption number: the four-digit number the IRS assigns to a central or parent organization that holds a group exemption letter, which its subordinates carry too. 0000 on about 1.59 million rows. |
| `subsection_code` | The subsection of section 501(c) of the Internal Revenue Code under which the organization is exempt: 03 on 84% of rows, for an organization such as a charitable, religious or educational one, then 04 for a social welfare organization, 06 for a business league or chamber of commerce, 07 for a social club and 05 for a labor, agricultural or horticultural organization. The PDF's table also has codes for other sections, such as 92 for a 4947(a)(1) private foundation that files Form 990-PF. |
| `affiliation_code` | The organization's place in a group: 3 for an independent organization (79% of rows), 9 for a subordinate in a group ruling (20%), 6 or 8 for the parent of a group ruling (8 when it is a church or a 501(c)(1) organization), 7 for an intermediate organization in a group exemption, and 1 or 2 for a central or intermediate organization without one. The IRS also uses 0, which its code list leaves out. |
| `classification_codes` | Four digits that hold one to four one-digit classification codes, which divide the subsection: 1000 is code 1 alone and 1200 is codes 1 and 2. Under subsection 03, 1 is a charitable, 2 an educational and 7 a religious organization. The meaning depends on the subsection. |
| `ruling_month` | Month of the ruling or determination letter that recognized the exemption, as YYYY-MM. Empty on about 11,500 rows where the IRS gives 000000. One row has month 00. |
| `deductibility_code` | Whether contributions to the organization are deductible: 1 for deductible (86% of rows), 2 for not deductible and 4 for deductible by treaty, for a foreign organization. The IRS also uses 0, on about 33,000 rows, which its code list leaves out. |
| `foundation_code` | Foundation code, which sorts 501(c)(3) organizations into public charities and private foundations: 15 for one that receives a substantial part of its support from a governmental unit or the general public (34% of rows), 16 for a 509(a)(2) organization, 10 for a church, 04 for a private non-operating foundation, 17 and 21 to 24 for a 509(a)(3) organization (21 to 24 by type), and 00 for every organization outside 501(c)(3). |
| `activity_codes` | Up to three three-digit activity codes for the organization's purposes, such as 001 for a church or synagogue. The IRS stopped assigning them in January 1995, when it adopted NTEE codes, and organizations recognized before then keep the codes they were given. 000000000 on 64% of rows. |
| `organization_code` | Type of organization: 1 for a corporation (76% of rows), 2 for a trust, 3 for a cooperative, 4 for a partnership and 5 for an association. The IRS also uses 0 and 6, which its code list leaves out. |
| `exempt_status_code` | Type of exemption: 01 for an unconditional exemption (99.6% of rows), 02 for a conditional exemption, 12 for a trust described in section 4947(a)(2), and 25 for an organization terminating its private foundation status under section 507(b)(1)(B). |
| `tax_period` | The period of the latest return filed, as YYYY-MM. Empty on about 437,000 rows. |
| `asset_code` | Book value of assets on the most recent Form 990 series return, as a range: 0 for $0, 1 for $1 to $9,999, 2 for $10,000 to $24,999, 3 for $25,000 to $99,999, 4 for $100,000 to $499,999, 5 for $500,000 to $999,999, 6 for $1 million to $4,999,999, 7 for $5 million to $9,999,999, 8 for $10 million to $49,999,999 and 9 for $50 million or more. |
| `income_code` | Income on the most recent Form 990 series return, in the ranges of asset_code. |
| `filing_requirement_code` | The primary return the organization must file: 02 for Form 990-N, for income under $50,000 a year (52% of rows), 01 for Form 990 or 990-EZ, 06 for none because it is a church, 13 for none because it is a religious organization, and 00 for none for any other reason. |
| `pf_filing_requirement_code` | 1 when the organization must file Form 990-PF and 0 when it need not. The IRS also uses 2 and 3, on about 200 rows, which its code list leaves out. |
| `accounting_period_month` | Month the organization's accounting period ends, from 01 to 12: 12 on 71% of rows and 06 on 14%. 00 on 52 rows. |
| `asset_amount` | Book value of total assets at the end of the year on the most recent Form 990 series return, in whole dollars. Empty on about 457,000 rows. |
| `income_amount` | Income on the most recent Form 990 series return, in whole dollars: the IRS computes it from total revenue and adds back expense items such as rental expenses. Negative on about 100 rows, and empty on about 457,000. |
| `revenue_amount` | Total revenue on the most recent return, in whole dollars, from Part I, line 12 of Form 990 or line 9 of Form 990-EZ. Negative on about 1,900 rows, and empty on about 583,000. |
| `ntee_code` | National Taxonomy of Exempt Entities code for the organization's primary exempt activity: a letter for the major group, such as X for religion-related or B for education, then two digits, and sometimes a fourth character. X20, Christianity, is the most common. About 200 rows have a letter and one digit, such as X2. About 20 rows start with a digit and 3 with a lowercase c. Empty on about 576,000 rows. |
| `secondary_name` | Sort name: another name the organization does business under, such as a trade name, a chapter name or a subordinate's local number. Empty on about 1.57 million rows. |

## Notes

- An entry means the IRS recognized the organization as exempt and had not revoked that recognition when it made the extract. The IRS treats a determination letter as valid only as long as the organization complies with the provisions of its exemption, so an entry is not proof that it is in good standing today. The IRS removes an organization from this file when it revokes its exemption and lists recent revocations at https://www.irs.gov/charities-non-profits/charitable-organizations/revocations-of-501c3-determinations.
- Absent from the file: self-declared organizations, split-interest trusts, and churches and other organizations that the Code does not require to apply for recognition and that have not applied.
- `asset_amount`, `income_amount` and `revenue_amount` come from the latest return the IRS has on file, and `tax_period` gives the period that return covers. Two organizations' amounts can be years apart.
- The address is the filing address, which the IRS says generally locates the organization's headquarters and may differ from where it operates.
- The file has about 2 million rows, and a spreadsheet sheet holds 1,048,576. To open one state in Excel, filter it first, for example with DuckDB: `copy (select * from read_csv('https://github.com/revenuepoint/public-datasets/releases/latest/download/us-exempt-organizations.csv.gz', all_varchar = true) where state_abbr = 'VT') to 'vt.csv'`.
- Open every column as text. A reader that guesses types turns the EIN 010674605 into 10674605 and the subsection code 03 into 3. In pandas, also pass `keep_default_na=False`: about 110 values of `secondary_name` and `street` are the text NA, which pandas otherwise reads as missing.
- The IRS explains every code in [eo-info.pdf](https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf), which lists the subsection and classification codes, the activity codes and the NTEE codes in full. The descriptions above give the most common values. Codes the PDF leaves out are kept as the IRS writes them.

## Use it

```
https://github.com/revenuepoint/public-datasets/releases/latest/download/us-exempt-organizations.csv.gz
```

The file is a gzip-compressed CSV, too large for the repository, so each [release](https://github.com/revenuepoint/public-datasets/releases) attaches it. pandas and DuckDB read it directly from the URL. To pin an edition, put a release tag in the URL:

```
https://github.com/revenuepoint/public-datasets/releases/download/<tag>/us-exempt-organizations.csv.gz
```

## Built from

- https://www.irs.gov/pub/irs-soi/eo1.csv
- https://www.irs.gov/pub/irs-soi/eo2.csv
- https://www.irs.gov/pub/irs-soi/eo3.csv
- https://www.irs.gov/pub/irs-soi/eo4.csv

The build is in [`pipeline/datasets/us_exempt_organizations.py`](../../pipeline/datasets/us_exempt_organizations.py). Rebuild it with `python -m pipeline build us-exempt-organizations`, which writes `dist/us-exempt-organizations.csv.gz`.
