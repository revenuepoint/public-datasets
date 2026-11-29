# US ZIP code to metro area

The metropolitan or micropolitan area each ZIP code falls in, with the share of its addresses in each.

| | |
|---|---|
| File | [us-zip-to-metro.csv](us-zip-to-metro.csv) |
| Rows | 47,629 |
| Edition | 2026 Q2 |
| Source | [US Department of Housing and Urban Development: USPS ZIP Code Crosswalk Files](https://www.huduser.gov/portal/datasets/usps_crosswalk.html) |
| License | Public domain (US government work) |
| Source updates | Quarterly |
| Last checked | 2026-11-29 |
| Key | `zip`, `cbsa_code` |

## Columns

| Column | Meaning |
|---|---|
| `zip` | Five-digit ZIP code. |
| `cbsa_code` | Five-digit code of the metro area. Empty for addresses outside every metro area. |
| `city` | The Postal Service's preferred city name for the ZIP code, in capitals. |
| `state_abbr` | The Postal Service's state for the ZIP code. |
| `is_primary` | true for the area with the most of the ZIP code's addresses. |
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
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-zip-to-metro/us-zip-to-metro.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.huduser.gov/hudapi/public/usps?type=3&query=All

The build is in [`pipeline/datasets/hud_crosswalk.py`](../../pipeline/datasets/hud_crosswalk.py). Rebuild it with `python -m pipeline build us-zip-to-metro`.
