# US ZIP code area population and income

Population, households, income, age, home value, poverty and education for each ZIP Code Tabulation Area, from the Census Bureau's American Community Survey five-year estimates.

| | |
|---|---|
| File | [us-zip-area-demographics.csv](us-zip-area-demographics.csv) |
| Rows | 33,772 |
| Edition | 2020-2024 |
| Source | [US Census Bureau: American Community Survey, five-year estimates](https://www.census.gov/programs-surveys/acs/data/summary-file.html) |
| License | Public domain (US government work) |
| Source updates | Yearly, usually in December |
| Last checked | 2026-11-29 |
| Key | `zcta` |

## Columns

| Column | Meaning |
|---|---|
| `zcta` | Five-digit ZIP Code Tabulation Area, matching the ZIP code it is built from. |
| `population` | Total population. |
| `households` | Number of households. A household is everyone who occupies one housing unit. |
| `median_household_income` | Median household income in the past 12 months, in dollars adjusted for inflation to the last year of the period. 250001 stands for $250,000 or more and 2499 for less than $2,500. Empty when the Census publishes no estimate. |
| `per_capita_income` | Per capita income in the past 12 months, in dollars adjusted for inflation to the last year of the period: the total income of the ZIP area's residents, including those in group quarters, divided by its population. Empty when the Census publishes no estimate or its per capita income table leaves the ZIP area out. |
| `median_age` | Median age of the population, to the nearest tenth of a year. Empty when the Census publishes no estimate. |
| `median_home_value` | Median value of owner-occupied homes in dollars: what the owner estimates the home would sell for. 2000001 stands for $2,000,000 or more and 9999 for less than $10,000. Empty when the Census publishes no estimate. |
| `poverty_status_population` | People for whom poverty status is determined: everyone except people in institutions, military group quarters and college dormitories, and unrelated individuals under 15. |
| `population_below_poverty` | Of poverty_status_population, the people whose income in the past 12 months was below the poverty level. |
| `adults_25_and_over` | Population 25 years and over. |
| `adults_with_bachelors_or_higher` | Of adults_25_and_over, the people whose highest degree is a bachelor's, master's, professional school or doctorate degree: the sum of four estimates, empty when the Census publishes no estimate for one of them. |

## Notes

- A ZIP Code Tabulation Area is the Census Bureau's approximation of the area a ZIP code covers. About 5,800 ZIP codes in use have no area, mostly those that serve only post office boxes or a single large mailer. [us-zip-areas](../us-zip-areas/) has each area's size and center point.
- The 2020-2024 file covers 33,772 of the 33,791 areas in us-zip-areas. The 19 it lacks are the areas in the US Virgin Islands, Guam, the Northern Mariana Islands and American Samoa, which the survey does not cover, and 11717 and 11798 in Suffolk County, New York.
- Each value is a five-year estimate: it comes from survey responses collected over the five years the edition names, such as 2020-2024, and describes the average over that period rather than any single year. A five-year edition shares four of its years with the one before it.
- The file holds counts and no rates. The poverty rate is population_below_poverty divided by poverty_status_population, and the share of adults with a bachelor's degree or higher is adults_with_bachelors_or_higher divided by adults_25_and_over. For a group of ZIP areas, add up each count first and divide the sums. Medians and per capita income cannot be combined that way.
- The Census reports a median in the open top or bottom bracket of its distribution as a fixed value: median_household_income is 250001 for $250,000 or more and 2499 for less than $2,500, and median_home_value is 2000001 for $2,000,000 or more and 9999 for less than $10,000.
- An empty value means the Census published no estimate. It codes -666666666 when too few people were sampled to compute one or, for a median, when the median's margin of error is larger than the median itself. It codes -999999999 when too few were sampled to show one for the geography and -888888888 when an estimate is not applicable or not available. The build turns each of the three codes into an empty value.
- Margins of error are left out. The estimates come from a sample, and the margin grows as the sample shrinks: in 2020-2024, the margin on median household income has a median of 35% of the estimate across the ZIP areas of fewer than 1,000 people and 7.5% across those of 20,000 or more. The Census marks the population of 13 ZIP areas as controlled, with no sampling error. Each estimate's margin is in the source file listed under Built from, in the column whose name has M in place of E, such as B19013_M001 for B19013_E001, median household income.
- In 2020-2024, median_household_income is empty for 3,225 ZIP areas, median_home_value for 3,512 and median_age for 952. per_capita_income is empty for 1,082: 613 with no estimate and 469 that the per capita income table leaves out. 118 ZIP areas have the top median household income value and 15 the bottom one, and 100 have the top median home value and 22 the bottom one.
- In 2020-2024, 598 ZIP areas have a population of 0, and their medians and per capita income are empty.
- Open the file with zcta as text. A spreadsheet that reads it as a number turns 00601 into 601.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-zip-area-demographics/us-zip-area-demographics.csv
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

The build is in [`pipeline/datasets/us_demographics.py`](../../pipeline/datasets/us_demographics.py). Rebuild it with `python -m pipeline build us-zip-area-demographics`.
