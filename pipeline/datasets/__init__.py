"""One module per source. ALL lists the datasets in build order: a dataset comes
after the datasets it refers to."""

from . import (
    hud_crosswalk,
    us_consumer_prices,
    us_counties,
    us_demographics,
    us_county_to_metro,
    us_county_time_zones,
    us_exempt_organization_codes,
    us_exempt_organizations,
    us_federal_holidays,
    us_metro_areas,
    us_provider_taxonomy,
    us_rural_urban_codes,
    us_states,
    us_zip_areas,
)

ALL = [
    us_states.DATASET,
    us_exempt_organizations.DATASET,
    us_exempt_organization_codes.DATASET,
    us_counties.DATASET,
    us_rural_urban_codes.DATASET,
    us_county_time_zones.DATASET,
    us_metro_areas.DATASET,
    us_zip_areas.DATASET,
    hud_crosswalk.COUNTY,
    hud_crosswalk.METRO,
    us_county_to_metro.DATASET,
    us_consumer_prices.MONTHLY,
    us_consumer_prices.YEARLY,
    us_federal_holidays.DATASET,
    us_provider_taxonomy.DATASET,
    us_demographics.ZIP_AREAS,
    us_demographics.COUNTIES,
]
BY_NAME = {dataset.name: dataset for dataset in ALL}
