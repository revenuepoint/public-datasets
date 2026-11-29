# US consumer prices by month

The Consumer Price Index for each month since 1913, for adjusting dollar amounts for inflation.

| | |
|---|---|
| File | [us-consumer-prices-monthly.csv](us-consumer-prices-monthly.csv) |
| Rows | 1,365 |
| Edition | 2026-10 |
| Source | [US Bureau of Labor Statistics: Consumer Price Index](https://www.bls.gov/cpi/data.htm) |
| License | Public domain (US government work) |
| Source updates | Monthly, around the middle of the month |
| Last checked | 2026-11-29 |
| Key | `month` |

## Columns

| Column | Meaning |
|---|---|
| `month` | Year and month, such as 2026-10. |
| `cpi` | The index for that month. |

## Notes

- The index is 100 for the average of 1982 to 1984. To state an old amount in a later period's dollars, multiply it by the later index and divide by the old one.
- Series CUUR0000SA0: all items, all urban consumers, US city average, not seasonally adjusted. It is the series behind most cost-of-living adjustments.
- October 2025 is absent: BLS published no index for that month.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-consumer-prices-monthly/us-consumer-prices-monthly.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://api.bls.gov/publicAPI/v2/timeseries/data/ (series CUUR0000SA0)

The build is in [`pipeline/datasets/us_consumer_prices.py`](../../pipeline/datasets/us_consumer_prices.py). Rebuild it with `python -m pipeline build us-consumer-prices-monthly`.
