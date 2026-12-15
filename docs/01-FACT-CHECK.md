# Mosaic: fact-check and validation report

**Checked:** 9 December 2026, using Firecrawl web search and page scrapes.
**Documents checked (newest first):**

1. `analysis_part_11 (Mosaic revised).jsx`: EXT-W3-09, the revised 9 Dec 2026 version with the AI and digital-twin roadmap. **This is the canonical version.**
2. `Mosaic - Decentralized Network Data Platform.docx`: the original "Namba Exchange" drill-down (blockchain marketplace).
3. `Mosaic: privacy-preserving data-insights exchange with on-chain audit.docx`: the short concept note (clean room and permissioned ledger).

**Verdict key:** ✅ Verified · 🟡 Partly right / needs rewording · ❌ Wrong or outdated · ⚪ Not verifiable (internal, illustrative or forward-looking)

---

## Summary

- **The JSX revision is largely sound.** Of the 25 claims checked, 15 are verified, 7 need a small correction or rewording, and 3 cannot be verified (internal model figures and one unsourced caveat). None of its core strategic claims is wrong.
- **The two .docx files should not be quoted in a pitch.** They contain at least 14 factual or technical errors. The worst are "Apple's DP3T" as a differential-privacy method, 30M M-PESA users, GCP/BigQuery as Safaricom's platform, an open 1,000-queries-per-minute DP API, USAID and DFID as buyers, and Vodafone (not Vodacom) as the group channel. The JSX already fixes most of these.
- **The JSX financial model is internally consistent.** Revenue minus opex ($1.85M a year midpoint after a $2.5M year-1 investment) gives a Base IRR of 15.1% and payback at about 52 months; the JSX says ~15% and ~54m. Bull gives about 25 months; the JSX says ~30m. Bear never pays back, as stated.
- **The demo build turned up a public-data error.** The Wikipedia "Counties of Kenya" table lists Turkana's 2019 population as 1,504,976. The census figure is **926,976**. With that corrected, the 47 counties sum exactly to Kenya's official **47,564,296**. The seed CSV in this pack uses the corrected figure.

---

## A. Revised JSX (canonical): claim-by-claim

