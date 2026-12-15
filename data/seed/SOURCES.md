# Seed data sources

## kenya_counties_2019.csv
- Columns: `county_code` (1–47, official order), `county_name`, `population_2019`.
- Source: KNBS 2019 Kenya Population and Housing Census, county totals, transcribed from the "Counties of Kenya" Wikipedia table (retrieved 9 Dec 2026), **with one correction**: Turkana is listed there as 1,504,976, but the census figure is **926,976** (confirmed via citypopulation.de and the KNBS-derived Turkana County page).
- Check: the column sums to **47,564,296**, Kenya's official 2019 census total [F-05]. `tests/test_seed.py` must assert this.
- Not included on purpose: areas and 2009 figures (the source table had at least one wrong row; compute areas from geoBoundaries polygons instead).

## kenya_counties_2026_knbs.csv [F-21]
- Columns: `county_code` (1–47, official order, same as the 2019 file), `county_name` (spelling of the 2019 file), `population_2026`.
- Source: KNBS, *2019 Kenya Population and Housing Census Analytical Report on Population Projections, Vol. XVI*, Appendix 5, "Base and Projected Age Distributions, 2026-2030", the "All Ages" 2026 Total for each county: https://www.knbs.or.ke/wp-content/uploads/2024/05/2019-Kenya-Population-and-Housing-Census-Analytical-Report-on-Population-Projections-Vol-XVI.pdf (read 15 Dec 2026).
- Extraction: the PDF was parsed to text (Firecrawl) and each county's "All Ages" row read; for every county, Male + Female equals the Total within ±1 (KNBS rounding). Three county headings are misspelt by the PDF text layer ("Isolo", "Menu", "Kitiui"); the tables appear in official county-code order, so rows were matched by order and these three names checked by hand.
- Check: the column sums to **54,226,998**; the KNBS national mid-2026 total is **54,227,015** [F-20]. The 17-person gap is KNBS's own rounding; the file is kept verbatim (not adjusted).

## Boundaries (downloaded by `make geo`, not committed in source form)
- geoBoundaries gbOpen KEN ADM1/ADM2, commit `9469f09`, CC BY 4.0. Attribution is required in the UI.
