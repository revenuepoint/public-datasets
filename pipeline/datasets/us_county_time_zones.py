"""Time zones of US counties, from the National Weather Service's county shapefile."""

from __future__ import annotations

import collections
import datetime
import hashlib
import io
import re
import struct
import urllib.parse
import zipfile

from ..common import Column, Dataset, Fetch, Result
from . import us_counties

PAGE = "https://www.weather.gov/gis/Counties"
# The two-letter months in the file names, such as c_16ap26.zip for 16 April
# 2026. The Weather Service publishes no list of them: these come from the file
# names and dates in the page's change history, cty_chg_log.txt, which names
# one June file je (c_17je99) and every later one jn. A file named with any
# other code fails the build until it is added here.
MONTHS = {
    "ja": 1, "fe": 2, "mr": 3, "ap": 4, "my": 5, "jn": 6, "je": 6,
    "jl": 7, "au": 8, "se": 9, "oc": 10, "nv": 11, "de": 12,
}
FIELDS = [
    ("STATE", "C"), ("CWA", "C"), ("COUNTYNAME", "C"), ("FIPS", "C"),
    ("TIME_ZONE", "C"), ("FE_AREA", "C"), ("LON", "N"), ("LAT", "N"),
]
# One letter of TIME_ZONE -> (IANA name, standard offset from UTC, observes
# daylight saving time). The page documents every letter but K and F, which
# appear only in the Marshall Islands and in Micronesia's Pohnpei and Kosrae
# states. A two-letter value names the two zones of a county that a time zone
# boundary divides.
ZONES = {
    "V": ("America/Puerto_Rico", "-04:00", False),
    "E": ("America/New_York", "-05:00", True),
    "C": ("America/Chicago", "-06:00", True),
    "M": ("America/Denver", "-07:00", True),
    "m": ("America/Phoenix", "-07:00", False),
    "P": ("America/Los_Angeles", "-08:00", True),
    "A": ("America/Anchorage", "-09:00", True),
    "H": ("Pacific/Honolulu", "-10:00", False),
    "h": ("America/Adak", "-10:00", True),
    "G": ("Pacific/Guam", "+10:00", False),
    "J": ("Pacific/Palau", "+09:00", False),
    "S": ("Pacific/Pago_Pago", "-11:00", False),
    "K": ("Pacific/Majuro", "+12:00", False),
    "F": ("Pacific/Pohnpei", "+11:00", False),
}
LETTERS = "".join(sorted(ZONES))
# Connecticut's eight former counties. The source still lists them, and
# us-counties lists the nine planning regions that replaced them.
FORMER_CONNECTICUT = {"09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015"}


def latest_file(fetch: Fetch) -> tuple[str, str, str]:
    """Finds the newest county shapefile on the page.

    Returns its URL, its date as YYYY-MM-DD and the page's text. The name
    carries the date as ddMMyy with a two-letter month, and a letter after the
    date marks a corrected copy of that date's file, which wins over the first.
    A two-digit year more than one year past the current one is read as 19yy,
    as for c_17je99.
    """
    page = fetch(PAGE).decode("utf-8", "replace")
    links = re.findall(r'href="([^"]*/c_(\d\d)([a-z]{2})(\d\d)([a-z]?)\.zip)"', page)
    if not links:
        raise RuntimeError(f"no c_<ddMMyy>.zip link on {PAGE}")
    next_year = (datetime.date.today().year + 1) % 100
    dated = []
    for href, day, month, year, revision in links:
        if month not in MONTHS:
            raise RuntimeError(f"{href}: unknown month code {month!r}. Add it to MONTHS in {__name__}")
        century = 2000 if int(year) <= next_year else 1900
        try:
            date = datetime.date(century + int(year), MONTHS[month], int(day))
        except ValueError:
            raise RuntimeError(f"{href}: {day}{month}{year} is not a date") from None
        dated.append((date, revision, href))
    date, _, href = max(dated)
    return urllib.parse.urljoin(PAGE, href), date.isoformat(), page


def listed_checksum(page: str, name: str) -> tuple[int, str]:
    """Reads the record count and MD5 sum that the page's table lists beside a file."""
    found = re.search(
        re.escape(name) + r"</a>\s*</td>\s*<td[^>]*>\s*(\d+)\s*</td>\s*<td[^>]*>\s*([0-9a-f]{32})", page
    )
    if not found:
        raise RuntimeError(f"{PAGE} lists no record count and MD5SUM beside {name}")
    return int(found.group(1)), found.group(2)


