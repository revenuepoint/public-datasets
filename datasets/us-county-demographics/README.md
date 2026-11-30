# US county population and income

Population, households, income, age, home value, poverty and education for every county and county equivalent in the 50 states, the District of Columbia and Puerto Rico, from the Census Bureau's American Community Survey five-year estimates.

| | |
|---|---|
| File | [us-county-demographics.csv](us-county-demographics.csv) |
| Rows | 3,222 |
| Edition | 2020-2024 |
| Source | [US Census Bureau: American Community Survey, five-year estimates](https://www.census.gov/programs-surveys/acs/data/summary-file.html) |
| License | Public domain (US government work) |
| Source updates | Yearly, usually in December |
| Last checked | 2026-11-29 |
| Key | `county_fips` |

## Columns

| Column | Meaning |
|---|---|
| `county_fips` | Five-digit FIPS code: the state's two digits, then the county's three. |
| `population` | Total population. |
| `households` | Number of households. A household is everyone who occupies one housing unit. |
| `median_household_income` | Median household income in the past 12 months, in dollars adjusted for inflation to the last year of the period. 250001 stands for $250,000 or more and 2499 for less than $2,500. Empty when the Census publishes no estimate. |
| `per_capita_income` | Per capita income in the past 12 months, in dollars adjusted for inflation to the last year of the period: the total income of the county's residents, including those in group quarters, divided by its population. Empty when the Census publishes no estimate. |
| `median_age` | Median age of the population, to the nearest tenth of a year. Empty when the Census publishes no estimate. |
| `median_home_value` | Median value of owner-occupied homes in dollars: what the owner estimates the home would sell for. 2000001 stands for $2,000,000 or more and 9999 for less than $10,000. Empty when the Census publishes no estimate. |
| `poverty_status_population` | People for whom poverty status is determined: everyone except people in institutions, military group quarters and college dormitories, and unrelated individuals under 15. |
| `population_below_poverty` | Of poverty_status_population, the people whose income in the past 12 months was below the poverty level. |
| `adults_25_and_over` | Population 25 years and over. |
| `adults_with_bachelors_or_higher` | Of adults_25_and_over, the people whose highest degree is a bachelor's, master's, professional school or doctorate degree: the sum of four estimates, empty when the Census publishes no estimate for one of them. |

## Notes

- Connecticut is listed by its nine planning regions (codes 09110 to 09190), as in [us-counties](../us-counties/).
- Each value is a five-year estimate: it comes from survey responses collected over the five years the edition names, such as 2020-2024, and describes the average over that period rather than any single year. A five-year edition shares four of its years with the one before it.
- The file holds counts and no rates. The poverty rate is population_below_poverty divided by poverty_status_population, and the share of adults with a bachelor's degree or higher is adults_with_bachelors_or_higher divided by adults_25_and_over. For a group of counties, add up each count first and divide the sums. Medians and per capita income cannot be combined that way.
- The Census reports a median in the open top or bottom bracket of its distribution as a fixed value: median_household_income is 250001 for $250,000 or more and 2499 for less than $2,500, and median_home_value is 2000001 for $2,000,000 or more and 9999 for less than $10,000.
- An empty value means the Census published no estimate. It codes -666666666 when too few people were sampled to compute one or, for a median, when the median's margin of error is larger than the median itself. It codes -999999999 when too few were sampled to show one for the geography and -888888888 when an estimate is not applicable or not available. The build turns each of the three codes into an empty value.
- Margins of error are left out. The estimates come from a sample, and the margin grows as the sample shrinks: in 2020-2024, the margin on median household income has a median of 26% of the estimate across the counties of fewer than 1,000 people and 4.8% across those of 20,000 or more. The Census marks the population of 3,090 counties as controlled, with no sampling error. Each estimate's margin is in the source file listed under Built from, in the column whose name has M in place of E, such as B19013_M001 for B19013_E001, median household income.
- In 2020-2024, median_household_income is empty for De Baca County, New Mexico, and median_home_value for 5 counties: Kalawao County, Hawaii, and Crockett, Edwards, Kenedy and Loving counties, Texas. Every county has a per capita income, a median age and all four degree counts, and no county has a capped median.
- Open the file with county_fips as text. A spreadsheet that reads it as a number turns 01001 into 1001.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-county-demographics/us-county-demographics.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b01003.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b11001.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b19013.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b19301.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b01002.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25077.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b17001.dat
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b15003.dat

The build is in [`pipeline/datasets/us_demographics.py`](../../pipeline/datasets/us_demographics.py). Rebuild it with `python -m pipeline build us-county-demographics`.
