# US counties

Every county and county equivalent in the 50 states, the District of Columbia and Puerto Rico, with its code, size and center point.

| | |
|---|---|
| File | [us-counties.csv](us-counties.csv) |
| Rows | 3,222 |
| Edition | 2026 |
| Source | [US Census Bureau: Gazetteer Files, counties](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) |
| License | Public domain (US government work) |
| Source updates | Yearly, in late summer |
| Last checked | 2026-11-29 |
| Key | `county_fips` |

## Columns

| Column | Meaning |
|---|---|
| `county_fips` | Five-digit FIPS code: the state's two digits, then the county's three. |
| `county_name` | Name with its type, such as Autauga County or Orleans Parish. |
| `state_abbr` | Two-letter postal abbreviation of the state. |
| `state_fips` | Two-digit FIPS code of the state. |
| `land_sq_mi` | Land area in square miles. |
| `water_sq_mi` | Water area in square miles. |
| `latitude` | Latitude of a point inside the county, in decimal degrees. |
| `longitude` | Longitude of that point. |

## Notes

- Connecticut is listed by its nine planning regions (codes 09110 to 09190), which replaced its eight counties in Census data in 2022.
- Open the file with the code columns as text. A spreadsheet that reads them as numbers turns 01001 into 1001.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-counties/us-counties.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_counties_national.zip

The build is in [`pipeline/datasets/us_counties.py`](../../pipeline/datasets/us_counties.py). Rebuild it with `python -m pipeline build us-counties`.