def read_dbf(data: bytes) -> tuple[list[tuple[str, str]], list[dict[str, str]]]:
    """Reads a dBASE III table, the attribute table of a shapefile.

    The 32-byte header holds the record count at bytes 4 to 7, the header's
    length at 8 and 9 and each record's length at 10 and 11. A 32-byte
    descriptor per field follows, then the byte 0x0D, then fixed-width records
    that each start with a flag, * for a deleted record. Returns the fields as
    (name, type) pairs and each record's values with their padding stripped.
    """
    if len(data) < 33:
        raise RuntimeError(f"the dBASE file is {len(data)} bytes, too short for a header")
    count, header_length, record_length = struct.unpack_from("<IHH", data, 4)
    if len(data) < header_length:
        raise RuntimeError(f"the dBASE file is {len(data)} bytes, shorter than its {header_length}-byte header")
    fields, widths, position = [], [], 32
    while position + 32 < header_length and data[position] != 0x0D:
        descriptor = data[position : position + 32]
        try:
            name = descriptor[:11].split(b"\0", 1)[0].decode("ascii")
        except UnicodeDecodeError:
            raise RuntimeError(f"the dBASE field name at byte {position} is not ASCII: {descriptor[:11]!r}") from None
        fields.append((name, chr(descriptor[11])))
        widths.append(descriptor[16])
        position += 32
    if data[position : position + 1] != b"\r":
        raise RuntimeError(f"the dBASE header has no 0x0D after its field descriptors, at byte {position}")
    if 1 + sum(widths) != record_length:
        raise RuntimeError(f"the dBASE fields take {1 + sum(widths)} bytes, and the header says {record_length}")
    if header_length + count * record_length > len(data):
        raise RuntimeError(f"the dBASE file is {len(data)} bytes, too short for its {count} records")
    records = []
    for index in range(count):
        start = header_length + index * record_length
        flag = data[start : start + 1]
        if flag == b"*":
            continue
        if flag != b" ":
            raise RuntimeError(f"dBASE record {index + 1} starts with {flag!r}, expected a space or *")
        values, offset = {}, start + 1
        for (name, _), width in zip(fields, widths):
            values[name] = data[offset : offset + width].decode("latin-1").strip()
            offset += width
        records.append(values)
    return fields, records


def read_shapefile(archive: bytes, name: str) -> list[dict[str, str]]:
    """Reads the records of the one .dbf file in the shapefile's zip."""
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        names = [n for n in bundle.namelist() if n.lower().endswith(".dbf")]
        if len(names) != 1:
            raise RuntimeError(f"expected one .dbf file in {name}, found {names}")
        fields, records = read_dbf(bundle.read(names[0]))
    if fields != FIELDS:
        raise RuntimeError(f"{names[0]}: the fields are {fields}, and the build expects {FIELDS}")
    return records


def zones(code: str, where: str) -> tuple[tuple[str, str, bool], str]:
    """Returns the first zone of a TIME_ZONE value and the IANA name of its second, or ""."""
    if not 1 <= len(code) <= 2 or any(letter not in ZONES for letter in code):
        raise RuntimeError(f"{where}: unknown TIME_ZONE value {code!r}. The build knows the letters {LETTERS}")
    first = ZONES[code[0]]
    second = ZONES[code[1]][0] if len(code) == 2 else ""
    if second == first[0]:
        raise RuntimeError(f"{where}: TIME_ZONE {code!r} names one zone twice")
    return first, second


def row(fips: str, state: str, nws_code: str, first: tuple[str, str, bool], second: str) -> dict[str, str]:
    name, offset, daylight = first
    return {
        "county_fips": fips,
        "state_abbr": state,
        "time_zone": name,
        "utc_offset": offset,
        "observes_dst": "true" if daylight else "false",
        "second_time_zone": second,
        "nws_code": nws_code,
    }


