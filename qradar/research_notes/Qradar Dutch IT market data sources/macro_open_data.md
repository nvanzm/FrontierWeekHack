# Official Dutch and EU open-data sources for macro labour-market statistics (Dutch IT market)

> **Verification method.** Where a claim is marked **[live-verified]** I called the endpoint directly with `curl` on **2026-12-04** and the response is quoted or summarised from the actual payload. Claims marked **[page]** come from reading the official documentation/web page. Claims marked **[not verified]** could not be confirmed and must not be treated as fact.

---

## 1. CBS StatLine / opendata.cbs.nl — which OData endpoint is current, free, keyless, licensed how?

### Takeaway
CBS runs **two live, free, keyless OData services in parallel as of 4 Dec 2026**: the older **OData v3** at `https://opendata.cbs.nl/ODataApi/` (plus the `ODataCatalog`) and the newer **OData v4** at `https://datasets.cbs.nl/odata/v1/CBS/`. Both serve the *same* table identifiers and both returned current Q3-2026 data in live tests. CBS's own "StatLine als open data" page still describes OData 3 as the way all datasets are published and OData 4 as something it "is working on introducing" — so **v3 is not formally deprecated and no migration deadline is published**. Data is CC BY 4.0, attribution to CBS required, no API key, no registration.

### Cited Findings

