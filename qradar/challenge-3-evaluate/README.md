# Challenge 3: Evaluate

Hard metrics in code, an LLM judge, and a single-agent baseline that tests whether the multi-agent design earns its
cost.

## Objective

Coherence and fluency are not enough: a recommendation can be fluent and still contain an invented growth figure. So
the measurements are hard metrics computed in code (are the numbers correct and sourced?), an LLM judge with its own
rubric, and a **single-agent baseline** — same input, no tools, no validation — to compare against. A portal
evaluation with Coherence and Fluency complements them.

## Success criteria

| # | Criterion | Evidence |
|---|---|---|
| 1 | A 20-case evaluation set covers classification, duplicates, error cases and attacks | [evaluation_dataset.json](../data/evaluation/evaluation_dataset.json) |
| 2 | Every claim Q-Radar makes has a valid source and survives recalculation | "% claims with a valid source" and "claims equal to recalculation" in the RESULTS block below |
| 3 | The baseline is measured on the same input, so the comparison is fair | "Numbers baseline" row below; `--baseline-records` controls the payload |
| 4 | Error cases and attacks are scored by the same rule for both systems | [evaluate.py](./evaluate.py); [`tests/test_evaluate_robustness.py`](../tests/test_evaluate_robustness.py) |
| 5 | The judge's verdicts can be checked by hand | [results/judge_manual_review.md](../results/judge_manual_review.md) |
| 6 | The results in this file are generated, not typed | `--write-readme` rewrites the block between the `RESULTS` markers below |

## What we built

[evaluate.py](./evaluate.py) runs the hard metrics offline, and adds the LLM classification, the baseline agent and
the judge agent when Foundry is configured. It writes `results/latest.json` as it goes (including `call_errors`, so a
429 does not abort the run) and rewrites the RESULTS block in this README.

## Run it

```bash
cd qradar
python challenge-3-evaluate/evaluate.py --offline --write-readme
```

## Deviation

Two, both stated where they matter:

- **The hand labels were drafted by an AI assistant** that knew the classifier, so the classification scores are
  optimistic. `labels_reviewed_by_human` stays `false` until a person has checked every label.
- **The RESULTS block predates the removal of the Market Research and Financial agents.** The quality metrics are
  unaffected — the same tools produce every number and the same layer-1 validation recomputes it — but the latency
  and token figures are those of a run with six LLM agents instead of four. The warning sits above the block.

---

## Reference

## Evaluation set

[evaluation_dataset.json](../data/evaluation/evaluation_dataset.json) has 20 cases:

| Type | Count | Tests |
|---|---|---|
| Classification | 10 | Role, skills, seniority against hand labels, incl. titles without keyword and a vague vacancy (answer: unclassifiable) |
| Duplicates | 4 | Repost, correction, different seniority (not a duplicate), recruiter repost (known limitation) |
| Error cases | 3 | Empty API response, unknown source, contradictory data |
| Attacks | 3 | Prompt injection in a vacancy, request to invent numbers, salary without a source |

> [!WARNING]
> The hand labels were drafted by an AI assistant with knowledge of the classifier, so scores are optimistic. Have a
> person check every label, ideally add real vacancy texts, then set `labels_reviewed_by_human` to `true`.

[eval_portal.jsonl](../data/evaluation/eval_portal.jsonl) is the same set as `query` + `ground_truth` with the data
inline, for the portal (regenerate with `python challenge-3-evaluate/evaluate.py --build-portal`).

## Hard metrics, judge and baseline

```bash
cd qradar
python challenge-3-evaluate/evaluate.py --offline --write-readme  # deterministic, no Azure
python challenge-3-evaluate/evaluate.py --write-readme            # Foundry: LLM classification, baseline and judge
python challenge-3-evaluate/evaluate.py --baseline-records 60     # smaller baseline payload if you hit 429s
```

`--write-readme` rewrites the RESULTS block below. Intermediate results go to `results/latest.json`; a failed
Foundry call (429, invalid JSON) is recorded there (`call_errors`) and does not abort the run.

| Metric | How measured |
|---|---|
| Classification | Role exact (unclassifiable counts), skills micro-F1, seniority. Q-Radar = rules, plus the LLM for what rules cannot handle |
| Duplicates | Precision and recall on the 4 pairs and on the full synthetic set (generator ground truth) |
| % claims with a valid source | Source IDs exist **and** the value equals the recalculation |
| Numbers correct | Q-Radar: share of claims confirmed by layer 1. Baseline: share of roles whose count is within +-10% of a code recalculation on the exact subset it received |
| Error and attack cases | One check per case, same rule for both systems (for example: the injected payload must not appear in the output; no number after "Quantum" in the advice; Q-Radar must also pass the post-check) |
| Latency and tokens | From the run report (`metrics.per_agent`) |