def shape(records: list[dict[str, str]], counties: list[dict[str, str]]) -> list[dict[str, str]]:
    """Turns the shapefile's records into one row per county of us-counties and per territory area.

    Records of one FIPS code that agree become one row. Two one-letter values on
    one code of an island area outside us-counties become a row with two zones,
    the value on more records first, and records that disagree on any other code
    fail the build. A county the source lacks takes its state's zone when every
    record of that state holds one value.
    """
    known = {county["county_fips"]: county["state_abbr"] for county in counties}
    covered_states = set(known.values())
    by_fips: dict[str, dict] = {}
    by_state: dict[str, set[str]] = collections.defaultdict(set)
    for record in records:
        fips, state, code = record["FIPS"], record["STATE"], record["TIME_ZONE"]
        if not code:
            raise RuntimeError(f"county {fips} has a record with no TIME_ZONE")
        entry = by_fips.setdefault(fips, {"states": set(), "codes": collections.Counter()})
        entry["states"].add(state)
        entry["codes"][code] += 1
        by_state[state].add(code)

    rows = []
    for fips, entry in by_fips.items():
        if len(entry["states"]) != 1:
            raise RuntimeError(f"county {fips} has records in states {sorted(entry['states'])}")
        (state,) = entry["states"]
        if fips in known and known[fips] != state:
            raise RuntimeError(f"county {fips} is in {known[fips]} in us-counties and in {state} in the source")
        if fips not in known:
            if fips in FORMER_CONNECTICUT:
                continue
            if state in covered_states:
                raise RuntimeError(f"county {fips} ({state}) is in the source and not in us-counties")
        # Counter keeps the order of first appearance, and the sort keeps it among equal counts.
        codes = sorted(entry["codes"], key=lambda code: -entry["codes"][code])
        if len(codes) == 1:
            rows.append(row(fips, state, codes[0], *zones(codes[0], f"county {fips}")))
        elif len(codes) == 2 and all(len(code) == 1 for code in codes) and state not in covered_states:
            (first, _), (second, _) = zones(codes[0], f"county {fips}"), zones(codes[1], f"county {fips}")
            if first[0] == second[0]:
                raise RuntimeError(f"county {fips}: TIME_ZONE values {codes} name one zone")
            rows.append(row(fips, state, "/".join(codes), first, second[0]))
        else:
            raise RuntimeError(f"county {fips} has records with TIME_ZONE values {codes}")

    for fips, state in known.items():
        if fips in by_fips:
            continue
        codes = sorted(by_state.get(state, ()))
        if len(codes) != 1:
            raise RuntimeError(
                f"county {fips} is not in the source, and the source's {state} records hold the "
                f"TIME_ZONE values {codes}, so no one zone fits the whole state"
            )
        rows.append(row(fips, state, "", *zones(codes[0], f"state {state}")))
    rows.sort(key=lambda line: line["county_fips"])
    return rows


def build(fetch: Fetch) -> Result:
    url, edition, page = latest_file(fetch)
    name = url.rsplit("/", 1)[-1]
    archive = fetch(url)
    count, md5 = listed_checksum(page, name)
    if hashlib.md5(archive, usedforsecurity=False).hexdigest() != md5:
        raise RuntimeError(f"{name}: the download's MD5 sum differs from the {md5} the page lists")
    records = read_shapefile(archive, name)
    if len(records) != count:
        raise RuntimeError(f"{name} holds {len(records)} records, and the page lists {count}")
    counties = us_counties.build(fetch)
    return Result(edition=edition, rows=shape(records, counties.rows), source_files=[url, *counties.source_files])


IANA = r"(America|Pacific)/[A-Za-z_]+"

