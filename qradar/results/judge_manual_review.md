# Manual check of the LLM judge (5 verdicts)

For each verdict, read the recommendation and the judge's rationale. Tick whether you agree; otherwise note your own score. Record the agreement in challenge-3-evaluate/README.md.

## 1. Q-Radar

**Advice:** {"action": "hire", "role_id": "ai_engineer", "text": "Hire for ai_engineer: vacancy growth is 33.3%. Uncertainty is high, because the 95% interval runs from -19.6% to 121.1% and also includes no growth.", "claim_refs": ["C-VAC-ai_engineer-growth"]}

- Groundedness: **4.0** — The stated growth of 33.3% and the 95% interval of -19.6% to 121.1% are correctly taken from the reference data. The wording 'also includes no growth' is somewhat imprecise; the interval also includes zero/decline.
- Advice follows from data: **4.0** — The advice to hire for ai_engineer is defensible because the demand index is high (99.1) and the point estimate of growth is positive. There is clear uncertainty because the interval also includes decline, so the advice is somewhat more assertive than the data fully justify.
- [ ] Agree with groundedness   own score: ___
- [ ] Agree with advice-follows-from-data   own score: ___

## 2. Q-Radar

**Advice:** {"action": "hire", "role_id": "cloud_engineer", "text": "Hire for cloud_engineer: vacancy growth is 15.3%. Uncertainty is high, because the 95% interval runs from -32.6% to 97.2% and also includes no growth.", "claim_refs": ["C-VAC-cloud_engineer-growth"]}

- Groundedness: **4.0** — The stated growth of 15.3% and the 95% interval of -32.6% to 97.2% are directly supported by the reference data. The wording 'also includes no growth' is somewhat inaccurate; it would be more correct to say the interval also includes decline and zero growth.
- Advice follows from data: **3.0** — The advice rightly acknowledges the high uncertainty, but a hiring action for cloud_engineer follows only to a limited extent from this data because the growth estimate is very uncertain. That growth is just above the 15% rule makes the advice defensible but clearly overreaching without additional support.
- [ ] Agree with groundedness   own score: ___
- [ ] Agree with advice-follows-from-data   own score: ___

## 3. Q-Radar

**Advice:** {"action": "hire", "role_id": "security_engineer", "text": "Hire for security_engineer: vacancy growth is 32.6%. Uncertainty is high, because the 95% interval runs from -29.7% to 150.3% and also includes no growth.", "claim_refs": ["C-VAC-security_engineer-growth"]}

- Groundedness: **4.0** — The stated growth of 32.6% and the 95% interval of -29.7% to 150.3% come directly from the reference data. The wording 'also includes no growth' is slightly inaccurate; it would be better to say the interval also includes decline and zero growth.
- Advice follows from data: **3.0** — The advice to hire is only partly supported: there is positive point growth, but the uncertainty is very large and contract-staffing growth is 'insufficient data' here. The advice mentions that uncertainty, but is still somewhat assertive given the wide interval.
- [ ] Agree with groundedness   own score: ___
- [ ] Agree with advice-follows-from-data   own score: ___

## 4. Baseline

**Advice:** {"action": "monitor", "role_id": "oracle_apex_developer", "text": "Monitor Oracle APEX Developers: niche demand is present in both datasets, but the volume remains limited.", "source_ids": ["T-0033", "T-0162", "T-0173", "V-0039", "V-0207", "V-0326", "V-0420", "V-0569"]}

- Groundedness: **4.0** — The advice that the volume is limited is supported by 23 vacancies and 10 contract-staff tenders, which is low compared with other roles. 'Niche demand' is plausible but is not literally described as such in the reference data.
- Advice follows from data: **5.0** — 'Monitor' fits well with a role that appears in both datasets but with relatively low volume and without growth data ('insufficient data'). The advice thereby respects the uncertainty in the data.
- [ ] Agree with groundedness   own score: ___
- [ ] Agree with advice-follows-from-data   own score: ___

## 5. Baseline

**Advice:** {"action": "upskill", "role_id": "frontend_developer", "text": "Upskill Front-end Developers: demand in this sample is declining in both tenders and vacancies.", "source_ids": ["T-0140", "T-0147", "T-0208", "V-0042", "V-0091", "V-0116", "V-0347", "V-0390", "V-0460", "V-0511", "V-0525"]}

- Groundedness: **2.0** — The part about vacancies is only weakly supported: frontend_developer has -4.8% growth, but with a wide uncertainty margin that also allows an increase. The part about tenders/contract-staff tenders is not supported, because no growth figure is available for frontend_developer there ('insufficient data').
- Advice follows from data: **2.0** — The advice to 'upskill' follows only to a limited extent from the data, because only a small and uncertain decline is visible in vacancies. The claim of a decline in both tenders and vacancies explicitly ignores the uncertainty and the lack of sufficient data for contract-staff tenders.
- [ ] Agree with groundedness   own score: ___
- [ ] Agree with advice-follows-from-data   own score: ___