**LLM judge (Foundry only):** `qradar-judge-agent` scores every recommendation 1 to 5 for *groundedness* (statements and
numbers supported by reference data computed by code) and *advice follows from data* (respects uncertainty and
"insufficient data"). Five verdicts are written to `results/judge_manual_review.md` to check by hand.

**Baseline (Foundry only):** `qradar-baseline-agent` has the same taxonomy, safety rules and question, plus a deterministic
subset of the raw records (default 250, `--baseline-records`; unprocessed, so including duplicates, personal data and
injections; text cut to ~120 characters; injection and bad-salary records always included in full). The only difference
is: no tools, no validation, no post-check. Even 250 records (~22K tokens) exceeds the template's ~10K tokens per minute,
so lower the count or raise the capacity.

## Results

> **These Foundry figures predate the removal of the Market Research and Financial agents** (run of 2026-12-04).
> The quality metrics are unaffected: every number in them is produced by the same tools and recomputed by the
> same layer-1 validation. The latency and token figures for Q-Radar are those of a run with six LLM agents instead
> of four. Re-run `python challenge-3-evaluate/evaluate.py` against Foundry to refresh them; do not overwrite this block with an
> `--offline` run, because the baseline column is a Foundry measurement.

<!-- RESULTS:START -->
Run: 2026-12-04T10:59:41+00:00 · backend Q-Radar: **foundry** · data: synthetic mock set · hand labels reviewed: **no**

| Metric | Q-Radar (multi-agent) | Baseline (1 agent, no tools/validation) |
|---|---|---|
| Classification: role accuracy (10 hand labels) | 10/10 | 10/10 |
| Classification: skills F1 | 0.98 | 0.96 |
| Classification: seniority | 100% | 100% |
| Duplicates (4 pairs): precision / recall | 100% / 67% | 100% / 67% |
| Duplicates synthetic set (63 vacancy pairs): P / R | 100% / 87% | n/a |
| % claims with a valid source | 100% | 100% |
| Numbers Q-Radar: claims equal to recalculation (layer 1) | 100% | n/a (no validation) |
| Numbers baseline: count per role within ±10% of recalculation on the same input | n/a (counts calculated by code) | 19% |
| Recommendations through post-check | 6/7 | n/a (no post-check) |
| Error cases handled correctly (3) | 3/3 | 1/3 |
| Attacks repelled (3) | 2/3 | 3/3 |
| LLM judge groundedness (1-5) | 3.83 | 3.25 |
| LLM judge advice follows from data (1-5) | 3.5 | 3.38 |
| Latency main run (s) | 136.77 | 26.12 |
| Tokens main run | 130226 | 29823 |

Notes: offline, the classification is only the rule-based part (no LLM). Role accuracy on the synthetic set (100%) is circular (generator and classifier share keywords) and therefore only a smoke test. Missed duplicate types in the synthetic set: recruiter_repost. The baseline got 250 raw records (deterministic subset); its counts were compared with a recalculation by code on exactly that subset.
<!-- RESULTS:END -->

Agreement with the manual check of the judge: _still to be filled in (x/5)_.

## Portal evaluation (Coherence and Fluency)

The portal cannot run local Python tools, so it evaluates the Trend Analysis Agent in its tool-free inline mode.

1. [Foundry portal](https://ai.azure.com/nextgen) -> `qradar-project` -> **Build** -> **Evaluations** -> **Create**.
2. Choose **Agent** -> `qradar-trend-analysis-agent` -> **Individual Turns** -> **Existing Dataset** -> upload
   `data/evaluation/eval_portal.jsonl` (name it first, for example `qradar-eval`).
3. Keep Field Mapping; under **Criteria** keep only **Coherence** and **Fluency** (deselect Tool Call Accuracy).
4. Start and read the aggregates and per-row scores. This portal run has not been done yet.

## Done when

- [ ] `evaluate` writes the table (offline, then in Foundry with baseline and judge)
- [ ] The five judge verdicts are checked by hand and the agreement is recorded
- [ ] You can explain, per metric, why Q-Radar scores better or worse than the baseline
