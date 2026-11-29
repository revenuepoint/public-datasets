# US federal holidays

Every federal holiday from 2000 to three years ahead, with the day federal offices observe it and the day banks close for it.

| | |
|---|---|
| File | [us-federal-holidays.csv](us-federal-holidays.csv) |
| Rows | 309 |
| Edition | 2000 to 2029 |
| Source | [US Code, title 5, section 6103: computed from the rules the law sets](https://www.law.cornell.edu/uscode/text/5/6103) |
| License | Public domain (US government work) |
| Source updates | Set by law. One more year is added each January |
| Last checked | 2026-11-29 |
| Key | `date` |

## Columns

| Column | Meaning |
|---|---|
| `date` | The holiday's date under the law. |
| `holiday` | Its legal name. |
| `weekday` | The day of the week it falls on. |
| `observed_date` | The day federal offices close: the Friday before a Saturday holiday, the Monday after a Sunday one. |
| `banks_closed_date` | The day Federal Reserve Banks close, which stops ACH and wire settlement. Empty for a Saturday holiday, when they stay open the Friday before. |

## Notes

- Card payouts and bank transfers do not settle on a day in `banks_closed_date`, which is why deposits arrive a day late around a holiday.
- One-time closures ordered by a president, such as a day added beside Christmas, are left out, as is Inauguration Day, which applies to the Washington, DC area only.
- Juneteenth appears from 2021, the year it became a holiday.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-federal-holidays/us-federal-holidays.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.law.cornell.edu/uscode/text/5/6103
- https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/

The build is in [`pipeline/datasets/us_federal_holidays.py`](../../pipeline/datasets/us_federal_holidays.py). Rebuild it with `python -m pipeline build us-federal-holidays`.
