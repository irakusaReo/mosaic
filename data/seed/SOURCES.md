# Seed data sources

## kenya_counties_2019.csv
- Columns: `county_code` (1–47, official order), `county_name`, `population_2019`.
- Source: KNBS 2019 Kenya Population and Housing Census, county totals, transcribed from the "Counties of Kenya" Wikipedia table (retrieved 9 Dec 2026), **with one correction**: Turkana is listed there as 1,504,976, but the census figure is **926,976** (confirmed via citypopulation.de and the KNBS-derived Turkana County page).
- Check: the column sums to **47,564,296**, Kenya's official 2019 census total [F-05]. `tests/test_seed.py` must assert this.
- Not included on purpose: areas and 2009 figures (the source table had at least one wrong row; compute areas from geoBoundaries polygons instead).

## Boundaries (downloaded by `make geo`, not committed in source form)
- geoBoundaries gbOpen KEN ADM1/ADM2, commit `9469f09`, CC BY 4.0. Attribution is required in the UI.
