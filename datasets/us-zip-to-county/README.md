# US ZIP code to county

The county or counties each ZIP code falls in, with the share of its addresses in each.

| | |
|---|---|
| File | [us-zip-to-county.csv](us-zip-to-county.csv) |
| Rows | 54,561 |
| Edition | 2026 Q2 |
| Source | [US Department of Housing and Urban Development: USPS ZIP Code Crosswalk Files](https://www.huduser.gov/portal/datasets/usps_crosswalk.html) |
| License | Public domain (US government work) |
| Source updates | Quarterly |
| Last checked | 2026-11-29 |
| Key | `zip`, `county_fips` |

## Columns

| Column | Meaning |
|---|---|
| `zip` | Five-digit ZIP code. |
| `county_fips` | Five-digit FIPS code of a county the ZIP code reaches into. |
| `city` | The Postal Service's preferred city name for the ZIP code, in capitals. |
| `state_abbr` | The Postal Service's state for the ZIP code. |
| `is_primary` | true for the county with the most of the ZIP code's addresses. |
| `residential_share` | Share of the ZIP code's home addresses in this area, from 0 to 1. |
| `business_share` | Share of its business addresses in this area. |
| `other_share` | Share of its other addresses in this area. |
| `total_share` | Share of all its addresses in this area. A ZIP code's rows add up to 1. |

## Notes

- A ZIP code is a set of mail routes, and thousands of them cross a county or metro boundary. For one area per ZIP code, keep the rows where `is_primary` is `true`. To split amounts across areas, multiply by a share.
- Built from the Postal Service's address counts, which HUD refreshes each quarter.
- This product uses the HUD User Data API but is not endorsed or certified by HUD User.
- Open the file with the code columns as text. A spreadsheet that reads them as numbers turns 00601 into 601.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-zip-to-county/us-zip-to-county.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.huduser.gov/hudapi/public/usps?type=2&query=All

The build is in [`pipeline/datasets/hud_crosswalk.py`](../../pipeline/datasets/hud_crosswalk.py). Rebuild it with `python -m pipeline build us-zip-to-county`.