**Endpoints and status**
- CBS's open-data page states all datasets are served over OData 3 — "Alle datasets zijn ontsloten volgens het OData 3 protocol" — and that "Het CBS werkt momenteel aan de introductie van OData 4." No deprecation label, **no migration deadline date is given on the page**. **[page]** — [CBS StatLine als open data](https://www.cbs.nl/nl-nl/onze-diensten/open-data/statline-als-open-data)
- **OData v3 base URLs** (all listed on that page): catalog `https://opendata.cbs.nl/ODataCatalog/`, table list `https://opendata.cbs.nl/ODataCatalog/Tables`, data API `https://opendata.cbs.nl/odataapi`, feed `https://opendata.cbs.nl/odatafeed`. Third-party/partner catalogue (StatLine voor samenwerkingspartners, e.g. UWV- and ministry-supplied tables) is a *separate* service at `https://dataderden.cbs.nl/odatacatalog/` and `https://dataderden.cbs.nl/odataapi/`. **[page]** — [CBS StatLine als open data](https://www.cbs.nl/nl-nl/onze-diensten/open-data/statline-als-open-data)
- **OData v4 base URL** is `https://datasets.cbs.nl/odata/v1/CBS/{tableId}`, with observations at `.../{tableId}/Observations`. CBS's v4 quick-start guide gives exactly this pattern using table 83765NED as its example. **[page]** — [CBS Snelstartgids OData v4](https://www.cbs.nl/nl-nl/onze-diensten/open-data/statline-als-open-data/snelstartgids-odata-v4)
- **[live-verified]** `GET https://datasets.cbs.nl/odata/v1/CBS/Datasets/$count` returned **4933** datasets in the CBS v4 catalogue (4 Dec 2026).
- **[live-verified]** The *same* table works on both: `https://opendata.cbs.nl/ODataApi/odata/83599NED/TypedDataSet` and `https://datasets.cbs.nl/odata/v1/CBS/83599NED/Observations` both returned data. The v4 shape is normalised long-format (`{"Id","Measure","ValueAttribute","Value","StringValue", <dimension columns>}`) vs v3's wide `TypedDataSet` rows.
- **[live-verified]** `https://odata4.cbs.nl/CBS/...` does **not** resolve (curl HTTP 000, no connection). Do not use this hostname.
- CBS also runs a browse/search front-end for v4 at `https://dataportal.cbs.nl/` (per-table detail pages at `https://dataportal.cbs.nl/detail/CBS/{id}`) and direct CSV download at `https://datasets.cbs.nl/csv/CBS/nl/{id}`. **[live-verified]** — these exact URLs appear as `AccessUrl`/`DownloadUrl` in the `Distributions` array of every record returned by `https://datasets.cbs.nl/odata/v1/CBS/Datasets`.

**Free / key / registration**
- **No API key and no registration.** Neither the v3 page nor the v4 quick-start guide mentions a key; the v4 guide's R and Python examples make plain unauthenticated requests. **[page]** — [CBS Snelstartgids OData v4](https://www.cbs.nl/nl-nl/onze-diensten/open-data/statline-als-open-data/snelstartgids-odata-v4)
- **[live-verified]** All ~20 curl calls in this research ran with no credentials, no cookies and no user-agent spoofing, and none were rate-limited or challenged.

**Rate / size limits**
- **OData v3**: "maximum of 10,000 cells per request" for the standard API; the *feed* has no maximum number of records. **[page]** — [CBS StatLine als open data](https://www.cbs.nl/nl-nl/onze-diensten/open-data/statline-als-open-data)
- **OData v4**: responses are capped at "maximaal 100 000 cellen" (max 100,000 cells); larger result sets are paged by following `@odata.nextLink` until it is absent. **[page]** — [CBS Snelstartgids OData v4](https://www.cbs.nl/nl-nl/onze-diensten/open-data/statline-als-open-data/snelstartgids-odata-v4)
- **No documented requests-per-second limit** was found on either page. **[not verified]** — treat as unspecified and self-throttle.

**Licence**
- CBS applies **CC BY 4.0**: "Tenzij anders vermeld, is op de inhoud van deze website de Creative Commons Naamsvermelding (CC BY 4.0) van toepassing" and "hergebruik van de inhoud van deze site is toegestaan, mits CBS als bron wordt vermeld." Licence URL: `https://creativecommons.org/licenses/by/4.0/deed.nl`. **[page]** — [CBS Copyright](https://www.cbs.nl/nl-nl/over-ons/website/copyright)
- Carve-outs stated on that page: you may not use the CBS logo or a confusingly similar one without permission; site design/styling is excluded; third-party photo rights are excluded; you must not imply CBS endorses your derivative work. **[page]** — [CBS Copyright](https://www.cbs.nl/nl-nl/over-ons/website/copyright)
- The copyright page says **nothing restricting commercial reuse** and **nothing about bots, scraping or automated access**. **[page]** — [CBS Copyright](https://www.cbs.nl/nl-nl/over-ons/website/copyright)
- The copyright page is about "deze website" and does not itself explicitly name StatLine data. **[not verified]** that CC BY 4.0 is restated per-table in StatLine metadata — the v3 `TableInfos` entity has **no `Licence` field at all** (**[live-verified]**: keys returned for 85663NED are `ID, Title, ShortTitle, Identifier, Summary, Modified, ReasonDelivery, ExplanatoryText, Language, Catalog, Frequency, Period, ShortDescription, Description, DefaultPresentation, DefaultSelection, GraphTypes, OutputStatus, Source, MetaDataModified, SearchPriority`).

### Inferences
- For a Python agent, **OData v3 is the lower-friction choice today**: the `ODataCatalog/Tables` endpoint supports `$filter=substringof(...)` title search, which makes table discovery trivial, and `TypedDataSet` returns ready-to-use wide rows. v4 is the strategically safer target (10× the cell limit, proper paging, CSV distributions) but needs a metadata join to resolve `Measure` codes.
- Because CBS ships both and labels neither as sunset, a resilient implementation should wrap both and fall back.

### Gaps
- No published CBS statement of a v3 shutdown date. If the consuming system needs long-term stability, this is an unresolved operational risk.
- No documented per-second/per-day request quota for either CBS endpoint.

---

## 2. Specific CBS table IDs for Dutch ICT labour demand

### Takeaway
All table IDs below were **retrieved live from the CBS catalogue API on 4 Dec 2026**, with their real titles, frequency, covered period and last-update date. The single most important limitation: **CBS open vacancy data is only published down to SBI letter J ("Informatie en communicatie"), not to SBI 62/63.** The ICT cut at finer granularity exists on the **occupation** side (BRC 2014 class 08 "ICT beroepen"), not the industry side.

### Cited Findings — verified table IDs

All of the following were returned by `GET https://opendata.cbs.nl/ODataCatalog/Tables?$filter=substringof('<term>',Title)&$select=Identifier,Title,Period,Updated,Frequency&$format=json`. **[live-verified]**

**Open vacancies by sector**
| Table ID | Title (verbatim) | Freq | Period covered | Last updated |
|---|---|---|---|---|
| `83599NED` | Openstaande vacatures; SBI 2008, regio | Per kwartaal | 2011 Q1 – **2026 Q3** | 2026-10-30 |
| `80472ned` | Vacatures; SBI 2008; naar economische activiteit en bedrijfsgrootte | Per kwartaal | 1997 Q1 – **2026 Q3** | 2026-10-30 |
| `80473ned` | Vacatures; SBI2008; particuliere bedrijven | Per kwartaal | 1997 Q1 – **2026 Q3** | 2026-10-30 |
| `80474ned` | Vacatures; seizoengecorrigeerd, SBI2008 | Per kwartaal | 1997 Q1 – **2026 Q3** | 2026-10-30 |
| `84545NED` | Vacatures; stroomcijfers, seizoengecorrigeerd | Per kwartaal | 1997 Q1 – **2026 Q3** | 2026-10-30 |
| `80567ned` | Vacatures; vacaturegraad naar SBI 2008 (**vacancy rate**) | Per kwartaal | 1997 Q1 – **2026 Q3** | 2026-10-30 |
| `80857ned` | Vacatures (openstaande, ontstane en vervulde); overheid en onderwijs | Per kwartaal | 1997 Q1 – **2026 Q3** | 2026-10-30 |

- **ICT granularity in 83599NED is limited.** **[live-verified]** `GET .../83599NED/BedrijfstakkenBranchesSBI2008` returns only two relevant codes: `T001081` = "A-U Alle economische activiteiten" and `391600` = "**J Informatie en communicatie**". There is **no SBI 62 or 63 breakdown** in this table.
- **[live-verified]** Dimensions of `83599NED` are `BedrijfstakkenBranchesSBI2008`, `RegioS`, `Perioden`. Sample live row: `{'BedrijfstakkenBranchesSBI2008': '391600 ', 'RegioS': 'PV31  ', 'Perioden': '2026KW03', 'OpenstaandeVacatures_1': 0.4}` (values in thousands). National total for all activities 2011Q1 was 135.5 thousand (v4 read).
- **[live-verified]** `80472ned` dimensions are `Bedrijfskenmerken`, `Perioden` — a single combined "business characteristics" dimension, not a separate SBI dimension; a probe for 62/63 codes under `BedrijfstakkenBranchesSBI2008` returned nothing because that entity does not exist on this table. **[not verified]** whether `Bedrijfskenmerken` contains SBI 62/63 — needs a direct read of that entity.

**Vacancies by occupation (this is where ICT really lives)**
| Table ID | Title (verbatim) | Freq | Period | Last updated |
|---|---|---|---|---|
| `85081NED` | Ontstane vacatures; beroepenindeling ROA-CBS 2014 (BRC 2014), SBI 2008 | Per jaar | 2018–2025 | 2026-06-30 |

- **[live-verified]** `GET https://opendata.cbs.nl/ODataApi/odata/85081NED/Beroepenindeling?$format=json` returns ICT codes: `T001014` = Totaal, **`A000273` = "08 ICT beroepen"**, **`A000274` = "081 Specialisten ICT"**, **`A000277` = "082 Vakspecialisten ICT"**. Dimensions: `BedrijfstakkenBranchesSBI2008`, `Beroepenindeling`, `Perioden`.
- Caveat: these are **ontstane** (newly created) vacancies, annual, and the series stops at 2025 — it is ~18 months behind the quarterly sector series.

**ICT employment / "ICT-ers" counts**
| Table ID | Title (verbatim) | Freq | Period | Last updated |
|---|---|---|---|---|
| `86320NED` | Werkzame beroepsbevolking; beroep | Per kwartaal | 2013 – **2026 Q3** | 2026-10-30 |
| `86277NED` | Werkzame beroepsbevolking; beroep en regio's (indeling 2025) | Per jaar | 2013–2025 | 2026-02-13 |
| `86309NED` | Werkzame beroepsbevolking; bedrijf | Per kwartaal | 2026 | 2026-11-12 |
| `85272NED` | Werkzame beroepsbevolking; bedrijf (2013-2025) — **discontinued**, predecessor of 86309NED | — | 2013–2025 | 2026-05-21 |
| `86355NED` | Werknemers; uurloon en beroep (**hourly wage by occupation**) | Per jaar | 2013–2025 | 2026-10-30 |
| `85388NED` | Werkzame beroepsbevolking; wisseling van beroepsklasse (occupational mobility) | Per kwartaal | 2013 Q1 – 2026 Q3 | 2026-11-12 |

- **[live-verified]** `86320NED` has the richest ICT occupation breakdown found anywhere in CBS open data. `GET .../86320NED/Beroep` returns: `T001014` Totaal, **`A000218` "0533 Managers ICT"**, **`A000273` "08 ICT beroepen"**, **`A000274` "081 Specialisten ICT"**, **`A059353` "0813 Systeemanalisten en ICT-adviseur..."**, **`A000277` "082 Vakspecialisten ICT"**, **`A000278` "0821 Gebruikersondersteuning ICT"**. Dimensions: `Geslacht`, `Persoonskenmerken`, `Beroep`, `Perioden`; measure `WerkzameBeroepsbevolking_1`. Latest period present in a live filtered read: **`2026KW03`**.

**CAO wage development**
| Table ID | Title (verbatim) | Freq | Period | Last updated |
|---|---|---|---|---|
| `85663NED` | Cao-lonen, contractuele loonkosten en arbeidsduur; indexcijfers (2020=100) | **Per maand** | 1972 – 2026 | **2026-12-03** |

- **[live-verified]** This is the current CAO wage index table and it was refreshed **the day before this research (3 Dec 2026)** — the freshest CBS source in this inventory. Dimensions: `CaoSectoren`, `BedrijfstakkenBranchesSBI2008`, `Versie`, `Perioden`. Summary field: "Cao-lonen, contractuele loonkosten en arbeidsduur / Indexcijfers (2020=100) naar cao-sector en SBI 2008".
- **[not verified]** whether `BedrijfstakkenBranchesSBI2008` on 85663NED contains a J / ICT code — a probe of that entity returned no matching titles in the filtered output, so the ICT cut for CAO wages is **unconfirmed**.
- Related: `81462ned` / `81463ned` / `81464ned` "Werkgelegenheid; … cao-sector" (twice-yearly, 2009–2025, updated 2026-10-08) and English mirror `81464ENG`. **[live-verified]**

**Self-employed / zzp**
| Table ID | Title (verbatim) | Freq | Period | Last updated |
|---|---|---|---|---|
| `85077NED` | Zelfstandigen; persoonskenmerken en bedrijfstak (SBI 2008) | Per jaar | 2011–2024 | 2025-11-19 |
| `84467NED` | Zelfstandigen; inkomen, vermogen, bedrijfstak | Per jaar | 2007–**2025** | 2026-10-27 |
| `84466NED` | Zelfstandigen; inkomen, vermogen, kenmerken | Per jaar | 2007–2025 | 2026-10-27 |
| `86382NED` | Zelfstandigen; inkomen, vermogen, regio (indeling 2026) | Eenmalig | 2007–2025 | 2026-10-27 |

- These are **bedrijfstak (industry)-based**, so the ICT cut will again be at SBI letter J level at best. **[not verified]** whether 85077NED / 84467NED break out SBI 62/63.

**Other useful, verified**
- `85843NED` **"Personeelsindicator; bedrijfstakken (SBI 2008)"** — **monthly**, Jan 2012 – **Nov 2026**, updated 2026-11-27. Dimensions: `BedrijfstakkenBranchesSBI2008`, `Marges`, `Seizoencorrectie`, `Perioden`. English mirror `85843ENG` "Employment indicator; by sector/branch". **[live-verified]** This is the single most *timely* CBS sector-level labour series (monthly, ~1 week lag).
- `86366NED` / `86367NED` / `86368NED` "ICT-gebruik bij bedrijven; …, 2026" and `86369NED` / `86370NED` "ICT-gebruik bij zzp'ers; …, 2026" — **annual, period 2026, updated 2026-11-26**. **[live-verified]** These are ICT *adoption* by firms (incl. a dedicated zzp cut), not labour demand, but they contain ICT-personnel and ICT-recruitment-difficulty items in the underlying survey. **[not verified]** whether the recruitment-difficulty variables are in the open tables.
- `84287NED` "Vacature-indicator 1999-2023" is **Stopgezet (discontinued)**, last data June 2023, last update 2024-02-15 — **do not use**. **[live-verified]**

### Inferences
- The correct join key between CBS and UWV is **BRC 2014** (`A000273` etc.), not SBI. Build the ICT definition on the occupation axis.
- A practical minimal CBS stack for the agent: `85843NED` (monthly sector pulse) + `83599NED` (quarterly J-sector vacancies, by province) + `86320NED` (quarterly ICT-occupation headcount) + `85663NED` (monthly CAO wage index) + `85081NED` (annual ICT-occupation vacancy flow).

### Gaps
- **No CBS open table found that publishes open vacancies at SBI 62/63.** Searches across `vacature`, `Arbeidsmarkt`, `Informatie` title terms returned nothing finer than sector J.
- **No CBS table named "spanningsindicator" exists.** `substringof('panning',Title)` returned **zero** rows against the full CBS catalogue. **[live-verified]** The vacancy/unemployed tension indicator is a **UWV** product, not a CBS open table. Any claim of a CBS spanningsindicator table ID should be rejected.
- SBI-level detail inside `80472ned`'s `Bedrijfskenmerken` dimension and `85663NED`'s SBI dimension were not enumerated.

---

## 3. UWV — open data, spanningsindicator, Kansrijke beroepen

### Takeaway
**UWV has no public API.** Everything is dashboards plus downloadable dataset files, published on a fixed monthly cadence. The spanningsindicator *is* available by occupation using **BRC 2014** and by region, which makes it joinable to CBS — but it must be obtained by file download, not by API call. A separate open bulk dataset (UWV Open Match Data, CC-BY 4.0) exists on data.overheid.nl but appears **stale since 2023**.

### Cited Findings

**No API**
- A data.overheid.nl data request answer states plainly that werk.nl has no API covering all vacancies: "Werk.nl beschikt helaas niet over een API van alle vacatures." and that none is planned; scraping is possible but technically demanding. — [data.overheid.nl datarequest: vacatures werk.nl](https://data.overheid.nl/community/datarequest/vacatures-werk-nl)
- **[live-verified]** The data.overheid.nl CKAN API at `https://data.overheid.nl/data/api/3/action/package_search` **works and is keyless** (returned `count` and full resource metadata), but a query for `spanningsindicator` returned **count = 0** and an organisation query for `uitvoeringsinstituut_werknemersverzekeringen` returned **count = 0** with that syntax. The UWV spanningsindicator is therefore **not registered as a machine-readable dataset on the national portal**.

**What UWV publishes**
- UWV's datasets page lists five topics: **WW-uitkeringen, Online vacatures, Vacaturemarkt (dashboard), Spanningsindicator (dashboard), Geregistreerde Werkzoekenden UWV (GWU)**. It says data can be sorted by region, occupation, gender, age and education and combined into your own dataset. **[page]** — [UWV Arbeidsmarktinformatie – datasets](https://www.uwv.nl/nl/arbeidsmarktinformatie/datasets)
- **Update cadence: "Elke derde donderdag van de maand zijn er nieuwe gegevens beschikbaar"** (new data every third Thursday of the month). **[page]** — [UWV Arbeidsmarktinformatie – datasets](https://www.uwv.nl/nl/arbeidsmarktinformatie/datasets)
- The **spanningsindicator dashboard specifically** is refreshed on **"de eerste werkdag van maart, juni, september en december"** (first working day of March, June, September, December) — i.e. **quarterly**, not monthly. **[page]** — [UWV dashboard Spanningsindicator](https://www.uwv.nl/nl/arbeidsmarktinformatie/dashboards/dashboard-spanningsindicator)
- **Major break in series:** since **December 2025** UWV uses a **different vacancy data supplier**. Time series on both the Vacaturemarkt and Spanningsindicator dashboards were **retroactively revised**, and UWV states that **data downloaded before 18 December 2025 is no longer current** and should be re-downloaded. **[page]** — [UWV dashboard Spanningsindicator](https://www.uwv.nl/nl/arbeidsmarktinformatie/dashboards/dashboard-spanningsindicator); same notice repeated on [UWV datasets](https://www.uwv.nl/nl/arbeidsmarktinformatie/datasets)
- The dashboard page says data is downloadable "via Datasets" but **names no file format and gives no download URL**. **[page]** — [UWV dashboard Spanningsindicator](https://www.uwv.nl/nl/arbeidsmarktinformatie/dashboards/dashboard-spanningsindicator)

**Occupation granularity of the spanningsindicator**
- UWV's own methodology note (December 2025) states the indicator is **"beschikbaar naar beroep (BRC2014) en regio"** and is calculated **quarterly**. — [Uitleg methodiek spanningsindicator arbeidsmarkt, extern, december 2025 (PDF)](https://www.uwv.nl/assets-kai/files/4f063097-cdde-45b6-a2af-c19475794774/uitleg-methodiek-spanningsindicator-arbeidsmarkt-extern-december-2025.pdf) — *this claim is from the search engine's extract of the PDF; I downloaded the PDF but could not extract its text (no PDF library in the environment), so the **numeric thresholds and the exact formula are not verified**.*

**UWV ICT figures that are directly citable (from UWV's own ICT page)**
- **589,000 people** work in an ICT occupation (undated on the page). **[page]**
- **Just over 18,900 ICT vacancies in Q2 2026**; UWV states vacancies have declined since 2023. **[page]**
- **Almost 6,400 people on a WW benefit coming from ICT in July 2026**; UWV states this has risen quickly since 2023. **[page]**
- **38% of ICT workers (2024 and 2025) work in the information-and-communication sector**; the other **62%** work in financial services, public administration, industry, trade etc. **[page]**
- All four: [UWV – Arbeidsmarktinformatie sector ICT](https://www.uwv.nl/nl/arbeidsmarktinformatie/sector/ict). The page offers **no Excel/CSV/PDF download links at all**.
- Related UWV PDFs that exist (titles verified via search result URLs, contents **[not verified]**): [ICT-beroepen in beeld (PDF)](https://www.uwv.nl/assets-kai/files/7bb39f40-eed5-4c0f-a869-c417416f0bf4/ICT-beroepen-in-beeld.pdf), [Ontwikkeling krapte naar beroep 2024-2030 (PDF)](https://www.uwv.nl/assets-kai/files/3dadda9c-258e-4d9f-b60c-eac75496816b/ontwikkeling-krapte-naar-beroep-2024-2030.pdf), [Regio in Beeld 2025-2026 Nederland (PDF)](https://www.uwv.nl/assets-kai/files/d0ff4e8d-a920-4d18-86c1-42cfc5778ec4/Regio_in_Beeld_2025-2026_Nederland.pdf).
- UWV reports **krapte in ICT occupations has been falling since 2022 but the ICT labour market remains very tight**; UWV has published a list of occupations where krapte still increases to 2030. — [UWV: krapte neemt nog verder toe in 32 beroepen](https://www.uwv.nl/nl/arbeidsmarktinformatie/trends-ontwikkelingen/krapte-neemt-nog-verder-toe-in-32-beroepen)

**UWV Open Match Data (the one genuinely open bulk UWV dataset)**
- Licence: **"CC-BY (4.0)"**, linking to `http://creativecommons.org/licenses/by/4.0/deed.nl`. Three individual ZIPs (dated 11-08-20, 15-12-20, 22-12-20) are instead labelled **CC-BY-SA (4.0)**. **[page]** — [data.overheid.nl: UWV open match data](https://data.overheid.nl/dataset/uwv-open-match-data)
- Format: **ZIP archives, one per weekly release, 181 listed**. Spec PDF: "Specificatie UWV open match data v1.4". URL pattern `https://data.overheid.nl/sites/default/files/dataset/84e76ca2-f91b-427d-918b-6a6d8299b3d3/resources/UWVopenmatch%20YYYYMMDD.zip`. RDF/XML metadata at `/dataset/uwv-open-match-data/rdf`. **[page]**
- Content: built from **vacancies and anonymised CVs on werk.nl**, aggregated **per beroep** and **per viercijferig postcodegebied** (4-digit postcode), nationwide coverage. Roughly **3,200 reference occupations**. **No API.** **[page]**
- **Critical freshness problem: the newest data file listed is dated 16-05-2023**, even though the page metadata shows "Bijgewerkt 28-08-2025". **[page]** — [data.overheid.nl: UWV open match data](https://data.overheid.nl/dataset/uwv-open-match-data)
- A separate [UWV beroepenkaart data](https://data.overheid.nl/dataset/uwv-beroepenkaart-data) dataset also exists on data.overheid.nl, with an instruction PDF at `https://data.overheid.nl/OpenDataSets/InstructieUWVWerkbedrijfberoepenkaart.pdf`. Contents, licence and freshness **[not verified]**.

### Inferences
- The UWV spanningsindicator is **usable programmatically only via a scheduled file download + parse**, not via an API. Because it is keyed on BRC 2014, it joins cleanly to CBS `86320NED` / `85081NED` on codes like `A000273` (08 ICT beroepen).
- The **December 2025 supplier change is a hard discontinuity**. Any agent comparing UWV vacancy or tension series across that boundary must re-download rather than cache, and should not treat pre-Dec-2025 downloads as comparable.
- UWV Open Match Data is effectively **abandoned for current analysis** (2.5+ years stale) but remains useful as a historical 4-digit-postcode × occupation benchmark.

### Gaps
- **Exact spanningsindicator download URL and file format are unverified.** I could not get UWV to expose a direct dataset file link from either the datasets page or the dashboard page.
- **Numeric thresholds for the krap/gemiddeld/ruim bands are unverified** — the methodology PDF text could not be extracted. Do not quote band thresholds without re-reading that PDF.
- **"Kansrijke beroepen" is not listed on UWV's current datasets page** at all. Whether it still exists as a product, and in what form, is **[not verified]**.
- UWV's licence for its dashboard/dataset downloads is **not stated anywhere I could find** — only the data.overheid.nl Open Match Data entry carries an explicit CC-BY.

---

## 4. ROA (Maastricht) — Arbeidsmarkt naar opleiding en beroep forecasts

### Takeaway
ROA's forecasts are **free to read as PDFs** and there is a free interactive database (AIS), but the underlying data is **not available as a keyless API**. A downloadable research dataset exists on DataverseNL. Granularity is at **112 beroepsgroepen** nationally — ICT occupation groups are included, but only via BRC-style occupational groups, not job titles.

### Cited Findings
- The current national forecast is **ROA-R-2025/8, "De arbeidsmarkt naar opleiding en beroep tot 2030"**, published **25 November 2025**, free full-text PDF at [cris.maastrichtuniversity.nl – ROA_R_2025_8_anob_tot_2030.pdf](https://cris.maastrichtuniversity.nl/ws/portalfiles/portal/286490364/ROA_R_2025_8_anob_tot_2030.pdf). Also listed at [roa.nl – De arbeidsmarkt naar opleiding en beroep tot 2030](https://roa.nl/en/node/12748) and [IDEAS/RePEc 2025008](https://ideas.repec.org/p/unm/umarep/2025008.html).
- Scope: **112 verschillende beroepsgroepen en 104 opleidingstypen**. — [Maastricht University news release](https://www.maastrichtuniversity.nl/nl/nieuws/ondanks-ruimere-arbeidsmarkt-voorlopig-geen-einde-aan-krapte-de-zorg-onderwijs-en-techniek)
- A **companion regional report** exists: "Regionale arbeidsmarkt naar opleiding en beroep tot 2030" — [roa.nl node 12756](https://roa.nl/en/node/12756), [CRIS record](https://cris.maastrichtuniversity.nl/en/publications/regionale-arbeidsmarkt-naar-opleiding-en-beroep-tot-2030/), plus a methodology report [ROA_TR_2024_5.pdf](https://cris.maastrichtuniversity.nl/files/187333773/ROA_TR_2024_5.pdf).
- Headline: ROA expects a **less tight labour market overall but persistent shortages in healthcare, education and technology**. — [Maastricht University news release](https://www.maastrichtuniversity.nl/nl/nieuws/ondanks-ruimere-arbeidsmarkt-voorlopig-geen-einde-aan-krapte-de-zorg-onderwijs-en-techniek)
- **Conflicting signal on ICT specifically:** UWV's summary of the ROA data states that **"bij ict-beroepen wordt de arbeidsmarkt tot 2030 minder krap"** (the ICT labour market becomes *less* tight through 2030) — which cuts against the general "persistent tech shortage" framing. — [UWV: welke beroepen zijn toekomstbestendig](https://www.uwv.nl/nl/kennis-cijfers/uwv-kennisorganisatie/welke-beroepen-zijn-toekomstbestendig-uwv-zet-krapte-tot-2030-op-een-rij); contrasted with [Maastricht University news release](https://www.maastrichtuniversity.nl/nl/nieuws/ondanks-ruimere-arbeidsmarkt-voorlopig-geen-einde-aan-krapte-de-zorg-onderwijs-en-techniek)
- **AIS (Arbeidsmarktinformatiesysteem)**: ROA describes it as "an online statistical database containing our labour market forecasts and actual labour market information". ROA says its free web applications let users "compile, customize, and download your own selection tables". — [ROA Project Onderwijs-Arbeidsmarkt (POA)](https://roa.nl/en/projects/project-onderwijs-arbeidsmarkt-poa), [ROA Statistics & data](https://roa.nl/en/node/95)
- **Data requests for AIS must be addressed to a named ROA person (S. Dijksman)** — i.e. a human gatekeeper, not self-service. — [ROA POA project page](https://roa.nl/en/projects/project-onderwijs-arbeidsmarkt-poa)
- A research dataset **"AIS tot 2030 - Arbeidsmarktinformatie"** is published on **DataverseNL under DOI `10.34894/DVQTOG`** (version 4, 2025). — cited on [ROA POA project page](https://roa.nl/en/projects/project-onderwijs-arbeidsmarkt-poa). **File formats, licence and access conditions of this DOI are [not verified]** — I did not open the Dataverse record.
- ROA also publishes an interpretation guide: [Hoe interpreteer je de ROA-prognoses (PDF, Dec 2025)](https://roa.nl/sites/roa/files/2025-12/Hoe%20interpreteer%20je%20de%20ROA-prognoses.pdf) — **content [not verified]**, PDF text extraction failed in this environment.

### Inferences
- ROA is a **quality input but not a wiring target**: no API, annual-ish cadence, and a human request path for bulk data. Best used as an annually-refreshed, manually-ingested forecast layer with citations to the PDF.
- The ICT-direction conflict (ROA/UWV "less tight" vs generic shortage narrative) is itself an important finding for a market-research agent — it should be surfaced, not averaged away.

### Gaps
- Forecast horizon granularity for ICT sub-groups (e.g. whether "081 Specialisten ICT" and "082 Vakspecialisten ICT" get separate ITA/ITKB values) is **[not verified]** — would require reading ROA-R-2025/8 directly.
- The DataverseNL DOI's licence and whether it is openly downloadable without a login is **[not verified]**.

---

## 5. Eurostat — free, keyless API and verified dataset codes

### Takeaway
The Eurostat dissemination/statistics API at `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{dataset}` is **live, free, keyless and returns JSON-stat**. I verified four relevant dataset codes against it by direct call. **DESI is not served through this API** — `desi_sk` returns 404.

### Cited Findings — all **[live-verified]** on 4 Dec 2026

**API mechanics**
- Base URL that works: `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{DATASET}?format=JSON&lang=EN&geo=NL&...`
- **No key, no registration, no auth header** — every call succeeded unauthenticated.
- Response is **JSON-stat 2.0** (`"version":"2.0","class":"dataset"`), including an `updated` timestamp and an `extension.datastructure` block with the SDMX DSD id/version.
- Dimension filtering works as plain query params (`geo=NL`, `unit=PC_EMP`, `nace_r2=J`, `s_adj=NSA`, `sizeclas=TOTAL`) and `lastTimePeriod=N` gives the N most recent periods — ideal for an agent that wants "the latest figure" cheaply.

**Verified dataset codes**
| Code | Label returned by the API (verbatim) | `updated` | Latest period returned |
|---|---|---|---|
| `isoc_sks_itspt` | Employed information and communications technology (ICT) specialists | 2026-04-17 | **2025** |
| `isoc_sks_itsps` | Employed information and communications technology (ICT) specialists by sex | 2026-04-17 | 2025 |
| `jvs_q_nace2` | Job vacancy statistics by NACE Rev. 2 activity - quarterly data (2001-2025) | 2026-03-20 | 2025-Q4 |
| `jvs_a_rate_r2` | Job vacancy rate by NACE Rev. 2 activity - annual data (2008-2025) | 2026-03-20 | 2025 |
| `lfsa_egan22d` | Employed persons by detailed economic activity (NACE Rev. 2 **two-digit level**) (2008-2026) | 2026-10-30 | 2025 |
| `isoc_sk_dskl_i21` | (HTTP 200; label not captured) | — | — |
| `educ_uoe_grad02` | (HTTP 200; graduates — education pipeline) | — | — |
| `desi_sk` | **HTTP 404 — does not exist in this API** | — | — |

- **Actual Dutch value verified:** `isoc_sks_itspt`, `geo=NL`, `unit=PC_EMP` → **NL ICT specialists as % of total employment: 2023 = 6.9, 2024 = 7.0, 2025 = 7.2**. (Live payload: `"value":{"0":6.9,"1":7.0,"2":7.2}` with `time` categories 2023/2024/2025.)
- `jvs_q_nace2` accepts `nace_r2=J` ("Information and communication") for `geo=NL` — the dimension is present and the quarterly structure covers 2025-Q1..Q4. My probe used `indic_em=JOBRATE` which returned an **empty `indic_em` category**, i.e. **`JOBRATE` is not a valid code for this dataset** — the correct `indic_em` code must be read from the dataset's own dimension list first. **Do not hard-code `JOBRATE`.**
- **`lfsa_egan22d` is the key one for SBI/NACE 62-63**: it is explicitly at **NACE two-digit level**, so it should carry J62 and J63 for NL — something CBS open data does **not** offer for vacancies. **[not verified]** that NL J62/J63 cells are populated (I did not fetch the nace_r2 code list).
- Eurostat data reuse: **[not verified]** — I did not fetch the Eurostat copyright page in this session. Eurostat's standard policy is free reuse with source acknowledgement, but **treat the exact licence wording as unverified** and check `https://ec.europa.eu/eurostat/about-us/policies/copyright` before citing it.
- Eurostat **rate limits: [not verified]** — the Getting-started wiki page could not be read (it 307-redirects to `webgate.ec.europa.eu`, which returned empty content to the fetcher).

**DESI**
- DESI is **not retrievable** from the Eurostat dissemination API under `desi_sk` (404). **[live-verified]**
- **[not verified]** where DESI currently lives. Since the Digital Decade reframing, DESI indicators are published through the Commission's digital-decade portal rather than Eurostat's dataset tree. **Do not invent a DESI dataset code.**

### Inferences
- Eurostat is the **easiest keyless wire-up of all sources** and the **only** one giving NACE 2-digit (62/63) employment for NL in a machine-readable form.
- Eurostat's lag is the trade-off: ICT-specialist share is annual with ~1-year lag (2025 figure published Apr 2026); CBS gives you quarterly/monthly.

### Gaps
- Eurostat licence text and rate limits not verified in this session.
- Correct `indic_em` code for the job vacancy *rate* within `jvs_q_nace2` not determined.
- No verified DESI access path.

---

## 6. data.overheid.nl and the EU Open Data Portal

### Takeaway
**data.overheid.nl runs a standard, keyless CKAN API that works**, but it holds very little useful on ICT labour demand — mostly CBS microdata stubs under a *closed* licence and stale municipal studies. The EU Open Data Portal search API responds, but I found nothing ICT-labour-specific through it.

### Cited Findings
- **[live-verified]** data.overheid.nl exposes CKAN at `https://data.overheid.nl/data/api/3/action/package_search?q=...&rows=N` — keyless, returns JSON with `result.count` and full `resources[]` including `license_id` and EU file-type URIs.
- **[live-verified]** `q=ICT+arbeidsmarkt` returned **count = 4**, of which three are **CBS Microdata** records licensed `http://standaarden.overheid.nl/owms/terms/geslotenlicentie` — i.e. **a closed licence, not open data**, and with **empty `resources` arrays** (metadata only, no files). The fourth was "Monitor aansluiting onderwijs arbeidsmarkt, tussenmeting 2015" (Gemeente Den Haag), **CC0 1.0**, with CSV/JSON/XLSX/RDF resources — but it is from **2015** and is a municipal study, not a national statistic.
- **[live-verified]** `q=spanningsindicator` → **count = 0**. `q=organization:uitvoeringsinstituut_werknemersverzekeringen` → **count = 0** (note: this may be a query-syntax artefact; UWV *does* have an [organisation page](https://data.overheid.nl/community/organization/uitvoeringsinstituut_werknemersverzekeringen) on the portal, so the correct call is probably `fq=organization:...` rather than `q=`).
- Datasets confirmed present on data.overheid.nl and relevant: [UWV open match data](https://data.overheid.nl/dataset/uwv-open-match-data) (CC-BY 4.0, ZIP, stale since 2023), [UWV beroepenkaart data](https://data.overheid.nl/dataset/uwv-beroepenkaart-data), [Groningen basisset regionale arbeidsmarktinformatie](https://data.overheid.nl/dataset/groningen-basisset-regionale-arbeidsmarktinformatie), [24468 Werkzoekenden; beroep, regio](https://data.overheid.nl/dataset/24468-werkzoekenden--beroep--regio).
- Some data.overheid.nl entries advertise "an API with JSON output" — but in the case checked this was simply a **pass-through to CBS's own OData API**, i.e. CBS data re-listed, not a new source. — [UWV open data search result context](https://data.overheid.nl/nl/dataset/uwv-open-match-data)
- **[live-verified]** EU Open Data Portal: `GET https://data.europa.eu/api/hub/search/search?q=ICT%20employment%20Netherlands&limit=3` returned **HTTP 200** — the search API is live and keyless. **I did not inspect the result payload**, so **[not verified]** whether it surfaces anything beyond re-published Eurostat/CBS records.

### Inferences
- data.overheid.nl is best treated as a **discovery/catalogue layer**, not a data source: its genuinely useful ICT-labour entries either point back at CBS OData or are stale UWV ZIPs.
- The EU Open Data Portal is almost certainly redundant with Eurostat for this use case.

### Gaps
- No government **ICT inhuur** (IT contractor spend) open dataset was found. Rijksoverheid publishes inhuur figures in the Jaarrapportage Bedrijfsvoering Rijk, but whether a machine-readable version exists is **[not verified]**.
- EU ODP result quality unassessed.

---

## 7. Other: NLdigital, CA-ICT / HCA ICT, Techleap, SEO, Dutch Digitalisation Strategy

### Takeaway
This tier is **free-to-read PDFs and press releases, with no machine-readable distribution at all**. The most recent full-scale ICT labour-market study I could identify is from **2021**. 2026 output is news items and policy documents, not datasets.

### Cited Findings
- **Most recent comprehensive study found: "Arbeidsmarktonderzoek ICT" (2021)**, produced with **CA-ICT and NLdigital**, themes: leven lang ontwikkelen, meer digitale vaardigheden. — [Dutch IT Channel, 30 Sep 2021](https://www.dutchitchannel.nl/news/173201/arbeidsmarktonderzoek-ict-leven-lang-ontwikkelen-meer-digitale-vaardigheden)
- **NLdigital 2024 alarm:** NLdigital reported the number of ICT-ers **falling** and called it a warning sign. — [Computable, 28 May 2024](https://computable.nl/2024/05/28/aantal-icters-daalt-nldigital-slaat-alarm)
- **NLdigital, Feb 2026:** an NLdigital board member called a **fall in student intake of just over 3%** a "wake-up call" and argued only joint public-private initiatives can expand intake. — [Dutch IT Channel, 14 Feb 2026](https://www.dutchitchannel.nl/news/726187/it-kloof-groeit-instroom-studenten-daalt-met-ruim-3)
- **HCA ICT + NLdigital are launching a "Pact voor Digitaal Talent"** with cross-sector employers; NLdigital deputy director René Corbijn argues employers' emphasis on experience excludes young professionals and career changers. Date of this item **[not verified]**. — surfaced via search; primary page not fetched.
- **CA-ICT procurement (ESF+), tender notice Dec 2025**, bid deadline **1 February 2026**, project runs to **31 December 2027**, training for vulnerable workers and jobseekers in the ICT labour market. — [TenderNed publication 405089](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/405089/documenten/13464875/content)
- An **"Evaluatie menselijk kapitaal"** document was submitted to the Eerste Kamer dated **10 July 2026** — [eerstekamer.nl](https://www.eerstekamer.nl/nonav/overig/20260710/evaluatie_menselijk_kapitaal/document); related Kamerstuk **kst-26643-1164** — [officielebekendmakingen.nl](https://zoek.officielebekendmakingen.nl/kst-26643-1164.pdf). Contents **[not verified]**.
- **"Krapte digitale arbeidsmarkt blijft"** industry-wire item — [Emerce](https://www.emerce.nl/wire/krapte-digitale-arbeidsmarkt-blijft). Date and figures **[not verified]**.
- **EURES (older, 2020):** estimated **1.6 million ICT vacancies to be filled between 2018 and 2030** EU-wide, with demand shifting from technical ICT skills toward sector knowledge and soft skills. This is **EU-wide, 2020 vintage, and pre-dates everything else here** — flag it as dated if used. — [EURES: Future of work – ICT professionals](https://eures.europa.eu/future-work-ict-professionals-2020-09-25_nl)

### Inferences
- None of this tier is wireable. Treat it as **qualitative colour / narrative corroboration** that a human adds, with a citation to a PDF — not as an agent data feed.
- The absence of a post-2021 comprehensive NLdigital/CA-ICT labour study is itself notable: the quantitative baseline for "the Dutch ICT labour market" is now effectively CBS + UWV, not the industry bodies.

### Gaps
- **Techleap:** no Techleap labour-market dataset or report surfaced in my searches. **[not verified]** whether Techleap publishes anything relevant and machine-readable.
- **SEO Economisch Onderzoek:** no relevant ICT-labour publication surfaced. **[not verified]** — SEO reports are generally free PDFs but I found no ICT-labour title.
- **Dutch Digitalisation Strategy / Nederlandse Digitaliseringsstrategie:** no current document located in this session. **[not verified]**
- NLdigital's and HCA ICT's own websites were **not fetched directly** — the "Pact voor Digitaal Talent" and any 2026 research outputs remain unconfirmed at source.

---

## 8. Practical answer: what can be wired into a Python agent in under an hour, keyless and contract-free?

### Takeaway
**Three sources clear the bar: CBS OData (v3 and/or v4), the Eurostat dissemination API, and the data.overheid.nl CKAN API.** Everything else is download-and-parse or PDF-only. CBS plus Eurostat alone covers vacancies, ICT headcount, wages and the EU benchmark, all keyless and all CC-BY-or-better.

### Tier 1 — keyless HTTP JSON, wireable in minutes **[all live-verified]**

| Source | Endpoint | Key? | Limit | Licence | Lag |
|---|---|---|---|---|---|
| **CBS OData v3** | `https://opendata.cbs.nl/ODataApi/odata/{id}/TypedDataSet` + `ODataCatalog/Tables` for discovery | none | 10,000 cells/request | CC BY 4.0 | monthly table ~1 wk; quarterly ~1 mo |
| **CBS OData v4** | `https://datasets.cbs.nl/odata/v1/CBS/{id}/Observations` | none | 100,000 cells/request, `@odata.nextLink` paging | CC BY 4.0 | same |
| **Eurostat** | `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{code}?format=JSON&geo=NL` | none | not documented | reuse w/ attribution *(wording unverified)* | annual, ~12 mo |
| **data.overheid.nl CKAN** | `https://data.overheid.nl/data/api/3/action/package_search?q=...` | none | not documented | per-dataset | n/a (catalogue) |

**Recommended minimum viable set, with the exact IDs:**
1. `85843NED` — Personeelsindicator by SBI, **monthly**, latest Nov 2026. Fastest-moving sector signal available.
2. `83599NED` — Openstaande vacatures by SBI 2008 + regio, **quarterly**, latest 2026 Q3, sector J available, provincial breakdown available.
3. `86320NED` — Werkzame beroepsbevolking by beroep, **quarterly**, latest 2026 Q3, with six distinct ICT occupation codes.
4. `85663NED` — Cao-lonen index (2020=100), **monthly**, updated 2026-12-03.
5. `80567ned` — Vacaturegraad (vacancy rate) by SBI 2008, quarterly to 2026 Q3.
6. Eurostat `isoc_sks_itspt` (NL ICT specialists % of employment: 6.9 / 7.0 / 7.2 for 2023/24/25) and `lfsa_egan22d` (NACE 2-digit → the only route to 62/63).

### Tier 2 — free but requires scheduled download + parse (hours, not minutes)
- **UWV spanningsindicator / vacaturemarkt / GWU dataset files** — quarterly (spanning) or monthly third-Thursday (others), BRC 2014 occupation codes, regional. No API, no published licence, **series broke in Dec 2025**.
- **UWV Open Match Data** ZIPs — CC-BY 4.0, 4-digit postcode × ~3,200 occupations, but **stale since May 2023**.

### Tier 3 — manual, PDF, annual
- **ROA-R-2025/8** (to 2030, 112 beroepsgroepen) + regional companion; AIS web tool; DataverseNL DOI `10.34894/DVQTOG`.
- **NLdigital / CA-ICT / HCA ICT / EURES** — narrative only.

### What each adds that job postings alone cannot

- **Denominator and saturation.** `86320NED` gives the ICT-occupation *headcount* (and `85843NED` the sector employment indicator). Without it, a vacancy count is a number with no base — you cannot tell a growing market from a churning one. Postings have no denominator.
- **Unbiased vacancy ground truth.** `83599NED` / `80472ned` / `80567ned` are a statistical survey of *all* open vacancies including those never posted online. Scraped postings systematically over-count aggregator duplicates and agency re-posts and under-count hidden/internal hiring. CBS gives the correction factor.
- **Supply side.** UWV WW-from-ICT (6,400 in July 2026) and GWU registered jobseekers measure *available candidates*. Postings measure only demand; tension is demand ÷ supply. The UWV spanningsindicator is the only ready-made ratio.
- **Price, not just volume.** `85663NED` (monthly CAO index) and `86355NED` (hourly wage by occupation) give wage pressure. Salary fields in postings are sparse, self-reported, and often ranges or absent entirely.
- **Contracting structure.** The `Zelfstandigen` tables plus `86369NED`/`86370NED` (ICT-gebruik bij zzp'ers) quantify the zzp share — central to the Dutch IT market and invisible in postings, which do not reliably distinguish employment from interim.
- **Pipeline and lead indicators.** `educ_uoe_grad02` (Eurostat graduates) and the NLdigital student-intake signal (−3% in Feb 2026) are 3-5 year leading indicators of supply. Postings are purely contemporaneous.
- **International benchmark.** Eurostat `isoc_sks_itspt` places NL (7.2% of employment in 2025) against EU peers using an identical definition. No posting source offers comparable cross-border normalisation.
- **Forecast.** ROA to 2030 gives direction of travel, and the ROA/UWV "ICT becomes *less* krap to 2030" finding is a direct, citable counterweight to a scrape that only sees current demand.

### Inferences
- A defensible architecture: **CBS as the spine** (it is the only free, keyless, frequently-updated, explicitly CC-BY, occupation-level Dutch source), **Eurostat as the benchmark and the only 2-digit NACE route**, **UWV as a scheduled file ingest for tension**, and **ROA as an annual manual forecast layer**.
- Because every number must be citable, prefer CBS/Eurostat for anything quoted: both expose a machine-readable `Modified`/`updated` timestamp per table, so the agent can cite "CBS table 83599NED, retrieved {date}, last updated 2026-10-30" automatically.

### Gaps
- **The single biggest unresolved gap for this use case: no free, machine-readable source gives Dutch open vacancies at SBI 62/63.** CBS stops at sector J; Eurostat's `lfsa_egan22d` gives 2-digit *employment* but not vacancies. SBI-62/63 vacancy counts would have to be modelled, not measured.
- No verified licence statement covering UWV's dashboard dataset downloads.
- No verified DESI access path, no verified Eurostat rate limits, no verified Eurostat licence wording.