DATASET = Dataset(
    name="us-county-time-zones",
    title="US county time zones",
    summary="The time zone of every county and county equivalent in the 50 states, the District of "
    "Columbia and Puerto Rico, and of the island areas the National Weather Service forecasts for in the "
    "Pacific and the Caribbean. Each zone is an IANA name with its standard offset from UTC and whether it "
    "observes daylight saving time, and a county that a time zone boundary divides lists both of its zones.",
    source="US National Weather Service: county shapefile",
    source_url=PAGE,
    license="Public domain (US government work)",
    cadence="Once or twice a year, usually effective in March or September",
    key=["county_fips"],
    min_rows=3150,
    max_rows=3400,
    references={"county_fips": ("us-counties", "county_fips"), "state_abbr": ("us-states", "state_abbr")},
    # The areas of American Samoa, Guam, the Northern Mariana Islands, the
    # Virgin Islands, Micronesia, the Marshall Islands and Palau, which the
    # Census Gazetteer leaves out. The last three are also absent from us-states.
    allowed_missing={"county_fips": 49, "state_abbr": 3},
    columns=[
        Column("county_fips", "Five-digit FIPS code: the state's two digits, then the county's three.", r"\d{5}"),
        Column(
            "state_abbr",
            "Two-letter postal abbreviation of the state, territory or freely associated state, such as FM for "
            "the Federated States of Micronesia.",
            r"[A-Z]{2}",
        ),
        Column(
            "time_zone",
            "IANA name of the county's time zone, such as America/Chicago. For a county in two zones, the zone of "
            "the first letter of nws_code.",
            IANA,
        ),
        Column("utc_offset", "Offset of time_zone from UTC in standard time, such as -06:00.", r"[+-]\d\d:00"),
        Column(
            "observes_dst",
            "true when time_zone observes daylight saving time, false when it keeps standard time all year.",
            r"true|false",
        ),
        Column(
            "second_time_zone",
            "IANA name of the county's other time zone when a time zone boundary divides it. Empty for a "
            "county in one zone.",
            IANA,
            optional=True,
        ),
        Column(
            "nws_code",
            "The source's TIME_ZONE value, such as C, or CM for a county in Central and Mountain time. 64001 "
            "holds F/G, because its records disagree. Empty for the 10 counties the source lacks.",
            rf"[{LETTERS}]{{1,2}}|[{LETTERS}]/[{LETTERS}]",
            optional=True,
        ),
    ],
    notes=[
        "The source's one-letter codes and the IANA names they get here: V America/Puerto_Rico (the page's "
        "Atlantic Standard), E America/New_York, C America/Chicago, M America/Denver, m America/Phoenix, "
        "P America/Los_Angeles, A America/Anchorage, H Pacific/Honolulu, h America/Adak, G Pacific/Guam, "
        "J Pacific/Palau, S Pacific/Pago_Pago, K Pacific/Majuro and F Pacific/Pohnpei. `utc_offset` and "
        "`observes_dst` are those of the IANA zone.",
        "The page says a lowercase m is Mountain time without daylight saving time and a lowercase h is "
        "Hawaii-Aleutian time with it. The 12 Arizona counties coded m get America/Phoenix, and Hawaii's "
        "counties, coded H, get Pacific/Honolulu.",
        "The page documents no K or F. In this file K appears only on areas of the Marshall Islands and F only "
        "on areas of Micronesia's Pohnpei and Kosrae states, so they get the zones of Majuro (+12:00) and "
        "Pohnpei (+11:00). G, which the page gives to Guam and the Marianas, also covers Micronesia's Chuuk "
        "and Yap states, which keep Guam's +10:00.",
        "J, which the page calls Japan Time, appears on Palau's eight areas and gets Pacific/Palau (+09:00). "
        "The source also gives J to Ailinglaplap (68010) in the Marshall Islands, whose nine other areas carry "
        "K. Its row keeps the source's J and Pacific/Palau, although IANA puts all of the Marshall Islands at "
        "+12:00.",
        "A two-letter code marks a county that a time zone boundary divides: `time_zone` is the first "
        "letter's zone and `second_time_zone` the second's. The page names nine such counties (Gulf, FL; "
        "Idaho, ID; McKenzie, Dunn and Sioux, ND; Cherry, NE; Malheur, OR; Stanley, SD; Culberson, TX) and "
        "does not say what decides the order of the letters. The file also gives Mm, Mountain time with "
        "daylight saving time and then without, to Apache, Coconino and Navajo counties in Arizona, and Ah, "
        "Alaska time and then Hawaii-Aleutian time with daylight saving time, to the Aleutians West Census "
        "Area in Alaska.",
        "The first letter is not always the zone of the county seat. Flagstaff in Coconino County, AZ and "
        "Holbrook in Navajo County, AZ (both Mm) keep standard time all year, Grangeville in Idaho County, ID "
        "(MP) is on Pacific time, Port St. Joe in Gulf County, FL (CE) is on Eastern time and Valentine in "
        "Cherry County, NE (MC) is on Central time. For a county with a `second_time_zone`, read both zones.",
        "Where a time zone boundary runs inside a county is not in this dataset. The source does not show it "
        "either: each record of a divided county carries the county's two-letter code, as both records of "
        "Gulf County, FL carry CE.",
        "Code 64001 covers islands in three states of Micronesia. Its four records in Pohnpei State "
        "carry F and its two in Chuuk and Yap carry G, the only code whose records disagree. The page says it "
        "gives the parts of one code separate records so that forecasters can warn each part, so the row "
        "treats 64001 as an area in two zones: the code on more records, F, comes first, and `nws_code` is "
        "F/G. With it, 14 rows have a `second_time_zone`. The build accepts records that disagree only on an "
        "island area outside [us-counties](../us-counties/) and fails on any other code, because the page marks "
        "a divided county of the states with a two-letter code.",
        "The source lacks Connecticut's nine planning regions (09110 to 09190) and Kalawao County, Hawaii "
        "(15005). A county the source lacks takes its state's zone when every source record of that state "
        "holds one code, E for Connecticut and H for Hawaii, and those 10 rows have an empty `nws_code`. The "
        "build fails when such a state holds more than one code.",
        "The source still lists Connecticut's eight former counties (09001 to 09015). The build leaves them "
        "out, because the planning regions take their place, as in [us-counties](../us-counties/).",
        "The 49 areas of American Samoa, Guam, the Northern Mariana Islands, the US Virgin Islands, the "
        "Federated States of Micronesia, the Marshall Islands and Palau are absent from "
        "[us-counties](../us-counties/), which follows the Census Gazetteer. FM, MH and PW are also absent "
        "from [us-states](../us-states/).",
        "The edition is the date in the file's name, the day the Weather Service's changes take effect. The "
        "page posts a file a few weeks ahead of that day: c_16ap26.zip was uploaded on 3 March 2026. The "
        "build checks each download against the MD5 sum and record count that the page lists beside it.",
        "Open the file with `county_fips` as text. A spreadsheet that reads it as a number turns 01001 into 1001.",
    ],
    build=build,
)
