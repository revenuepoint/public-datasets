# US metro areas

Metropolitan and micropolitan statistical areas (core-based statistical areas), with their codes, size and center point.

| | |
|---|---|
| File | [us-metro-areas.csv](us-metro-areas.csv) |
| Rows | 935 |
| Edition | 2026 |
| Source | [US Census Bureau: Gazetteer Files, core-based statistical areas](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) |
| License | Public domain (US government work) |
| Source updates | Yearly, in late summer |
| Last checked | 2026-11-29 |
| Key | `cbsa_code` |

## Columns

| Column | Meaning |
|---|---|
| `cbsa_code` | Five-digit code of the area. |
| `cbsa_name` | Principal cities and states, such as Worcester, MA. |
| `cbsa_type` | Metropolitan (an urban core of 50,000 people or more) or Micropolitan (10,000 to 49,999). |
| `csa_code` | Three-digit code of the combined statistical area it belongs to, if any. |
| `land_sq_mi` | Land area in square miles. |
| `water_sq_mi` | Water area in square miles. |
| `latitude` | Latitude of a point inside the area, in decimal degrees. |
| `longitude` | Longitude of that point. |

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-metro-areas/us-metro-areas.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_cbsa_national.zip

The build is in [`pipeline/datasets/us_metro_areas.py`](../../pipeline/datasets/us_metro_areas.py). Rebuild it with `python -m pipeline build us-metro-areas`.
