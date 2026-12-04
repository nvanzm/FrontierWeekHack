# Challenge 1: Build Agents

Tijd: ~30 minuten

## Doel

Aan het eind van deze challenge heb je:

- ✅ Een **Market Research Agent** die vacatures en inhuuropdrachten verzamelt en ontdubbelt
- ✅ Een **Trend Analysis Agent** die classificeert volgens een vaste taxonomie en de vraag en groei per rol laat berekenen
- ✅ Beide agents end-to-end gedraaid op mock-data, met zichtbare tool-calls

Dit is de Q-Radar-versie van *Anomaly Detection + Fault Diagnosis* uit de factory-template. De andere drie
specialisten en de orchestrator staan al in `agents.py` gedefinieerd; die rol je uit en orkestreer je in
challenge 4.

## Bestanden

| Bestand | Inhoud |
|---|---|
| [agents.py](./agents.py) | Prompts, `AgentSpec` voor alle 6 agents, `AgentRunner` (Foundry-tool-loop + offline-modus) |
| [agent_output.py](./agent_output.py) | Het uitvoercontract per agent: `normalize_output()` dwingt de vorm af van wat een LLM teruggeeft |
| [env.py](./env.py) | Vindt de repo-root en laadt `.env` (één keer, in plaats van een kopie per script) |
| [qradar_core/](./qradar_core/) | **De deterministische kern**: tools, run-context, claims, validatie (zie hieronder) |
| [check_sources.py](./check_sources.py) | **Stap 1: haalbaarheidscheck van de databronnen** (zonder `--live` geen netwerk) |
| [generate_mock_data.py](./generate_mock_data.py) | Maakt de synthetische dataset (seed 42) |
| `data/taxonomy.json` | 16 rollen, 44 skills, synoniemen en aangrenzende rollen |
| `data/assumptions.json` | Tarieven, salarissen, overhead, bezetting, drempels: **placeholders**, elk met een ID `A-…` |
| `data/mock_vacancies.json`, `data/mock_tenders.json` | 672 vacatures en 235 inhuuropdrachten, **synthetisch** |
| `data/mock_truth.json` | Ground truth van de generator (rol, duplicaat-van), gebruikt in challenge 3 |
| `data/cache/` | Cache van live API-resultaten (wordt automatisch gevuld in data-modus `live`) |

### De deterministische kern (`qradar_core/`)

Geen Azure en geen LLM. Een module importeert alleen uit modules die hoger in deze tabel staan.

| Module | Inhoud |
|---|---|
| `config`, `shapes`, `formatting`, `telemetry` | Paden en constanten; coercion van LLM-waarden; Nederlandse getalopmaak; OpenTelemetry-spans |
| `taxonomy`, `hygiene`, `dedupe`, `classification` | Vaste taxonomie; PII-stripping, injectie-neutralisatie en bias-vlaggen bij inname; fuzzy ontdubbelen; regelgebaseerde classificatie |
| `context` | `RunContext`: alle state van één run (records, tool-calllog, budgetten, aannames) |
| `providers`, `stats`, `financial` | Data ophalen (live → cache → mock); pandas-statistieken en claims; indicatieve marges |
| `numguard`, `validation` | Getallencontrole op LLM-tekst; validatielaag 1 en de post-check van het advies |
| `toolbox` | De tools die de agents aanroepen, hun register en JSON-schema's |

`import qradar_core as T` geeft de namen die scripts en tests gebruiken; al het andere importeer je uit de eigen module.

De mock-data bevat bewust de problemen van echte vacaturedata: 55 herplaatsingen, 8 herplaatsingen door
recruiters, 19 evergreen-vacatures, persoonsgegevens in 89 teksten, skill-opsommingen, creatieve titels,
3 prompt-injecties, tegenstrijdige duplicaten en een onrealistisch salaris.

## Agents en tools

