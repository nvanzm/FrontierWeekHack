# Skills/Occupation Taxonomy Sources and Technology-Trend Signal Sources for Dutch IT Job-Posting Classification

**Verification date: 2026-12-04.** Facts marked "live-probed" were verified by direct HTTP request from this machine on that date. Anything not verified is labelled "not verified" rather than guessed.

---

## PART 1, Q1: ESCO — API, bulk downloads, version, licence, Dutch coverage, and skill granularity

### Takeaway
ESCO is free, keyless, genuinely multilingual (Dutch labels confirmed live for both occupations and skills), and ships an ISCO-08 crosswalk inside every occupation record — so it can **validate and extend the 16-role list** and provide Dutch job-title synonyms. But its skill pillar stops at ~2015-era ICT tooling: live probing confirms **Kubernetes, Docker, Terraform, Salesforce, Databricks and MuleSoft all return ZERO hits**, so ESCO cannot replace a hand-made 44-skill list for a modern cloud/data stack.

### Cited Findings

**Access type, endpoints, keys (live-probed)**
- The ESCO web-service API is a **FREE API, keyless**. `GET https://ec.europa.eu/esco/api/search?text=Kubernetes&language=en&type=skill&limit=5` returned HTTP 200 JSON with no API key, no registration and no `Authorization` header — live-probed 2026-12-04.
- Resource endpoint form confirmed live: `https://ec.europa.eu/esco/api/resource/occupation?uri=<urlencoded ESCO URI>&language=nl`.
- API reference documentation: HTML at `https://ec.europa.eu/esco/api/doc/esco_api_doc.html` and PDF at `https://ec.europa.eu/esco/api/doc/esco-api-doc.pdf`; a further-doc page at `https://ec.europa.eu/esco/api/doc/esco-api-further-doc.html`. The PDF reference is **version 1.0.2, dated 09/07/2021** — [ESCO REST API docs](https://ec.europa.eu/esco/api/doc/esco_api_doc.html)
- Note: `https://esco.ec.europa.eu/en/use-esco/esco-api-documentation` returns **HTTP 404** as of 2026-12-04 (live-probed). The working portal page is `https://esco.ec.europa.eu/en/use-esco/use-esco-services-api/esco-web-service-api`.
- **Rate limits: not verified.** Neither the portal API page nor the search-surfaced documentation states a rate limit, quota or throttle — [ESCO web service API](https://esco.ec.europa.eu/en/use-esco/use-esco-services-api/esco-web-service-api)
- The ESCO **API software** is licensed under **EUPL 1.2**, per the API documentation; support contact is `EMPL-ESCO-SECRETARIAT@ec.europa.eu` — [ESCO REST API docs](https://ec.europa.eu/esco/api/doc/esco_api_doc.html)
- A downloadable **local API** (ZIP) exists for self-hosting, giving "better performance and independence from the Commission's service availability" — [ESCO local API quick start guide](https://esco.ec.europa.eu/en/about-esco/publications/publication/local-api-quick-start-guide)

**Version situation (there is a real inconsistency here)**
- Current dataset version is **ESCO v1.2.1**, download page "Last update 10/12/2025" — [ESCO download page](https://esco.ec.europa.eu/en/use-esco/download)
- But the hosted web-service API page states: "Currently, the default ESCO version is v1.0.9", with v1.1.2 and v1.2.0 also selectable via a `selectedVersion` parameter — [ESCO web service API](https://esco.ec.europa.eu/en/use-esco/use-esco-services-api/esco-web-service-api). The same page's footer reports current version v1.2.1. **Conflict: the portal's dataset page and the API page disagree on what the API serves by default.** An integrator must pass `selectedVersion` explicitly rather than rely on the default.
- Version history on the download page: v1.2.0 released May 2024; v1.1 published January 2022; older v1.0.x versions still downloadable — [ESCO download page](https://esco.ec.europa.eu/en/use-esco/download)

**Bulk download**
- **Free bulk download**, in **RDF, TTL, ODS, CSV, XML and JSON-LD** (delta files CSV only; local API as ZIP; ESCO Model as HTML and RDF/XML) — [ESCO download page](https://esco.ec.europa.eu/en/use-esco/download)
- "Download ESCO dataset free of charge in all **28 ESCO languages**" — [ESCO download page](https://esco.ec.europa.eu/en/use-esco/download)
- **Registration: a light email gate.** The download flow requires accepting a privacy statement and entering an email address, after which a download link is sent. No account or paid key — [ESCO download page](https://esco.ec.europa.eu/en/use-esco/download)

**Licence / commercial use**
- ESCO's own FAQ states the classification "can be downloaded, used, reproduced and reused for any purpose and by any interested party free of charge", under the Commission's 2011 decision on reuse of Commission documents — [ESCO FAQ](https://esco.ec.europa.eu/en/about-esco/faq)
- The EU reuse regime (Decision 2011/833/EU) permits reuse including commercial reuse, provided credit is given and changes are indicated — [Europa legal notice](https://interoperable-europe.ec.europa.eu/licence/europa-legal-notice)
- A dedicated ESCO download legal-notice page at `https://esco.ec.europa.eu/en/use-esco/download/legal-notice` returns **HTTP 404** (live-probed 2026-12-04). The exact verbatim ESCO data-licence text was therefore **not verified**; the FAQ wording above is the best available primary statement.

**Dutch-language coverage — CONFIRMED (live-probed)**
- Occupation records carry Dutch preferred and alternative labels. For `software ontwikkelaar` (URI `http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1`), `preferredLabel.nl` = **"software ontwikkelaar"** and `alternativeLabel.nl` = **["applicatie ontwikkelaar", "software developper", "application programmer", "software ontwerper", "application engineer", "software engineer", "software programmer", "programmeur"]** — live-probed via `https://ec.europa.eu/esco/api/resource/occupation?uri=...&language=nl`, 2026-12-04.
- Each occupation record carries an **ISCO-08 crosswalk built in**: the same record has `code: "2512.3"` and `_links.broaderIscoGroup` = `http://data.europa.eu/esco/isco/C2512` with Dutch title **"Softwareontwikkelaars"** — live-probed 2026-12-04.
- **Skill labels are also in Dutch.** The same record lists 23 essential and 63 optional skills; Dutch essential-skill labels include "ICT-foutopsporing", "softwarebibliotheken gebruiken", "computerprogrammering", "software voor geïntegreerde ontwikkelomgevingen", "softwareontwerppatronen gebruiken". Dutch optional-skill labels include **"Java (computerprogrammering)"**, **"Python (computerprogrammering)"**, **"Ansible"**, **"Jenkins (hulpmiddelen voor het beheer van softwareconfiguratie)"**, **"Puppet (hulpmiddelen voor het beheer van softwareconfiguratie)"**, "ASP.NET", "PHP", "Xcode", "C#", "Groovy", "R", "COBOL", "Erlang", "Haskell", "Objective-C", "Internet of Things" — live-probed 2026-12-04.
- Dutch free-text occupation search works: `?text=ontwikkelaar&language=nl&type=occupation` → **total 39**; `?text=softwareontwikkelaar&language=nl` → total 1, exact hit — live-probed 2026-12-04.

**Skill granularity — the decisive limitation (all live-probed 2026-12-04, `type=skill`, `language=en`)**

| Query | ESCO `total` | Top titles returned |
|---|---|---|
| Kubernetes | **0** | — |
| Docker | **0** | — |
| Terraform | **0** | — |
| Salesforce | **0** | — (also 0 with no type filter) |
| Databricks | **0** | — |
| MuleSoft | **0** | — |
| Python | 2 | Python (computer programming); use scripting programming |
| Java | 19 | Java (computer programming); Jboss; Apache Tomcat |
| SQL | 6 | SQL; SQL Server; database management systems |
| Oracle | 10 | Oracle Relational Database; Oracle Warehouse Builder; Oracle Data Integrator |
| Ansible | 1 | Ansible |
| Jenkins | 1 | Jenkins (tools for software configuration management) |
| PL/SQL | 7 | SQL Server; SQL; SQL Server Integration Services (**no exact PL/SQL concept in top hits**) |
| Spring Boot ("Spring Framework") | 81 | types of spring; install spring suspension; tend spring making machine (**pure false positives — no software concept**) |
| Microsoft Azure | 20 | SQL Server; Microsoft Access; use microsoft office (**no Azure concept**) |
| Amazon Web Services | 708 | web application security threats; software components libraries (**no AWS concept; pure keyword noise**) |
| Apache Spark | 10 | tend spark erosion machine; Apache Maven; SPARK (**no Databricks/Spark big-data concept**) |
| machine learning | 894 | data mining; utilise machine learning; apply statistical analysis techniques |

**Dutch IT role coverage gaps in the occupation pillar (live-probed, `language=nl`, `type=occupation`)**
- `testautomatisering` → **total 0**. `cloudarchitect` → **total 0**.
- `integratiespecialist` → total 3 (integration engineer; ict system integration consultant; **database integratiespecialist**).
- `functioneel ontwerper` → total 115 but top hits are *textielontwerper, meubelontwerper, software architect* — i.e. **no exact Dutch concept for the common NL role "functioneel ontwerper"**, only fuzzy matches.
- `tester` → total 23 (software tester; ict integration tester; ict system tester) — these titles came back in English even on a `language=nl` search, suggesting partial Dutch label coverage within the ICT branch.
- `data-ingenieur` → total 249, top hits data warehouse designer / ict network engineer / databaseontwerper — no clean "Data Engineer" concept surfaced.

### Inferences
- ESCO is the right **spine** for the role layer: free, keyless, commercially reusable, Dutch-labelled, and ISCO-mapped out of the box. For 16 roles you can anchor most of them (Java Developer → `software ontwikkelaar` 2512.3, Test Engineer → software tester, Integration Specialist → integration engineer) and harvest Dutch `alternativeLabel.nl` arrays as free synonym gazetteers for title matching ("programmeur", "applicatie ontwikkelaar").
- ESCO **cannot validate or replace the 44-skill list**. Six of the eight example skills named in the brief (Kubernetes, Terraform, Databricks, MuleSoft, Salesforce, Oracle APEX — the last untested but almost certainly absent given Salesforce is) have no ESCO concept at all. Searching ESCO for vendor products actively produces false positives ("Spring Framework" → mechanical springs; "AWS" → 708 unrelated hits), so naive ESCO lookup as a validator would be worse than useless without a stoplist.
- Practical split: use ESCO for **roles + abstract competences + Dutch synonyms**, and a separate product-name gazetteer (Wikidata/Linguist/SO tags) for **concrete tech skills**.
- The bulk download in CSV/JSON-LD is the better integration path than the API for a fixed 16+44 taxonomy: one-time download of the NL + EN language packs, build local lookup tables, avoid an undocumented rate limit and the v1.0.9-vs-v1.2.1 default-version trap.

### Gaps
- Exact ESCO **data** licence text: the dedicated legal-notice URL 404s; only the FAQ's "free for any purpose by any party" wording was obtainable. Whether formal attribution is mandatory for a commercial product is **not verified** against a licence document.
- ESCO **rate limits: not verified** — no published figure found on any primary page.
- Whether ESCO v1.2.1 is actually selectable through the hosted API (the page lists only up to v1.2.0 as selectable) was **not verified**.
- Whether "Oracle APEX" exists as an ESCO concept was not individually probed (the broader "Oracle" probe returned only Oracle Relational Database / Warehouse Builder / Data Integrator).

---

## PART 1, Q2: O*NET, ISCO-08, Dutch CBS BRC/SBC, and CompetentNL

### Takeaway
O*NET is free but English-only and structurally US-centric, so it is a vocabulary donor at best. The Dutch official layer is CBS **BRC 2014 (editie 2025)**, free Excel downloads with an explicit ISCO-08 crosswalk — but at 114 occupational groups it is far too coarse for 16 IT roles. The genuinely interesting Dutch source is **CompetentNL** (UWV/SBB/TNO/CBS), a national Dutch skills taxonomy with an API and SPARQL endpoint — but as of July 2026 its Edustandaard registration still reads status **"Concept"** and its licence is listed as unknown.

### Cited Findings

**O*NET (US)**
- **Free API + free bulk database**, but **registration required**. "Registration is required to start using the services"; the page does not state whether access is free on that page — [O*NET Web Services](https://services.onetcenter.org/)
- Site carries a Reference Manual, OpenAPI description, interactive demo and GitHub sample code; previous v1.9 docs also listed. Site footer "Site updated October 6, 2026" — [O*NET Web Services](https://services.onetcenter.org/)
- **Licence is split and this matters.** The site's documentation, reference material and sample results are CC BY 4.0, but: "This license does not cover data returned through Web Services APIs." API response data is governed by a separate **O*NET Web Services Data License** — [O*NET license page](https://services.onetcenter.org/help/license)
- Attribution requirements: credit the website and the U.S. Department of Labor / ETA, link the CC BY 4.0 licence, indicate changes, and use "O*NET" only as an adjective (trademark rule) — [O*NET license page](https://services.onetcenter.org/help/license)
- **Rate limits: not stated** on the services landing page or licence page — [O*NET Web Services](https://services.onetcenter.org/); [O*NET license page](https://services.onetcenter.org/help/license)
- **Dutch coverage: none.** No Dutch-language labels are offered; O*NET is an English-language US classification (O*NET-SOC). No source found indicating NL localisation.
- Current O*NET database version/release date: **not verified** (not stated on the pages fetched).

**ISCO-08 and CBS Dutch classifications**
- CBS uses **only ISCO 2008 and BRC 2014** for labour-market statistics from reference year 2013: "Vanaf verslagjaar 2013 gebruikt het CBS alleen nog de International Standard Classification of Occupations 2008". **SBC 1992 and SBC 2010 are legacy and no longer updated** — [CBS Beroepenclassificatie (ISCO en SBC)](https://www.cbs.nl/nl-nl/onze-diensten/methoden/classificaties/onderwijs-en-beroepen/beroepenclassificatie--isco-en-sbc--)
- **Free bulk downloads, machine-readable, no registration, direct URLs** — [CBS Beroepenclassificatie](https://www.cbs.nl/nl-nl/onze-diensten/methoden/classificaties/onderwijs-en-beroepen/beroepenclassificatie--isco-en-sbc--):
  - ISCO 2008 code lists + occupation index (XLS): `https://www.cbs.nl/-/media/_excel/2021/27/codelijstenisco08.xls`
  - BRC 2014 editie 2025 code lists (XLSX): `https://www.cbs.nl/-/media/_excel/2026/17/brc2014.xlsx`
  - **Crosswalk ISCO 2008 → BRC 2014 (XLS)**: `https://www.cbs.nl/-/media/imported/onze-diensten/methoden/classificaties/documents/2015/09/schakelschema-isco2008-brc2014.xls?sc_lang=nl-nl&hash=C47DFB2A6DAB53FAF3FA63E71675E25B`
  - BRC 2014 editie 2025 methodology (PDF): `https://www.cbs.nl/-/media/_pdf/2026/17/beroepenindeling-roa-cbs-2014-editie-2025.pdf`
  - Legacy SBC 1992 code lists (XLS): `https://www.cbs.nl/-/media/_excel/2018/27/codelijsten-sbc92.xls`
- **Granularity**: from ISCO-08 4-digit unit groups you reach **114 occupational groups, 41 occupational segments, or 13 occupational classes** in BRC 2014 — [CBS Beroepenindeling ROA CBS 2014](https://www.cbs.nl/nl-nl/onze-diensten/methoden/begrippen/beroepenindeling-roa-cbs-2014--brc-2014--)
- The current edition is **BRC 2014 editie 2025**, documented in a ROA technical report (ROA-TR 2026/1, Dijksman) — [ROA/CBS 2026 technical report listing](https://ideas.repec.org/p/unm/umarot/2026001.html); original methodology ROA-TR-2015/5, Fouarge & Dijksman — [ROA TR 2015/5](https://cris.maastrichtuniversity.nl/ws/files/3019905/ROA_TR_2015_5.pdf)
- **No ESCO mapping on the CBS classification page** — the page does not mention ESCO at all — [CBS Beroepenclassificatie](https://www.cbs.nl/nl-nl/onze-diensten/methoden/classificaties/onderwijs-en-beroepen/beroepenclassificatie--isco-en-sbc--)
- **Licence/terms for the CBS classification files: not stated** on that page; it only links a general Copyright page and an Open data page — [CBS Beroepenclassificatie](https://www.cbs.nl/nl-nl/onze-diensten/methoden/classificaties/onderwijs-en-beroepen/beroepenclassificatie--isco-en-sbc--)

**CompetentNL — the Dutch national skills taxonomy**
- Developed by **UWV, SBB, TNO and CBS** on behalf of the ministries SZW (owner/client) and OCW (co-client); UWV and SBB are responsible for ongoing development and management — [Staatscourant 2025, 31827](https://zoek.officielebekendmakingen.nl/stcrt-2025-31827.html); [CBS: CompetentNL standaard voor het beschrijven van skills](https://www.cbs.nl/nl-nl/corporate/2023/45/competentnl-standaard-voor-het-beschrijven-van-skills)
- **Access: API + SPARQL endpoint + a viewer.** The Edustandaard registration for CompetentNL versie 2 states users can connect via an API or a SPARQL endpoint. **Registration date "juli 2026", status "Concept", Gebruiksadvies "Onbekend", licence not stated, no endpoint URLs given** — [Edustandaard: CompetentNL versie 2](https://www.edustandaard.nl/standaard_afspraken/competentnl/competentnl-versie-2/)
- Registered scope covers three taxonomies: **Vaardigheden (skills), Kennisgebieden (knowledge areas), (Vreemde) talenbeheersing** — [Edustandaard: CompetentNL versie 2](https://www.edustandaard.nl/standaard_afspraken/competentnl/competentnl-versie-2/)
- UWV will make the set "publicly available on a portal as Linked Open Data through a separate gateway", using the SPARQL standard; tool builders get access via API and SPARQL endpoint — [UWV hosting projectplan CompetentNL](https://uwv.nl/overuwv/Images/24-108-projectplan-hosting-cnl.pdf); [Staatscourant 2025, 31827](https://zoek.officielebekendmakingen.nl/stcrt-2025-31827.html)
- **Its skills taxonomy borrows from ESCO and O*NET**: three hierarchical layers, skills sourced from UWV and CBS plus concepts from O*NET and "some skills from ESCO's S-category" — [CompetentNL vaardighedentaxonomie documentation](https://competentnl.nl/attachment/entity/b01619fe-0df2-4ddd-bdbb-008698f72954)
- Metadata methodology published by TNO (2025) — [TNO: CompetentNL 2025 metadatering](https://publications.tno.nl/publication/34645225/UfmHs0kr/competentNL-2025-metadatering.pdf)
- CBS already uses CompetentNL data (labelled CNL-UWV) to link occupations to digital skills — [CBS: Digitale score voor beroepen (2026)](https://www.cbs.nl/-/media/_pdf/2026/27/digitale-score-voor-beroepen.pdf); [CBS pilotstudie digitale vaardigheden per beroep](https://www.cbs.nl/nl-nl/longread/rapportages/2025/pilotstudie-digitale-vaardigheden-per-beroep?onepage=true)
- Separate, older, clearly-licensed UWV dataset: **UWV Beroepenkaart on data.overheid.nl under CC-BY 4.0** — [data.overheid.nl UWV beroepenkaart](https://data.overheid.nl/en/dataset/uwv-beroepenkaart-data); see also [UWV open match data](https://data.overheid.nl/en/dataset/uwv-open-match-data)
- `https://competentnl.nl/` is a JavaScript-rendered Pleio site; a plain fetch returns only the title, so endpoint and licence details could **not** be read from the homepage (live-probed 2026-12-04).

### Inferences
- **O*NET's US-centricity is disqualifying for NL posting text**, not merely inconvenient: no Dutch labels, SOC codes that do not map to Dutch job titles, and occupational detail shaped by the US labour market. Its only defensible use is as an English synonym donor for role descriptions, and even there ESCO is better because ESCO has the NL labels.
- CBS BRC/SBC is an **aggregation target, not a classifier**: 114 groups across the whole economy means all 16 IT roles collapse into a handful of ISCO 25xx codes. It is useful for one thing — joining your classified postings to official CBS/UWV labour statistics for the Dutch market, via the ISCO-08 code that ESCO already gives you per occupation.
- CompetentNL is the only source that is *both* Dutch-native *and* skills-level, and it is explicitly designed as the national skills language. But "status: Concept", unknown Gebruiksadvies, and no published endpoint URL mean it is **not something you can wire in within an hour** today. It is the right thing to monitor and the right thing to cite as the strategic target.
- A defensible Dutch stack: ESCO (roles + NL synonyms + ISCO link) → CBS crosswalk (for statistics joins) → CompetentNL (when it exits Concept status) → hand-curated product gazetteer for the 44 skills.

### Gaps
- CompetentNL's **actual API base URL, SPARQL endpoint URL, authentication, rate limits and licence: not verified.** Edustandaard confirms they exist but publishes no URLs; the competentnl.nl site is JS-rendered and did not yield them.
- Whether CompetentNL contains IT-specific Dutch occupation titles at the granularity of "testautomatiseerder" or "Oracle APEX Developer": **not verified.**
- CBS classification-file licence: **not verified** (page links a generic copyright page only).
- Current O*NET database version number and release date: **not verified.**

---

## PART 1, Q3: Lightcast Open Skills, and the practical/open alternatives (SO tags, StackShare, Linguist, Wikidata, SkillNer, Textkernel, DigComp/e-CF)

### Takeaway
Lightcast Open Skills is **no longer the free resource it was** — current docs restrict free API access to approved nonprofits at 50 calls/month — and no Dutch coverage is documented. The genuinely free, keyless, *and* product-name-granular options are **Stack Exchange tags, GitHub Linguist and Wikidata** (all live-probed working today); Wikidata is the only one of the three that also gives Dutch labels. Textkernel is the only commercial source verified to combine Dutch Tier-1 support with a mapping to a Dutch official classification (UWV-BOC).

### Cited Findings

**Lightcast Open Skills — PAID in practice**
- Browsing is free: "See all 34,000+ skills in the Lightcast taxonomy right here, for free"; nonprofits get full access at no charge; API access requires requesting it through an access form — [Lightcast Open Skills](https://lightcast.io/open-skills)
- Current docs are more restrictive: free access is for **nonprofit organisations and public-good initiatives subject to approval**, limited to **50 skill-extraction API calls per month**, delivered on the `lightcast_open_free` scope, and "not intended for production-scale workloads"; commercial users are directed to time-bound test access before a full licence — [Lightcast API access options](https://docs.lightcast.io/lightcast-api/docs/api-access); [Lightcast free API access](https://docs.lightcast.io/lightcast-api/docs/free-api-access)
- **Conflicting older pages persist**: the Open Skills FAQ still says "you are welcome to use Lightcast's Open Skills Library for free—as long as you attribute Lightcast and abide by our policies", and a Free API Access page says Lightcast provides free access to the Skills API and Titles API — [Lightcast Open Skills FAQs](https://lightcast.io/open-skills/faqs); [Lightcast free API access](https://docs.lightcast.io/lightcast-api/docs/free-api-access). **Treat the docs.lightcast.io access-options page as authoritative and the marketing FAQ as stale.**
- Licence: the Open Terms of Use grant "a limited, personal, royalty-free, fully paid-up, perpetual, non-transferable, non-sublicensable, and worldwide right and license to use the Datasets solely as provided in these Terms"; page last updated **14 July 2025** — [Lightcast Open Terms of Use](https://legal.lightcast.io/lightcast-legal/open-terms-of-use)
- A third-party report states that since **April 2026** the free Skills tier is nonprofit-only, capped at 50 extractions/month, with commercial use moved to contract terms — [JobsPipe: Lightcast API](https://jobspipe.dev/blog/lightcast-api.md). Non-official source, but consistent with the current docs.
- **Dutch coverage: not documented anywhere found.** The Open Skills pages mention no languages; regional sites are listed but not languages — [Lightcast Open Skills](https://lightcast.io/open-skills). Rate limits for paid tiers: a docs page exists at `https://docs.lightcast.io/lightcast-api/docs/rate-limits` but its contents were **not verified**.

**Stack Overflow / Stack Exchange tags — FREE API, keyless (live-probed)**
- `GET https://api.stackexchange.com/2.3/tags?order=desc&sort=popular&site=stackoverflow&pagesize=5` returned HTTP 200 with no key; top tag `android` with `count: 1413676` — live-probed 2026-12-04. (Keyless requests are subject to a documented low daily quota; the exact anonymous quota was **not verified** on this run.)
- Stack Exchange user contributions are **CC BY-SA** (2.5/3.0/4.0 depending on date; current content CC BY-SA 4.0) — [Stack Exchange terms, as reported](https://wiki.archiveteam.org/index.php/Stack_Exchange)
- **The bulk data dump is the problem, not the tags API.** In 2024 Stack Exchange changed the data-dump licence terms; one report states the dump licence was changed to **exclude commercial use, distribution, and LLM training**, which critics argued is incompatible with CC BY-SA — [DevClass: Stack Exchange restricts access to data dump](https://www.devclass.com/development/2024/07/30/stack-exchange-restricts-access-to-dump-of-user-contributed-data-critics-complain-this-contradicts-license/1625192); [Archive Team wiki](https://wiki.archiveteam.org/index.php/Stack_Exchange)
- Historic dumps were hosted at the Internet Archive from 2014, released quarterly; the June 2023 dump is missing — [Stack Overflow blog: CC data now hosted by the Internet Archive](https://stackoverflow.blog/2014/01/23/stack-exchange-cc-data-now-hosted-by-the-internet-archive/); [Archive Team wiki](https://wiki.archiveteam.org/index.php/Stack_Exchange)
- Downstream copies still circulate under CC BY-SA 4.0 attribution to archive.org — [ClickHouse Stack Overflow sample dataset](https://clickhouse.com/docs/getting-started/example-datasets/stackoverflow)
- **Dutch coverage: none.** Stack Overflow tags are English product names only — useful precisely because product names are language-invariant.

**GitHub Linguist — FREE bulk download, keyless (live-probed)**
- `https://raw.githubusercontent.com/github-linguist/linguist/master/lib/linguist/languages.yml` returned HTTP 200, 171,846 bytes — live-probed 2026-12-04. No key, no registration, one HTTP GET.
- Covers **programming/markup languages only**, not frameworks, cloud services or vendor platforms. English identifiers.
- Licence: Linguist is MIT-licensed (repository `github-linguist/linguist`); **the licence file was not individually fetched — not verified.**

**Wikidata / DBpedia — FREE SPARQL, keyless, and it HAS Dutch labels (live-probed)**
- `https://query.wikidata.org/sparql` returned HTTP 200 JSON with no key. Item **Q22661306** returns `itemLabel` (en) = "Kubernetes" and `rdfs:label@nl` = **"Kubernetes"** — live-probed 2026-12-04 with a custom User-Agent.
- This is the only free source verified to carry **both** modern tech entities (Kubernetes, which ESCO lacks entirely) **and** Dutch labels, plus aliases, instance-of typing and release dates.
- DBpedia: **not probed, not verified** in this run.
- Wikidata data is CC0; Wikidata Query Service enforces a query timeout and a user-agent policy — **exact limits not verified** in this run.

**StackShare — not verified / likely unavailable**
- `https://api.stackshare.io/graphql` failed to connect (curl exit, HTTP 000) from this machine on 2026-12-04. No public, documented, free StackShare API was confirmed. **Treat StackShare as web-only / not verified.**

**Textkernel — PAID, but the strongest Dutch commercial option**
- **Dutch is a Tier 1 language** in the Skills API ("Dutch | 1 | nl"); the Professions API also lists Dutch (nl) — [Textkernel Skills API reference](https://developers.textkernel.com/SkillsIntelligence/master/skills); [Textkernel Professions API overview](https://developer.textkernel.com/tx-platform/v10/skills-intelligence/professions-api/overview/)
- The **Professions API maps job titles to Textkernel's Profession Normalization Taxonomy plus ISCO-2008, KLDB-2020, ONET-2019, UK-SOC-2010 and UWV-BOC** — i.e. it maps directly to a Dutch official classification. **ESCO is not in that list** — [Textkernel Professions API overview](https://developer.textkernel.com/tx-platform/v10/skills-intelligence/professions-api/overview/)
- Scale: "more than 12,000 skill concepts that categorize over 300,000 synonyms across over 25 languages"; taxonomy updated **four times per year** — [Textkernel skills](https://www.textkernel.com/skills); [Textkernel Skills API reference](https://developers.textkernel.com/SkillsIntelligence/master/skills)
- Pricing and rate limits: **not verified** (commercial, quote-based).
- Precedent: research on Dutch vacancies used Textkernel Extract for skill extraction and then matched extracted skills to ESCO — [Job Posting-Enriched Knowledge Graph for Skills-based Matching](https://ar5iv.labs.arxiv.org/html/2109.02554)

**e-CF / EN 16234 — PAID standard, not a dataset**
- e-CF **version 4.0 launched January 2020**, recognised as European standard **EN 16234** — per a Dutch-hosted summary — [KNVI ICT-professionaliteit literatuur en downloads](https://www.knvi.nl/l/library/download/urn:uuid:016791c6-1ce0-4a4f-83b4-54183d47322e/ict+professionaliteit+-+literatuur+en+downloads.pdf)
- The Dutch adoption is **NEN-EN 16234-1:2016**, listed as the English-language edition; it is sold, not freely downloadable — [KNVI ICT-professionaliteit](https://www.knvi.nl/l/library/download/urn:uuid:016791c6-1ce0-4a4f-83b4-54183d47322e/ict+professionaliteit+-+literatuur+en+downloads.pdf)
- The earlier **e-CF 3.0 (CWA 16234:2014) was free** — [KNVI ICT-professionaliteit](https://www.knvi.nl/l/library/download/urn:uuid:016791c6-1ce0-4a4f-83b4-54183d47322e/ict+professionaliteit+-+literatuur+en+downloads.pdf)
- e-CF describes **41 abstract competences across 5 areas (PLAN/BUILD/RUN/ENABLE/MANAGE)** — this structural claim is from general knowledge and was **not verified** against a fetched primary source in this run.
- **Dutch full text: not verified.** A Dutch heading "Digitale Competenties (e-CF)" appears in KNVI material but no downloadable Dutch full text was found.

### Inferences
- Lightcast has effectively closed: 50 calls/month for approved nonprofits is not a production path, and with no documented Dutch support it fails the hard requirement twice over. **Do not plan around it.**
- For validating a 44-skill list of concrete technologies, the ranking by practical value is: **Wikidata (product entities + NL labels + CC0) > Stack Exchange tags API (co-occurrence and popularity signal, English, keyless) > GitHub Linguist (languages only)**. ESCO and e-CF sit at the opposite end — they describe *competences*, not *products*, and would validate at most "computerprogrammering", never "Terraform".
- e-CF is a reasonable **grouping layer** for the 16 roles (it is the European standard a Dutch IT employer would recognise), but it is a paid PDF standard, has no machine-readable open release at v4.0, and has no verified Dutch text — so it cannot be an automated classification target.
- Textkernel's UWV-BOC mapping is the single most directly relevant commercial capability found: it is the only verified path from a *Dutch job title string* to a *Dutch official occupation code*. If budget exists and the hand-made 16-role list needs external validation on real NL titles, this is the source to evaluate.

### Gaps
- **SkillNer: no reliable source found in this run.** Its licence, current maintenance status, and which taxonomy it ships against were **not verified**. Do not state anything about it without a direct check of its repository.
- **EU DigComp: not researched in this run** — no findings.
- Stack Exchange API anonymous daily quota: **not verified** (the API returned 200 keyless but the documented quota figure was not read).
- Whether a current (2026) Stack Exchange data dump exists and under what terms: **not verified.** Sources only cover the 2024 licence change and the pre-2024 Internet Archive history.
- Wikidata Query Service rate/timeout limits and user-agent policy specifics: **not verified.**
- StackShare public API: **not verified / probe failed.**

---

## PART 1, Q4: Is there an authoritative job-title → role mapping in Dutch?

### Takeaway
Partially, and from two directions: **ESCO** gives free, keyless Dutch alternative labels per occupation (verified: "programmeur", "applicatie ontwikkelaar" → software ontwikkelaar → ISCO 2512) and is the only free authoritative option; **Textkernel's Professions API** maps Dutch titles to UWV-BOC commercially. Neither covers modern NL IT job titles like "testautomatiseerder" or "Oracle APEX Developer" — ESCO returned **zero** for "testautomatisering" and "cloudarchitect".

### Cited Findings
- ESCO occupation records expose `alternativeLabel.nl` arrays usable directly as a Dutch title gazetteer; verified content for *software ontwikkelaar*: applicatie ontwikkelaar, software developper, application programmer, software ontwerper, application engineer, software engineer, software programmer, programmeur — live-probed 2026-12-04 at `https://ec.europa.eu/esco/api/resource/occupation?uri=http%3A%2F%2Fdata.europa.eu%2Fesco%2Foccupation%2Ff2b15a0e-e65a-438a-affb-29b9d50b77d1&language=nl`
- ESCO supplies the ISCO-08 link per occupation (`code: 2512.3`, `broaderIscoGroup: .../isco/C2512`, NL title "Softwareontwikkelaars") — live-probed 2026-12-04.
- CBS supplies the official ISCO-08 → BRC 2014 crosswalk as a free XLS — [CBS Beroepenclassificatie](https://www.cbs.nl/nl-nl/onze-diensten/methoden/classificaties/onderwijs-en-beroepen/beroepenclassificatie--isco-en-sbc--)
- Textkernel's Professions API normalises job titles and maps to **UWV-BOC** (and ISCO-2008), with Dutch as a supported language — [Textkernel Professions API overview](https://developer.textkernel.com/tx-platform/v10/skills-intelligence/professions-api/overview/)
- UWV publishes a related-occupations study for the Dutch market — [Verwante beroepen UWV 2026](https://www.uwv.nl/assets-kai/files/e975e293-94d6-4216-b7d8-a0eab19b8f4c/verwante-beroepen-uwv-2026.pdf)
- **Verified coverage failures (ESCO, `language=nl`, `type=occupation`, live-probed 2026-12-04):** "testautomatisering" → 0 results; "cloudarchitect" → 0 results; "functioneel ontwerper" → no exact concept (top hits textielontwerper, meubelontwerper, software architect).

### Inferences
- The honest answer for the consuming system: **no single source authoritatively maps modern Dutch IT job titles to the 16 roles.** ESCO gets you perhaps the classical half (Java Developer, Test Engineer, Integration Specialist, Data Engineer approximations); the vendor-specific and newer roles (Oracle APEX Developer, Salesforce Consultant, AI Engineer, Cloud Engineer, testautomatiseerder) have no authoritative Dutch concept.
- Therefore the hand-made 16-role list is **defensible and should be kept**. The right use of ESCO is to *enrich* it — attach an ESCO URI and ISCO code to each of the 16 roles where one exists, and harvest `alternativeLabel.nl` as free matching aliases — rather than to replace or re-derive it.
- Being able to state "role X ↔ ESCO URI ↔ ISCO 2512" is also what lets the system's output be joined to CBS/UWV official Dutch labour statistics, which is a stronger validation story than taxonomy coverage alone.

### Gaps
- Whether CompetentNL contains Dutch IT job titles at this granularity: **not verified** (no accessible endpoint).
- Textkernel pricing, rate limits and accuracy on Dutch IT titles: **not verified.**

---

## PART 2, Q1: Technology-trend signal sources — access type, limits, licence, and currency

### Takeaway
Four signals are free, keyless and wireable in well under an hour, all **live-probed working on 2026-12-04**: **npm registry downloads, pypistats, Hacker News Algolia, and the Stack Exchange tags API** — plus GitHub's REST API at 60 req/h unauthenticated (5,000/h with a free token). Google Trends is effectively closed (official API still a gated alpha; pytrends unmaintained), Reddit is now paid/approval-gated with reported sunset dates, and TIOBE's dataset costs US$5,000.

### Cited Findings

**Live-probed keyless endpoints (all 2026-12-04, all HTTP 200, no key)**
| Source | Endpoint probed | Result |
|---|---|---|
| npm registry downloads | `https://api.npmjs.org/downloads/point/last-month/react` | `{"downloads":1141849241,"start":"2026-11-03","end":"2026-12-02","package":"react"}` |
| pypistats | `https://pypistats.org/api/packages/requests/recent` | `{"last_day":56680668,"last_month":1490274487,"last_week":339764281}` |
| Hacker News Algolia | `https://hn.algolia.com/api/v1/search?query=kubernetes&tags=story&hitsPerPage=1` | HTTP 200, JSON hits |
| Stack Exchange tags | `https://api.stackexchange.com/2.3/tags?order=desc&sort=popular&site=stackoverflow&pagesize=5` | HTTP 200, `android count 1413676` |
| GitHub REST | `https://api.github.com/rate_limit` | HTTP 200, header `X-RateLimit-Limit: 60` |
| Wikidata SPARQL | `https://query.wikidata.org/sparql` | HTTP 200 |
| GitHub Linguist | `raw.githubusercontent.com/.../languages.yml` | HTTP 200, 171,846 bytes |

- **Libraries.io requires a key**: `https://libraries.io/api/pypi/requests` returned **HTTP 401** — live-probed 2026-12-04. So it is a free-with-registration API, not keyless.
- **Maven Central search** (`https://search.maven.org/solrsearch/select?...`) could not be reached from this machine (curl HTTP 000) — **not verified**; may be a local network restriction rather than an outage.

**GitHub REST / GraphQL — FREE API, free token**
- Unauthenticated: **60 requests/hour per IP** (confirmed both in docs and by live header). Personal access tokens, OAuth app and GitHub App user tokens: **5,000/hour**. GitHub App installation tokens: 5,000/hour minimum, **15,000/hour** for GitHub Enterprise Cloud org installs, scaling +50/hour per repo and per user above 20, capped at 12,500/hour — [GitHub REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- Search endpoints have "more restrictive limits" — the exact number is on a separate page and was **not verified**. GraphQL has a separate primary limit (number **not verified**) plus a documented secondary limit of **2,000 points/minute**, where a query without mutations costs 1 point and with mutations 5 — [GitHub REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- Code-search limits: **not verified.**

**GitHub Octoverse 2026**
- Published around **28 October 2026** — [GitHub blog: Octoverse](https://github.blog/2026-10-28-octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/)
- **TypeScript #1, Python #2, JavaScript #3** by monthly contributors, same order as 2025; **Rust fastest-growing at +162% YoY monthly contributors**, TypeScript +134%, Python +118%; TypeScript gained 3.62M monthly contributors, Python 3.23M, JavaScript 1.82M between Sept 2025 and Sept 2026; public contributions reached 2.5bn in 2026 vs 1.12bn the prior year — [TechRepublic: GitHub Octoverse 2026](https://www.techrepublic.com/article/news-github-octoverse-2026-typescript-rust/); [Data Studios: Octoverse 2026](https://www.datastudios.org/post/github-octoverse-2026-17-9-billion-pushes-agents-start-40-percent-pull-requests)
- **Caution:** these figures come from secondary reporting; the primary GitHub blog pages returned mostly navigation on fetch. Verify against [github.blog/octoverse](https://github.blog/octoverse) before quoting. Octoverse is a **report, not a dataset** — no bulk download or API; licence for reuse **not verified**.

**Stack Overflow Developer Survey — FREE bulk download, ODbL**
- **"Survey data licensed under ODbL 1.0, contents under DbCL 1.0"** — [survey.stackoverflow.co](https://survey.stackoverflow.co/)
- Archive folders exist for **2011 through 2026** at `https://github.com/StackExchange/Survey/tree/main/packages/archive/<year>` — [survey.stackoverflow.co](https://survey.stackoverflow.co/)
- **The 2026 dataset IS published.** Live-probed the GitHub contents API for `packages/archive/2026` on 2026-12-04: it contains `README.md` (4,189 bytes), a `json/` directory, `survey_results_public.csv` (134 bytes) and `survey_results_schema.csv` (130 bytes). The 134/130-byte sizes indicate **Git LFS pointer files**, so the real CSVs must be pulled via Git LFS or the survey site's zip, not via a raw GitHub fetch.
- 2026 results were published **6 October 2026**, based on **30,903 valid responses from 169 countries** — [Stack Overflow blog: 2026 Developer Survey results](https://stackoverflow.blog/2026/10/06/the-results-of-the-2026-developer-survey-are-here/)
- **Dutch cut:** the survey records respondent country, so a Netherlands subset is derivable from the public CSV, but with ~30.9k respondents across 169 countries the NL cell will be small (**exact NL n: not verified**).

**Google Trends — effectively closed**
- The official Trends API, announced July 2025, **remains an application-gated alpha through 2026**; access requires a tester application and Google prioritises applicants with a clear use case; reported free during alpha with tight quotas and Google Cloud auth — [Google Trends API: what the official alpha gives you](https://www.lilachbullock.com/google-trends-api/); [webscraping.cc: Google Trends API in 2026](https://webscraping.cc/blog/google-trends-api/)
- A Search Central community thread from May 2026 titled "Google Trends API alpha access application - no response received" reports applicants hearing nothing — [webscraping.cc](https://webscraping.cc/blog/google-trends-api/)
- One source claims there is still no API at all in 2026, contradicting the alpha reports — [SocialCrawl](https://www.socialcrawl.dev/blog/best-google-trends-apis-2026). **Sources conflict; the alpha-exists reading is better supported.**
- **pytrends is unmaintained.** Sources agree it is archived and broken but disagree on the cause and date: one says archived with last release April 2023 and 429s on first call due to stale session handling; another says archived April 2025; a GitHub issue reports Google changed URL endpoints — [dev.to: pytrends is dead](https://dev.to/esteban_ortega/pytrends-is-dead-heres-how-to-get-google-trends-data-in-2026-1a18); [pytrends issue #638](https://github.com/GeneralMills/pytrends/issues/638)
- Datacenter IPs are reportedly blocked by Google within a few requests — [Apify Google Trends actor](https://apify.com/surefetch/google-trends)
- **Terms on automated querying: not verified.** No primary Google ToS text on scraping Trends was read in this run. Note that scraping would in any case sit outside sanctioned use.

**Reddit API — paid/approval-gated, with reported sunset**
- Free tier reported as **100 queries/minute per OAuth client ID, for approved non-commercial use only**, citing Reddit's Data API Wiki as of November 2026 — [Data365: Reddit API pricing](https://data365.co/blog/reddit-api-pricing)
- Sources disagree on an unauthenticated tier: some cite 10 QPM, Data365 says that figure is a 2023 fossil — [Data365](https://data365.co/blog/reddit-api-pricing); [SocialCrawl: Reddit Data API 2026](https://www.socialcrawl.dev/blog/reddit-data-api-2026)
- Commercial pricing of ~$12,000/year plus ~$0.24 per 1,000 calls derives from Reddit's 2023 announcement and one source says that figure is no longer in Reddit's terms — [ColdIQ: best Reddit APIs](https://coldiq.com/blog/best-reddit-apis)
- Several vendors report **new public API access requests stopped 31 October 2026, with remaining public API access ending March 2027** — [Techloy: Reddit API pricing 2026](https://www.techloy.com/reddit-api-pricing-in-2026-complete-guide-for-developers-and-businesses/). **All Reddit findings here are from vendor blogs, not Reddit's own documentation — treat as unverified and check Reddit's Data API wiki directly before building on it.**

**TIOBE — web-only, dataset is PAID**
- Updated **monthly**; ratings based on skilled-engineer counts, courses, third-party vendors and search counts from Google, Amazon, Wikipedia and Bing — [TIOBE index](https://www.tiobe.com/tiobe-index/)
- **No API.** The complete dataset (CSV, June 2001 to present) costs **US$5,000**, by request to sales@tiobe.com — [TIOBE index](https://www.tiobe.com/tiobe-index/)
- Free reuse of the published index is permitted with attribution: "Yes, the only condition is to refer to its original source" (www.tiobe.com) — [TIOBE index](https://www.tiobe.com/tiobe-index/)
- Free historical material includes a table of average positions 1986–2026 and a yearly Hall of Fame — [TIOBE index](https://www.tiobe.com/tiobe-index/)
- **Automated access / scraping terms: not addressed on the page — not verified.**

**RedMonk, ThoughtWorks Radar, State of JS/Python**
- RedMonk publishes periodic language rankings; a post "language rankings 1/26" exists at `https://redmonk.com/sogrady/2026/04/14/language-rankings-1-26/` — surfaced in search results but **not fetched; contents, licence and methodology not verified.**
- ThoughtWorks Radar PDFs are "© Thoughtworks, Inc. All Rights Reserved" — [Thoughtworks Radar vol. 30 PDF](https://thoughtworks.com/content/dam/thoughtworks/documents/radar/2024/04/tr_technology_radar_vol_30_en.pdf); [Thoughtworks Radar FAQ](https://www.thoughtworks.com/radar/faq)
- **No official Thoughtworks data download found.** An unofficial third-party project offers the radar volumes in CSV, JSON and Google Sheets, auto-checked weekly, and explicitly states it "is a personal project and is not officially affiliated with Thoughtworks"; its licence was **not verified** — [setchy/thoughtworks-tech-radar-volumes](https://www.github.com/setchy/thoughtworks-tech-radar-volumes)
- **State of JS / State of Python: no source found in this run. Licence, data availability and Dutch cut all not verified.**

### Inferences
- **Wireable in under an hour, keyless, zero registration:** npm downloads API, pypistats, HN Algolia, Stack Exchange tags, GitHub REST at 60/h (or 5,000/h after creating a free PAT, which takes two minutes), Wikidata SPARQL, Linguist YAML. That is enough to build a rising/falling signal for most of a 44-skill list without a single contract or key.
- **Not wireable in an hour:** Google Trends (gated alpha, application with reported non-response; pytrends dead), Reddit (approval + reported sunset), TIOBE ($5,000), Lightcast (nonprofit-only free tier), ThoughtWorks Radar (no official data feed, all-rights-reserved PDFs), CompetentNL (no published endpoint).
- Coverage mismatch to be aware of: package-registry downloads cover **Python (PyPI), JavaScript (npm)** well, and Java/Maven poorly from this environment (Maven probe failed). For a 44-skill list containing Spring Boot, Oracle APEX, PL/SQL, MuleSoft, Databricks and Terraform, **package download counts will only cover a minority of the list**. HN Algolia and Stack Exchange tags cover the rest by mention volume, which is a weaker but broader signal.
- GitHub's 60/h unauthenticated ceiling is the practical constraint: 44 skills × a few queries each is fine, but any repo-level time series needs a token.

### Gaps
- GitHub search-endpoint and GraphQL primary rate-limit numbers: **not verified.**
- Reddit's own current documented limits and the sunset dates: **not verified** against Reddit's Data API wiki.
- Google Trends' terms on automated querying: **not verified.**
- State of JS / State of Python data availability and licence: **no sources found.**
- RedMonk methodology, licence and latest edition: **not verified.**
- Maven Central / Maven download statistics: **not verified** (network probe failed).
- Exact Netherlands respondent count in the 2026 Stack Overflow survey: **not verified.**
- Stack Exchange API anonymous daily quota figure: **not verified.**

---

## PART 2, Q2: Which signals actually say anything about *Dutch employer demand*?

### Takeaway
**None of the Part 2 sources measure Dutch employer demand. Not one.** Every source inventoried here measures either global developer enthusiasm (surveys, HN, Reddit, Octoverse, TIOBE, RedMonk, Radar) or global machine consumption (npm, PyPI, GitHub). Using any of them as a demand proxy for the Dutch IT labour market introduces a systematic, directional bias — and the only Dutch-demand sources that exist are the national statistical ones (CBS/UWV), which are not technology-level.

### Cited Findings
- Stack Overflow's 2026 survey has 30,903 respondents across 169 countries — a Netherlands subset is derivable but small — [Stack Overflow blog: 2026 survey results](https://stackoverflow.blog/2026/10/06/the-results-of-the-2026-developer-survey-are-here/)
- Octoverse measures contributor counts on GitHub globally; its 2026 headline is global ("a new developer joins GitHub every second", TypeScript #1) — [GitHub blog: Octoverse](https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/)
- TIOBE's inputs are global search-engine counts (Google, Amazon, Wikipedia, Bing) and global counts of engineers, courses and vendors — no geographic segmentation offered — [TIOBE index](https://www.tiobe.com/tiobe-index/)
- npm/PyPI counts are download events, not job postings: the verified figure for `react` is 1.14 billion downloads in one month globally — live-probed 2026-12-04 — which is dominated by CI pipelines and mirrors, not by human adoption decisions.
- The Dutch sources that *do* measure the national labour market are statistical, not technological: CBS/UWV occupation-level data via BRC 2014 / ISCO-08 — [CBS Beroepenclassificatie](https://www.cbs.nl/nl-nl/onze-diensten/methoden/classificaties/onderwijs-en-beroepen/beroepenclassificatie--isco-en-sbc--) — and UWV's labour-market publications such as [Verwante beroepen UWV 2026](https://www.uwv.nl/assets-kai/files/e975e293-94d6-4216-b7d8-a0eab19b8f4c/verwante-beroepen-uwv-2026.pdf) and [UWV open match data](https://data.overheid.nl/en/dataset/uwv-open-match-data). Neither resolves to "Kubernetes" or "Terraform".
- CBS has begun publishing digital-skill scores per occupation using CompetentNL data (CNL-UWV) — [CBS: Digitale score voor beroepen (2026)](https://www.cbs.nl/-/media/_pdf/2026/27/digitale-score-voor-beroepen.pdf) — the closest thing found to an official Dutch technology-demand signal, but at occupation-score level, not technology level.

### Inferences
- **Where a global signal would be actively misleading for the Dutch market:**
  - *Enterprise/legacy stacks are systematically under-signalled.* The Dutch IT market has heavy demand for Oracle APEX, PL/SQL, Java/Spring Boot, MuleSoft and SAP/Salesforce consulting — exactly the categories with little GitHub, HN or npm footprint. A GitHub- or HN-driven trend engine would report Oracle APEX as "declining" while Dutch employer demand is flat or rising. This is the single biggest risk given the stated 16 roles and 44 skills.
  - *Octoverse's TypeScript/Rust growth story reflects open-source contribution behaviour, not hiring.* Rust at +162% contributors says almost nothing about Dutch vacancy counts for Rust, which are likely negligible.
  - *Stack Overflow's survey is self-selected and increasingly unrepresentative* — its own 2026 framing ("open for human developers only") and declining Q&A volume mean the respondent pool skews toward hobbyist and OSS-adjacent developers, not Dutch enterprise contractors.
  - *npm/PyPI download counts are machine traffic.* A package's downloads rise when CI runs more often; they are near-useless as an adoption-direction signal and should at most be used as a coarse liveness check.
  - *Google Trends, even if accessible, measures public curiosity*, with Dutch-language queries diluted because Dutch developers search in English — so an NL geo-filter would undercount rather than localise.
- The defensible design is to treat global signals as **momentum/novelty features only** and to source the actual demand signal from the Dutch job postings the system already ingests. The posting corpus itself is the only Dutch-employer-demand measurement available; global signals should be used to (a) suggest candidate new skills for the 44-item list, and (b) sanity-check that a skill is alive, never to rank Dutch demand.
- A practical, honest framing for the consuming system: compute rising/falling from **own-corpus posting frequency over time** (Dutch demand, direct measurement), and carry global signals as a separate, clearly-labelled "global developer momentum" column so the divergence between the two is visible rather than conflated.

### Gaps
- No free, technology-level, Netherlands-specific demand index was found. Dutch vacancy aggregators (Jobdigger, Intelligence Group, Textkernel Jobfeed) exist commercially but were **not researched in this run** — their pricing, coverage and terms are **not verified**.
- Whether CBS/UWV publish any open technology-level (as opposed to occupation-level) vacancy data: **not verified.**
