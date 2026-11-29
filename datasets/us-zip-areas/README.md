# US ZIP code areas

The Census Bureau's ZIP Code Tabulation Areas: the area each five-digit ZIP code covers, with its size and center point.

| | |
|---|---|
| File | [us-zip-areas.csv](us-zip-areas.csv) |
| Rows | 33,791 |
| Edition | 2026 |
| Source | [US Census Bureau: Gazetteer Files, ZIP Code Tabulation Areas](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) |
| License | Public domain (US government work) |
| Source updates | Yearly, in late summer |
| Last checked | 2026-11-29 |
| Key | `zcta` |

## Columns

| Column | Meaning |
|---|---|
| `zcta` | Five-digit ZIP Code Tabulation Area, matching the ZIP code it is built from. |
| `land_sq_mi` | Land area in square miles. |
| `water_sq_mi` | Water area in square miles. |
| `latitude` | Latitude of a point inside the area, in decimal degrees. |
| `longitude` | Longitude of that point. |

## Notes

- The Census Bureau draws these areas once a decade. The current set comes from the 2020 census, and yearly editions revise the sizes and center points.
- About 5,800 ZIP codes in use have no area here, mostly those that serve only post office boxes or a single large mailer. The ZIP to county dataset lists them.
- Open the file with zcta as text. A spreadsheet that reads it as a number turns 00601 into 601.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-zip-areas/us-zip-areas.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip

The build is in [`pipeline/datasets/us_zip_areas.py`](../../pipeline/datasets/us_zip_areas.py). Rebuild it with `python -m pipeline build us-zip-areas`.
