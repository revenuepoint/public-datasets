# US county to metro area

The metropolitan or micropolitan statistical area each county belongs to, with its metropolitan division and combined statistical area, and whether the county is central or outlying in its area.

| | |
|---|---|
| File | [us-county-to-metro.csv](us-county-to-metro.csv) |
| Rows | 1,915 |
| Edition | 2023-07 |
| Source | [US Census Bureau: Core-Based Statistical Area delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html) |
| License | Public domain (US government work) |
| Source updates | Every few years, when OMB revises the delineations (most recently 2018, 2020 and 2023) |
| Last checked | 2026-11-29 |
| Key | `county_fips` |

## Columns

| Column | Meaning |
|---|---|
| `county_fips` | Five-digit FIPS code: the state's two digits, then the county's three. |
| `cbsa_code` | Five-digit code of the metropolitan or micropolitan area. Its name, size and center point are in [us-metro-areas](../us-metro-areas/). |
| `cbsa_type` | Metropolitan or Micropolitan, written as in [us-metro-areas](../us-metro-areas/). |
| `metro_division_code` | Five-digit code of the metropolitan division the county is in. In the 2023-07 edition, 13 metropolitan areas are split into 37 divisions that hold 139 counties. Empty for every other county. |
| `metro_division_title` | Name of that division, such as Boston, MA. Empty when the code is empty. |
| `csa_code` | Three-digit code of the combined statistical area the county's area belongs to. Empty when it belongs to none, as for 574 of the 1,915 counties in the 2023-07 edition. |
| `csa_title` | Name of that combined statistical area, such as Boston-Worcester-Providence, MA-RI-NH. Empty when the code is empty. |
| `county_role` | Central or Outlying: OMB's designation of the county within its area. |

## Notes

- The Office of Management and Budget (OMB) issues the delineations, and the Census Bureau publishes them as the file this dataset is built from.
- Only counties inside a metropolitan or micropolitan area have a row. A county with no row is outside every one of them. The 2023-07 edition has rows for 1,915 counties, and every other county in [us-counties](../us-counties/) has none.
- Join `cbsa_code` to [us-metro-areas](../us-metro-areas/) for the area's name, size and center point, and `county_fips` to [us-counties](../us-counties/) for the county's name, state and size.
- [us-zip-to-metro](../us-zip-to-metro/) starts from ZIP codes and splits each one across areas by HUD's shares of its addresses. Here a whole county belongs to one area, as OMB delineates it.
- Connecticut is listed by its nine planning regions (codes 09110 to 09190), as in [us-counties](../us-counties/).
- Open the file with the code columns as text. A spreadsheet that reads them as numbers turns 01001 into 1001.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-county-to-metro/us-county-to-metro.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx

The build is in [`pipeline/datasets/us_county_to_metro.py`](../../pipeline/datasets/us_county_to_metro.py). Rebuild it with `python -m pipeline build us-county-to-metro`.
