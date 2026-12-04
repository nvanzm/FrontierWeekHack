# Dutch public tenders and IT contracting/freelance assignment ("inhuuropdrachten") data sources

> Research date: **2026-12-04**. All endpoint behaviour marked "verified live" was tested by direct HTTP call on that date.
> Design rule applied throughout: **"has a usable API / open dataset" is kept strictly separate from "would require scraping"**.

---

## Q1. TenderNed — is there an official open-data API or bulk download? What is the real `TENDERNED_API_URL`?

### Takeaway
TenderNed has **three distinct access routes**, and the project's placeholder should point at the **unauthenticated JSON web service `https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties`** — it is free, needs no key, and returned HTTP 200 on live test. The *official* credentialed XML API exists but is **closed to new applicants right now**, and the CC0 bulk JSON/XLSX dumps are the best route for history. Critically, **the public endpoint cannot filter by CPV server-side** (verified), so an IT filter must be applied client-side.

### Cited Findings

**Route A — public JSON web service (FREE API, no registration) — RECOMMENDED**
- Endpoint: `https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties?page=0&size=100` — **verified live 2026-12-04: HTTP 200, `application/json;charset=UTF-8`, no auth header, no API key, no registration.** Listed as an official resource ("TNS publicatie webservice") on the dataset record — [data.overheid.nl: Aankondigingen van overheidsopdrachten - TenderNed](https://data.overheid.nl/dataset/aankondigingen-van-overheidsopdrachten---tenderned)
- Detail endpoint: `https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/{publicatieId}` — **verified live: HTTP 200, unauthenticated.**
- Atom/RSS feed: `https://www.tenderned.nl/papi/tenderned-rs-tns/rss/laatste-publicatie.rss` — listed on the same dataset record; verified by a parallel researcher as HTTP 200, `application/atom+xml`, `<atom:title>TenderNed NL : Laatste Publicaties</atom:title>`.
- **Exact access limit — page size is capped at 100.** `size=101` and `size=200` both return **HTTP 400** with the literal body `[PARAMETER][findPublications.arg1][must be less than or equal to 100][101]`. `size=100` returns 100 records. (verified live)
- **Corpus size: `totalElements` = 147,870–147,899** across calls minutes apart (it drifts because publications are added live). (verified live)
- Pagination is Spring Pageable: response carries `first`, `last`, `totalElements`, `totalPages`, `size`, `numberOfElements`, `number`. (verified live)
- **Working filter parameters (verified live):** `publicatieDatumVanaf=YYYY-MM-DD` (→ 2,906 records since 2026-11-01) and `publicatieDatumTotEnMet=YYYY-MM-DD`. Combined `publicatieDatumVanaf=2026-01-01&publicatieDatumTotEnMet=2026-12-04` → **26,543 publications in 2026 YTD**.
- **⚠️ CPV FILTERING IS BROKEN / NON-FUNCTIONAL — verified live.** `cpvCode=72000000`, `cpvCode=45000000` and `cpvCode=48000000` ALL return the **identical** `totalElements` of 147,870, i.e. the same as no filter at all. Spot-checking the returned records' detail pages confirms they do not match the requested CPV: under `cpvCode=72000000` the top hits had CPVs `['30200000','32250000','72100000']`, `['79000000','79210000']` and `['79997000']`. The parameter name *is* recognised (passing `cpvCodes=72` returns `{"message":"The parameter [cpvCode] is not valid. The CPV code didn't match the expected format."}`), but it has no filtering effect.
- **No keyword search.** `zoekwoord=software` and `trefwoord=software` both return the unfiltered 147,899 total. (verified live)
- **CPV data IS available, but only on the detail endpoint.** `/v2/publicaties/{id}` returns `cpvCodes: [{"isHoofdOpdracht": true, "code": "45200000", "omschrijving": "..."}, ...]` — including the main/secondary flag. The **list** endpoint does not include CPV at all. (verified live)
- List-endpoint fields (verified live): `publicatieId`, `publicatieDatum`, `typePublicatie{code,omschrijving}`, `aanbestedingNaam`, `opdrachtgeverNaam`, `sluitingsDatum`, `sluitingsDatumMarktconsultatie`, `aantalDagenTotSluitingsDatum`, `procedure`, `typeOpdracht`, `digitaal`, `europees`, `publicatiecode`, `publicatiestatus`, `isVroegtijdigeBeeindiging`, `opdrachtBeschrijving` (full free text).
- Detail-endpoint fields (verified live): adds `cpvCodes`, `kenmerk`, `referentieNummer`, `aankondigingCode`, `formType`, `juridischKaderCode`, `nationaalOfEuropeesCode`, `opdrachtAardCode`, `procedureCode`, `isGegund`, `isGeimporteerd`, `isVroegtijdigBeeindigd`, `aanvangOpdrachtDatum`, `voltooiingOpdrachtDatum`, `plaatsVanUitvoeringDienstenAndere`, `trefwoord1`, `urlDigitaalSysteem`, `links`, `publicatieIDLaatsteRectificatie`.
- **⚠️ Stability warning, quoted from the official dataset record:** the TNS web service *"kan zonder voorafgaande kennisgeving gewijzigd worden"* (can be changed without prior notice) — [data.overheid.nl](https://data.overheid.nl/dataset/aankondigingen-van-overheidsopdrachten---tenderned)

**Route B — official credentialed XML API (FREE but currently CLOSED to new applicants)**
- Documentation (Swagger UI): `https://www.tenderned.nl/info/swagger/` — **verified live: the page is client-side rendered and returns only the title "Swagger UI" to any non-JS fetcher.** The spec is not readable without a browser. The dataset record states *"De instructie van de XML API wordt bij elke release automatisch geüpdatet"* — [data.overheid.nl](https://data.overheid.nl/dataset/aankondigingen-van-overheidsopdrachten---tenderned)
- Access: *"Om onze API te gebruiken, heeft u een gebruikersnaam en wachtwoord nodig. Vraag deze aan via functioneelbeheer@tenderned.nl."* — [data.overheid.nl](https://data.overheid.nl/dataset/aankondigingen-van-overheidsopdrachten---tenderned); restated on the TenderNed page as *"Als u de TenderNed API wilt gebruiken, dan heeft u een gebruikersnaam en wachtwoord nodig."* — [TenderNed: Datasets aanbestedingen](https://www.tenderned.nl/cms/aanbesteden-in-cijfers/datasets-aanbestedingen)
- **🚩 BLOCKER, quoted verbatim: *"Wegens aanpassingen in de werkwijze worden nieuwe aanvragen tot de XML API voorlopig niet verwerkt."*** New requests go on a waiting list said to take several months — [TenderNed: Datasets aanbestedingen](https://www.tenderned.nl/cms/aanbesteden-in-cijfers/datasets-aanbestedingen)
- Code example: [github.com/tenderned-analyse/code-example-tn-xml-api](https://github.com/tenderned-analyse/code-example-tn-xml-api) (eForms only).
- A parallel researcher reports the XML API is TED-XSD-based and covers publications from 4 April 2018 onward, with some confidential fields filtered — *this detail is second-hand and I could not confirm it against the (JS-only) Swagger page.*

**Route C — open bulk datasets (FREE, CC0, no registration) — best for history**
- Landing page: [TenderNed: Datasets aanbestedingen](https://www.tenderned.nl/cms/aanbesteden-in-cijfers/datasets-aanbestedingen). Covers market consultations, prior information notices, contract notices, rectifications, award notices, early terminations and modifications. Updated **every six months**.
- XLSX: 2010–2015 (17.32 MB) `https://www.tenderned.nl/cms/sites/default/files/2025-03/Dataset_TenderNed_2010_2015.xlsx`; 2016–2020 (52.24 MB) `https://www.tenderned.nl/cms/sites/default/files/2026-06/Dataset_Tenderned%202016-01-01-2020-12-31.xlsx`; 2021–2026Q3 (88.68 MB) `https://www.tenderned.nl/cms/sites/default/files/2026-10/Dataset_Tenderned-compleet-2021-01-01-2026-10-01.xlsx`
- JSON, one file per year 2016–2025 plus 2026 Q1–Q3, e.g. 2025 (110.16 MB) `https://www.tenderned.nl/cms/sites/default/files/2026-07/Dataset_Tenderned-2025-01-01-2025-12-31.json`
- **⚠️ The URL path contains a publication-month folder (`/2026-07/`, `/2026-10/`) that changes on every refresh — do not hardcode these; read them off the landing page.**

**Licence and legal position**
- **Licence: CC-0 1.0 (public domain dedication)**, access rights "Public", stated on the official dataset record for every TenderNed distribution — [data.overheid.nl](https://data.overheid.nl/dataset/aankondigingen-van-overheidsopdrachten---tenderned). The data owner/publisher of record is **PIANOo**.
- robots.txt: `https://www.tenderned.nl/robots.txt` **302-redirects to** `https://www.tenderned.nl/cms/robots.txt` (verified live). That file has `User-agent: *` and disallows only CMS plumbing — `/cms/admin/`, `/cms/user/login`, `/cms/user/register`, `/cms/search/`, `/cms/node/add/`, `/core/`, `/profiles/`, `/admin/`, etc. **It does NOT disallow `/papi/` or `/aankondigingen/`.** Sitemaps are advertised for `/cms/`, `/aankondigingen/overzicht/` and `/uea/`.
- Terms of use ([gebruiksvoorwaarden](https://www.tenderned.nl/cms/nl/over-deze-site/gebruiksvoorwaarden)) are **silent on scraping, crawling, robots and automated access** — no such clause exists. They state *"Alle aankondigingen op het aankondigingenplatform zijn openbaar"* and *"De openbare gegevens uit de aankondigingen zijn ook beschikbaar als dataset."* The IP clause says rights *"berusten bij de Staat der Nederlanden"* and that use of the **beeldmerk** (logo) requires *"voorafgaande schriftelijke toestemming van TenderNed"*. No licence is named on that page — the CC0 statement lives on data.overheid.nl.

### Inferences
- The right value for `TENDERNED_API_URL` is **`https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties`**. It is a documented resource on the government's own open-data record, needs no key, and works today. It is *not* branded "the TenderNed API" — that name belongs to the credentialed XML service — so the variable is best renamed or commented to avoid confusion.
- Because the public endpoint has **no working CPV filter and no keyword search**, an IT-demand pipeline must either (a) page the list endpoint by date and classify on `aanbestedingNaam` + `opdrachtBeschrijving` text, or (b) page the list and then call the detail endpoint per publication to read true `cpvCodes`. Option (b) costs one extra request per record — at 100/page and ~26.5k publications/year that is ~265 list calls plus ~26.5k detail calls for a full year, so for a demo, date-bound (b) over a short window, or the bulk JSON for history, is the practical shape.
- This is an **API/open-dataset route, not scraping** — it satisfies the project's "no scraping, APIs only" rule cleanly, and the CC0 licence removes reuse risk.
- The XML API being closed to new applicants means any design that assumes credentialed access is **not deliverable on a hackathon timescale**, and probably not within months.

### Gaps
- The TenderNed Swagger spec contents (parameter list, auth scheme, full field set of the credentialed XML API) — **not verified**, the page is JS-rendered and the underlying OpenAPI JSON URL was not discovered.
- **No published rate limit for `/papi/` could be found — not verified.** Only the page-size cap of 100 is documented by the server's own error.
- Whether any *other* query parameter on `/v2/publicaties` does filter usefully (only date params were found to work) — I tested `cpvCode`, `cpvCodes`, `zoekwoord`, `trefwoord`, `typeOpdracht`, `typeOpdrachtCode`, `sort`; routes `/v2/publicaties/zoeken` and `/v2/cpv` return 404. A full parameter list is **not verified**.
- Whether contract values/budgets are present in the bulk datasets — the detail API exposes no value field, and third-party tooling reports TenderNed rarely populates contract value. **Not verified first-hand.**

---

## Q2. TED (Tenders Electronic Daily) — current API version, cost, limits, NL and CPV filtering, bulk exports

### Takeaway
**TED API v3 is current, free, and needs no API key for published notices — verified live.** `POST https://api.ted.europa.eu/v3/notices/search` works anonymously; hard limits are **250 notices per page** and a **15,000-record pagination window**. Dutch filtering via `buyer-country IN (NLD)` and IT filtering via `classification-cpv` both work, and CPV queries **auto-expand down the hierarchy**. Usable history starts around 2016, not earlier.

### Cited Findings

**Version, endpoint, auth**
- **Current version is TED API 3.0 (v3)**, with "one unified version number for all APIs"; URL pattern `https://api.ted.europa.eu/{api-version}/{resource}/{action}`; Swagger at `https://api.ted.europa.eu/swagger` — [TED API docs](https://docs.ted.europa.eu/api/latest/index.html)
- Six APIs exist: Conversion, Developer Operations, Publication, Search, Validation, Visualisation — [TED API docs](https://docs.ted.europa.eu/api/latest/index.html)
- **No API key for published notices.** "The Search API does not require a key"; anonymous access covers services handling published notices, while endpoints for *unpublished* notices need a key in the request header — [TED API docs](https://docs.ted.europa.eu/api/latest/index.html). Restated as "does not require authentication" — [TED Search API](https://docs.ted.europa.eu/api/latest/search.html)
- **v2 is NOT yet deprecated:** it "will remain supported until version 4 becomes available", with v4 plans announced in advance — [TED API docs](https://docs.ted.europa.eu/api/latest/index.html)
- Endpoint: `POST /v3/notices/search` — [TED Search API](https://docs.ted.europa.eu/api/latest/search.html). **Verified live 2026-12-04: anonymous POST returned HTTP 200 with real 2026 Dutch notices.**
- Working request body (verified live): `{"query": "...", "fields": ["publication-number","notice-title","buyer-name","classification-cpv","publication-date"], "page": 1, "limit": 250, "scope": "ALL"}`. Response carries `notices`, `totalNoticeCount`, `iterationNextToken`, `timedOut`, and per-notice `links` to XML/PDF/HTML in all 24 EU languages.

**Exact limits (all verified live by triggering the server's own errors)**
- **Max page size = 250.** `limit: 300` → `{"message":"Value (300) of parameter 'limit' exceeds maximum allowed value (250)","error":{"type":"SEARCH_EXCEEDS_MAX_LIMIT","limit":300,"maxLimits":250}}`. `limit: 250` returns exactly 250 notices.
- **Max pagination window = 15,000 (page × limit).** `page: 61, limit: 250` → `{"message":"Value (15250) of parameter 'Window size (page x limit)' exceeds maximum allowed value (15000)","error":{"type":"SEARCH_WINDOW_TOO_WIDE","windowSize":15250,"maxResultWindow":15000}}`. To go beyond 15,000 you must slice the query (e.g. by date) or use `iterationNextToken`.
- **No rate-limit headers are returned.** A live response's full headers contain **no `RateLimit-*`, `X-RateLimit-*` or `Retry-After`** — only CloudFront/security headers. (verified live)
- **Published fair-usage limits exist but are site-wide, not API-specific:** **600 notice views/downloads per IP in under 6 minutes; 700 HTTP requests in the last minute; 3 concurrent downloads** of daily/monthly packages — [TED fair usage policy](https://ted.europa.eu/en/fair-usage-policy-on-ted), restated on [Developers' corner for reusers](https://ted.europa.eu/en/simap/developers-corner-for-reusers). The Publications Office "strongly recommends that technical users must use the public API". Their 2025 reusers Q&A confirms limits exist without giving API-specific numbers: "we put some limits to protect the system" — [OP TED reusers Q&A 2025](https://op.europa.eu/en/web/ted-reusers-workshops/questions-and-answers-2025)
- **Query syntax caveat (verified live):** `SORT BY publication-date ASC` inline in `query` is a **syntax error** (`QUERY_SYNTAX_ERROR`). Sorting is not expressed inside the expert query string.

**Dutch + IT filtering — verified working**
- Working expert query (verified live): `classification-cpv IN (72000000) AND buyer-country IN (NLD) AND publication-date >= today(-365)`
- `buyer-country IN (NLD)` uses the **3-letter ISO code**, not `NL`. All-time NL notice count: **185,414**. (verified live)
- Date helpers `today(-N)` and absolute `publication-date >= 20260101` both work. (verified live)
- Field docs point to the TED Expert Search page; place of performance is hierarchical (NUTS) and business sectors are hierarchical (CPV) — [TED Search API](https://docs.ted.europa.eu/api/latest/search.html)

**History depth — verified live, NL notices per calendar year**
| Year | NL notices |
|---|---|
| 2014 | **0** |
| 2016 | 1,235 |
| 2018 | 15,491 |
| 2020 | 16,573 |
| 2022 | 18,665 |
| 2024 | 21,545 |
| 2026 (YTD) | 22,085 |

A 2010 full-year query returned `totalNoticeCount: 0`.

**Bulk XML / CSV exports (FREE, no registration)**
- **Monthly and daily XML packages:** UI at [ted.europa.eu/en/simap/xml-bulk-download](https://ted.europa.eu/en/simap/xml-bulk-download); direct patterns `https://ted.europa.eu/packages/monthly/{yyyy-n}` and `https://ted.europa.eu/packages/daily/{yyyynnnnn}`. Verified by a parallel researcher as **`.tar.gz` archives of XML** (`Content-Type: application/gzip`), serving HTTP 200 with real payloads **back to 1993-01** (e.g. 2024-01 = 291,615,691 B). ⚠️ The data.europa.eu metadata says monthly collections start "from January 2011" — **contradicted by the live server.**
- **No registration:** "There is no need to sign in to download the daily or monthly packages" — [TED ODS docs](https://docs.ted.europa.eu/ODS/latest/reuse/download-xml.html). ⚠️ The data.europa.eu description still says "for registered users" — that text is stale.
- Update cadence: daily edition Mon–Fri, daily XML package by 09:30 same day; monthly package by 09:30 on the **fifth working day** of the following month — [TED data reuse](https://ted.europa.eu/en/help/data-reuse). **FTP is discontinued.**
- **EU Open Data Portal records:** [`ted-1`](https://data.europa.eu/data/datasets/ted-1) (Publications Office, accrual *daily*) is a **pointer record with no download URLs**; [`ted-csv`](https://data.europa.eu/data/datasets/ted-csv) (DG GROW, accrual *annual*) holds the tabular exports.
- **TED CSV per-year ZIPs:** `https://data.europa.eu/api/hub/store/data/ted-contract-notices-{YYYY}.zip` and `ted-contract-award-notices-{YYYY}.zip`, **years 2006–2023** plus 2018–2023 bundles and `ted-veat.zip`. **⚠️ Coverage ends at 2023 — the CSV subset is frozen/lagging; several distributions are explicitly marked "deprecated version of the data: for reference only".**
- **Licence (layered)** — [TED legal notice](https://ted.europa.eu/en/legal-notice): procurement notices in the OJ S are freely reusable commercially and non-commercially under **Decision 2011/833/EU**; editorial content is **CC BY 4.0**; system metadata is **CC0 1.0**. data.europa.eu records the distribution licence as "European Commission reuse notice" (COM_REUSE).

### Inferences
- TED is a **free API with no signup friction at all** — zero registration, zero key, immediately callable from a hackathon script. It is the lowest-friction EU-level source by a wide margin.
- The 15,000-record window plus 250/page cap means any full-history pull must be **sliced by date**; a one-year NL+CPV72 slice (2,463 records) fits comfortably inside the window, so year-by-year slicing is the natural pagination strategy.
- The 2014=0 / 2016=1,235 / 2018=15,491 ramp suggests the v3 search index does **not** carry pre-2016 notices and only reaches steady state from ~2018. Treat **2018+** as the reliable history floor for the search API; use the bulk XML packages if deeper history is genuinely needed.
- Since no `RateLimit-*` headers are returned, any client must use **blind exponential backoff** — there is no machine-readable quota signal to react to.

### Gaps
- **No numeric rate limit specific to `api.ted.europa.eu` is published anywhere — not verified.** The 600/6min, 700/min and 3-concurrent figures are framed as site-wide fair-usage limits, not API quotas.
- The exact first date present in the v3 search index (I probed at year granularity: 2014 = 0, 2016 = 1,235) — **not verified** to the month.
- The TED SPARQL endpoint URL, and the Open Data Service's licence/coverage/registration terms — **not verified**; [data.ted.europa.eu](https://data.ted.europa.eu/) exists but the bare endpoint URL is not published on its docs pages.
- Whether `scope: "ALL"` vs other scope values changes the result set materially — **not verified**.

---

## Q3. How well do CPV 72xxxxxx / 48xxxxxx work as an "IT demand" filter?

### Takeaway
They work well **on TED** — CPV queries auto-expand down the hierarchy, so a single division-level code captures the whole branch, and NL IT volumes are healthy (~2,400 CPV-72 notices/year). They work **badly on TenderNed's public API**, where the CPV filter is non-functional and CPV is only reachable on the per-record detail call.

### Cited Findings
- **CPV queries on TED are hierarchical — verified live.** `classification-cpv IN (72000000)` for NL over 365 days returns **2,463**; `classification-cpv IN (72000000 72500000)` returns **2,463** (identical); `classification-cpv IN (72500000)` alone returns **132**. Since adding the child code changes nothing, the **132 are already inside the 2,463** — the division-level code expands to its subcodes. This matches the docs' statement that business sectors are hierarchical — [TED Search API](https://docs.ted.europa.eu/api/latest/search.html)
- **NL notice volume by CPV division, last 365 days (verified live):**
  | CPV division | Meaning | NL notices / 365d |
  |---|---|---|
  | **72000000** | IT services: consulting, software development, internet, support | **2,463** |
  | **71000000** | Architectural, construction, engineering & inspection services | **2,560** |
  | **48000000** | Software package and information systems | **1,539** |
  | **30000000** | Office & computing machinery, equipment, supplies (ex. furniture/software) | **982** |
- NL CPV-72 for 2026 YTD alone: **2,291**. (verified live)
- **Notices carry multiple CPVs.** A live TenderNed detail record showed `['30200000','32250000','72100000']` for "End User en Werkplek Devices" — hardware + telecom + IT services on one notice. (verified live)
- TenderNed exposes CPV with a **main/secondary flag**: `cpvCodes: [{"isHoofdOpdracht": true, "code": "45200000", ...}, {"isHoofdOpdracht": false, "code": "45232440", ...}]`. (verified live)
- PIANOo maintains a Dutch CPV reference page — [pianoo.nl CPV-codes](https://www.pianoo.nl/nl/regelgeving/cpv-codes)

### Inferences
- **A Dutch IT consultancy should track, at division level: 72 (IT services — the core), 48 (software packages), 30 (hardware/office computing), and 71 only selectively** (71 is dominated by construction/architecture engineering, so it is a poor IT proxy despite the brief listing it — its 2,560 NL notices are mostly civil engineering, not IT). Within 72, the sub-branches that map to contracting demand are 72100000 (hardware consultancy), 72200000 (software programming/consultancy), 72220000 (systems/technical consultancy), 72300000 (data services), 72500000 (computer-related services), 72600000 (support), and 72700000 (network services). *These sub-branch mappings are from the CPV scheme itself, not separately verified by query.*
- Because CPV expands hierarchically on TED, **querying `72000000` alone is sufficient** — enumerating subcodes adds nothing and risks nothing.
- **Union of 72 + 48 + 30 ≈ 4,984 NL notices/year gross**, but the true unique figure is lower because notices carry multiple CPVs across these divisions (as the hardware example shows). De-duplicate by `publication-number`.
- CPV is an **award/notice classification, not a skills taxonomy** — it tells you a tender is "IT services" but not whether it wants a Java developer or a SAP consultant. Free-text classification over `notice-title` / `opdrachtBeschrijving` is still needed for role-level demand signal.
- On TenderNed the only workable CPV strategies are: page the bulk JSON dumps (which should carry CPV per record), or hydrate each list record via the detail endpoint. **Server-side CPV filtering is not an option.**

### Gaps
- Whether the TenderNed **bulk JSON/XLSX** files contain the `cpvCodes` array per record — **not verified** (files are 60–110 MB each and were not downloaded).
- Precise NL notice counts per CPV *sub*-code (e.g. 72200000 vs 72600000) — **not verified**; only division-level and the single 72500000 probe were run.
- How much of the 2,463 CPV-72 figure is contract *notices* (forward-looking demand) vs award notices and corrections — **not verified**; I did not break the total down by `notice-type`.

---

## Q4. Commercial inhuur/freelance marketplaces in the Netherlands

### Takeaway
**Not one of the fifteen named platforms offers a public, documented, free API.** Four of the brands no longer exist as independent sources (consolidated into Striive or Inhuurdesk). The only legitimate machine-readable feed in the whole commercial set is **Hoofdkraan's public RSS**, and its content skews SMB/creative rather than enterprise IT. Everything else would require scraping — which the project's design rule excludes — and several carry explicit anti-scraping clauses.

### Cited Findings

**Four brands are dead — the list of 15 is really ~8 operators** (redirects verified by a parallel researcher):
- `fastflex.nl` → 302 → `headfirst.nl/fastflex` → assignments on **Striive**; `between.nl` → 302→301 → `headfirst.nl/between` → **Striive**; `staffingms.com` → 301 → `headfirst.nl/staffingms` → listings on **inhuurdesk.nl**; `yacht.nl` → 301 → **randstadprofessional.nl**; `brainnet.nl` → 301 → **magnitglobal.com/nl**; `negometrix.com` → **info.mercell.com** (platform at `s2c.mercell.com`). Striive/HeadFirst/Fastflex/Between/Staffing MS are one group, "powered by Vertage" — [headfirst.nl/between](https://www.headfirst.nl/between/)

**Per-platform summary** (robots.txt verified live by me; API/ToS/volume verified by a parallel researcher):

| Platform | API status | Listings public? | robots.txt (verified live) | ToS on scraping | Rates published |
|---|---|---|---|---|---|
| **Hoofdkraan** | **No formal API, but a working public RSS feed** `https://www.hoofdkraan.nl/opdrachten/rss` — HTTP 200, RSS 2.0, exactly 100 items | Yes, fully open | `User-agent: * / Disallow: /files/` | Silent on scraping; **but clause 4.5 bans collecting users' personal data, clause 4.6 attaches a €1,000-per-event penalty** | **Yes** — budget embedded in RSS title, e.g. "budget E40-60 per uur" |
| **Inhuurdesk** | No API; fully server-rendered HTML | Yes, list + detail, no login | `User-agent: * / Disallow:` (allow all) | **Silent on scraping.** Art. 7.1: *"Het is niet toegestaan om zonder toestemming van Staffing MS content openbaar te maken buiten de Inhuurdesk"*; asserts **databankrechten** | **Yes** — *"Tarief: Max €95,00 inclusief MSP fee"* |
| **Flextender** | No API; index is AJAX-only (`admin-ajax.php`, `action=kbs_flx_searchjobs`) | Index needs AJAX; **per-ID PDF is public**: `app.flextender.nl/nologin/jobtopdf/{id}` → HTTP 200 PDF | `User-agent: * / Disallow:` (allow all) | **No clause at all** — [Inschrijfvoorwaarden FLX 2026](https://www.flextender.nl/wp-content/uploads/2026/04/Inschrijfvoorwaarden-FLX-2026.pdf), 0 hits for scrap/crawl/robot/spider | **Yes, richest** — *"Een maximum uurtarief van [€] 130,00 exclusief btw"* plus weighted award criteria |
| **Striive** | No documented API; an **undocumented CMS endpoint** `https://striive-cms.codebridge.nl/api/jobs?open=true` returns HTTP 200 JSON, no auth, `{"total":145}` | Yes, server-rendered | `User-agent: * / Disallow:` (allow all) | **⚠️ CONFLICTING DOCS.** [terms-of-use-uk](https://striive.com/nl/terms-of-use-uk) bans *"Use data mining, robots, screen scraping or similar data gathering tools"* and *"Use the Platform to build a competing product or service"*; [gebruikersvoorwaarden-nl-en](https://striive.com/en/gebruikersvoorwaarden-nl-en) is silent | Not in UI; `hourlyRateClient` present in the JSON (115, 105, 100, 123.97…) |
| **Mercell / Negometrix** | **Paid, sales-gated only.** Monitoring API is *"available exclusively to Business Plus subscribers"* as a *"premium add-on"*, contact support — [Mercell docs](https://mercell.atlassian.net/wiki/spaces/MTBLT/pages/197595660289/API+Integration+Monitoring+Profile+Results). **No price published.** `developer/api.mercell.com` → NXDOMAIN | EU locales public; **NL tenders are an Angular SPA on `s2c.mercell.com` serving an empty shell** | 404 for negometrix.com; mercell.com allow-all bar 9 specific pages | **Not verified** — binding docs gated behind trust.mercell.com access request | Not verified |
| **Freelance.nl** | API exists but **inbound-only and login-gated** ("Plaats opdrachten direct vanuit je eigen systeem via onze API koppeling"); no docs | **Teaser only while open**; full text only once closed | **⚠️ `User-agent: * / Disallow: /`** — blanket block for unnamed bots, while explicitly `Allow: /` for named bots incl. ClaudeBot, GPTBot, OAI-SearchBot | Silent on scraping; Art. 4 lid 2 bans *"het kopiëren en her publiceren op een andere website van Content"* | **No** — "Tarief: in overleg" |
| **Randstad Professional / talent-pool** (ex-Yacht) | No public API; `job-sitemap.xml` daily | Yes, both properties | Disallows `/vacatures?*` (faceted URLs) + 8 other paths | **⚠️ Broadest ban:** *"Het is verboden om zonder voorafgaande schriftelijke toestemming … de informatie, data en/of bestanden … te verzamelen, kopiëren, verkopen … te gebruiken"*; names **databankrechten** — [voorwaarden](https://www.randstadprofessional.nl/voorwaarden) | **Yes, best** — "70 - 90 €/uur" per listing; 7,749 projects on talent-pool |
| **Magnet.me** | No public read API; integration is inbound only | Yes | `User-Agent: * / Allow: /` + `Crawl-delay: 1`; **publishes an [llms.txt](https://magnet.me/llms.txt) inviting AI crawlers** | **⚠️ Explicit ban despite llms.txt:** *"The Member is not allowed to scrape data from the public parts of the Platform"* — [member ToS](https://magnet.me/legal/member-terms-of-service.html) §7.3 | Monthly salary, not hourly |
| **Aanbestedingskalender** | Not verified | Not assessable | **Cloudflare bot challenge; HTTP 403 on every URL** incl. the terms PDF | **Not verified** (403) | Not verified |
| **Circle8** | Not verified | Not assessable | **Vercel Security Checkpoint; HTTP 429 on every URL** | **Not verified** | Not verified |
| **Jellow** | None. Product SPA robots.txt is `Disallow: /` | **No assignment board exists at any access level** — reverse marketplace, opdrachtgever invites freelancers by email | 404 on www; `platform.jellow.nl` near-total lockdown | **⚠️ Strictest:** bans *"Het langs geautomatiseerde weg … opvragen of hergebruiken van substantiële delen van de inhoud van de Database ('spideren'/'harvesten'/'uitmelken')"* and reserves *"strafrechtelijk te laten vervolgen"* — [jellow.nl/legal](https://www.jellow.nl/legal/) v3.7 (Dec 2025) | No |
| **Brainnet / Magnit** | None — VMS/MSP vendor, not a marketplace | **Zero public assignments** | 404 | Not verified; no visitor ToU found | n/a |

- Signup friction, where verified: Striive free ("Maak nu een gratis account"), KvK "and/or" so not unambiguously mandatory; Flextender free (*"Het gebruik van het online platform www.flextender.nl is kosteloos"*), registration step 1 asks only an email, **KvK extract + VOG only at contracting stage**; Inhuurdesk free account but **KvK uittreksel required and checked**, MFA mandatory; Hoofdkraan free, **no KvK, no vetting**, paid tiers €70/€90 per month, but free tier can read assignments and budgets; Freelance.nl free tier is **time-crippled** ("Na 72 uur ook toegang tot PRO opdrachten"), PRO **€159/year**; Jellow free but **KvK number required** and intermediaries barred; Magnet.me free but **reCAPTCHA-protected signup**.

**Dynamisch Aankoopsysteem (DAS) — the structural blocker**
- A DAS is *"een elektronisch proces voor het doen van gangbare aankopen"*, governed by *"De artikelen 2.144 tot en met 2.149"* of the Aanbestedingswet 2012; it runs in two phases (instelling, then nadere uitvraag) — [PIANOo: DAS](https://www.pianoo.nl/nl/inkoopproces/aanbestedingsprocedures/dynamisch-aankoopsysteem-das)
- **The publication asymmetry is the crux:** *"De instelling van het DAS moet openbaar worden aangekondigd op TenderNed"* and *"dien je de gunningen binnen een DAS per opdracht of periodiek weer op TenderNed te publiceren"*, **but** *"Voor geplaatste opdrachten binnen een raamovereenkomst is geen publicatieplicht"* — [PIANOo](https://www.pianoo.nl/nl/inkoopproces/fase-2-doorlopen-aanbestedingsprocedure/afronden-aanbestedingsprocedure)
- Confirmed from a live TenderNed notice (Gemeente Edam-Volendam, publication 229331): *"Voor de uitvoering van het DAS zal het digitale platform van www.flextender.nl worden ingezet. Hier zal per nadere uitvraag ook de uitgebreide beschrijving te lezen zijn."*
- Corroborated from the Mercell side: *"Een Dynamisch Aankoopsysteem (DAS) is meestal openbaar in de eerste ronde. Maar na de tweede ronde, om daadwerkelijk opdrachten te zien, is het niet meer openbaar."* — [Mercell NL community Q&A](https://community.mercell.com/nederland-161/q-a-van-het-webinar-verbeter-jouw-publieke-verkoopaanpak-voor-2025-220)
- **Flextender is the most common DAS host** for Dutch municipalities (confirmed in TenderNed notices for Edam-Volendam, Hilversum 299952, Voorschoten 248591, Leidschendam-Voorburg 295185). Mercell hosts per-buyer DAS instances. **Circle8 is not a DAS operator — it is the replacement for one:** Rijkswaterstaat states *"Let op: Rijkswaterstaat maakt geen gebruik meer van het Dynamisch Aankoopsysteem (DAS)"*, having moved to broker services from Circle8 and Magnit Global on 1 Dec 2023 — [Rijkswaterstaat](https://www.rijkswaterstaat.nl/zakelijk/zakendoen-met-rijkswaterstaat/werkwijzen/werkwijze-in-gww/contracten-gww/marktplaats-voor-inhuur-extern-personeel)

### Inferences
- **Under a strict "no scraping, APIs only" rule, essentially the entire commercial marketplace tier is out of scope.** The only thing that passes cleanly is **Hoofdkraan's RSS** (a published, officially promoted feed — "Ontvang nieuwe opdrachten via e-mail, RSS en X"), and its 100-item window with no category filter and an SMB/creative skew (€40–60/hour) makes it a weak proxy for enterprise Dutch IT contracting.
- Striive's undocumented CMS endpoint and Mercell's undocumented `api.s2c.mercell.com/api/v1` are **not APIs in the contractual sense** — they are internal endpoints with no stability guarantee and no terms granting use. Treating them as APIs would be scraping with extra steps, and in Striive's case one of its two terms documents bans exactly that *and* bans building a competing product, which an aggregator arguably is.
- The **DAS asymmetry is the single most important structural finding for this feed**: the thing a market-research agent actually wants (the role description and the max uurtarief) sits in DAS round two, which has **no publication duty** and lives on the operating platform behind supplier admission. TenderNed gives you the DAS *establishment* and the *award*, not the assignment.
- **Flextender is the most interesting commercial target** — its terms contain no scraping clause at all and its `nologin/jobtopdf/{id}` route publishes full assignment text with max rates — but it is still a scrape, not an API, so it fails the design rule. Worth flagging to the user as the best candidate *if* the rule is ever relaxed.
- Freelance.nl's robots.txt is notable in the opposite direction: a blanket `Disallow: /` for unnamed agents means a generic crawler is explicitly unwelcome, even though the terms text is silent.

### Gaps
- **Aanbestedingskalender and Circle8 are entirely unassessed** — Cloudflare 403 and Vercel 429 respectively blocked every fetch including their terms pages. API, ToS wording, volume and rates for both are **not verified**. A real browser session would be needed.
- **Mercell's binding terms on automated access — not verified**; the documents sit behind a trust-portal access request. **Mercell API pricing — not verified**; no price is published anywhere.
- **Flextender's live assignment count — not verified** (the AJAX endpoint was not exercised).
- Striive's volume figures conflict irreconcilably: **145** live open (counted twice, on-page and via the endpoint) vs "1.179" new in 30 days vs "over 20,000 assignments" in marketing copy. Only 145 is a verified live count.
- Which Striive terms document governs a Dutch user — **genuinely ambiguous and unresolved**; the Dutch-language footer links to a UK-labelled document that bans scraping, while a Vertage-issued Dutch document is silent, and robots.txt (allow-all) contradicts the restrictive one.
- Striive's supplier fee — two conflicting unverified snippets (€0/€3/€4.50 per hour vs €2,50 per worked hour).

---

## Q5. Do Dutch municipalities/ministries publish inhuur spend or assignment open data?

### Takeaway
**Spend: yes, and it is CC0.** Central-government external-hiring spend is published annually as XLSX inside the Rijksoverheid procurement-spend datasets on data.overheid.nl, and data.overheid.nl itself has a free, key-less CKAN API. **Assignments: no** — no government body publishes individual inhuur assignments as open data; PIANOo publishes no data at all.

### Cited Findings
- **data.overheid.nl has a working free CKAN API, no key for reads:** base `https://data.overheid.nl/data/api/3/action/{action}`; live `status_show` returns `ckan_version 2.8.12`, `site_title "DONL Dataset Store"`. Actions confirmed working: `package_search`, `package_show`, `package_list`, `status_show`. Write access needs an approved account + API key; **reads do not** — [data.overheid.nl API docs](https://data.overheid.nl/en/ondersteuning/data-publiceren/api). The portal notes CKAN v3 "is not a REST API" and that **no complete OpenAPI spec exists yet**.
- **The key dataset: [Totaaloverzicht Inkoopdata Rijksoverheid 2025](https://data.overheid.nl/dataset/totaaloverzicht-inkoopdata-rijksoverheid-2025)** — publisher **Ministerie van BZK**, licence **CC0 1.0**, modified 2026-09-07, 10 resources all XLSX. Resource #2 is literally **"Totaal Externe Inhuur (2025)"**. Sibling cost-category files include `OD_6 - ICT`. A series of ~9 such datasets exists (2025, 2024, 2023, 2022, 2020 confirmed), slug pattern `totaaloverzicht-inkoopdata-rijksoverheid-{YYYY}`.
- **⚠️ Documented contradiction:** the portal's own explainer [data.overheid.nl/informatie-over-spendata](https://data.overheid.nl/informatie-over-spendata) states that external hiring is **NOT** included in the Open Inkoopdata Rijk and is reported separately in the Jaarrapportage Bedrijfsvoering Rijk — which is inconsistent with the "Totaal Externe Inhuur" files that actually exist in the 2025 dataset. Verify file contents before relying on either.
- Same explainer: spend data runs **from 2014 onward**, fields are purchasing department, hoofdkostensoort, supplier (KvK registered name), year, and **expenditure in bands/staffels — not exact amounts**; amounts incl. VAT; some withheld/anonymised.
- **Other relevant CC0/public-domain datasets:** [Ontvangers ICT uitgaven 2015–2022](https://data.overheid.nl/dataset/ontvangers-ict-uitgaven-2015-2022) (Ministerie van Financiën, **CSV/XLSX/ODS/JSON**, government-wide ICT spend by department — directly relevant to IT procurement); [Uitsplitsing Apparaat in Kostensoorten 2014–2023](https://data.overheid.nl/dataset/uitsplitsing-apparaat-in-kostensoorten) (Financiën, XLSX/ODS/CSV/JSON).
- ⚠️ [Mutaties BZK personeel](https://data.overheid.nl/dataset/mutaties-bzk-personeel) covers external hires but is licensed **"Geen open licentie"** — **not reusable**.
- ⚠️ Search gotcha: the CKAN API `q=inhuur` returns 8 precise hits; the **web UI** returns ~20,853 noisy full-text matches. Use the API.
- **PIANOo publishes no open data and has no API.** A full read of [pianoo.nl/nl/sitemap](https://www.pianoo.nl/nl/sitemap) (543 links) found **zero** matching `open-data`, `opendata`, `/api` or `dataset`. It offers only an RSS feed, a CPV reference page, and PDF reports (e.g. *Monitor aanbestedingen in Nederland 2017–2019*). **PIANOo is, however, the registered publisher of the TenderNed dataset on data.overheid.nl.**
- **Jaarrapportage Bedrijfsvoering Rijk is PDF-only.** [JBR 2025](https://open.overheid.nl/documenten/d7aadf0d-c9a3-46bb-9c79-7886a14907ec) returns a **14,554,660-byte PDF**; no XLSX/CSV/ODS annex is offered.
- **Dashboard externe inhuur** went live 05-12-2025 at `https://dashboards.rijksoverheid.nl`, per-ministry inhuur share, **updated twice a year** (peildata 1 July, 31 December) — [Rijksoverheid news](https://www.rijksoverheid.nl/actueel/nieuws/2025/12/05/nieuw-dashboard-voor-meer-overzicht-van-externe-inhuur). Reported: **11.4%** of total personnel spend at 1-7-2025; 15.4% for 2024 and 2023; a later Kamerbrief cites **13.1%** at end-2025.
- **Netherlands procurement data IS published in OCDS — but hosted by OCP, not by a Dutch endpoint.** [data.open-contracting.org/en/publication/133](https://data.open-contracting.org/en/publication/133), OCID prefix `ocds-1l04xe`, OCDS-for-eForms profile, **licence CC0 1.0**, **coverage January 2016 → October 2026**, 139,654 tenders / 146,382 awards / 147,706 contracts. Bulk downloads verified: `https://data.open-contracting.org/en/publication/133/download?name=full.jsonl.gz` → HTTP 200, 73,762,101 B; also `full.xlsx` (~115 MB), `full.csv.tar.gz` (~93 MB), and per-year variants for 2016–2026. **No API — bulk files only.** ⚠️ The TenderNed site itself never uses the word OCDS.
- **Critical coverage caveat repeated across sources:** above-threshold publication on TenderNed is mandatory, **below-threshold (onderhands) is voluntary** — so inhuur bought via onderhandse procedures or framework call-offs is **largely invisible** in TenderNed/TED.

### Inferences
- There is a clean separation: **spend data is open (CC0, annual, aggregated, banded)** while **assignment-level demand is not open at all**. The spend datasets tell you how much a ministry spends on externe inhuur and ICT; they tell you nothing about individual open assignments, skills or rates.
- For a demand-signal feed, the spend datasets are **context/denominator data, not a feed** — they update annually or twice-yearly and are banded, so they cannot drive a live market-research agent.
- The **OCP OCDS mirror is an attractive alternative history source** to TenderNed's own dumps: CC0, 2016–2026, one 73 MB gzipped JSONL file, already normalised to a standard schema with lots/bids extensions. It lags (OCP retrieves monthly; publisher updates quarterly) but needs no scraping.
- The below-threshold invisibility plus the DAS round-two invisibility (Q4) together mean **TenderNed/TED systematically under-represent actual Dutch IT contracting demand**. Any volume figure derived from them is a floor, not a total.

### Gaps
- Whether `dashboards.rijksoverheid.nl` offers CSV/Excel export or an underlying API — **not verified** (TLS certificate chain error on fetch). Worth a manual browser check.
- A "Dashboard IT/IV-personeel Rijk" reportedly launched July 2026 with quarterly updates — **single trade-press source only, not verified against a government source.** Potentially the most on-point source for IT-specific inhuur if it exists.
- **Rate limits for the data.overheid.nl CKAN API — not verified**; none published.
- Whether any *municipality* (as opposed to central government) publishes inhuur assignment or spend open data — **not investigated in depth**; the CKAN search surfaced only one municipal hit (Gemeente Groningen, PDF-only, 2004–2007).
- The full year list of the `totaaloverzicht-inkoopdata-rijksoverheid-*` series — 9 exist; 2025/2024/2023/2022/2020 confirmed, the rest **not enumerated**.

---

## Q6. Which single tender/inhuur source is realistically usable in a one-day hackathon demo?

### Takeaway
**TED API v3** is the answer for zero-friction speed, and **TenderNed's public `/papi/` JSON** is the answer for Dutch specificity. Both are free, key-less, CC0/open-licensed and were verified working today. Use TED if you need CPV filtering to work out of the box; use TenderNed if you need full Dutch national coverage including below-EU-threshold notices.

### Cited Findings
- **TED API v3:** no registration, no key, no contract, no sales call. `POST https://api.ted.europa.eu/v3/notices/search` returned HTTP 200 anonymously on first try. One query — `classification-cpv IN (72000000) AND buyer-country IN (NLD) AND publication-date >= today(-365)` — yields **2,463 Dutch IT notices**, with CPV hierarchy expansion working automatically. (all verified live)
- **TenderNed `/papi/`:** no registration, no key. `https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties?page=0&size=100` returned HTTP 200 anonymously, **147,870+ publications**, **26,543 in 2026 YTD**, licence **CC0** — [data.overheid.nl](https://data.overheid.nl/dataset/aankondigingen-van-overheidsopdrachten---tenderned). (verified live)
- Everything else fails at least one hackathon constraint: TenderNed's official XML API is **closed to new applicants**; Mercell's API is **Business Plus subscribers only, contact support, no published price**; every commercial marketplace requires scraping; Circle8 and Aanbestedingskalender are behind active bot protection.

### Inferences
- **Recommended demo architecture:** TED v3 as the primary feed (CPV filter works server-side, so one HTTP call gives a clean IT-only Dutch result set), with TenderNed `/papi/` as the Dutch-coverage complement, filtered client-side by date and then classified on `aanbestedingNaam` + `opdrachtBeschrijving` text. The two overlap heavily for above-threshold notices (TenderNed forwards EU notices to TED), so de-duplicate.
- **If only one source:** pick **TED**, purely because its CPV filter works and TenderNed's does not — that difference is worth hours of pipeline work on a one-day build.
- **If the demo must be visibly Dutch-national:** pick **TenderNed `/papi/`**, accept the client-side filtering cost, and bound the pull with `publicatieDatumVanaf` to keep it small.
- Set `TENDERNED_API_URL=https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties` and add a comment that this is the **unauthenticated TNS publicatie webservice**, not the credentialed XML API, and that it may change without notice.
- Neither source carries hourly rates or budgets, so a rate-intelligence feature cannot be demoed from them — rates live on the commercial platforms (Flextender €130 max, Inhuurdesk €95 max, Randstad talent-pool €70–90/hour), all of which require scraping.

### Gaps
- Actual overlap rate between TED NL notices and TenderNed publications — **not measured**. The de-duplication burden is therefore unquantified.
- Whether `/papi/` imposes an undocumented rate limit that a fast demo loop would trip — **not verified**.
