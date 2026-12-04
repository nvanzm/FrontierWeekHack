# Dutch (Netherlands) IT Job Vacancy Data Sources — API, Pricing, Legal and Quality Inventory

> Research date: 2026-12-04. Every figure below carries a source URL. Where a number could not be
> confirmed against a primary source it is marked **not verified** rather than guessed.
> Where a source is a competitor/vendor blog with an incentive to disparage an alternative, that is flagged.

---

## Q1. Adzuna API — free tier, NL coverage, salary semantics, description truncation, and what the terms permit

### Takeaway
Adzuna is a **freemium API with instant self-serve keys**, genuine and large Dutch coverage (~207k live NL vacancies, 14-day window), and it is by far the lowest-friction legitimate option for this project — but two hard constraints matter: **the API returns only a truncated description snippet**, and **commercial use beyond a 14-day evaluation trial requires a written licence agreement**.

### Cited Findings

**API type and signup friction**
- Freemium with instant key issue: "Every registered API user receives a free API key immediately, with no payment details required." Paid plans exist for higher volumes — [Adzuna Terms of Service](https://developer.adzuna.com/docs/terms_of_service)
- Auth is simple query-string `app_id` + `app_key` on every request; nine endpoints covering job ad search plus employment data (salaries, histograms, regional data, top companies); response formats JSON, JSONP, HTML, XLSX (XML "has not yet been finalised") — [Adzuna API Overview](https://developer.adzuna.com/overview)
- Adzuna does **not publish** its rate limits on the public docs; "limits are shown in your account rather than published" and "We may vary limits from time to time" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service); [JobsPipe Adzuna field guide](https://jobspipe.dev/blog/adzuna-api)

**Free-tier limits (secondary sources only — Adzuna itself does not publish them)**
- Most commonly cited default limits: **25 hits/minute, 250/day, 1,000/week, 2,500/month**, with higher limits requestable for commercial applications — [CleanJobData, article dated 2026-08-12](https://cleanjobdata.com/articles/how-to-integrate-adzuna-free-job-api)
- Same 250/day figure independently repeated in a third-party scraper README — [adzuna-job-scraper GitHub](https://github.com/shriram264/adzuna-job-scraper)
- **Conflict:** one JobsPipe page states roughly 1,000 calls/month (~33/day), while other JobsPipe pages give 2,500/month and 250/day — [JobsPipe free job API roundup](https://jobspipe.dev/blog/free-job-api)
- **Outlier to ignore:** a Pipeworx MCP wrapper advertises "50 calls/day free" — that is the wrapper's own limit, not Adzuna's — [Pipeworx Adzuna pack](https://pipeworx.io/packs/adzuna/)

**Netherlands coverage**
- adzuna.nl front page showed **206,904 vacancies in the Netherlands**, and the page states it covers positions **posted in the last 14 days** — [adzuna.nl/NL](https://www.adzuna.nl/NL)
- Regional/category snapshots from the same site: Noord-Holland 47,446; gemeente 22,377; stage 7,208; thuiswerk 9,076 — [adzuna.nl Noord-Holland](https://www.adzuna.nl/noord-holland), [adzuna.nl gemeente](https://www.adzuna.nl/gemeente), [adzuna.nl stage](https://www.adzuna.nl/stage), [adzuna.nl thuiswerk](https://www.adzuna.nl/thuiswerk)
- Adzuna has operated in the Netherlands **since January 2014** — [Wikipedia: Adzuna](https://en.wikipedia.org/wiki/Adzuna)
- Country count is disputed in secondary sources: docs list **19 country endpoints** while Adzuna's marketing says it operates in **20 countries**; a separate source says 16 — [Hirebase Adzuna review, facts checked 2026-10-21](https://www.hirebase.org/compare/adzuna-api-review); [JobsPipe Adzuna guide](https://jobspipe.dev/blog/adzuna-api)

**Salary: real or predicted**
- Responses carry `salary_min`, `salary_max` and a `salary_is_predicted` flag; the official search docs show the flag with value `0` in examples but **do not define it** — [Adzuna /search docs](https://developer.adzuna.com/docs/search)
- Third-party consensus on semantics: `salary_is_predicted = "1"` means **Adzuna estimated the figure from similar postings because the advert stated no salary**; `"0"` means advertiser-stated. Guidance is to check the flag before displaying pay as the employer's number — [JobsPipe Adzuna guide](https://jobspipe.dev/blog/adzuna-api); [CleanJobData](https://cleanjobdata.com/articles/how-to-integrate-adzuna-free-job-api)
- The flag is returned on both the search endpoint and the `get_ad` endpoint — [JobsPipe Adzuna guide](https://jobspipe.dev/blog/adzuna-api)
- Adzuna separately brands its salary prediction product "Jobsworth", and the ToS treats "Publishing Jobsworth salary estimates" as a distinct permitted use with its own attribution icon — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)

**Description truncation (critical for skill extraction)**
- Official docs state plainly: "we currently only provide a snipped [sic] of the job description in the response" — [Adzuna /search docs](https://developer.adzuna.com/docs/search)
- No length limit is published; no full-text detail endpoint exists, so the only route to full text is following `redirect_url` to the original posting (which is scraping) — [CleanJobData](https://cleanjobdata.com/articles/how-to-integrate-adzuna-free-job-api)
- Other fields returned per ad: `id`, `title`, `created`, `redirect_url`, `category`, `company`, `location`, `latitude`, `longitude`, `contract_type`, `contract_time` — [Adzuna /search docs](https://developer.adzuna.com/docs/search)

**Terms: commercial use, caching, redistribution, attribution**
- Permitted uses are enumerated as: "Personal job search", "Publishing Adzuna ad listings", "Publishing Jobsworth salary estimates", "Personal and academic research" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- "Any other use, including commercial analysis, resale of data, and sales prospecting or lead generation" requires Adzuna's **written agreement** — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- Commercial/government/academic use is "permitted subject to a **14 day trial period**", and that trial is "strictly for the purpose of validating the general coverage and quality of the data" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- During the trial the data "may not be used in its original format **or in aggregation** (including but not limited to vacancy counts, average salaries etc)" to deliver ongoing work or research without written consent — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- After the trial, a licence agreement is required for any use in a product or service that generates revenue or leads — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- Attribution is mandatory: each advert must be labelled "Adzuna" at **at least 116 × 23 pixels** hyperlinked to the Adzuna domain; each Jobsworth estimate needs an icon **at least 20 × 20 pixels** plus the words "Adzuna Jobsworth", both linking to the salary predictor page — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- For research use: "An API user shall acknowledge Adzuna as the source of all salary and vacancies data wherever it is published" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- On termination: "an API user shall immediately remove all insertion codes and data acquired from Adzuna from all pages of its web sites" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- Other restrictions: no disclosure of Adzuna Confidential Information without written consent; contacting a third-party content provider causes immediate revocation; "Creation of multiple accounts for a single entity or individual will immediately be considered misuse" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)

### Inferences
- A one-day internal hackathon demo plausibly falls under the 14-day evaluation trial (validating coverage and data quality) rather than requiring a licence — but the trial clause explicitly forbids using even **aggregate** output (vacancy counts, average salaries) for ongoing work without written consent. A market-research agent that publishes NL IT vacancy counts or salary averages as a product is exactly the use the ToS reserves for a licence.
- Because descriptions are snippets only, **skill extraction from Adzuna alone will be weak**. The architecture should either (a) extract skills from title + snippet and accept lower recall, or (b) pair Adzuna with a source that returns full descriptions (Arbeitnow, Remotive, JSearch, Jooble) for the subset of roles where full text matters.
- `salary_is_predicted` must be filtered on. Treating all `salary_min`/`salary_max` as employer-stated would systematically corrupt a salary-benchmark feature, since Adzuna back-fills estimates for ads with no stated pay.
- The 14-day window on adzuna.nl is a *site* statement; whether the API's `max_days_old` can reach further back is unconfirmed. Plan for **no meaningful historical depth** from Adzuna's free search endpoint.

### Gaps
- **Adzuna's own published rate limits: not verified.** Adzuna deliberately does not publish them; the 25/min–250/day–1,000/week–2,500/month set comes only from secondary sources, and at least one secondary source contradicts the monthly figure. The authoritative value is visible only inside a logged-in Adzuna account.
- **`results_per_page` maximum and maximum page depth: not verified.** Both the official docs page and every secondary source show `results_per_page=20` or `=50` as examples without stating a cap. `/activedocs` returned no readable parameter list without a login.
- **`max_days_old` maximum / historical depth via API: not verified.** The parameter is widely used in the wild but neither the public docs nor any secondary source consulted states its ceiling.
- **Whether `nl` is a documented country code: not formally verified** from the docs (only `gb` appears in examples, and the country list was not retrievable). However adzuna.nl exists as a full Adzuna country site since 2014, so the `nl` endpoint's existence is near-certain — treat as "strongly indicated, not documented".
- **Adzuna paid licence pricing: not verified / not published anywhere.** No public figure exists; it is a sales conversation.
- **Explicit caching/storage clause: absent.** The ToS has no caching rule. Only the trial-period aggregation restriction and the on-termination deletion obligation bear on storage.

---

## Q2. Realistic alternatives — API type, limits, pricing, friction, Dutch fitness

### Takeaway
Only a handful of these are genuinely self-serve and NL-relevant: **Jooble (free, gated by a request form, 100 req/day), Careerjet (free partner key, hard 10-page × 100-result cap), JSearch on RapidAPI (freemium, 200 req/mo free), SerpApi Google Jobs (freemium, 250 searches/mo free)**. Everything in the enterprise tier (Textkernel, Lightcast, Coresignal, Jobdigger, Intelligence Group) is quote-based with sales contact and is out of reach for a one-day build. Arbeitnow/Remotive/Findwork are free but have effectively no Dutch IT coverage.

### Cited Findings

**Jooble API — free, but form-gated**
- Access requires submitting a form with name, position, email, website and phone: "To get started with the Jooble REST API, please fill out the following form. This is required to obtain a key." Code examples in PHP, JS, Ruby, C#, Python 3.5, Python 2.7. No pricing, limits, countries, or response schema on the landing page — [jooble.org/api/about](https://jooble.org/api/about)
- Official help centre states a limit of **100 requests per day per key for a specific country**, resetting at midnight UTC; exceeding it returns HTTP 429; higher limits can be requested per key — [Jooble REST API documentation, Help Center](https://help.jooble.org/en/support/solutions/articles/60001448238-rest-api-documentation)
- **Keys are country-specific**: each Jooble domain requires its own unique REST API key — [Jooble Help Center](https://help.jooble.org/en/support/solutions/articles/60001448238-rest-api-documentation)
- **Conflicting third-party claims**: several guides assert the free plan is a **lifetime** cap of 500 requests per key rather than a daily quota — [CleanJobData Jooble guide](https://cleanjobdata.com/articles/jooble-api-guide); [CleanJobData vs Jooble](https://cleanjobdata.com/vs/jooble-api). The official help centre (daily 100) is the more direct source; the discrepancy is unresolved.
- A RapidAPI Jooble listing shows 1,000 requests/hour, but it is unclear whether that reflects Jooble's own API — [RapidAPI Jooble pricing](https://rapidapi.com/jooble-jooble-default/api/jooble/pricing)
- Practical note from developer discussion: transient failures with retries consume the 100/day quota, so retry logic must be budgeted — [freehire PR #5195 (Jooble aggregator source)](https://github.com/strelov1/freehire/pull/5195)

**Careerjet API — free partner key, hard result ceiling**
- Endpoint `https://search.api.careerjet.net/v4/query` (HTTP GET); Basic auth with the API key as username and an empty password; "Each publisher website requires a unique API key" from a Publisher account — [Careerjet Partners API](https://www.careerjet.com/partners/api/)
- Documented caps: `page_size` 1–100 (default 20); **`page` 1–10**; `offset` 1–999 (default 0); `fragment_size` default **120 characters**; `user_ip` and `user_agent` are **required** (403 without them). No rate limits documented — [Careerjet Partners API](https://www.careerjet.com/partners/api/)
- Fields returned: title, company, date, **description (excerpt)**, locations, salary, salary_currency_code, salary_min, salary_max, salary_type (Y/M/W/D/H), url — [Careerjet Partners API](https://www.careerjet.com/partners/api/)
- Locale codes take the form `[language]_[COUNTRY]` and "must match the list of supported locale codes"; default `en_GB`; a 400 is returned for an unsupported locale — [Careerjet Partners API](https://www.careerjet.com/partners/api/)

**JSearch (RapidAPI) — freemium, cheap, aggregates Google for Jobs**
- Official RapidAPI tiers: **Basic free = 200 requests/month (hard limit); Pro $25/mo = 10,000; Ultra $75/mo = 50,000; Mega $150/mo = 200,000**, each with a per-second rate limit (5 rps on Pro up to 20 rps on Mega) and a 10,240 MB/month bandwidth allowance. Overage: +$0.003/request on Pro, +$0.002 on Ultra, +$0.001 on Mega — [RapidAPI JSearch pricing](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch/pricing)
- OpenWeb Ninja (the publisher's own site) matches those figures and adds pay-as-you-go at **$0.005 per use** with no monthly fee, 5 rps — [OpenWeb Ninja JSearch](https://www.openwebninja.com/api/jsearch)
- A third-party comparison dated 2026-11-23 lists slightly different prices ($24.99 / $74.99 / $149) — likely rounding or an older snapshot — [Hirebase JSearch review](https://www.hirebase.org/compare/jsearch-review)
- Signup friction: instant, self-serve RapidAPI key.

**SerpApi (Google Jobs engine) — freemium, published ladder**
- Free $0/mo = **250 searches/month, 50 searches/hour**. Paid: Starter $25 = 1,000; Developer $75 = 5,000; Production $150 = 15,000; Big Data $275 = 30,000; Searcher $725 = 100,000; Volume $1,475 = 250,000; Infrastructure $2,750 = 500,000; Cloud 1M $3,750 = 1,000,000; up to Cloud 54M $106,050 — [SerpApi pricing](https://serpapi.com/pricing)
- The pricing page does not mention the Google Jobs engine specifically or its availability per plan — [SerpApi pricing](https://serpapi.com/pricing)
- Signup friction: instant self-serve.

**Apify — paid per-result actors wrapping scrapers (not an API over licensed data)**
- Platform plans: **Free $0 (includes $5 platform usage/month, then blocked until next cycle); Starter $19/mo ($19 usage); Scale $199/mo; Business $999/mo**; annual pricing $17/$179/$899 per month equivalent. Unused usage does not roll over — [Apify pricing](https://apify.com/pricing)
- Example actor cost: the widely used Indeed scraper starts at **$3.00 per 1,000 job listings**, pay-per-event, cheaper on higher subscription plans. Output includes a complete `description` field plus `descriptionHTML`; optional `parseCompanyDetails` adds company description/website/logo/size/rating — [Apify misceres/indeed-scraper](https://apify.com/misceres/indeed-scraper)
- Apify's own legal framing: its scrapers "do not extract any private user data" and collect only publicly shared data, but it warns results "could contain personal data", advises against scraping personal data without a legitimate reason, and recommends consulting your own lawyers. **The actor page does not discuss Indeed's Terms of Service** — [Apify misceres/indeed-scraper](https://apify.com/misceres/indeed-scraper)
- Dutch-specific actors exist, e.g. multiple Nationale Vacaturebank scrapers, one of which "describes direct HTTP requests to the NVB internal JSON API" and another advertising it "collects recruiter name and email on the majority of listings" — [Apify unfenced-group NVB scraper](https://apify.com/unfenced-group/nationale-vacaturebank-scraper); [Apify solidcode NVB scraper](https://apify.com/solidcode/nationalevacaturebank-scraper)
- Werk.nl (UWV) actors also exist — [Apify parsebird werk-nl-jobs-scraper](https://apify.com/parsebird/werk-nl-jobs-scraper); [Apify blackfalcondata werk-scraper](https://apify.com/blackfalcondata/werk-scraper)

**Arbeitnow — free, no auth, full descriptions, but German**
- The public endpoint returns a `data` array where each record's `description` field contains the **full job text as HTML**, plus `slug`, `company_name`, `title`, `remote`, `url`, `tags`, `job_types`, `location`, `created_at` — [Arbeitnow job board API](https://www.arbeitnow.com/api/job-board-api)
- Observed `location` values in the sampled response were all German: Munich, Berlin, Frankfurt am Main, Frankfurt (Hesse), "Munich, Bavaria". The site also links to "English Speaking Jobs in Germany" — [Arbeitnow job board API](https://www.arbeitnow.com/api/job-board-api)

**Remotive — free, tiny, explicitly restricts redistribution**
- The public endpoint returned **15 jobs total** (`job-count` and `total-job-count` both 15) at time of fetch. Fields: id, url, title, company_name, company_logo, category, tags, job_type, publication_date, candidate_required_location, salary, **description (HTML, full)** — [Remotive remote-jobs API](https://remotive.com/api/remote-jobs)
- Usage terms stated inline in the response: jobs are **delayed by 24 hours**; data should be requested **no more than about four times a day** and excessive requests may be blocked; listings must link back to Remotive and credit it as the source; and Remotive asks that **jobs not be submitted to third-party sites such as Jooble, Neuvoo, Google Jobs or LinkedIn Jobs**. A private paid API exists at a **starting budget of $5,000/month** — [Remotive remote-jobs API](https://remotive.com/api/remote-jobs)
- No Netherlands-specific roles were visible in the sampled subset (one "Worldwide" entry).

**Findwork — could not be assessed**
- `findwork.dev/developers/` returns a sign-in page only; no public documentation of pricing, auth, rate limits, pagination, coverage or fields is reachable without an account — [findwork.dev/developers](https://findwork.dev/developers/)

**Coresignal — paid, credit-based, published ladder**
- Monthly plans: Mini $49 (2,500 credits); Starter $199 (12,000); Pro $499 (35,000); Growth $1,000 (150,000); Premium $1,500 (1,000,000); Scale $3,000 (4,000,000); Elite $5,000 (10,000,000). A free tier with 2,000 credits appears in the comparison table, plus a 7-day free trial — [Coresignal pricing](https://coresignal.com/pricing/)
- **Each job posting costs 1 credit per full data record.** The bulk jobs dataset (482M+ postings) is quote-based, **starting from $1,000** — [Coresignal pricing](https://coresignal.com/pricing/)

**Textkernel Jobfeed / Market IQ — paid, quote-based, the canonical Dutch vacancy dataset**
- Textkernel's Dutch Jobfeed page advertises "Prijzen vanaf €100/Maand" without stating what that includes — [textkernel.com/nl/jobfeed](https://www.textkernel.com/nl/jobfeed/)
- The API itself is **not publicly priced**; both Market IQ API and the Data Feed route to a contact form — [JobsPipe Textkernel review](https://jobspipe.dev/blog/textkernel-review)
- Reported rate limits: **4 requests/second and 30 requests/minute** per account on Market IQ — [JobsPipe Textkernel review](https://jobspipe.dev/blog/textkernel-review) *(vendor-competitor blog; treat as secondary)*
- Scope claimed by Textkernel: more than 3 billion current and historical job postings across more than 33 million websites — [JobsPipe Textkernel review](https://jobspipe.dev/blog/textkernel-review)
- Third-party Apify wrapper exists but **requires your own Textkernel credentials** and bills $12.00 per 1,000 job results on top of your Textkernel contract — [Apify Jobfeed Labor Market Data API](https://apify.com/nabeelbaghoor/jobfeed-labor-market-data-api)

**Lightcast (formerly Emsi/Burning Glass) — paid, licence-gated**
- Official docs: OAuth 2.0 bearer tokens valid one hour; the `postings:us` scope is required for US postings; "By default, all clients are allowed a maximum of 5 requests per second" with higher limits on request — [Lightcast US Job Postings docs](https://docs.lightcast.io/lightcast-api/reference/overview-us-job-postings)
- Access was reportedly split in April 2026 into public-good access (nonprofits/public sector, after approval) and commercial access (licence requested via a form, routed to a sales rep, with time-bound test access during evaluation) — [JobsPipe Lightcast guide](https://jobspipe.dev/blog/lightcast-api) *(vendor-competitor blog)*
- Rough cost signal from AWS Marketplace listings: single-country datasets with raw data and taxonomies at roughly **$22,000–$27,500/year** — [Bloomberry: best job posting data providers](https://bloomberry.com/blog/the-best-job-posting-data-providers-i-recommend-in-2025/) *(competitor blog; estimate only)*

**Jobdigger (NL) — paid, quote-based, deepest Dutch history**
- Collects vacancies from across the Dutch web — job boards, social media and corporate websites — and states it holds **at least five years of historical and current vacancy data** at national, provincial, COROP and municipal level — [Jobdigger vacatures](https://www.jobdigger.nl/vacatures/)
- Its API can push all vacancies from its database to a job board; Insights can load lead lists into an ATS via API; datafeeds come as one-off delivery or real-time dataflow in Excel, XML or JSON, or via API — [Jobdigger vacatures](https://www.jobdigger.nl/vacatures/); [Jobdigger Insights](https://www.jobdigger.nl/jobdigger-insights/); [Jobdigger Data](https://www.jobdigger.be/jobdigger-data-uit/)

**Intelligence Group / Giant (NL) — paid, quote-based**
- The Giant platform is available as a dashboard or via API; "For custom API integrations, Intelligence Group will contact you to discuss the setup"; the Giant API targets ATS, VMS, HRIS and job board platforms; pricing depends on number of calls and data points — [Intelligence Group HR Tech](https://intelligence-group.nl/hr-tech/); [Intelligence Group](https://intelligence-group.nl/)
- Intelligence Group's Vacatureverbeteraar combines **Jobdigger's vacancy database** with Intelligence Group's own data — [Vacatureverbeteraar over ons](https://vacatureverbeteraar.intelligence-group.nl/over-ons)

**OTYS / Broadbean — ATS-side APIs, wrong direction for market research**
- OTYS Web API is a REST API that exposes vacancies, recruiters and application forms **of a single OTYS customer**, with endpoints such as `/api/vacancies`; auth via API key plus a temporary token — [OTYS Web API Integration Guide](https://webapi.otys.app/api/integration-guide); [Kobalt Digital OTYS koppeling](https://kobaltdigital.nl/expertises/api-koppelingen/otys)
- Broadbean is a multiposter that pushes vacancies **out** to job boards; OTYS lists Broadbean as a partner for extending vacancy distribution — [OTYS uitzenden](https://www.otys.com/nl/otys-markten/uitzenden/page/3/); [Broadbean integrations overview](https://integrations.broadbean.com/213312029-Broadbean-Overview.html)

### Inferences
- **Self-serve ladder for this project, in order of friction:** JSearch and SerpApi (instant card-free keys) → Adzuna (instant key, but licence clause) → Careerjet (publisher account) → Jooble (form + manual approval, country-specific keys) → everything else (sales call).
- Careerjet's `page 1–10 × page_size ≤ 100` means a **hard ceiling of ~1,000 results per query**; to reach 500–2,000 NL IT postings you must fan out across many distinct `keywords`/`location` queries rather than paginate deeply. The same shape applies to most of these APIs.
- Jooble's **country-specific keys** are an advantage here: an `nl.jooble.org` key gives a purely Dutch feed with no filtering waste — but 100 requests/day is a real constraint for a bulk pull, and the daily-vs-lifetime contradiction must be resolved empirically on day one.
- Arbeitnow, Remotive and Findwork are **not viable primary sources** for a Dutch IT market agent: Arbeitnow is Germany-centric, Remotive returned 15 jobs and explicitly discourages aggregation and frequent polling, Findwork is undocumented behind a login. Arbeitnow remains interesting only as a free source of *full-text* descriptions for prompt/pipeline development.
- Apify is the pragmatic fallback for full descriptions and Dutch-only boards, but it is **scraping with a billing wrapper**, which the project's "no scraping, APIs only" rule excludes. Apify's own page pointedly declines to address the target site's ToS.
- Textkernel Jobfeed is the single best-fit dataset for Dutch vacancy market research (it is the de-facto Dutch standard, with history and full-text), and Jobdigger is its closest Dutch competitor with ≥5 years history — but both are sales-led and cannot be onboarded in a day.

### Gaps
- **Jooble free-tier quota: contradictory.** Official docs say 100/day; multiple third parties say 500 lifetime. Not resolved.
- **Jooble NL coverage, response fields, full-vs-snippet description, salary presence: not verified.** The public landing page documents none of it; it is visible only after key approval.
- **Careerjet supported locale list: not verified.** `careerjet.com/partners/api/locales.html` and `/docs.html` both returned 404. A `careerjet.nl` domain exists, so `nl_NL` is very likely supported, but this is **not confirmed** — test it against the API and expect a 400 if wrong.
- **Careerjet rate limits: not documented anywhere.**
- **Whether SerpApi's Google Jobs engine is available on the free plan: not verified** — the pricing page does not break it out by engine.
- **JSearch NL IT volume, history depth, and whether it returns full or truncated descriptions: not verified.**
- **Textkernel and Lightcast actual contract prices: not verified / not published.** The €100/month Jobfeed figure is a starting price for an unspecified bundle, not an API price.
- **Jobdigger and Intelligence Group pricing and API documentation: not public.** No endpoints, schemas or figures found.
- **Coresignal's Dutch IT posting volume specifically: not verified.** Only the global 482M+ postings figure is published.

---

## Q3. Large Dutch job boards — public/partner APIs, ToS and robots.txt

### Takeaway
**None of the major Dutch consumer job boards offers a public, self-serve vacancy-search API.** Their robots.txt files consistently disallow the parameterised search and vacancy-detail paths that an automated collector would need, which means every one of them falls on the "would require scraping" side of the project's design rule.

### Cited Findings

**Indeed.nl**
- robots.txt under `User-agent: *` allows `/` then disallows country job-listing paths (`/jobs/US/`, `/jobs/GB/`), `/jobs/title`, `/viewjob`, `/m/viewjob`, and search/pagination parameter patterns such as `/*&start=` — [nl.indeed.com/robots.txt](https://nl.indeed.com/robots.txt)
- A block covering search and retrieval/grounding bots (Googlebot, Google-Extended, ChatGPT-User, Slurp, DuckDuckBot, PerplexityBot, Claude-User, Claude-SearchBot, OAI-SearchBot and others) adds bare-path disallows `Disallow: /jobs` and `Disallow: /viewjob` — [nl.indeed.com/robots.txt](https://nl.indeed.com/robots.txt)
- A **full-site `Disallow: /`** is applied to OmniExplorer_Bot, ia_archiver, GoogleOther, **Scrapy**, Webzio and several other crawlers — [nl.indeed.com/robots.txt](https://nl.indeed.com/robots.txt)
- Training bots (GPTBot, CCBot, anthropic-ai, ClaudeBot, Bytespider and others) are disallowed from `/jobs`, `/viewjob`, `/career/`, `/cmp/`, `/companies/` — [nl.indeed.com/robots.txt](https://nl.indeed.com/robots.txt)
- Dutch legal terms: the only automated-access clause found in the readable portion is in Deel A §3 (Solliciteren op vacatures), item 5 (Beperkingen), which prohibits "Het gebruik van automatisering, scripting of bots om het proces van Direct Solliciteren te automatiseren" — i.e. it targets automating the *application* flow — [nl.indeed.com/legal](https://nl.indeed.com/legal)

**LinkedIn**
- robots.txt opens by stating that using robots or other automated means to access LinkedIn "without the express permission of LinkedIn" is prohibited; limited automated access may be allowed mainly for approved public search engines, via an email permission request governed by LinkedIn's separate Crawling Terms and Conditions — [linkedin.com/robots.txt](https://www.linkedin.com/robots.txt)
- `__usage_ai-training` is disallowed from the entire site (`Disallow: /`) — [linkedin.com/robots.txt](https://www.linkedin.com/robots.txt)
- Jobs-related disallows for Googlebot/Bingbot/Applebot/Yandex include `/jobs?runSearch*`, `/jobs/view/externalApply/`, `/jobs-guest/`, `/api/jobPostings/jobs*`, `/job-apply/`, `/jsearch*`, plus `/search*`, `/voyager/api` — [linkedin.com/robots.txt](https://www.linkedin.com/robots.txt)

**Jobbird.com (operates NL, DE and UK sections)**
- robots.txt `User-agent: *` disallows, among others, `/*/api`, `/*/export`, `/*/xml`, `/*/ajax/*`, and for the Dutch section specifically **`Disallow: /nl/vacature?*`** (the parameterised vacancy search), `/nl/mijn/*`, `/nl/vacature-mailing/*`, `/nl/opgeslagen-vacatures`, `/nl/amp/*`; `Allow: /nl/mijn/cv-plaatsen`. Equivalent rules exist for `/de/stellenangebote?*` and `/uk/job?*`. **No crawl-delay is specified.** Sitemaps are published per language including `https://www.jobbird.com/nl/sitemaps/index.xml` — [jobbird.com/robots.txt](https://www.jobbird.com/robots.txt)

**Werkzoeken.nl**
- robots.txt has two `User-agent: *` groups, **no Crawl-delay and no Sitemap directive**. Group 1 blocks account/cart/checkout, internal/staff/extranet areas, CV databases and CV downloads, vacancy application ("solliciteren") pages, legal pages under `/over-ons/`, and the `/nl/` and `/en/` language directories. Group 2 blocks any URL containing tracking/campaign parameters, session/login/cache parameters, and **search, filter, sorting and pagination parameters** — [werkzoeken.nl/robots.txt](https://www.werkzoeken.nl/robots.txt)
- Werkzoeken.nl does document receiving applications **via Broadbean**, i.e. an inbound/ATS integration rather than an outbound vacancy API — [Werkzoeken.nl support: Broadbean](https://www.werkzoeken.nl/support/228-hoe-ontvang-ik-sollicitaties-in-broadbean/)

**Magnet.me**
- robots.txt `User-agent: *`: `Allow: /` and `/llms.txt`, **`Crawl-delay: 1`**, 13 sitemaps. Disallows include `/applyExternally` (and `?*`), `/admin*`, `/analytics/*`, `/api/clickstream/events`, `/rest-api/users/me/session-start`, `/rest-api/views/bulk`, and critically **any path under `/_/`, `/en/`, `/en-GB/`, `/nl/` or `/nl-NL/` containing `query=` or `country=`** — i.e. the parameterised job-search URLs. `MagnetmeBot`, `proximic` and `laboraybot` are each given `Disallow: /` — [magnet.me/robots.txt](https://magnet.me/robots.txt)

**Nationale Vacaturebank**
- The site's robots.txt and algemene voorwaarden **could not be retrieved** (fetch blocked; search returned only third-party scraper marketing pages).
- Third-party scraper listings describe the site as "the Netherlands' second-largest job portal with 100K+ listings" and one describes making "direct HTTP requests to the NVB internal JSON API"; another advertises collecting "recruiter name and email on the majority of listings" — [Apify unfenced-group NVB scraper](https://apify.com/unfenced-group/nationale-vacaturebank-scraper); [Apify solidcode NVB scraper](https://apify.com/solidcode/nationalevacaturebank-scraper). These are vendor marketing pages, **not statements from Nationale Vacaturebank**.

**Monsterboard.nl**
- `monsterboard.nl/robots.txt` returned **HTTP 403 Forbidden** to an automated fetch — itself a signal that the site actively blocks non-browser agents. Not verified further.

**Honeypot, Technisch Werken**
- Not researched within this budget. **No findings.**

### Inferences
- The pattern across Jobbird, Werkzoeken and Magnet.me is identical and deliberate: *content pages are crawlable for SEO, parameterised search results are not*. An automated collector needs exactly the parameterised search paths, so robots.txt compliance and bulk collection are mutually exclusive on these sites.
- An "internal JSON API" discovered by a third party (as advertised for Nationale Vacaturebank) is **not a public API**. Using an undocumented internal endpoint is scraping by another name and should be treated as out of scope under the project's rule, regardless of how convenient the JSON is.
- Indeed.nl explicitly names Scrapy and the major AI crawlers in full-site or path-level disallows. There is no reading of that file under which a bulk collector is permitted.
- Magnet.me's `Crawl-delay: 1` is the only crawl-delay found and applies to the pages that are allowed — not to the disallowed search paths.

### Gaps
- **Nationale Vacaturebank robots.txt and algemene voorwaarden: not verified.** Direct fetch was blocked and no primary text was found. This is the single most important unverified item in this section, because NVB is one of the two largest Dutch boards.
- **Monsterboard.nl robots.txt and ToS: not verified** (403 to automated fetch).
- **Indeed's full Dutch ToS on scraping: not verified.** Only ~25% of the 392k-character legal page was readable; the clause explicitly covering crawling/copying of listings, if present, is in the unread portion. The clause actually found addresses automating applications, not data collection — do not cite it as a scraping prohibition.
- **Honeypot.io and Technisch Werken: not researched.** No API, ToS or robots.txt findings.
- **Whether any of these boards offers a partner/affiliate XML feed:** not verified for any of them. Dutch boards commonly accept inbound feeds (Broadbean, OTYS) but outbound vacancy feeds for third parties were not found documented for any of them.

---

## Q4. UWV / werk.nl — is there an open vacancy dataset or API?

### Takeaway
**No officially documented public vacancy search API from UWV/werk.nl was found.** UWV does publish an open dataset ("UWV Open Match Data") covering werk.nl vacancies and anonymised CVs via the Dutch government open-data portal, but it appears to be a periodic/historical dataset rather than a live feed.

### Cited Findings
- "UWV Open Match Data" is listed as an open dataset covering vacancies and anonymised CVs in werk.nl, with a listing noting the dataset starts per turn date 25-11-2019 — [api.store listing of UWV Open Match Data](https://api.store/netherlands-api/ministerie-van-binnenlandse-zaken-en-koninkrijksrelaties-api/uwv-open-match-data-api)
- Multiple Apify actors scrape werk.nl without a werk.nl login or API key; one states it reads the vacancies werk.nl shows to logged-out visitors — [Apify parsebird werk-nl-jobs-scraper](https://apify.com/parsebird/werk-nl-jobs-scraper); [Apify santamaria werk-nl-scraper](https://apify.com/santamaria-automations/werk-nl-scraper)
- One scraper listing claims werk.nl has a "public vacancy API (no account required)", but it is undocumented; a third-party wrapper service states there is **no publicly documented REST API from werk.nl itself for real-time vacancy search**, while noting UWV publishes open data through data.overheid.nl — [Apify blackfalcondata werk-scraper](https://apify.com/blackfalcondata/werk-scraper); [parse.bot werk.nl API](https://parse.bot/marketplace/ee27aa44-cad3-4f9e-a1ec-0ceab54d5ec4/werk-nl-api)

### Inferences
- UWV open data is attractive for *historical* Dutch labour-market context (it is public-sector, free, and licence-clean) but is unlikely to serve as a live vacancy feed for a demo requiring current postings.
- The "public vacancy API" referenced by scraper vendors is almost certainly werk.nl's own internal front-end JSON endpoint. Same conclusion as NVB: undocumented internal endpoint ≠ public API, and it should be excluded under "APIs only".

### Gaps
- **data.overheid.nl UWV dataset specifics: not verified.** Update frequency, licence (CC0 / CC-BY?), field schema, whether full job descriptions are included, whether IT roles are classifiable (ISCO/BRC codes), and current availability as of late 2026 were all unconfirmed — the portal itself was not fetched within budget. This is a worthwhile 10-minute follow-up.
- **Whether werk.nl exposes a documented partner API to employers/intermediaries: not verified.**

---

## Q5. Indeed and LinkedIn — current (late 2026) status of their public job APIs

### Takeaway
Both are **closed to new general-purpose developers as of late 2026**. Indeed's Publisher job-search API is gone and its remaining APIs push data *into* Indeed; LinkedIn's only official jobs API is a partner-gated Job Posting (write) API whose own documentation says LinkedIn is not accepting new partnerships. Neither is a viable source for this project.

### Cited Findings

**Indeed**
- Multiple independent sources state there is no open Indeed job-search API in 2026, and that the old `apisearch` / `apigetjobs` endpoints no longer return jobs — [Scrape.do: Is there an Indeed API](https://scrape.do/blog/indeed-api/); [RolesAPI: Does Indeed have an API](https://rolesapi.com/blog/does-indeed-have-an-api/)
- Timing accounts conflict: one source says Indeed stopped admitting new publishers to the Publisher Program in **late 2020**; another reports the API stopped working around **2023** and that the author could find no official Indeed announcement with a date; a third reports the documentation URL and the `api.indeed.com` host stopped resolving on **20 November 2026** (single source, uncorroborated) — [JobsPipe: what happened to the Indeed Publisher API](https://jobspipe.dev/blog/indeed-publisher-api); [CleanJobData: Indeed Publisher API deprecated](https://cleanjobdata.com/articles/indeed-publisher-api-deprecated); [JobsPipe Indeed source page](https://jobspipe.dev/sources/indeed)
- Indeed's remaining APIs — Job Sync API, Indeed Apply, Disposition Sync — move data from an employer or ATS **into** Indeed and return no search results. The Publisher JavaScript Plugin is a widget for approved partners with no raw data — [RolesAPI Indeed API guide](https://rolesapi.com/blog/indeed-api/)
- **Caveat:** nearly all of these are vendors selling alternative job-data APIs or scraping services (RolesAPI, CleanJobData, Scrape.do, JobsPipe), so their framing is self-serving. **No official Indeed announcement confirming the shutdown or its date was found.**

**LinkedIn**
- LinkedIn's own documentation states: "We are currently not accepting new partnerships for LinkedIn's Job Posting API. If you would like to gain access to LinkedIn's Job Posting APIs please request access to Apply Connect." — [Microsoft Learn: LinkedIn Job Posting API Overview (li-lts-2026-03)](https://learn.microsoft.com/en-us/linkedin/talent/job-postings/api/overview?view=li-lts-2026-03)
- The Job Posting API is a **write** API intended for ATS and job-distribution platforms; access requires being an approved LinkedIn Talent Solutions partner and signing an API agreement — [Microsoft Learn Job Posting API Overview](https://learn.microsoft.com/en-us/linkedin/talent/job-postings/api/overview?view=li-lts-2026-03); [CleanJobData: LinkedIn Jobs API 2026](https://cleanjobdata.com/articles/linkedin-jobs-api)
- There is no public search/read endpoint: "LinkedIn does not offer a public, open-access Jobs Search API for general use" — [CleanJobData: LinkedIn Jobs API 2026](https://cleanjobdata.com/articles/linkedin-jobs-api)
- Commercial products marketed as a "LinkedIn jobs API" are scrapers or datasets, and one source notes this is still automated access under LinkedIn's terms — [Scrapfly LinkedIn API guide](https://scrapfly.io/blog/posts/guide-to-linkedin-api-and-alternatives)
- **Caveat:** most of the supporting commentary is vendor blogs; the Microsoft Learn page (dated to the `li-lts-2026-03` doc version) is the only primary source here, and it confirms the closed-partnership status.

### Inferences
- For a late-2026 project, Indeed and LinkedIn should be written off entirely as API sources. Any product claiming to be an "Indeed API" or "LinkedIn Jobs API" today is reselling scraped data and carries the target site's ToS risk, not the reseller's.
- The Microsoft Learn doc version string `li-lts-2026-03` dates the LinkedIn statement to at least March 2026 — this is the most reliable "as of late 2026" anchor in this whole report. The Indeed shutdown date, by contrast, rests on uncorroborated vendor claims and should be presented as "no longer functional, exact date unconfirmed".

### Gaps
- **Official Indeed announcement or date: not verified.** No primary Indeed source confirming the Publisher API shutdown was found. The "20 November 2026" DNS claim rests on a single vendor source and should not be stated as fact.
- **Whether LinkedIn has reopened any read-side partnership since March 2026: not verified** beyond the `li-lts-2026-03` documentation version.

---

## Q6. Which single source for a one-day hackathon demo needing ~500–2,000 Dutch IT postings?

### Takeaway
**Adzuna `nl` is the right pick** — it is the only source combining an instant free key, ~207k live Dutch vacancies, and code the project already has. The two things the team must design around are the **snippet-only descriptions** and the **`salary_is_predicted` flag**; and the demo must be framed as evaluation under the 14-day trial clause, not as a shipped commercial product.

### Cited Findings
- Adzuna issues a free key immediately with no payment details, and commercial/academic evaluation is explicitly permitted for 14 days "strictly for the purpose of validating the general coverage and quality of the data" — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)
- Volume is sufficient by a wide margin: 206,904 NL vacancies live on adzuna.nl, posted within the last 14 days — [adzuna.nl/NL](https://www.adzuna.nl/NL)
- Reported free limits of 250 calls/day at up to 50 results per call are more than enough for 500–2,000 postings in one day — [CleanJobData](https://cleanjobdata.com/articles/how-to-integrate-adzuna-free-job-api); [JobsPipe Adzuna guide](https://jobspipe.dev/blog/adzuna-api)
- Descriptions are snippets only, with no full-text endpoint — [Adzuna /search docs](https://developer.adzuna.com/docs/search)
- Mandatory attribution: an "Adzuna" label ≥116×23 px linking to the Adzuna domain on each advert displayed — [Adzuna ToS](https://developer.adzuna.com/docs/terms_of_service)

### Inferences
- **Query plan to hit 500–2,000 NL IT postings:** fan out one `what=` query per target role ("java developer", "data engineer", "ai engineer", "cloud engineer", "oracle apex") against `/v1/api/jobs/nl/search/{page}`, with `results_per_page` set high and a modest page depth, optionally crossed with `where=` for Amsterdam / Utrecht / Rotterdam / Eindhoven / Den Haag. At 250 calls/day this is comfortably within budget even with a generous fan-out, and de-duplication on `id` handles overlap between role queries.
- **Niche-role caveat:** "Oracle APEX developer" is a thin query in any aggregator. Expect single- or low-double-digit results for it on Adzuna NL, versus hundreds for "java developer". Build the demo so a sparse role degrades gracefully rather than looking broken.
- **Backup/complement, in order:** (1) **Careerjet** `nl_NL` — free publisher key, up to 1,000 results per query shape, returns a `salary_type` dimension Adzuna lacks; (2) **JSearch** free 200 requests/month on RapidAPI, instant key, worth a smoke test for NL coverage and full-description behaviour; (3) **SerpApi Google Jobs** free 250 searches/month if Google for Jobs NL coverage proves broader. Any of these can be added in under an hour.
- **For skill extraction specifically**, the snippet limitation is the binding constraint, not volume. If the demo's headline feature is "which skills are rising in the Dutch IT market", consider running extraction over `title + category + snippet` and being explicit in the demo that full-description extraction requires a licensed feed (Textkernel/Jobdigger) — which is also a credible slide for the "what would production look like" question.
- **Do not** reach for Apify/NVB/werk.nl scrapers for the demo: they violate the project's stated design rule, and the Dutch boards' robots.txt files disallow exactly the paths those actors use.

### Gaps
- **Actual Adzuna NL IT-role counts per query ("java developer", "data engineer", "ai engineer", "cloud engineer", "oracle apex developer"): not verified.** These require a live API key and 5 calls to measure. Strongly recommended as the team's first action — it validates coverage, the real rate limit shown in the account, `results_per_page` ceiling, and snippet length all in one go.
- **Adzuna snippet length in characters: not verified.** Measure it on the first response; it determines whether skill extraction is viable at all.
- **Careerjet `nl_NL` locale support: not verified** (locale list page 404s). Test with one call; a 400 response means unsupported.
