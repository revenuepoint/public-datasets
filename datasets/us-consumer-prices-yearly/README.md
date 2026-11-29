# US consumer prices by year

The yearly average of the Consumer Price Index since 1913, for comparing dollar amounts across years.

| | |
|---|---|
| File | [us-consumer-prices-yearly.csv](us-consumer-prices-yearly.csv) |
| Rows | 113 |
| Edition | 2025 |
| Source | [US Bureau of Labor Statistics: Consumer Price Index](https://www.bls.gov/cpi/data.htm) |
| License | Public domain (US government work) |
| Source updates | Yearly, in January |
| Last checked | 2026-11-29 |
| Key | `year` |

## Columns

| Column | Meaning |
|---|---|
| `year` | Calendar year. |
| `cpi` | The year's average index, as BLS publishes it. |

## Notes

- The index is 100 for the average of 1982 to 1984. To state an old amount in a later period's dollars, multiply it by the later index and divide by the old one.
- Series CUUR0000SA0: all items, all urban consumers, US city average, not seasonally adjusted. It is the series behind most cost-of-living adjustments.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-consumer-prices-yearly/us-consumer-prices-yearly.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://api.bls.gov/publicAPI/v2/timeseries/data/ (series CUUR0000SA0)

The build is in [`pipeline/datasets/us_consumer_prices.py`](../../pipeline/datasets/us_consumer_prices.py). Rebuild it with `python -m pipeline build us-consumer-prices-yearly`.