| # | Claim in JSX | Verdict | Finding | Source |
|---|---|---|---|---|
| 1 | Safaricom has "~7,000 base-station sites" | 🟡 | Close. At FY26 year-end Safaricom Kenya had **24,479 base stations across technologies: 7,540 2G, 7,536 3G, 7,524 4G**, plus others. Say **"~7,500 sites"**. | Business Daily (FY26 figures) |
| 2 | "an average site covers ~83 km²" | 🟡 | The arithmetic holds for 7,000 sites (≈580,000 km² ÷ 7,000). With ~7,540 sites it is **≈77 km²**. Update together with #1. | Derived |
| 3 | 40.99M one-month-active M-PESA customers (FY26) | ✅ | Safaricom FY26 results booklet: 40.99Mn, +14.5% YoY. | safaricom.co.ke FY26 Earnings Booklet |
| 4 | Safaricom and KNBS mobile-data pilot "since 2019" | ✅ | Safaricom's own ITU slide says "Started in 2019 as a Pilot". **Add:** a formal KNBS–Safaricom strategic partnership was signed on **4 May 2026** at the Global Data Festival in Nairobi. This strengthens the pitch. | ITU WTIS-26 deck; data4sdgs.org |
| 5 | T4D presented "Mobile Big Data for Shared Value" at the ITU in September 2026, naming new insight products | ✅ | WTIS-26, 7–8 Sep 2026, presented by Benjamin Makai (Senior Manager, T4D). "New insight products" is listed under Business Value. | itu.int WTIS-26 presentations |
| 6 | The "Describe → Predict → Simulate → Act" path in Safaricom's T4D roadmap | ✅ | Same deck: "Now: integrated data · Next: predictive models · Then: digital twins", followed by "Describe → Predict → Simulate → Act". | ITU WTIS-26 deck |
| 7 | ~67% of SIM subscriptions | ❌ outdated | CA data: **66.8% (Dec 2025) → 68.9% (Mar 2026) → 69.8% (Jun 2026)**. Use **"~70%"**. | Business Daily, 21 Sep 2026 (CA statistics) |
| 8 | ~89% of active mobile-money subscriptions | ✅ | 89.1% (CA, March 2026), reported through a secondary source that cites CA. Confirm in the CA quarterly report before print. | paybillke.com (cites CA) |
| 9 | Airtel ~27–28% (~23M); the old "15M" figure is out of date | 🟡 | The direction is right. Airtel was at 27% in an earlier CA quarter; with Safaricom at 69.8%, Airtel is now below 27%. The 23M subscriber count was not re-verified. Say **"roughly a quarter of subscriptions"**. | The Star (CA); Business Daily |
| 10 | No Airtel "Smart Insights" product in Kenya; MTN has no consumer network in Kenya | 🟡 | No Kenyan Airtel insights product was found in this pass, and none was found by the JSX author either. Phrase it as "none found", not "none exists". The MTN point is consistent with the public record. | Search returned nothing |
| 11 | ODPC November 2026 Guidance Note on Privacy-Enhancing Technologies | ✅ with caveat | It exists: ODPC PDF uploaded Nov 2026, consultation opened 1 Aug 2026. It covers anonymisation, pseudonymisation, encryption, **differential privacy**, federated learning, ZKPs, controller obligations and DPIAs. **Not confirmed in this pass:** that it prescribes "threat modelling, a motivated-intruder test and a quantified residual-risk statement" as the JSX says. Quote those only after checking the relevant sections of the 56-page PDF. | odpc.go.ke PET guidance PDF; digitalpolicyalert.org |
| 12 | DPIA under s.31 of the DPA, submitted ≥60 days before processing | ✅ | Data Protection (General) Regulations 2021, Reg. 51–52: DPIA reports are submitted 60 days before processing. If the Data Commissioner sends no communication within 60 days, processing may begin and the DPIA is deemed approved. | kenyalaw.org (L.N. 263/2021) |
| 13 | **New and relevant, missing from the JSX:** ODPC Guidance Note on Artificial Intelligence | ➕ | Released **24 November 2026**. It applies directly to "Ask Mosaic" and the digital twin, so add it to the DPIA scope. | digitalpolicyalert.org |
| 14 | Google DP libraries, PipelineDP, OpenDP; "DP3T is a Bluetooth contact-tracing protocol, not a DP method" | ✅ | DP-3T is the EPFL/ETH-led proximity-tracing protocol (Troncoso et al., 2020). OpenDP's current release is v0.16. | github.com/DP-3T; docs.opendp.org |
| 15 | Post-processing DP outputs does not weaken the guarantee | ✅ | A standard theorem of differential privacy. | n/a |
| 16 | Safaricom publicly announced AWS in 2025; Vodacom is moving to Google Cloud BigQuery | ✅ | Safaricom/AWS press release of 4 Jun 2025 (partnership since 2022). Vodacom/Google Cloud announced Nov 2025: "migrate and unify its critical data platforms onto Google Cloud … including BigQuery". | safaricom.co.ke; PR Newswire |
| 17 | Vodacom has held 55% of Safaricom since 30 June 2026 | ✅ | Vodacom and Vodafone releases confirm completion and the 55% holding. | vodacom.com; vodafone.com |
| 18 | "the January 2025 data-sharing allegations and the Senate questions that followed" | 🟡 | The order is wrong. Senate ICT Committee questions came in **Nov 2024**. Safaricom's reply to the KHRC/MUHURI open letter is dated **7 Jan 2025**. Say **"the 2024–25 data-sharing allegations and Senate questions"**. | Eastleigh Voice (10 Nov 2024); business-humanrights.org |
| 19 | Meta's population maps come from satellite imagery and census data, not Facebook user data, and are free on HDX | ✅ | Meta/CIESIN: buildings detected in satellite imagery at 30 m, with census totals distributed over them. | ai.meta.com; HDX |
| 20 | Google COVID-19 Community Mobility Reports stopped updating in October 2022 | ✅ | "No longer being updated as of 2022-10-15." | google.com/covid19/mobility |
| 21 | Draft National Data Governance Policy marketplace, "draft published June 2026", ~1,000 datasets over five years, ~$3.07M | ✅ / 🟡 | The draft is dated **25 May 2026** and was publicised in June. The ≥1,000 datasets over five years and KSh 396M (~$3.07M) figures are confirmed. **Not verified:** "free public-interest tiers" and "includes traffic-flow data". | ict.go.ke draft; CIO Africa; ITWeb |
| 22 | de Montjoye's "Unique in the Crowd" is the canonical mobility re-identification study | ✅ | Sci. Reports 2013: four spatio-temporal points uniquely identify 95% of 1.5M people. | nature.com/articles/srep01376 |
| 23 | Privacy-budget example: 1,000 queries/min at ε=1 ≈ 1.44M ε per subscriber per day | ✅ | 1,000 × 1,440 min = 1.44M (basic composition). | Arithmetic |
| 24 | USAID closed 1 July 2025; DFID merged into FCDO in 2020; Telefónica Smart Steps and Orange Flux Vision exist | ⚪ | Consistent with the public record; not re-fetched in this pass. | n/a |
| 25 | "Synthetic data can capture commuters well but under-represent groups such as children" | ⚪ | Plausible but unsourced. Cite a study or soften it to "may under-represent". | n/a |
| 26 | Financial scenarios (Bear negative, Base ~15% / ~54m, Bull >100% / ~30m) | ✅ internally | Recomputed from the JSX's own revenue, opex and investment figures: Base IRR 15.1%, payback ~52 months; Bull payback ~25 months; Bear never pays back. Caveats: Bull assumes opex stays flat while licensees grow, and none of the cases includes V2/V3 costs (the JSX says so). | Recomputed |

