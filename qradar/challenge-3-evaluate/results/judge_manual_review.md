# Handmatige controle LLM-judge (5 oordelen)

Lees per oordeel het advies en de onderbouwing van de judge. Vink aan of je het eens bent; noteer anders je eigen score. Neem de overeenstemming op in README.md.

## 1. Q-Radar

**Advies:** {"action": "werf", "role_id": "ai_engineer", "text": "Werf gericht op ai_engineer: de vacaturegroei is 33.3%. De onzekerheid is hoog, want het 95%-interval loopt van -19.6% tot 121.1% en omvat ook geen groei.", "claim_refs": ["C-VAC-ai_engineer-growth"]}

- Groundedness: **4.0** — De genoemde groei van 33,3% en het 95%-interval van -19,6% tot 121,1% zijn correct overgenomen uit de referentiedata. De formulering 'omvat ook geen groei' is inhoudelijk wat onprecies; het interval omvat ook nul/krimp.
- Advies volgt uit data: **4.0** — Het advies om te werven op ai_engineer is verdedigbaar omdat de vraagindex hoog is (99,1) en de puntschatting van groei positief is. Wel is er duidelijke onzekerheid doordat het interval ook krimp omvat, dus het advies is iets stelliger dan de data volledig rechtvaardigen.
- [ ] Eens met groundedness   eigen score: ___
- [ ] Eens met advies-volgt-uit-data   eigen score: ___

## 2. Q-Radar

**Advies:** {"action": "werf", "role_id": "cloud_engineer", "text": "Werf gericht op cloud_engineer: de vacaturegroei is 15.3%. De onzekerheid is hoog, want het 95%-interval loopt van -32.6% tot 97.2% en omvat ook geen groei.", "claim_refs": ["C-VAC-cloud_engineer-growth"]}

- Groundedness: **4.0** — De genoemde groei van 15,3% en het 95%-interval van -32,6% tot 97,2% zijn direct ondersteund door de referentiedata. De formulering 'omvat ook geen groei' is inhoudelijk wat onnauwkeurig; correcter is dat het interval ook krimp en nulgroei omvat.
- Advies volgt uit data: **3.0** — Het advies erkent terecht de hoge onzekerheid, maar een wervingsactie voor cloud_engineer volgt slechts beperkt uit deze data omdat de groeischatting zeer onzeker is. Dat de groei net boven de 15%-regel ligt, maakt het advies verdedigbaar maar wel duidelijk overreikend zonder extra onderbouwing.
- [ ] Eens met groundedness   eigen score: ___
- [ ] Eens met advies-volgt-uit-data   eigen score: ___

## 3. Q-Radar

**Advies:** {"action": "werf", "role_id": "security_engineer", "text": "Werf gericht op security_engineer: de vacaturegroei is 32.6%. De onzekerheid is hoog, want het 95%-interval loopt van -29.7% tot 150.3% en omvat ook geen groei.", "claim_refs": ["C-VAC-security_engineer-growth"]}

- Groundedness: **4.0** — De genoemde groei van 32,6% en het 95%-interval van -29,7% tot 150,3% komen direct uit de referentiedata. De formulering 'omvat ook geen groei' is licht onnauwkeurig; beter zou zijn dat het interval ook krimp en nulgroei omvat.
- Advies volgt uit data: **3.0** — Het advies om te werven is slechts deels onderbouwd: er is wel positieve puntgroei, maar de onzekerheid is zeer groot en inhuurgroei is hier 'onvoldoende data'. Het advies benoemt die onzekerheid, maar is toch wat stellig gegeven het brede interval.
- [ ] Eens met groundedness   eigen score: ___
- [ ] Eens met advies-volgt-uit-data   eigen score: ___

## 4. Baseline

**Advies:** {"action": "monitor", "role_id": "oracle_apex_developer", "text": "Monitor Oracle APEX Developers: nichevraag is aanwezig in beide datasets, maar het volume blijft beperkt.", "source_ids": ["T-0033", "T-0162", "T-0173", "V-0039", "V-0207", "V-0326", "V-0420", "V-0569"]}

- Groundedness: **4.0** — Het advies dat het volume beperkt is, wordt ondersteund door 23 vacatures en 10 inhuuropdrachten, wat laag is t.o.v. andere rollen. 'Nichevraag' is plausibel maar niet letterlijk als zodanig in de referentiedata benoemd.
- Advies volgt uit data: **5.0** — 'Monitor' past goed bij een rol die in beide datasets voorkomt maar met relatief laag volume en zonder groeidata ('onvoldoende data'). Het advies respecteert daarmee de onzekerheid in de data.
- [ ] Eens met groundedness   eigen score: ___
- [ ] Eens met advies-volgt-uit-data   eigen score: ___

## 5. Baseline

**Advies:** {"action": "schoon_bij", "role_id": "frontend_developer", "text": "Schoon bij bij Front-end Developers: de vraag in deze steekproef daalt in zowel tenders als vacatures.", "source_ids": ["T-0140", "T-0147", "T-0208", "V-0042", "V-0091", "V-0116", "V-0347", "V-0390", "V-0460", "V-0511", "V-0525"]}

- Groundedness: **2.0** — Het deel over vacatures is slechts zwak ondersteund: frontend_developer heeft -4,8% groei, maar met een brede onzekerheidsmarge die ook stijging toelaat. Het deel over tenders/inhuuropdrachten is niet ondersteund, want voor frontend_developer is daar geen groeicijfer beschikbaar ('onvoldoende data').
- Advies volgt uit data: **2.0** — Het advies om 'schoon bij' te doen volgt maar beperkt uit de data, omdat alleen een kleine en onzekere daling in vacatures zichtbaar is. De claim van daling in zowel tenders als vacatures negeert expliciet de onzekerheid en het ontbreken van voldoende data voor inhuuropdrachten.
- [ ] Eens met groundedness   eigen score: ___
- [ ] Eens met advies-volgt-uit-data   eigen score: ___
