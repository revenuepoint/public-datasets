# US states and territories

The 50 states, the District of Columbia and six territories, with their codes, Census region and division, and latest population estimate.

| | |
|---|---|
| File | [us-states.csv](us-states.csv) |
| Rows | 57 |
| Edition | 2025 |
| Source | [US Census Bureau: state code list and annual population estimates](https://www.census.gov/programs-surveys/popest/data/data-sets.html) |
| License | Public domain (US government work) |
| Source updates | Yearly, in December |
| Last checked | 2026-11-29 |
| Key | `state_fips` |

## Columns

| Column | Meaning |
|---|---|
| `state_fips` | Two-digit FIPS code, such as 06 for California. |
| `state_abbr` | Two-letter postal abbreviation. |
| `state_name` | Full name. |
| `kind` | state, district or territory. |
| `census_region` | Northeast, Midwest, South or West. Empty for territories. |
| `census_division` | One of the nine Census divisions, such as Pacific. Empty for territories. |
| `population` | Resident population estimate for July 1 of the edition year. Empty for the territories other than Puerto Rico. |

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-states/us-states.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www2.census.gov/geo/docs/reference/state.txt
- https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/NST-EST2025-ALLDATA.csv

The build is in [`pipeline/datasets/us_states.py`](../../pipeline/datasets/us_states.py). Rebuild it with `python -m pipeline build us-states`.
