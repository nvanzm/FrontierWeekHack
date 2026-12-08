# Dutch IT Hourly Contractor Rates and IT Salary Benchmarks — Source Inventory

Research date: 2026-12-04. All access/price/ToS statements below reflect what was observable on that date.

Throughout, figures are tagged with their provenance class:
- **[SURVEY]** = self-reported or employer-reported survey
- **[POSTING]** = derived from job advertisements
- **[PAID]** = actually invoiced/paid rates (placement or payroll administration data)
- **[ADMIN]** = government register / tax-administration data

---

## Q1: Free/official statistical sources — CBS, UWV, ROA, Eurostat

### Takeaway
CBS StatLine is the only free, open, API-accessible, genuinely authoritative Dutch wage source — but it stops at **one aggregate "08 ICT beroepen" occupational class** (median gross hourly wage €34.90 in 2025), with no per-role, per-seniority or per-region split, and it covers **employees only, not freelance rates**. UWV publishes free ICT labour-market material but **no wage figures at all**. ROA and Eurostat ICT-specific wage cuts were not verified in this pass.

### Cited Findings
- CBS states "All datasets in StatLine are available as open data," retrieved via the OData protocol through three services under `opendata.cbs.nl`: a Catalog service (`/ODataCatalog/`), a standard API (`/odataapi`) and a bulk Feed (`/odatafeed`) — [CBS, StatLine as open data](https://www.cbs.nl/en-gb/our-services/open-data/statline-as-open-data)
- The standard CBS API caps each request at **10,000 cells**; the Feed has no per-call cell limit. No registration requirement and no request-frequency limit is stated on that page — [CBS, StatLine as open data](https://www.cbs.nl/en-gb/our-services/open-data/statline-as-open-data)
- A newer OData v4 API exists at `datasets.cbs.nl/odata/v1`, versioned since January 2023 and based on OData 4.0; the migration from OData 3 changed the data model from row-oriented records to cell-oriented data — [CBS OData release notes](https://datasets.cbs.nl/odata/v1/releasenotes.html); [CBS OData4 migration guide](https://www.cbs.nl/-/media/statline/documenten/odata4-overstappen-odata3.pdf)
- CBS has announced a move to **SDMX**, stating that this choice means "saying goodbye to the OData channels in their current form," with a rollout planned for Q3 2025; the developer.overheid.nl API listing also says the portal is moving from OData to SDMX. **Whether the cutover has actually happened is not verified** — [CBS open data newsletter](https://www.cbs.nl/nl-nl/onze-diensten/open-data/nieuwsbrief-open-data/nieuwsbrief-vernieuwing-statline-open-data); [developer.overheid.nl CBS Cijfers](https://apis.developer.overheid.nl/apis/cbs-cijfers)
- **The most directly usable CBS table is 86355NED "Werknemers; uurloon en beroep"**: population = employees aged 15–75 excluding institutional population; measure = `Bruto uurloon 50e percentiel (mediaan)` in euros, defined as gross pay divided by paid hours, **excluding special payments and overtime pay**; occupations classified per BRC 2014, edition 2025 — [CBS 86355NED](https://www.cbs.nl/nl-nl/cijfers/detail/86355NED)
- Table 86355NED values for occupational group **"08 ICT beroepen"**: 2024 = 465 thousand employees, median gross hourly wage **€33.50**; 2025 = 479 thousand employees, median gross hourly wage **€34.90**. Status: final figures. Last updated **30-10-2026** (final 2025 figures added); next update July 2027. Series available from 2013 — [CBS 86355NED](https://www.cbs.nl/nl-nl/cijfers/detail/86355NED) **[ADMIN]**
- Granularity limits of 86355NED: breakdowns are Total, occupation skill level (Beroepsniveau 1–4, ISCO 2008, plus unknown), and 13 occupational groups (01 Pedagogische … 12 Transport en logistiek, plus 13 overig). **"08 ICT beroepen" is NOT split into sub-groups** such as software developers or database/network specialists. **No sector, age or region breakdown in this table** — [CBS 86355NED](https://www.cbs.nl/nl-nl/cijfers/detail/86355NED)
- Direct access points for that table: full table at `https://opendata.cbs.nl/#/CBS/nl/dataset/86355NED/table`, full CSV at `https://datasets.cbs.nl/CSV/CBS/nl/86355NED` — [CBS 86355NED](https://www.cbs.nl/nl-nl/cijfers/detail/86355NED)
- An older/predecessor version of the same table is **85517NED** — [CBS 85517NED](https://www.cbs.nl/nl-nl/cijfers/detail/85517NED)
- CBS defines ICT workers by **ISCO-2008 occupation codes**, not by industry; its ICT *vacancy* figures use **SBI-2008 codes 61, 62 and 63** — [search synthesis of CBS pages]; CBS is migrating from SBI 2008 to **SBI 2025**, so the classification a given table uses must be checked before comparing across years — [CBS ICT-gebruik bij kleine bedrijven 86364NED](https://www.cbs.nl/en-gb/figures/detail/86364NED?dl=E2794)
- An R client `cbsodataR` exists for pulling CBS OData straight into R — [CRAN cbsodataR vignette](https://search.r-project.org/CRAN/packages/cbsodataR/vignettes/cbsodata.html)
- CBS also publishes a longread "Digitalisering en kenniseconomie 2025", chapter 2 "ICT en economie" (2026 publication) — [CBS](https://www.cbs.nl/nl-nl/longread/rapportages/2026/digitalisering-en-kenniseconomie-2025/2-ict-en-economie)
- CBS has an explanatory longread on how its different wage statistics differ (lonen vs loonkosten vs cao-lonen), useful for defending which number you quote — [CBS, Lonen en loonkosten overzicht](https://www.cbs.nl/nl-nl/longread/rapportages/2021/lonen-en-loonkosten-een-overzicht-van-de-verschillende-cbs-cijfers?onepage=true)
- **UWV publishes NO wage/salary figures** on its ICT sector page: it covers employment, vacancies and WW (unemployment benefit) recipients only. Vintage on that page: employment 589,000 persons; vacancies Q2 2026; WW recipients July 2026. No open data or API access route is mentioned — [UWV ICT arbeidsmarktinformatie](https://www.uwv.nl/nl/arbeidsmarktinformatie/sector/ict)
- UWV publishes a free PDF "ICT-beroepen in beeld" — [UWV PDF](https://www.uwv.nl/assets-kai/files/7bb39f40-eed5-4c0f-a869-c417416f0bf4/ICT-beroepen-in-beeld.pdf). Its contents were **not verified** in this pass.

### Inferences
- CBS 86355NED's €34.90 median gross hourly wage for ICT occupations (2025) is a defensible **floor anchor** for permanent-employee pay. Annualising it is an inference, not a CBS figure: at roughly 1,750–1,800 paid hours/year it implies on the order of **€61k–63k gross annual excluding holiday allowance and other special payments** — which is explicitly excluded from the CBS measure, so a full-package annual figure would be meaningfully higher. Label any such derivation as your own calculation.
- Because 86355NED is a **median across all 479k ICT workers** (helpdesk through architect), it cannot discriminate between the 16 target roles. It is best used as a cross-check that a role-level source is not systematically inflated, not as a per-role source.
- CBS's SDMX migration is a real production risk: do not hard-code OData v3 `opendata.cbs.nl/odataapi` paths without a fallback.

### Gaps
- **ROA (Researchcentrum voor Onderwijs en Arbeidsmarkt)**: not researched in this pass. Their "Arbeidsmarkt naar opleiding en beroep" (AOB) forecasts are known to exist but I did not verify whether they publish wage levels per ICT occupation, their access terms, or vintage. **Not verified.**
- **Eurostat**: not researched in this pass. Eurostat's Structure of Earnings Survey (SES) is 4-yearly and NACE J62-level at best; whether a usable NL × ICT-occupation cut exists, and its vintage, is **not verified**.
- Whether CBS publishes any table with ICT occupations split by **sub-group (ISCO 25xx)** crossed with wage — I found none; CBS *maatwerk* (custom tables) appears to be the route, e.g. an older maatwerk "Werkzame ICT-ers naar achtergrondkenmerken 1998-2010" ([CBS maatwerk](https://www.cbs.nl/nl-nl/maatwerk/2011/44/werkzame-ict-ers-naar-achtergrondkenmerken-1998-2010)). Cost and turnaround of a CBS maatwerk request: **not verified**.
- CBS open data **licence text** (likely CC BY 4.0) was not displayed on the pages fetched. **Not verified** — check `opendata.cbs.nl` footer before citing a licence.

---

## Q2: Dutch rate benchmark reports — Berenschot, HeadFirst/Striive, Intelligence Group, ZiPconomy, Brainnet

### Takeaway
The **HeadFirst Group × Intelligence Group "Talent Monitor"** is the single most relevant Dutch source for *freelance/inhuur hourly rates* and is partly **[PAID]** (real HeadFirst hiring data) — but the full report is **gated behind a lead-capture form**, and all per-role rate tables sit inside the gated PDF. The free blog/press layer gives only headline averages. I found **no evidence of a current Berenschot "ICT-tarievenonderzoek"**; Berenschot's ICT work is a *salary* survey (with AG Connect), not a tariff study.

### Cited Findings
- **Talent Monitor headline rate:** in 2025 the average hourly rate of ICT professionals passed **€100/hour for the first time, +4.7% vs 2024** — reported from the HeadFirst Group/Intelligence Group Talent Monitor **[PAID + SURVEY hybrid]** — [Striive, Talent Monitor ICT](https://striive.com/en/the-ict-labour-market-in-figures); [Emerce Industry Wire](https://www.emerce.nl/wire/ictzzper-profiteert-explosieve-vraag-aiskills)
- Talent Monitor press material carries a heading that the **highest rates are for IT-architect and management roles**, but the publicly visible text gives **no euro figure for architects** — [Striive](https://striive.com/en/the-ict-labour-market-in-figures)
- A Talent Monitor summary on central-government IT states **software developers are the most sought-after group, with an average rate of around €102/hour** — this applies to the central-government (Rijk) segment, not the whole market — [HeadFirst, Central government IT](https://www.headfirst.nl/en/blog/central-government-it/) **[PAID]**
- **Talent Monitor methodology:** it combines **Intelligence Group's recruitment/labour-market data with HeadFirst Group's hiring data**, both stored structured per the **ISCO** occupational standard. Published **quarterly** — [Striive blog, Talent Monitor ICT labor market in figures](https://striive.com/en/blog/talent-monitor-ict-labor-market-in-figures)
- **Access:** the ICT Talent Monitor is **gated** — the page states you must submit your details and then "receive immediate access"; the report is **in Dutch**; file naming indicates "ICT_2025-2026" and an "E2 2026" (second edition of 2026) label. **No sample size is stated publicly** — [Striive, Talent Monitor ICT](https://striive.com/en/the-ict-labour-market-in-figures)
- **2026 rate forecast (free, blog layer):** expected rate increase for external professionals in 2026 is **about 1.0%**, described as "exceptionally low in historical perspective"; scenario band is **+4.4%** (rising vacancy rate + high inflation) to **about −1.0%** (decreasing scarcity + low inflation). Model is a **statistical prediction model by Intelligence Group** driven mainly by **inflation and the vacancy rate**, with DNB inputs (inflation 3.0% in 2025 → 2.4% in 2026; GDP growth ~1.3%; unemployment rising to 4.1%; vacancy rate fell 44.5 → 43.3 in 2025). Published **4 Feb 2026**, updated 18 Feb 2026. **No euro figures and no per-role breakdown in the free article** — [HeadFirst, Rates 2026: stable market for self-employed](https://www.headfirst.nl/en/blog/rates-2026-stable-market-self-employed/)
- Earlier Talent Monitor forecast: rates of highly educated zzp'ers expected to grow **1%–1.5% in 2025**, below ~3% expected inflation; that estimate combined rates from **multiple sources and platforms including HeadFirst Group, Sentior and Planet Interim** — [Consultancy.nl](https://www.consultancy.nl/nieuws/amp/58943/tarieven-van-hoogopgeleiden-zzpers-nemen-in-2025-met-circa-15-toe)
- Contract-mix data point from the same stable: **68% of ICT professionals have a permanent contract**, number of zzp'ers falling — [Intelligence Group](https://intelligence-group.nl/resources/aandeel-vaste-contracten-onder-icters-stijgt-naar-68-procent/); [Dutch IT Channel, 12 May 2026](https://www.dutchitchannel.nl/news/733513/68-icters-heeft-vast-contract-aantal-zzpers-daalt)
- Further Talent Monitor-derived 2026 items: AI skills demand growing strongly (24 March 2026) — [Dutch IT Channel](https://www.dutchitchannel.nl/news/727839/vraag-naar-ai-vaardigheden-in-ict-sector-groeit-sterk); flexible Dutch labour market stabilising after growth spurt (5 Sept 2026) — [Dutch IT Channel](https://www.dutchitchannel.nl/news/759218/flexibele-nederlandse-arbeidsmarkt-stabiliseert-na-groeispurt)
- **Berenschot:** I found **no ICT tariff study**. What Berenschot has in this space is the long-running **AG Connect salary survey** (an IT *salary* survey, not rates): 2019 edition was the 20th, with **1,756 completed questionnaires**; **2022 edition had ~400 respondents**, of whom 45% were on payroll at an IT company and 39% at a non-IT company. Those editions are **free PDFs on berenschot.nl** — [Berenschot Salary Survey 2022 PDF](https://www.berenschot.nl/media/g0yafaxg/resultaten_salary_survey_2022.pdf); [Berenschot Salary Survey 2019 PDF](https://www.berenschot.nl/media/iz0kjlhy/ag_rapportage_salarysurvey2019.pdf); also [2018](https://www.berenschot.nl/media/levimn5y/ag_rapportage_salarysurvey2018.pdf), [2020](https://www.berenschot.nl/media/lppbn3dy/ag_rapportage_salarysurvey2020-1.pdf), [2021](https://www.berenschot.nl/media/heypj5l0/ag_rapportage_salarysurvey2021.pdf) **[SURVEY]**
- Berenschot also runs an **ICT benchmark for the Rijksoverheid** with a reference date of **1 July 2023**, and a commercial "Benchmark Arbeidsvoorwaarden" publication line — [Berenschot benchmark publications PDF](https://www.berenschot.nl/media/qmojwhdr/benchmark-arbeidsvoorwaarden_overzicht-publicaties.pdf)
- Berenschot's *current* (2026) salary work with Emerce covers **online professionals and digital agencies**, not IT engineering roles: most common raise again 5%, average slightly higher than last year at **7.4%** — [Emerce salarisonderzoek online professionals 2026](https://www.emerce.nl/knowledgebase/salarisonderzoek-online-professionals-2026); [Emerce digital agencies 2026](https://www.emerce.nl/knowledgebase/emerce-salaris-werktevredenheidsonderzoek-digital-agencies-2026)
- **ZiPconomy** publishes free PDFs, but the ones found are dated: "ZiPconomy rapport 2023" — [PDF](https://www.zipconomy.nl/wp-content/uploads/2023/10/ZiPconomy_rapport_2023_digitaal.pdf); "De zzp'er bestaat wél — feiten over zelfstandigen zonder personeel" (2021, free from headfirst.group) — [PDF](https://www.zipconomy.nl/wp-content/uploads/2021/11/De-zzper-bestaat-wel_feiten-over-zelfstandigen-zonder-personeel.pdf); "Internationaal perspectief op zzp-wetgeving" (2024) — [PDF](https://www.zipconomy.nl/wp-content/uploads/2024/09/Internationaal-perspectief-op-zzp-wetgeving.pdf). ZiPconomy's January 2026 trend piece on levelling-off rate growth draws on the HeadFirst/Intelligence Group Talent Monitor rather than original data.
- Cross-sector zzp rate context **[SURVEY]**: a KNAB page updated 12 June 2026 reports the **average zzp hourly rate rising to €83**, with legal highest at €146 and hospitality lowest at €49 — [KNAB](https://bieb.knab.nl/knab/bieb/ondernemen/onderzoek/zzpers-in-2026-hogere-tarieven-meer-winst-maar-ook-meer-zorgen)
- Freelance professionals in the **financial sector** averaged **€102.07/hour at end-2025** (Talent Monitor-derived, not ICT) — [Accountancy Vanmorgen, 10 March 2026](https://www.accountancyvanmorgen.nl/2026/03/10/zzpers-in-financiele-sector-steeds-duurder-uurtarief-boven-100-euro/)
- General Dutch consultancy hourly rates (not IT-specific, source Simplicate, date not shown): average **€112**; firms <10 fte **€123**; firms 21–120 fte **€126** — [Consultancy.nl](https://www.consultancy.nl/nieuws/71814/koplopers-in-de-consultancybranche-realiseren-een-34-hoger-uurtarief)
- SEO Economisch Onderzoek has a report "Karakteristieken en tarieven zzp'ers"; free/paid status **not verified**.

### Inferences
- The Talent Monitor is the only Dutch source I found that is partly **[PAID]** (actual HeadFirst placements) *and* ISCO-coded, which makes it the strongest candidate for defensible per-role hourly rates — but the per-role tables are behind the form, so a production system would need either a manual download (one email address, one-off) or a commercial data agreement with HeadFirst/Intelligence Group.
- "Average ICT rate just over €100/hour in 2025" plus "architect/management highest" plus "software developers ~€102/hour in Rijk" is enough to bracket the market: it implies seniority-weighted role rates plausibly spanning roughly €75–140/hour, with architects at the top. **This bracketing is my inference, not a sourced figure.**
- The **+1% 2026 forecast** matters for the consuming system: 2025 rate data does **not** need large uplift to be current for 2026. That is a defensible, citable escalation assumption.
- Berenschot should be dropped from the "rate" shortlist and kept only as a *salary* source — and even then the latest free ICT edition I could confirm is 2022.

### Gaps
- **Brainnet / Staffing MS market reports**: not researched in this pass. **Not verified.**
- Talent Monitor **sample size** — never stated publicly on any page fetched. **Not verified.**
- Whether the gated Talent Monitor PDF actually contains a **per-role euro rate table** (as opposed to per job-family indices) — the public pages reference role rankings but never show a table. **Not verified without downloading.**
- Berenschot / HeadFirst **commercial licence prices** for the underlying rate data: **not verified**, no public price list found.
- Whether a **2026 AG Connect × Berenschot IT salary survey** exists — not found in the index; it may be unpublished or not indexed. **Not verified.**

---

## Q3: Salary guides — Hays, Michael Page, Robert Walters, Robert Half, and others

### Takeaway
Recruiter salary guides are the **best free per-role, per-seniority Dutch source available today**, and at least two give usable numbers without a paywall: **Robert Half's web salary guide pages show percentile tables inline (no form needed)**, and **The Search Company's IT & Sales Salarisgids 2026** has been reproduced with full junior/medior/senior/lead bands in trade press. Hays, Michael Page and Robert Walters are **form-gated**. All are **[SURVEY]** plus recruiter placement judgement; none publishes a sample size.

### Cited Findings
- **Robert Half (NL) — not gated, numbers visible on the web page.** Current edition on the site is the **2027 Netherlands Salary Guide**. Example inline table (IT > Business Analysis), 25th / 50th / 75th percentile:
  - IT Business Analyst: **58,250 / 71,250 / 87,500**
  - Functional Analyst: **52,500 / 62,250 / 75,500**
  - Application Consultant: **51,500 / 60,500 / 71,750**
  The page does not label currency or annual/monthly; annual EUR is the obvious reading but **is not stated on the page** — [Robert Half NL salary guide, IT](https://www.roberthalf.com/nl/en/insights/salary-guide/it)
- Robert Half projected **2027 salary growth**: IT Manager 4.0%, Application Manager 3.4%, Network Engineer 3.1%, Product Manager 2.9%, against a **2.3% IT average** — [Robert Half NL](https://www.roberthalf.com/nl/en/insights/salary-guide/it)
- **Robert Half methodology (as stated):** a "rigorous, multistep process designed to reflect projected market trends for 2027"; factors current and projected demand, talent supply, market conditions, plus local insights from Robert Half consultants; non-salary data from online surveys by an independent research firm; respondents are hiring managers and workers at firms of 20–249 and 250+ employees across NL, private, listed and public sector. **No total sample size or placement count is given** — [Robert Half NL](https://www.roberthalf.com/nl/en/insights/salary-guide/it) **[SURVEY]**
- Robert Half also offers a **salary calculator** and an IT-trends report; 33% of Dutch companies plan to expand IT teams in the coming year; 69% of IT hiring managers say they offer higher salaries when qualified talent is scarce — [Robert Half IT trends](https://www.roberthalf.com/nl/en/insights/research/it-trends); [calculator](https://www.roberthalf.com/nl/en/insights/salary-guide/calculator)
- **The Search Company, "IT & Sales Salarisgids Nederland 2026"** — gross annual EUR, excluding bonus and secondary benefits, as reproduced by Dutch IT Channel on **11 March 2026** **[PAID-ish: placement data]**:

  | Role | Junior | Medior | Senior | Lead/Manager |
  |---|---|---|---|---|
  | Software Developer (Java/Python) | 42,000–52,000 | 52,000–68,000 | 68,000–85,000 | 85,000–110,000 |
  | DevOps / Cloud Engineer | 45,000–55,000 | 55,000–72,000 | 72,000–90,000 | 90,000–115,000 |
  | Data Engineer / Data Scientist | 44,000–54,000 | 54,000–70,000 | 70,000–88,000 | 88,000–115,000 |
  | Cybersecurity Specialist | 45,000–56,000 | 56,000–73,000 | 73,000–92,000 | 92,000–120,000 |

  Methodology as stated: based on **placement data from 2025–2026** plus conversations with candidates and employers across the Netherlands. **Sample size not stated. Whether the guide itself is free to download is not stated in the article.** The same article reports IT salaries rose **6–8% on average in 2025** and that **Eindhoven remains the leading region** — [Dutch IT Channel, Salarisgids 2026](https://www.dutchitchannel.nl/blog/726995/salarisgids-2026-tech-lonen-stijgen-door-eindhoven-blijft-koploper); guide page — [Source Group International 2026 Netherlands Technology Salary Guide](https://www.sourcegroupinternational.com/source-reports/2026-netherlands-technology-salary-guide/) *(note: SGI's 2026 NL Technology Salary Guide is a separate, similarly-positioned product covering data, AI, cloud and cyber security)*
- **Hays Netherlands IT Salary Guide — gated and undated.** The landing page shows **no salary figures, no role list, no edition year and no methodology**; it offers a "Download your copy" form asking for company sector, nearest Hays office and recruitment status — [Hays NL IT Salary Guide](https://www.hays.nl/en/web/hays-netherlands/salary-guide/it-salary-guide)
- **Michael Page** publishes a "Netherlands Salary Guide 2026"; a copy is mirrored publicly as a PDF on IE Business School's careers site. **The PDF is image-based (rendered 1240×1754 JPEG pages), so its salary tables could not be text-extracted** in this pass — [Michael Page NL Salary Guide 2026 PDF (IE mirror)](https://static.ie.edu/CMC/Career%20Education/Career%20Website/MARKET%20OVERVIEW/Salary%20guides%202026/Netherlands%20Salary%20Guide%202026%20-%20Michael%20Page.pdf)
- **Robert Walters Netherlands Salary Survey**: the salary-survey landing page returned **HTTP 403** to automated fetching, so gating, edition and methodology could not be confirmed directly — [Robert Walters NL salary survey](https://www.robertwalters.nl/en/our-services/salary-survey.html). Via search, the **2026** survey reports that permanent salaries are expected to remain largely stable with increases mainly limited to inflation adjustments, while scarce specialist profiles can expect more noticeable growth.
- **FNV / CNV / De Unie / Computable joint ICT salary survey**, dated **March 2026**, reporting on salary development in ICT at end-2025, based on **approximately 450 ICT workers**; roughly two-thirds of respondents are FNV members and about a quarter are not union members. The PDF is **free and ungated** but is image/compressed such that automated text extraction failed here; visible structure includes hourly wage by gender and age category — [FNV, Salarisontwikkeling in de ict eind 2025 (PDF)](https://www.fnv.nl/getmedia/161f3899-26cc-4a68-a005-774bdd16bb0d/Salarisontwikkeling-in-de-ict-eind-2025.pdf) **[SURVEY]**
- A Computable article listing salaries for **25 IT profiles** exists but uses **Robert Half 2021 data** — too old to use — [Computable](https://www.computable.nl/?p=287018)
- **Nationale Beroepengids** publishes salary scales per occupation — [Nationale Beroepengids salarisschalen](https://www.nationaleberoepengids.nl/beroep/salarisschalen). Methodology, vintage and licence **not verified**.
- **Loonwijzer is now WageIndicator.** A May 2026 item confirms Loonwijzer has been folded into WageIndicator.org, which hosts the Dutch salary check, minimum wages and a gross/net check — [Salaris van Morgen, 4 May 2026](https://www.salarisvanmorgen.nl/2026/05/04/loonwijzer-is-nu-wageindicator-doe-de-salarischeck/); [WageIndicator NL salarischeck](https://wageindicator.org/nl-nl/werk-in-nederland/salaris/check/)
- WageIndicator's salary check is built on **wages voluntarily submitted by visitors through surveys** and is **updated twice a year** — [WageIndicator, Salary Checks](https://wageindicator.org/salary/Salarycheckers) **[SURVEY]**
- WageIndicator microdata is **not an open API**: a 2018 codebook describes the 2016 Salary Check dataset being delivered to the **IZA data archive** (i.e. file-based access through an archive), and the continuous web-survey record states survey microdata is **confidential with direct access limited to research purposes** — [WageIndicator codebook](https://wageindicator.org/ai/what-we-do/publications/2018/codebook-salary-check/); [B2FIND WageIndicator continuous web-survey record](https://b2find.eudat.eu/dataset/f7920cd3-c243-5b9a-9795-9e4c50cfe4c8)
- **OfferZen** published a "State of the Netherlands Software Developer Nation" report with Dutch developer salary data — [OfferZen NL report](https://www.offerzen.com/reports/software-developer-netherlands); the downloadable PDF found is the **2022** edition — [2022 PDF](https://www.offerzen.com/marketing/tools/2022_OfferZen_State_of_the_Netherlands_Software_Developer_Nation_Report.pdf). Currency of any newer edition **not verified**.
- Berenschot/Binnenlands Bestuur finding worth noting for public-sector comparisons: an IT'er at government earns more than at an IT company — [Binnenlands Bestuur](https://www.binnenlandsbestuur.nl/digitaal/arbeidsmarkt/it-er-bij-overheid-verdient-meer-dan-bij-it-bedrijf). Vintage **not verified**.

### Inferences
- **Robert Half NL is the single best free, citable, ungated, role-and-percentile source** found: inline tables, 25/50/75 percentiles, named edition year (2027), stated (if thin) methodology. Its weakness is coverage — the visible table covers analysis roles; other IT families have their own pages under the same path pattern.
- The Search Company 2026 guide is the best free source for a **seniority grid** across the engineering roles, and it maps cleanly onto several of the 16 target roles (Java/Python Developer, DevOps/Cloud Engineer, Data Engineer, Data Scientist, Security Engineer).
- Cross-source consistency is good: Robert Half's IT Business Analyst median €71,250 sits inside The Search Company's medior/senior Software Developer band; the two independent recruiter datasets corroborate each other within ~10%.

### Gaps
- **Yacht** salary guide: not researched. **Not verified.**
- **Honeypot / Magnet.me** tech salary reports: not researched; Honeypot's status in 2026 is **not verified**.
- **Intermediair** salary checker: not researched. **Not verified.**
- Michael Page NL 2026 and Robert Walters NL 2026 **actual role-level numbers**: blocked by image-only PDF and HTTP 403 respectively. **Not verified.**
- Whether any recruiter guide publishes **freelance/interim day or hourly rates** alongside permanent salaries — none of the pages fetched showed contractor rates. **Not verified.**
- Sample sizes: **no Dutch recruiter salary guide examined states one.** This is a real defensibility weakness to flag to the finance team.

---

## Q4: Crowd-sourced / platform data — Glassdoor, Levels.fyi, Payscale, Indeed, LinkedIn, Stack Overflow, Blind

### Takeaway
Of the platforms, only **Stack Overflow's Developer Survey is cleanly licensed for reuse (ODbL 1.0, free bulk CSV)** — but it has no published Netherlands sub-sample and its role taxonomy does not match the 16 roles. **Glassdoor, Levels.fyi and Indeed all explicitly block Anthropic/AI crawlers at robots.txt level**, and Levels.fyi's policy text additionally states salary/level/benchmark pages may not be used for AI/ML training. Payscale has **no free public API**.

### Cited Findings — robots.txt and ToS
- **Glassdoor robots.txt**: named AI/LLM crawlers (**GPTBot, ClaudeBot, anthropic-ai, Google-Extended and others**) are **disallowed from `/` entirely**, with only `/blog/`, `/Award/`, `/About/` and `/employers/` allowed — so **`/Salaries/` is blocked for those agents**. CCBot, Bytespider and FacebookBot are fully blocked. For the generic `*` agent there is **no blanket disallow** of `/Salaries/` or `/Salary/`; instead specific patterns are blocked: `/Salaries/search-salary-SRCH_KO0,6.htm`, `/Salary/Glassdoor-Salaries-E100431.htm`, `/Salary/*_DEPT*`, `/Salaries/*_IP*.htm*` (with `_IP2`–`_IP5` explicitly re-allowed), plus query patterns `*sort=*`, `*experienceLevel=*`, `*locationId=*`, `*filter.location=*`. `ia_archiver`, `Baiduspider`, `OmniExplorer_Bot` are disallowed from `/` — [glassdoor.com/robots.txt](https://www.glassdoor.com/robots.txt)
- **Levels.fyi robots.txt**: default `*` is **Allow `/`** with only four disallows (`/salaries/add?*values=`, `/surveys/*?*values=`, `/surveys/new$`, `/download?*openLink=`) and a **Content-Signal line: `search=yes, ai-input=yes, ai-train=no`**. **GPTBot, ClaudeBot, CCBot, Applebot-Extended, anthropic-ai and Claude-Web are Disallow `/`**, with narrow allows for `/about/`, `/blog/`, `/offerings/`, `/api-access/`, `/2025/`, `/llms.txt`, `/llms-full.txt`. Data brokers and scraper agents (**Diffbot, Omgilibot, ImagesiftBot, FirecrawlAgent, Scrapy, SemrushBot**) are Disallow `/`. **The site's policy text states salary, level and benchmark pages may not be used for AI/ML training.** No crawl-delay. Note Levels.fyi advertises an `/api-access/` path, i.e. a commercial data offering — [levels.fyi/robots.txt](https://www.levels.fyi/robots.txt)
- **Indeed NL robots.txt**: the training-bot group (**GPTBot, CCBot, ClaudeBot** and others) disallows **`/career/`** and `/career-advice/` and localised equivalents, and disallows **`/cmp/`** entirely. Because robots.txt matches by path prefix, **`/career/*/salaries` is covered by the `/career/` disallow for those bots**. No rule names salaries explicitly. A separate group (GoogleOther, Webzio, omgili, Scrapy, MyCentralAIScraperBot) gets a full-site block. **Claude-User and Claude-SearchBot sit in the retrieval group, which allows the whole site apart from a shorter disallow list** — [nl.indeed.com/robots.txt](https://nl.indeed.com/robots.txt)
- **Indeed NL salary pages exist and are current** (data through **November 2026**): IT Manager average **€5,941/month** in the Netherlands; IT Medewerker typically **€2,498–€4,969/month** — [Indeed NL IT Manager salaries](https://nl.indeed.com/salaries/it-manager-Salaries) **[SURVEY + POSTING hybrid; Indeed's methodology mixes user-reported salaries and job ads]**
- **Payscale**: sources conflict on whether a public API exists. An apis.io profile states PayScale **publishes no public developer API, developer portal or SDKs**; Payscale's own site has a **data API page with volume-based pricing and a demo request** (i.e. **no public price list, sales-gated**), plus a separate developer docs site covering a Jobalyzer API — [apis.io/providers/payscale](https://apis.io/providers/payscale/); [Payscale Data API](https://www.payscale.com/products/data/data-api); [developers.payscale.com](https://developers.payscale.com/index.html)
- Payscale's **data addendum** states Payscale may use Payscale Data "for any purpose in its sole discretion," may build an aggregated dataset from customer-entered compensation ranges and job titles, and that **use outside the Subscription Term is not permitted** — i.e. you cannot retain figures after a subscription lapses — [Payscale data addendum](https://www.payscale.com/about/data-addendum); [Payscale terms of use](https://payscale.com/about/terms-of-use)
- **Stack Overflow Developer Survey**: the survey site publishes **Results, Data (CSV) and Archive** pages by year, and the data is licensed **ODbL 1.0** — i.e. free bulk download, share-alike with attribution. The 2025 cycle used **49,009 responses from 177 countries** — [survey.stackoverflow.co](https://survey.stackoverflow.co/); [2025 methodology](https://survey.stackoverflow.co/2025/methodology/); [2025 work section](https://survey.stackoverflow.co/2025/work) **[SURVEY, self-reported]**
- **No Netherlands respondent count is published** in the Stack Overflow 2025 results; a Netherlands cut requires downloading the CSV and filtering on the country field. A 2024-cycle Stack Overflow blog note said front-end developers in the Netherlands showed a **+15% shift in 2024 salary data**, the largest positive change for that role there — [Stack Overflow blog](https://stackoverflow.blog/2025/05/29/not-just-a-vibe-the-stack-overflow-developer-survey-is-really-here/)
- Stack Overflow survey data is also mirrored by **OECD.AI** — [OECD.AI Stack Overflow survey data](https://oecd.ai/en/stackoverflow-survey-data)
- **Caution — do not use aijobs.net**: its Netherlands developer medians rest on a **sample size of 6** and are not Stack Overflow data — [aijobs.net](https://aijobs.net/salaries/developer-salary-in-netherlands-during-2025)
- Third-party scraper actors for Payscale exist on Apify priced from **$10.00 per 1,000 results**; these are unofficial and their legality was not assessed — [Apify Payscale Salary Data pricing](https://apify.com/urban_quidnunc/payscale-salary-data/pricing)
- **Lemon.io** publishes a Netherlands freelance rate calculator with a "2026 Report" label — [Lemon.io NL rate calculator](https://lemon.io/rate-calculator/netherlands/). Methodology and sample **not verified**; treat as marketing content.

### Inferences
- **For this project, Glassdoor, Levels.fyi and Indeed should be treated as not usable programmatically.** All three explicitly disallow ClaudeBot/anthropic-ai (Glassdoor and Levels.fyi site-wide; Indeed on the exact `/career/` prefix that holds salary pages). Levels.fyi goes further with an explicit no-AI-training policy statement on benchmark pages. Citing a human-read figure from these sites is a different question from crawling them, but automated collection is off the table.
- **Stack Overflow is the only platform source with a licence that survives a finance-team review (ODbL 1.0)**, and it is free — but it is self-reported, the Dutch N is unpublished and almost certainly thin once you split by 16 roles, and its job-title taxonomy ("Developer, back-end", "Data scientist or machine learning specialist") does not map onto roles like Oracle APEX Developer, Integration Specialist or Salesforce Consultant at all.
- Levels.fyi's Dutch sample is dominated by big-tech Amsterdam employers (Booking, Uber, Adyen, Databricks); it would systematically **overstate** rates for a consultancy benchmark. This is a judgement, not a sourced finding.

### Gaps
- **LinkedIn Salary**: not researched. LinkedIn's ToS are known to prohibit scraping, but the current state of the Salary product and any Dutch coverage is **not verified**.
- **Blind**: not researched; Dutch sample almost certainly negligible, but **not verified**.
- **Glassdoor Terms of Use text** (as distinct from robots.txt): **not verified** — only robots.txt was read.
- **Indeed Terms of Service text**: **not verified** — only robots.txt was read.
- **Netherlands respondent count in the Stack Overflow 2025 CSV**: requires downloading and filtering the file; **not verified**.
- Payscale's **actual API rate card** and whether it permits redistributing returned figures: **not verified**, no public price list found.

---

## Q5: Adzuna — is there a salary/histogram API, free, and are the figures real or modelled?

### Takeaway
Adzuna has a free, self-serve, documented **histogram** endpoint that returns a salary distribution built from **matching job advertisements** — but the ToS is restrictive for exactly this use case: **aggregated use such as vacancy counts or average salaries is limited to a 14-day trial, and any revenue-generating product requires a licence and written agreement.** Free-tier call quotas are **not published** by Adzuna.

### Cited Findings
- **Endpoint and URL shape:** `GET /v1/api/jobs/{country}/histogram`. Documented example: `http://api.adzuna.com/v1/api/jobs/gb/histogram?app_id={ID}&app_key={KEY}&location0=UK&location1=London&what=finance%20officer&content-type=application/json`. Parameters include `what` (search term), `location0`, `location1`, … (lookup via the Regional data call), and credentials — [Adzuna histogram docs](https://developer.adzuna.com/docs/histogram)
- **Response:** JSON with `__CLASS__: Adzuna::API::Response::SalaryHistogram` and a `histogram` object whose keys are salary lower bounds and values are vacancy counts (e.g. `"20000": "154"`). Key order is explicitly not guaranteed — [Adzuna histogram docs](https://developer.adzuna.com/docs/histogram)
- Adzuna also documents **Historical data** (average salary by location, category or job title over time), **Regional data** (current vacancies by region) and **Top companies** endpoints — [Adzuna salary docs](https://developer.adzuna.com/docs/salary); [historical](https://developer.adzuna.com/docs/historical)
- **Provenance:** the histogram docs describe the data as the "current distribution of salaries" counting "job ads that match" the query, which indicates **[POSTING]**-derived — but **the page never explicitly confirms advertised vs predicted** — [Adzuna histogram docs](https://developer.adzuna.com/docs/histogram). Separately, Adzuna operates **"Jobsworth"**, an explicitly *predicted* salary estimate product — [Adzuna Jobsworth docs](https://developer.adzuna.com/docs/jobsworth). **These are two different things and must not be conflated.**
- **Registration:** required; `app_id` and `app_key` are mandatory on every call. Every registered user gets a **free API key immediately, with no payment details required** — [Adzuna overview](https://developer.adzuna.com/overview); [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- **Free tier is for evaluation only.** Adzuna's ToS states the free tier is meant for evaluating the API; **commercial, government and academic use is permitted only during a 14-day trial**, intended to check data coverage, quality and usability. **Trial data "may not be used in aggregated form, such as vacancy counts or average salaries, for ongoing work without written consent."** After the trial, a licence is required for any product or service that generates revenue or leads; commercial analysis, data resale and lead generation need written agreement — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- **Attribution requirements:** job listings must be labelled "Adzuna" at **at least 116×23 pixels**, hyperlinked to adzuna.co.uk or the relevant local domain. Jobsworth estimates need a **20×20 pixel icon** plus the text "Adzuna Jobsworth", both linking to the salary predictor page, with mouseover text "Salary estimate powered by Adzuna Jobsworth". Personal/academic research must credit "The Adzuna API" with a link — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- **Termination clause:** on termination by either party you must **immediately remove all insertion codes and Adzuna-sourced data** from your websites — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- **Rate limits are not published.** Adzuna states limits are shown in your account and may change, and that "our biggest API users do millions of hits per day". Third parties disagree on the free quota: JobsPipe says **~1,000 calls/month**; publicapis.io says **hundreds per day**. Neither is Adzuna's own figure — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service); [JobsPipe](https://jobspipe.dev/blog/adzuna-api); [publicapis.io](https://publicapis.io/adzuna-api). Jentic notes limits are per-`app_id`, undeclared in the spec, and signalled by HTTP 429 — [Jentic Adzuna spec](https://jentic.com/apis/adzuna.com/adzuna.md)
- **Netherlands coverage is NOT confirmed.** Neither the overview nor the histogram docs list supported country codes; both use `gb` examples and **neither mentions `nl`**. The full country list would be in `/activedocs` — [Adzuna overview](https://developer.adzuna.com/overview); [Adzuna histogram docs](https://developer.adzuna.com/docs/histogram)
- Adzuna operates a separate **Adzuna Intelligence API** product — [developer.intelligence.adzuna.com](https://developer.intelligence.adzuna.com/api-8430053). Pricing **not verified**.

### Inferences
- Adzuna's histogram would be technically ideal for the hackathon (one free key, a per-role salary distribution from live postings, trivially mappable to the 16 roles via the `what` parameter) — but **its ToS prohibits exactly the aggregated, ongoing, commercial use this system is for** without a written licence. For a one-day internal hackathon demo it falls inside the 14-day evaluation trial; for anything shipped to a client or used to price work, it needs a licence.
- The Jobsworth/histogram distinction is the single most important thing to get right for defensibility: a histogram number is advertised-salary-derived; a Jobsworth number is a model output. Mislabelling one as the other in a finance-facing deliverable would be a material error.

### Gaps
- Whether `nl` is a supported Adzuna country: **not verified**. Resolve by querying `https://api.adzuna.com/v1/api/jobs/nl/histogram?...` with a free key, or reading `/activedocs`.
- Adzuna's **actual free-tier quota**: **not verified** — Adzuna does not publish a number; the two third-party figures conflict by an order of magnitude.
- **Adzuna licence pricing** for commercial use: **not verified**, no public price list.
- Whether Adzuna NL postings carry salary fields densely enough to populate histograms — Dutch job ads often omit salary. **Not verified**, and this is a known structural weakness of posting-derived salary data in NL.

---

## Q6: Open datasets of actually-paid Dutch government ICT inhuur rates

### Takeaway
**No open dataset of Dutch government ICT hourly rates was found.** Central government publishes ICT *spend* (euros per supplier) and contract registers as open data, and tender documents reference tariff sections and KWIV profile/scale fields — but the rate cards themselves sit inside individual tender documents on TenderNed/TED, not in any machine-readable open dataset.

### Cited Findings
- The Ministry of Finance publishes **Rijksoverheid ICT spending as open data**, covering external staff hired for ICT tasks and outsourced services (hosting, datacentre space, custom software). Public domain; **last updated 21 May 2025** — [data.overheid.nl, Ontvangers ICT-uitgaven 2015–2022](https://data.overheid.nl/dataset/ontvangers-ict-uitgaven-2015-2022); mirrored with column definitions at [rijksfinancien.nl](https://www.rijksfinancien.nl/open-data/ontvangers%20ict%20uitgaven); see also [data.overheid.nl, Informatie over ICT-uitgaven Rijk](https://data.overheid.nl/en/dataset/informatie-over-ict-uitgaven-rijk) **[ADMIN — but spend totals, not rates]**
- The **Rijkscontracten** contract register is refreshed **quarterly (March, June, September, December)** and includes an ICT Professionals category covering contract duration and terms for external hires; the latest version found is dated **2026-03-01** — [Rijkscontracten lijst contracten, 1 March 2026 (PDF)](https://www.rijksoverheid.nl/binaries/rijksoverheid/documenten/publicaties/2018/12/06/rijkscontracten/2026-03-01+-+Lijst+contracten.pdf)
- Procurement spend publication is limited by the **Woo**: some entries are restricted and some supplier names anonymised for state-security and confidentiality reasons — [Rijkscontracten PDF](https://www.rijksoverheid.nl/binaries/rijksoverheid/documenten/publicaties/2018/12/06/rijkscontracten/2026-03-01+-+Lijst+contracten.pdf)
- Hiring of Rijk ICT/IV professionals goes through an **internal inhuurdesk**, located at the purchasing centre (IUC), the organisation's purchasing department, or a government-wide provider such as UBR — [Rijksoverheid, Categorie ICT-professionals](https://www.rijksoverheid.nl/themas/overheid-en-democratie/zakendoen-met-het-rijk/inkoopcategorieen/categorie-ict-professionals); [Categorieplan ICT-professionals Rijk](https://www.rijksoverheid.nl/documenten/2021/12/31/categorieplan-ict-professionals-rijk)
- Tender documents for "Inhuur ICT-Professionals" contain a hiring request form with the fields **KWIV Profiel, Functiefamilie, Functiegroep, Schaalrange, Schaal conform salarisschaal Rijk** — i.e. the structure that ties a profile to a scale/rate band — [TenderNed document](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/325464/documenten/8597308/content)
- A **2025 programme of requirements for ICT professional hiring, prepared for IND and DTenV**, contains a section on tariffs and invoicing — [TenderNed document](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/426284/documenten/14277722/content). **The rates themselves were not retrieved.**
- A parliamentary essay on Rijk ICT hiring states the question of whether hiring is inherently expensive has no simple answer, and notes that **the rates include a markup** — [Eerste Kamer](https://eerstekamer.nl/9370000/1/j4nvgs5kjg27kof_j9vvkfvj6b325az/vme8dnbep8x3); see also [officielebekendmakingen.nl blg-1137525](https://zoek.officielebekendmakingen.nl/blg-1137525.pdf)
- Related EU tender notices for Dutch ICT inhuur are on TED — e.g. [TED 249975-2023](https://ted.europa.eu/en/notice/249975-2023/pdf), [TED 283466-2023](https://ted.europa.eu/en/notice/283466-2023/pdf), [TED 574951-2021](https://ted.europa.eu/en/notice/574951-2021/pdf)
- The HeadFirst Talent Monitor's central-government cut gives the nearest thing to an actually-paid Rijk ICT rate found: **software developers ~€102/hour** in that segment — [HeadFirst, Central government IT](https://www.headfirst.nl/en/blog/central-government-it/) **[PAID]**

### Inferences
- The **KWIV profile × Rijk salary scale** structure in the tender forms is the mechanism that would yield real per-profile rate bands, and the documents are publicly downloadable from TenderNed — but extracting them means parsing individual tender PDFs, which is a multi-day job, not a hackathon task, and the result would be *maximum permitted* rates rather than average paid rates.
- The ICT-spend open dataset is a dead end for rates: it gives euros per supplier, with no hours denominator.

### Gaps
- **DAS (Dynamisch Aankoopsysteem) award data** with rates: nothing found; the term did not surface at all in searching. **Not verified whether such award data is published with rates.**
- **WNT-related publications** as a rate source: not researched. **Not verified.** (WNT caps apply to top officials and external hires above a threshold, which is a different construct from market hourly rates.)
- Any **published Rijk tariefstaffel / maximumtarief table per ICT profile**: **not found, not verified.** Next step would be pulling the IND/DTenV 2025 programme of requirements PDF and reading its tariff section directly.

---

## Q7: Are the current placeholders plausible, and what should the hackathon vs production approach be?

### Takeaway
The **€58k–92k/year placeholder is plausible but narrow** — it corresponds to roughly the medior-to-senior band of the Dutch IT market and excludes both juniors (~€42–56k) and leads/managers (~€85–120k). The **€80–120/hour placeholder is plausible and well-centred** — the market average crossed €100/hour in 2025 — but it is too narrow at the bottom for low-seniority roles and probably too low at the top for architects. Neither is "badly off"; both are defensible as mid/senior-weighted indicative ranges, and both should be re-cut by seniority rather than widened.

### Cited Findings — plausibility evidence
- Average ICT **hourly rate passed €100 in 2025, +4.7% YoY** — [Striive Talent Monitor](https://striive.com/en/the-ict-labour-market-in-figures) **[PAID+SURVEY]**
- Software developers in the Rijk segment: **~€102/hour** — [HeadFirst](https://www.headfirst.nl/en/blog/central-government-it/) **[PAID]**
- Expected 2026 rate increase for external professionals: **~1.0%** (range −1.0% to +4.4%) — [HeadFirst, Rates 2026](https://www.headfirst.nl/en/blog/rates-2026-stable-market-self-employed/)
- Cross-sector zzp average hourly rate **€83** (all sectors, June 2026); legal highest at €146 — [KNAB](https://bieb.knab.nl/knab/bieb/ondernemen/onderzoek/zzpers-in-2026-hogere-tarieven-meer-winst-maar-ook-meer-zorgen) **[SURVEY]**
- The Search Company 2026 annual salary bands by seniority: juniors **€42k–56k**, mediors **€52k–73k**, seniors **€68k–92k**, leads/managers **€85k–120k**, depending on role — [Dutch IT Channel](https://www.dutchitchannel.nl/blog/726995/salarisgids-2026-tech-lonen-stijgen-door-eindhoven-blijft-koploper) **[placement data]**
- Robert Half NL 2027 guide, IT Business Analyst: **58,250 / 71,250 / 87,500** at the 25th/50th/75th percentile — [Robert Half NL](https://www.roberthalf.com/nl/en/insights/salary-guide/it) **[SURVEY]**
- CBS median gross hourly wage for all ICT occupations, 2025: **€34.90**, final figures, 479k employees — [CBS 86355NED](https://www.cbs.nl/nl-nl/cijfers/detail/86355NED) **[ADMIN]**
- IT salaries rose **6–8% on average in 2025** — [Dutch IT Channel](https://www.dutchitchannel.nl/blog/726995/salarisgids-2026-tech-lonen-stijgen-door-eindhoven-blijft-koploper); Robert Half projects a **2.3% IT average** for 2027 — [Robert Half NL](https://www.roberthalf.com/nl/en/insights/salary-guide/it)
- Contract mix: **68% of ICT professionals on permanent contracts**, zzp numbers falling — [Intelligence Group](https://intelligence-group.nl/resources/aandeel-vaste-contracten-onder-icters-stijgt-naar-68-procent/)

### Inferences — recommendation
**Fastest free + citable path for a one-day hackathon (recommended):**
1. **Robert Half NL salary guide web pages** (`roberthalf.com/nl/en/insights/salary-guide/it` and sibling paths) — ungated, inline 25/50/75 percentile tables, named 2027 edition, stated methodology. Covers analyst/consultant-type roles directly.
2. **The Search Company "IT & Sales Salarisgids Nederland 2026"** bands as reproduced by Dutch IT Channel — gives the junior/medior/senior/lead grid for Software Developer (Java/Python), DevOps/Cloud Engineer, Data Engineer/Data Scientist and Cybersecurity Specialist, i.e. 5–6 of the 16 target roles directly and more by analogy.
3. **CBS 86355NED** via the free CSV at `datasets.cbs.nl/CSV/CBS/nl/86355NED` as the official sanity-check anchor (median €34.90/hour, 2025 final).
4. **HeadFirst/Striive Talent Monitor public figures** for the hourly-rate side: €100+/hour 2025 average, +4.7% YoY, ~+1% expected 2026 — all citable from free blog/press pages without downloading the gated PDF.
5. **Stack Overflow Developer Survey CSV (ODbL 1.0)** only if a defensible open-licensed dataset is required in the pipeline; filter on NL and report the N honestly.

Avoid in the hackathon: Glassdoor, Levels.fyi, Indeed (robots.txt blocks ClaudeBot/anthropic-ai), Payscale (no free API), Adzuna for anything beyond a 14-day evaluation.

**Production-grade paid option:**
- A **commercial data agreement with HeadFirst Group / Intelligence Group** for Talent Monitor underlying data. It is the only Dutch source combining actually-paid placement rates with ISCO role coding and quarterly refresh. Price **not verified** — no public rate card.
- Secondary: **Levels.fyi `/api-access/`** commercial data (price not verified; NL sample big-tech-skewed), **Payscale data API** (volume-based pricing, sales-gated, no public list), **Adzuna commercial licence** (price not verified).

**Labelling guidance for the consuming system:**
- Tag CBS as **[ADMIN]** — the only non-survey, non-posting figure available free.
- Tag recruiter guides as **[SURVEY + recruiter judgement]** and note that **none states a sample size**.
- Tag Talent Monitor rate figures as **[PAID placement data]** — the strongest provenance for hourly rates.
- Tag Adzuna histogram as **[POSTING]** and Adzuna Jobsworth as **[MODEL-PREDICTED]** — never merge them.
- Tag Indeed/Glassdoor/Levels.fyi as **[SELF-REPORTED, unverified N]**.

### Gaps — roles with no source found
Of the 16 target roles, I found **no Dutch role-specific published benchmark** for: **Oracle APEX Developer, Integration Specialist, Salesforce Consultant, Business Analyst (hourly rate specifically), Solution Architect (euro figure — only "highest rates" qualitatively), Test Engineer, Frontend Developer (2026 figure — only a 2024 +15% shift note), .NET Developer, AI Engineer**. These would have to be derived by analogy from the covered roles plus a seniority/scarcity multiplier, and that derivation must be labelled as an assumption.

Other gaps: ROA, Eurostat, Yacht, Honeypot, Magnet.me, LinkedIn Salary, Blind, Brainnet/Staffing MS, Michael Page actual numbers, Robert Walters actual numbers, Nationale Beroepengids methodology — all **not verified** in this pass.