### Edits to make to the JSX before presenting
1. "~7,000 sites" → **"~7,500 sites"**; "~83 km²" → **"~77 km²"**.
2. "~67% share" → **"~70% share (CA, June 2026)"**.
3. Add **"formalised as a strategic partnership on 4 May 2026"** after the 2019 pilot sentence.
4. Reword the "January 2025 … Senate questions that followed" sentence (claim 18).
5. Add the **ODPC AI Guidance Note (24 Nov 2026)** to the DPIA and the governance section.
6. Before quoting the specific PET-guidance requirements (motivated-intruder test and so on), confirm them in the PDF.
7. Airtel: "roughly a quarter of subscriptions"; drop or qualify the 23M figure.

---

## B. "Decentralized Network Data Platform" .docx (original): errors

| # | Claim | Verdict | Correction |
|---|---|---|---|
| 1 | "Mosaic ('number exchange' in Swahili)" | ❌ | *Namba* is Swahili for "number", from the old name Namba Exchange. "Mosaic" is not Swahili. |
| 2 | "30M-user M-PESA platform" | ❌ outdated | 40.99M one-month-active (FY26). |
| 3 | "Apple's DP3T … methodology adapted for telco data" | ❌ | DP-3T is a Bluetooth contact-tracing protocol from an EPFL/ETH-led academic consortium. It is neither Apple's nor a DP method. Use OpenDP, PipelineDP or Google DP. |
| 4 | "making it impossible to reverse-engineer any individual" | ❌ overclaim | DP *bounds* the risk; it does not eliminate it. |
| 5 | ε=1.0 gives "±3%" accuracy everywhere | ❌ | Error depends on cell size: Laplace noise has a fixed absolute scale (sensitivity/ε), so small rural cells have large relative error. |
| 6 | Hourly, 500 m resolution across all 47 counties | ❌ | Not feasible in rural areas at ~77 km² per site, and a high re-identification risk (see de Montjoye 2013). |
| 7 | "integrated into Safaricom's GCP BigQuery pipeline" | ❌ | Safaricom's announced cloud partner is AWS. BigQuery is Vodacom's Google Cloud move. |
| 8 | Apigee API at 1,000 queries/min per subscriber | ❌ | Incompatible with any finite DP budget (≈1.44M ε per day). Use publish-once releases. |
| 9 | ERC-1155 tokens, IPFS delivery, Chainlink oracle | ❌ design | Brings crypto-asset regulatory exposure, puts undeletable copies on IPFS (in tension with DPA retention and erasure), and leaks buyer identities. The JSX rightly drops all of it. |
| 10 | Google mobility "measures route planning and map usage" | ❌ | The reports measured visits by place category from Location History, and were discontinued in Oct 2022. |
| 11 | Meta Data for Good maps "from Facebook user data" | 🟡 | Meta's population-density maps use satellite imagery and census data. Only Meta's separate movement datasets used app data. |
| 12 | Airtel "15M subscribers"; Airtel "Smart Insights" | ❌ / ⚪ | Outdated (≈¼ of subscriptions); no Kenyan product found. |
| 13 | KeNHA "how many vehicles use the Isiolo–Moyale road" | ❌ | Cell data counts phones, not vehicles. It needs roadside-count calibration. |
| 14 | "15 additional years of … data … available" | ⚪ / risk | Unverified, and in tension with the DPA's retention limits. Confirm what history actually exists and may lawfully be kept. |
| 15 | Target buyers include USAID and DFID | ❌ | USAID closed (July 2025); DFID merged into FCDO (2020). |
| 16 | Vodafone Group licensing (€8M a year, €500K per market) and "Vodafone IP disputes" | ❌ framing | Vodacom now controls Safaricom (55%). Group rollout runs through Vodacom as a shared capability. The IP-dispute history is unsourced. |
| 17 | 85%+ gross margin; Base Y1 $4.2M; Bear IRR 28% | ❌ | Ignores sales, legal and trust costs, and conflicts with its own KPI of Month 9 ARR ≥ $1M. Replace with the JSX model. |
| 18 | "ODPC endorsement as a standard" / "ODPC formal clearance published" | 🟡 | ODPC's mechanism is DPIA consultation, and silence after 60 days allows processing. It does not "endorse" products. |
| 19 | WFP "three weeks before" and IFC "Kisumu contracted 8%" | ⚪ | Hypothetical illustrations. Label them as such. |

