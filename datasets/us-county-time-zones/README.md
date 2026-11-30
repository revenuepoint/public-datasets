# US county time zones

The time zone of every county and county equivalent in the 50 states, the District of Columbia and Puerto Rico, and of the island areas the National Weather Service forecasts for in the Pacific and the Caribbean. Each zone is an IANA name with its standard offset from UTC and whether it observes daylight saving time, and a county that a time zone boundary divides lists both of its zones.

| | |
|---|---|
| File | [us-county-time-zones.csv](us-county-time-zones.csv) |
| Rows | 3,271 |
| Edition | 2026-04-16 |
| Source | [US National Weather Service: county shapefile](https://www.weather.gov/gis/Counties) |
| License | Public domain (US government work) |
| Source updates | Once or twice a year, usually effective in March or September |
| Last checked | 2026-11-29 |
| Key | `county_fips` |

## Columns

| Column | Meaning |
|---|---|
| `county_fips` | Five-digit FIPS code: the state's two digits, then the county's three. |
| `state_abbr` | Two-letter postal abbreviation of the state, territory or freely associated state, such as FM for the Federated States of Micronesia. |
| `time_zone` | IANA name of the county's time zone, such as America/Chicago. For a county in two zones, the zone of the first letter of nws_code. |
| `utc_offset` | Offset of time_zone from UTC in standard time, such as -06:00. |
| `observes_dst` | true when time_zone observes daylight saving time, false when it keeps standard time all year. |
| `second_time_zone` | IANA name of the county's other time zone when a time zone boundary divides it. Empty for a county in one zone. |
| `nws_code` | The source's TIME_ZONE value, such as C, or CM for a county in Central and Mountain time. 64001 holds F/G, because its records disagree. Empty for the 10 counties the source lacks. |

## Notes

- The source's one-letter codes and the IANA names they get here: V America/Puerto_Rico (the page's Atlantic Standard), E America/New_York, C America/Chicago, M America/Denver, m America/Phoenix, P America/Los_Angeles, A America/Anchorage, H Pacific/Honolulu, h America/Adak, G Pacific/Guam, J Pacific/Palau, S Pacific/Pago_Pago, K Pacific/Majuro and F Pacific/Pohnpei. `utc_offset` and `observes_dst` are those of the IANA zone.
- The page says a lowercase m is Mountain time without daylight saving time and a lowercase h is Hawaii-Aleutian time with it. The 12 Arizona counties coded m get America/Phoenix, and Hawaii's counties, coded H, get Pacific/Honolulu.
- The page documents no K or F. In this file K appears only on areas of the Marshall Islands and F only on areas of Micronesia's Pohnpei and Kosrae states, so they get the zones of Majuro (+12:00) and Pohnpei (+11:00). G, which the page gives to Guam and the Marianas, also covers Micronesia's Chuuk and Yap states, which keep Guam's +10:00.
- J, which the page calls Japan Time, appears on Palau's eight areas and gets Pacific/Palau (+09:00). The source also gives J to Ailinglaplap (68010) in the Marshall Islands, whose nine other areas carry K. Its row keeps the source's J and Pacific/Palau, although IANA puts all of the Marshall Islands at +12:00.
- A two-letter code marks a county that a time zone boundary divides: `time_zone` is the first letter's zone and `second_time_zone` the second's. The page names nine such counties (Gulf, FL; Idaho, ID; McKenzie, Dunn and Sioux, ND; Cherry, NE; Malheur, OR; Stanley, SD; Culberson, TX) and does not say what decides the order of the letters. The file also gives Mm, Mountain time with daylight saving time and then without, to Apache, Coconino and Navajo counties in Arizona, and Ah, Alaska time and then Hawaii-Aleutian time with daylight saving time, to the Aleutians West Census Area in Alaska.
- The first letter is not always the zone of the county seat. Flagstaff in Coconino County, AZ and Holbrook in Navajo County, AZ (both Mm) keep standard time all year, Grangeville in Idaho County, ID (MP) is on Pacific time, Port St. Joe in Gulf County, FL (CE) is on Eastern time and Valentine in Cherry County, NE (MC) is on Central time. For a county with a `second_time_zone`, read both zones.
- Where a time zone boundary runs inside a county is not in this dataset. The source does not show it either: each record of a divided county carries the county's two-letter code, as both records of Gulf County, FL carry CE.
- Code 64001 covers islands in three states of Micronesia. Its four records in Pohnpei State carry F and its two in Chuuk and Yap carry G, the only code whose records disagree. The page says it gives the parts of one code separate records so that forecasters can warn each part, so the row treats 64001 as an area in two zones: the code on more records, F, comes first, and `nws_code` is F/G. With it, 14 rows have a `second_time_zone`. The build accepts records that disagree only on an island area outside [us-counties](../us-counties/) and fails on any other code, because the page marks a divided county of the states with a two-letter code.
- The source lacks Connecticut's nine planning regions (09110 to 09190) and Kalawao County, Hawaii (15005). A county the source lacks takes its state's zone when every source record of that state holds one code, E for Connecticut and H for Hawaii, and those 10 rows have an empty `nws_code`. The build fails when such a state holds more than one code.
- The source still lists Connecticut's eight former counties (09001 to 09015). The build leaves them out, because the planning regions take their place, as in [us-counties](../us-counties/).
- The 49 areas of American Samoa, Guam, the Northern Mariana Islands, the US Virgin Islands, the Federated States of Micronesia, the Marshall Islands and Palau are absent from [us-counties](../us-counties/), which follows the Census Gazetteer. FM, MH and PW are also absent from [us-states](../us-states/).
- The edition is the date in the file's name, the day the Weather Service's changes take effect. The page posts a file a few weeks ahead of that day: c_16ap26.zip was uploaded on 3 March 2026. The build checks each download against the MD5 sum and record count that the page lists beside it.
- Open the file with `county_fips` as text. A spreadsheet that reads it as a number turns 01001 into 1001.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-county-time-zones/us-county-time-zones.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.weather.gov/source/gis/Shapefiles/County/c_16ap26.zip
- https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_counties_national.zip

The build is in [`pipeline/datasets/us_county_time_zones.py`](../../pipeline/datasets/us_county_time_zones.py). Rebuild it with `python -m pipeline build us-county-time-zones`.
