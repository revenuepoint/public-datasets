# US rural-urban codes by county

USDA's rural-urban continuum code for every county and county equivalent in the 50 states, the District of Columbia, Puerto Rico and the island territories, with its 2020 population. The codes run from 1, a county in a metro area of 1 million people or more, to 9, a county outside every metro area with an urban population under 5,000 that is not adjacent to one.

| | |
|---|---|
| File | [us-rural-urban-codes.csv](us-rural-urban-codes.csv) |
| Rows | 3,235 |
| Edition | 2023 |
| Source | [US Department of Agriculture, Economic Research Service: Rural-Urban Continuum Codes](https://www.ers.usda.gov/data-products/rural-urban-continuum-codes) |
| License | Public domain (US government work) |
| Source updates | Once a decade, after each census |
| Last checked | 2026-11-29 |
| Key | `county_fips` |

## Columns

| Column | Meaning |
|---|---|
| `county_fips` | Five-digit FIPS code: the state's two digits, then the county's three. |
| `county_name` | Name with its type, such as Autauga County or Añasco Municipio. |
| `state_abbr` | Two-letter postal abbreviation of the state or territory. |
| `rural_urban_code` | USDA's code from 1 to 9. Codes 1 to 3 rank metro counties by the population of their metro area, and 4 to 9 rank the others by urban population and by whether they are adjacent to a metro area. Empty for the counties USDA marks Not Applicable. |
| `metro_status` | Metro for codes 1 to 3 and Nonmetro for 4 to 9. Empty when the code is empty. |
| `description` | USDA's meaning of the code, such as Counties in metro areas of 250,000 to 1 million population. Empty when the code is empty. |
| `population_2020` | Population in the 2020 census. |

## Notes

- Connecticut is listed by its nine planning regions (codes 09110 to 09190), as in [us-counties](../us-counties/).
- The counties of American Samoa, Guam, the Northern Mariana Islands and the US Virgin Islands appear here and are absent from [us-counties](../us-counties/), which follows the Census Gazetteer.
- USDA cautions that codes from different decades compare poorly, because the definitions of urban areas and metro areas changed between censuses.
- Open the file with `county_fips` as text. A spreadsheet that reads it as a number turns 01001 into 1001.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-rural-urban-codes/us-rural-urban-codes.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.ers.usda.gov/media/5768/2023-rural-urban-continuum-codes.csv

The build is in [`pipeline/datasets/us_rural_urban_codes.py`](../../pipeline/datasets/us_rural_urban_codes.py). Rebuild it with `python -m pipeline build us-rural-urban-codes`.