| Agent | Tool | Wat de tool doet |
|---|---|---|
| Market Research | `search_vacancies(query, region, n, page)` | Live → cache → mock. Records gaan de run-store in (PII gestript, injecties geneutraliseerd); terug komen alleen aantallen en ID's |
| | `search_tenders(keyword_or_cpv, n, page)` | Zelfde, voor inhuuropdrachten (zoekterm of CPV-code) |
| | `dedupe(dataset)` | Fuzzy op titel + bedrijf + locatie + datum, met senioriteit- en rol-guard; geeft de duplicaatratio en conflicten |
| Trend Analysis | `get_unclassified(dataset)` | Records die de regels niet kunnen classificeren (titel + fragment, gemarkeerd als DATA) |
| | `submit_classifications(dataset, items)` | Labels van het LLM; **alleen taxonomie-ID's** worden geaccepteerd, de rest wordt geweigerd met een reden |
| | `compute_demand_stats(dataset)` | Pandas: gewogen aantal, aandeel ± 95%-BI, vraag-index, groei (alleen bij n ≥ N) en claims met bron-ID's |

**Classificatie in twee stappen:** eerst regels (trefwoorden in de titel, anders overlap met de
kern-skills van een rol), daarna het LLM voor wat overblijft. Offline blijft de rest "niet geclassificeerd" en
dat wordt ook zo gerapporteerd.

**Claims:** `compute_demand_stats` maakt per rol claims als
`C-VAC-ai_engineer-growth`: waarde, tekst, bron-ID's (`S-VAC-role.ai_engineer` + voorbeeldrecords `V-…`) en
`derived_by` (tool + call-ID). Het LLM schrijft alleen interpretaties die naar claim-ID's verwijzen.

## Stap 1: bronnencheck

```bash
cd qradar/challenge-1-build
python check_sources.py            # droog: controleert sleutels en de offline-dataset, geen netwerk
python check_sources.py --live     # roept Adzuna aan met JOUW sleutels (gebruikt quota)
```

Laatste droge run: mock **OK**; Adzuna en TenderNed **NIET GETEST** (geen sleutels/URL); CBS/UWV en
inhuurplatforms **buiten de MVP**. Werkt een bron niet, dan blokkeert dat niets: Q-Radar valt terug op cache en
daarna op mock.

## Uitvoeren

```bash
cd qradar/challenge-1-build
python agents.py --offline     # zonder Azure
python agents.py               # met Foundry (na challenge 0): maakt qradar-market-research-agent en
                               # qradar-trend-analysis-agent aan, of een nieuwe versie als de prompt wijzigde
```

Je ziet per dataset een tabel met vraag-index, groei en onzekerheid, plus de interpretaties van de Trend
Analysis Agent met claim-ID's. In Foundry verschijnen de agents onder **Build → Agents** (klik op Refresh).
Elke versie heeft in `metadata.qradar_sha` een hash van prompt, tools én de JSON-modus-vlag, en in
`metadata.qradar_json_mode` of de versie echt met JSON-modus is uitgerold. Een nieuwe versie wordt alleen
gemaakt als de hash verandert, of met `--redeploy`.

> In challenge 1 halen we per rol één pagina van 50 records op. Daardoor zijn de grootste rollen afgekapt
> (de uitvoer meldt "meer beschikbaar voor"). Challenge 4 lost dat adaptief op via de feedbackloop.

## Succescriteria

- [ ] `check_sources.py` geeft per bron een status en `data/source_check.json` is geschreven
- [ ] De Market Research Agent heeft voor alle 16 rollen vacatures en inhuuropdrachten opgehaald en ontdubbeld
- [ ] De Trend Analysis Agent geeft voor vacatures en inhuuropdrachten **aparte** tabellen; rollen onder N tonen "onv. data"
- [ ] Elke interpretatie verwijst naar claim-ID's
- [ ] (Foundry) Beide agents zijn zichtbaar in de portal, met de tool-calls in de run
