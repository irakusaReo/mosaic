# VERIFIED_FACTS.md: the only real-world facts Mosaic may state

**Rule:** any real-world number, date, name or legal reference that appears in code comments, UI copy, docs, seed data or an "Ask Mosaic" answer must come from this file, with its ID (e.g. `[F-03]`). If a fact is not here, do not state it. Write `TODO(fact)` and ask the human.
Everything else in the demo is **synthetic** and must be labelled "Synthetic demo data".

Last verified: 9 Dec 2026 (Firecrawl); F-18 to F-21 and F-03 re-checked 15 Dec 2026 against primary sources (Safaricom booklets, KNBS, CA PDF). Source links are in `docs/01-FACT-CHECK.md` (section E for F-18 onwards).

| ID | Fact | Source |
|---|---|---|
| F-01 | Safaricom Kenya had 40.99M one-month-active M-PESA customers in FY26 (year to 31 Mar 2026), +14.5% YoY. | Safaricom FY26 results booklet |
| F-02 | Safaricom Kenya had 24,479 base stations at FY26 year-end: 7,540 2G, 7,536 3G, 7,524 4G (≈7,500 physical sites). | Business Daily, FY26 |
| F-03 | Safaricom's share of Kenyan mobile (SIM) subscriptions: 66.8% (Dec 2025), 68.9% (Mar 2026), 69.8% (Jun 2026). Total mobile (SIM) subscriptions at end-June 2026: 87,999,998. Latest quarter as of 15 Dec 2026 (no Q1 FY2026/27 sector report on ca.go.ke yet). | CA Sector Statistics Report Q4 FY2025/26 (1 Apr–30 Jun 2026), ca.go.ke; earlier quarters via Business Daily, 21 Sep 2026 |
| F-04 | M-PESA held 89.1% of active mobile-money subscriptions (CA, Mar 2026). | paybillke.com citing CA |
| F-05 | Kenya's 2019 census population was 47,564,296; county figures are in `data/seed/kenya_counties_2019.csv` (Turkana = 926,976). | KNBS 2019 census (Turkana checked against citypopulation.de) |
| F-06 | Safaricom and KNBS started a mobile-data pilot for official statistics in 2019 and signed a strategic partnership on 4 May 2026 (Global Data Festival, Nairobi). | Safaricom ITU deck; data4sdgs.org |
| F-07 | Safaricom T4D presented "Mobile Big Data for Shared Value" at ITU WTIS-26 (7–8 Sep 2026), with the roadmap "Describe → Predict → Simulate → Act" (Now: integrated data; Next: predictive models; Then: digital twins). | ITU WTIS-26 deck |
| F-08 | Kenya DPA s.31 requires a DPIA for high-risk processing. Data Protection (General) Regulations 2021, Reg. 51–52: DPIA reports are submitted 60 days before processing, and processing may begin if the Commissioner does not respond within 60 days. | kenyalaw.org L.N. 263/2021 |
| F-09 | ODPC published a Guidance Note on Privacy-Enhancing Technologies (Nov 2026), covering differential privacy among other PETs. | odpc.go.ke |
| F-10 | ODPC released a Guidance Note on Artificial Intelligence on 24 Nov 2026. | digitalpolicyalert.org |
| F-11 | Vodacom completed the purchase of an additional 20% of Safaricom on 30 Jun 2026, taking its holding to 55%. | Vodacom / Vodafone releases |
| F-12 | Post-processing a differentially private output cannot weaken its DP guarantee. | DP theory |
| F-13 | de Montjoye et al. (Sci. Reports, 2013): 4 spatio-temporal points uniquely identify 95% of individuals in a 1.5M-person mobility dataset. | nature.com/articles/srep01376 |
| F-14 | Google COVID-19 Community Mobility Reports stopped updating on 15 Oct 2022. | google.com/covid19/mobility |
| F-15 | Meta's High Resolution Population Density Maps are built from satellite imagery and census data (with CIESIN) at 30 m, and are free on HDX. | ai.meta.com |
| F-16 | Kenya's Draft Final National Data Governance Policy (25 May 2026) proposes a marketplace with ≥1,000 datasets over five years, costing ~KSh 396M (~$3.07M). | ict.go.ke; CIO Africa |
| F-17 | County and sub-county boundaries: geoBoundaries gbOpen KEN ADM1/ADM2 (CC BY 4.0), listed on HDX. | data.humdata.org |
| F-18 | Safaricom **Kenya** FY26 (year to 31 Mar 2026): one-month active customers 39.92M (+7.6% YoY); one-month active mobile data customers 34.13M (+11.2%). (M-PESA 40.99M is F-01.) | Safaricom FY26 results booklet, 7 May 2026, "Safaricom Kenya Performance" and "Business Review – Kenya" |
| F-19 | Safaricom **Kenya** HY27 (six months to 30 Sep 2026), Kenya KPI table: one-month active customers 40.61M* (+7.1% YoY; HY26 37.92M); under "Connectivity KPIs" one-month active customers 40.20M and one-month active mobile data customers 35.43M; one-month active M-PESA customers 42.31M (+11.6%; HY26 37.91M). The **Group** figures in the same booklet are 52.81M one-month active customers and **44.47M** one-month active M-PESA customers (Kenya + Ethiopia): 44.47M is not a Kenya figure. | Safaricom HY27 results booklet (safaricom.co.ke), results released 5 Nov 2026 |
| F-20 | KNBS projects Kenya's population at **54,227,015** in mid-2026 (26,884,804 male, 27,342,211 female). | knbs.or.ke home page; KNBS 2019 KPHC Analytical Report on Population Projections, Vol. XVI (Appendix 5, Kenya "All Ages" 2026) |
| F-21 | KNBS county population projections for 2026, for all 47 counties, are in `data/seed/kenya_counties_2026_knbs.csv` (Nairobi City 4,978,028; Turkana 1,102,157). The 47 county figures sum to 54,226,998, 17 below the national 54,227,015 [F-20] because KNBS rounds each table separately. | KNBS Vol. XVI, Appendix 5 ("Base and Projected Age Distributions, 2026-2030", "All Ages" 2026 Total per county) |

## Explicitly NOT facts (never state as true)
- Any Mosaic number shown in the demo (presence counts, OD flows, forecasts, twin outputs, M-PESA indices). These are **synthetic**.
- "Mosaic means 'number exchange' in Swahili." This is wrong.
- "DP makes re-identification impossible." DP bounds the risk; it does not remove it.
- Any claim that the demo uses real Safaricom, M-PESA or customer data. It uses none.
- "Safaricom Kenya has 44.47M M-PESA customers." 44.47M is the Group (Kenya + Ethiopia) HY27 figure [F-19].
- Scaled estimates in the demo ("estimated phone lines", "people (model estimate)") are synthetic outputs calibrated to F-19/F-21 totals, not Safaricom or KNBS figures for any area.