## C. "Privacy-preserving data-insights exchange with on-chain audit" .docx (concept note)

| # | Claim | Verdict | Note |
|---|---|---|---|
| 1 | "fresh breach claims" | 🟡 | In 2025 hackers claimed theft of 17M records from M-Tiba, a Safaricom-backed health wallet. Safaricom's 2026 sustainability report states no confirmed material breaches in FY26. Name the incident or drop the phrase. |
| 2 | "ODPC AI and data rules" | ✅ (now) | The ODPC AI Guidance Note (24 Nov 2026) and PET Guidance Note (Nov 2026) both exist. |
| 3 | Permissioned ledger for audit | 🟡 | Workable. The JSX's signed, append-only internal log achieves the same tamper-evidence without a blockchain, which is what this demo implements. |
| 4 | Clean-room "pre-approved queries" | 🟡 | Only safe if every query draws on a finite budget. The JSX's publish-once model is simpler and stronger. |
| 5 | 50–150 subscriptions at KSh 2–10M a year | ⚪ | Optimistic compared with the JSX base case (25 licensees by Y3). |
| 6 | "unified data platform in FY26" | ⚪ | Not verified in this pass. |
| 7 | Orange Flux Vision sells aggregated mobility analytics | ✅ | Consistent with the public record. |

---

## D. Facts the demo build relies on (see `docs/VERIFIED_FACTS.md`)

Only the facts in that registry may appear in UI copy, docs or "Ask Mosaic" answers. Everything else in the product is **synthetic and labelled as such**.

## E. Re-check for the rescale (15 Dec 2026)

| Claim | Verdict | Finding | Source |
|---|---|---|---|
| Kenya FY26: 39.92M one-month active customers, 40.99M M-PESA, 34.13M mobile data | ✅ | All three appear in the "b. Safaricom Kenya" KPI table. The table also has a "connectivity" one-month active row of 39.52M. Now F-18. | FY26 results booklet |
| HY27 (to 30 Sep 2026) Kenya-only figures exist | ✅ | The HY27 booklet's Kenya highlights and "b. Safaricom Kenya" table give 40.61M one-month active customers, 42.31M one-month active M-PESA customers and 35.43M mobile data customers. The press release of 5 Nov 2026 gives no customer counts. Now F-19. | HY27 results booklet |
| 44.47M one-month active M-PESA customers (secondary coverage) | 🟡 Group | The booklet's Group business review says 44.47M (from 39.82M). That is Group, not Kenya. Kenya is 42.31M. | HY27 results booklet; pib.africa |
| KNBS mid-2026 projection 54,227,015 | ✅ | Shown on the KNBS home page. Now F-20. | knbs.or.ke |
| Official KNBS county projections for 2026 | ✅ found (corrected 15 Dec 2026) | First checked against the Summary Report, which has no 2026 county column. Vol. XVI, Appendix 5 C does publish single-year county tables for 2026; the 47 "All Ages" totals sum to 54,226,998 (KNBS rounds each table). They are the seed now, and each is within 2 people of the straight line between 2025 and 2030. Now F-21. | KNBS Vol. XVI PDF |
| Newer CA SIM share than June 2026 | ⚪ none yet | The latest CA report is Q4 FY2025/26 (to 30 Jun 2026): 69.8%. No Q1 FY2026/27 report was found on 15 Dec 2026. F-03 now cites the CA PDFs directly. | ca.go.ke |

