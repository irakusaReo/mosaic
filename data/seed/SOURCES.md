# Seed data sources

## kenya_counties_2019.csv
- Columns: `county_code` (1–47, official order), `county_name`, `population_2019`.
- Source: KNBS 2019 Kenya Population and Housing Census, county totals, transcribed from the "Counties of Kenya" Wikipedia table (retrieved 9 Dec 2026), **with one correction**: Turkana is listed there as 1,504,976, but the census figure is **926,976** (confirmed via citypopulation.de and the KNBS-derived Turkana County page).
- Check: the column sums to **47,564,296**, Kenya's official 2019 census total [F-05]. `tests/test_seed.py` must assert this.
- Not included on purpose: areas and 2009 figures (the source table had at least one wrong row; compute areas from geoBoundaries polygons instead).

## kenya_counties_2026.csv (ADR 0011 §3.1)
- Columns: `county_code`, `county_name` (same as the 2019 file), `pop_2025`, `pop_2030`, `pop_2026`.
- `pop_2025` and `pop_2030`: KNBS, 2019 KPHC "Summary Report on Kenya's Population Projections", table "Population Projections by County, 2020-2045" [F-21], transcribed 15 Dec 2026: https://www.knbs.or.ke/wp-content/uploads/2023/09/2019-Kenya-population-and-Housing-Census-Summary-Report-on-Kenyas-Population-Projections.pdf
- `pop_2026`: **ASSUMPTION**, KNBS publishes no 2026 county column. Computed by `mosaic.geo.projection.interpolate_2026`: the straight line `pop_2025 + (pop_2030 − pop_2025) / 5`, then largest-remainder rounding so the counties sum to KNBS's mid-2026 national projection, **54,227,015** [F-20]. KNBS's own national figure is exactly that straight line between its 2025 and 2030 totals.
- The KNBS county rows sum to 53,330,964 (2025) and 57,811,144 (2030), 14 and 17 below the table's national rows (rounding in the source). The rounding step absorbs the difference; no county moves by more than two people from its straight-line value.
- `tests/test_seed.py` checks the sum, the [2025, 2030] range and the interpolation.

## Boundaries (downloaded by `make geo`, not committed in source form)
- geoBoundaries gbOpen KEN ADM1/ADM2, commit `9469f09`, CC BY 4.0. Attribution is required in the UI.
