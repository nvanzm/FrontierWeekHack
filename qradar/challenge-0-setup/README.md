# Challenge 0: Setup

Deploy the Foundry infrastructure Q-Radar runs on, and write the `.env` every program reads.

## Objective

A Foundry project `qradar-project` with a model deployment (`gpt-5.4`), Application Insights linked to it, and a
`qradar/.env` that the other four challenges pick up without further configuration.

## Success criteria

| # | Criterion | Evidence |
|---|---|---|
| 1 | The resource group holds the Foundry resource, Log Analytics and Application Insights | [deploy.sh](./deploy.sh) creates them; check the [Azure portal](https://portal.azure.com/) |
| 2 | `gpt-5.4` reports status "Succeeded" and answers in the playground | Foundry portal -> `qradar-project` -> **Models** |
| 3 | `qradar/.env` exists and holds the Q-Radar settings | [.env.template](./.env.template) is the block to copy; `.env` is git-ignored |
| 4 | A program finds that `.env` without being told where it is | [`qradar_core/env.py`](../qradar_core/env.py) walks up to the nearest parent holding a `.env` |

## What we built

`deploy.sh` is the template's infrastructure script with the Q-Radar resource names. `.env.template` adds the block
"Q-Radar: extra settings" that `deploy.sh` does not know about: data mode, backend choice, budgets and the fallback
switch.

## Run it

```bash
cd qradar
bash challenge-0-setup/deploy.sh
```

## Deviation

None. This challenge is the template's, with Q-Radar resource names.

Skip it entirely if you only work offline: every Q-Radar program runs with `--offline` on mock data, which needs no
Azure account at all.

---

## Reference

> [!IMPORTANT]
> `deploy.sh` creates **Azure resources that cost money**. Remove them with `bash qradar/cleanup.sh`
> (see [wrapup.md](../wrapup.md)).

## Requirements

- An Azure subscription with the roles **Contributor** and **Foundry User** (Contributor alone cannot build agents).
- Python 3.10+, Azure CLI (`az login`). On Windows run the scripts in Git Bash or WSL.

```bash
pip install -e qradar          # the shared qradar_core package and its dependencies
az login
```

## Deploy

```bash
cd qradar
bash challenge-0-setup/deploy.sh
```

This creates the resource group, Foundry resource, project, model deployment, Log Analytics and App Insights, and
writes `qradar/.env`. The programs find that file themselves (`qradar_core/env.py`: the nearest parent folder with a
`.env`).

`deploy.sh` **overwrites** `.env` and does not know the Q-Radar variables: copy the block "Q-Radar: extra settings" from
[.env.template](./.env.template) to the bottom of `qradar/.env`. The main variables:

| Variable | Default | Meaning |
|---|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | empty | Optional. Empty means mock or cache data |
| `TENDERNED_API_URL` | empty | Fill in only after checking the official documentation and terms |
| `QRADAR_DATA_MODE` | `mock` | `mock`, `cache` or `live` (live calls APIs with your keys) |
| `QRADAR_BACKEND` | `auto` | `auto` (Foundry if a connection string is set), `foundry` or `offline` |
| `QRADAR_MAX_TOOL_CALLS` | `200` | Maximum LLM-driven tool calls per run |
| `QRADAR_EXTRA_RESEARCH_BUDGET` | `24` | Maximum extra search queries per feedback iteration |
| `QRADAR_OFFLINE_FALLBACK` | `true` | Per-step deterministic fallback on a Foundry error (warning in the report) |
| `QRADAR_JSON_MODE` | `true` | Ask for JSON objects; falls back if the model does not support it |

The workflow and dashboard in `challenge-4-deploy/workflow/` read their own
`challenge-4-deploy/workflow/.env` with `FOUNDRY_PROJECT_ENDPOINT` and `AZURE_AI_MODEL_DEPLOYMENT_NAME`, which
`qradar_workflow.py` maps to `PROJECT_CONNECTION_STRING` and `MODEL_DEPLOYMENT_NAME`
([challenge 4](../challenge-4-deploy/README.md#backend)).

The Part B workflow settings (`WORKFLOW_AGENT_NAME`, `QRADAR_WORKFLOW_POLL_S`) are described in
[challenge 4](../challenge-4-deploy/README.md). Never put keys in code or git; `.env` is git-ignored.

## Increase capacity (TPM)

`deploy.sh` deploys the model with `--sku-capacity 10`, roughly 10K tokens per minute for GlobalStandard. One Q-Radar run
makes dozens of model calls with large payloads, so raise it:

1. [Foundry portal](https://ai.azure.com/nextgen) -> `qradar-project` -> **Models** -> `gpt-5.4` -> **Edit**.
2. Set **Tokens per Minute Rate Limit** as high as your quota allows (guideline: at least 100K), or request quota under
   **Quota**.

With too little capacity you get 429 errors. The SDK client retries (`max_retries=6`); if that fails, that step falls
back to the deterministic variant and the report shows a warning, so a run can end up largely offline.

## Check

1. The resource group in the [Azure Portal](https://portal.azure.com/) contains Foundry, Log Analytics and App Insights.
2. `gpt-5.4` has status "Succeeded" in the Foundry portal; test it in the playground.
3. `cd qradar && python challenge-1-build/agents.py` uses Foundry when `.env` is correct.