## Sources
- Safaricom FY26 Results Booklet: https://www.safaricom.co.ke/images/Downloads/FY26-Earnings-Booklet-2026-7th-May-2026.pdf
- Safaricom HY27 Results Booklet: https://www.safaricom.co.ke/images/Downloads/HY27-Earnings-Booklet.pdf
- Safaricom HY27 press release (5 Nov 2026): https://www.safaricom.co.ke/media-center-landing/press-releases/safaricom-group-net-income-surges-36-to-kes-58-2-billion-as-ethiopia-start-up-losses-falls-to-kes-434-4-million-in-hy27
- KNBS home page (mid-2026 projection): https://www.knbs.or.ke/
- KNBS Summary Report on Kenya's Population Projections (county table 2020–2045): https://www.knbs.or.ke/wp-content/uploads/2023/09/2019-Kenya-population-and-Housing-Census-Summary-Report-on-Kenyas-Population-Projections.pdf
- KNBS Analytical Report on Population Projections, Vol. XVI (Appendix 5, county tables for 2026): https://www.knbs.or.ke/wp-content/uploads/2024/05/2019-Kenya-Population-and-Housing-Census-Analytical-Report-on-Population-Projections-Vol-XVI.pdf
- CA Sector Statistics Q4 FY2025/26 (69.8%): https://www.ca.go.ke/sites/default/files/2026-09/Sector%20Statistics%20Report%20Q4%202025-2026_0.pdf
- CA Sector Statistics Q3 FY2025/26 (68.9%): https://ca.go.ke/sites/default/files/2026-06/Sector%20Statistics%20Report%20Quarter%203%20%20FY%202025-2026.pdf
- CA Sector Statistics Q2 FY2025/26 (66.8%): https://www.ca.go.ke/sites/default/files/2026-04/Sector%20Statistics%20Report%20Q2%202025-2026.pdf
- Safaricom T4D, "Mobile Big Data for Shared Value", ITU WTIS-26: https://www.itu.int/itu-d/meetings/wp-content/uploads/IPS/documents/38/14_WTIS-26_MobileBigDataSharedValue_BenjaminMakai.pdf
- KNBS–Safaricom partnership (4 May 2026): https://www.data4sdgs.org/blog/impact-story/kenya-signs-landmark-mobile-data-partnership-safaricom-2026-global-data-festival
- ODPC PET Guidance Note: https://www.odpc.go.ke/wp-content/uploads/2026/11/GUIDANCE-NOTE-ON-PRIVACY-ENHANCING-TECHNOLOGIES.pdf
- ODPC AI Guidance Note (24 Nov 2026): https://digitalpolicyalert.org/event/46288-office-of-the-data-protection-commissioner-released-guidance-note-on-artificial-intelligence
- Data Protection (General) Regulations 2021, Reg. 51–52: https://new.kenyalaw.org/akn/ke/act/ln/2021/263/eng@2022-12-31
- CA market shares (Business Daily, 21 Sep 2026): https://www.businessdailyafrica.com/bd/corporate/companies/safaricom-widens-mobile-market-lead-over-airtel-11144866
- Safaricom base stations, FY26 (Business Daily): https://www.businessdailyafrica.com/bd/corporate/companies/safaricom-moves-to-secure-fuel-for-base-stations-amid-crisis-5459110
- Mobile money share (cites CA): https://paybillke.com/kenya-mobile-money-statistics-2026
- Vodacom 55%: https://www.vodafone.com/news/newsroom/corporate-and-financial/vodafone-completes-safaricom-transaction
- Safaricom on AWS: https://www.safaricom.co.ke/media-center-landing/press-releases/safaricom-set-to-transform-kenyan-consumers-digital-experience-on-aws
- Vodacom and Google Cloud: https://www.prnewswire.com/news-releases/vodacom-announces-multi-year-strategic-collaboration-with-google-cloud-to-boost-africas-ai-advancement-302624944.html
- Senate questions (Nov 2024): https://eastleighvoice.co.ke/national/88668/safaricom-under-fire-as-senators-demand-answers-on-alleged-data-breaches
- Safaricom response to KHRC/MUHURI (7 Jan 2025): https://www.business-humanrights.org/en/latest-news/safaricom-plcs-response-to-khrcmuhuri-open-letter-on-alleged-breaches-of-customers-data-privacy/
- Draft National Data Governance Policy: https://ict.go.ke/sites/default/files/2026-05/Draft%20Final%20National%20Data%20Governance%20Policy%20May%2025%202026.pdf and https://cioafrica.co/kenya-plans-to-monetise-government-data-through-national-marketplace/
- Meta HRSL methodology: https://ai.meta.com/ai-for-good/datasets/high-resolution-population-density-maps/
- Google Community Mobility Reports: https://www.google.com/covid19/mobility/
- Unique in the Crowd: https://www.nature.com/articles/srep01376
- DP-3T: https://github.com/DP-3T/documents
- Safaricom 2026 sustainability report coverage (no material breaches): https://techweez.com/2026/10/29/safaricom-2026-sustainable-business-report/
- M-Tiba breach claim: https://www.linkedin.com/posts/techcabal_hackers-say-they-have-stolen-millions-of-activity-7388903265565945856-xb__
- Turkana 2019 census (926,976): https://www.citypopulation.de/en/kenya/sub/admin/23__turkana/
