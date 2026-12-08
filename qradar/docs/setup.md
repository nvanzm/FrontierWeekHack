# Challenge 0: Setup & Authentication

Time: ~20 minutes

## Goal

By the end of this challenge you have:

- ✅ A Microsoft Foundry project (`qradar-project`) with a deployed model (`gpt-5.4`)
- ✅ Application Insights, linked to Foundry (needed for challenge 2)
- ✅ A `.env` in `qradar/` with the connection details and the Q-Radar settings
- ✅ Verified authentication from your own machine

> [!IMPORTANT]
> `deploy.sh` creates **Azure resources that cost money**. Clean them up after the hackathon with
> `bash qradar/infra/cleanup.sh` (see [wrapup.md](./wrapup.md)).
>
> Want to work without Azure first? Skip this challenge: all Q-Radar scripts run with `--offline`
> on mock data.

> [!NOTE]
> According to the docstring of `WorkflowAgentDefinition` in `azure-ai-projects` 2.11.0, Microsoft Foundry
> phased out workflows as of **1 December 2026**. Part B of challenge 4 (the linear portal workflow) may
> therefore fail. This has not been verified in the portal. Part A is the real Q-Radar and is not affected.

## Requirements

- An Azure subscription with the roles **Contributor** (deploy resources) and **Foundry User**
  (build and run agents). Owner or Contributor alone is not enough, see the explanation in
  [factory/challenge-0-setup](../../factory/challenge-0-setup/README.md).
- Python 3.10+, Azure CLI (`az`). On Windows: run `deploy.sh` in **Git Bash** or WSL.

```bash
# from the repo root
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r qradar/backend/requirements.txt
az login
```

## Deploy the infrastructure

`deploy.sh` is a copy of the factory version. Only `PROJECT_NAME` was changed (`qradar-project`).

```bash
cd qradar
bash infra/deploy.sh
```

The script creates the resource group, the Foundry resource, the project, the model deployment, Log Analytics and
App Insights. Afterwards it writes **`qradar/.env`**. All Q-Radar scripts find that file automatically
(`env.find_repo_root()`: the nearest folder with a `.env`).

### Add the Q-Radar settings

`deploy.sh` **overwrites** `.env` and does not know the Q-Radar variables. So copy the block
*"Q-Radar — extra settings"* from [.env.template](../infra/.env.template) and paste it at the bottom of `qradar/.env`:

| Variable | Default | Meaning |
|---|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | empty | Adzuna keys (optional). Empty means mock or cache data. |
| `TENDERNED_API_URL` | empty | Only fill in after checking the official documentation and terms |
| `QRADAR_DATA_MODE` | `mock` | `mock` · `cache` · `live` (live calls APIs with your keys) |
| `QRADAR_BACKEND` | `auto` | `auto` (Foundry if there is a connection string) · `foundry` · `offline` |
| `QRADAR_MAX_TOOL_CALLS` | `200` | Maximum number of LLM-driven tool calls per run |
| `QRADAR_EXTRA_RESEARCH_BUDGET` | `24` | Maximum number of extra search queries per feedback iteration |
| `QRADAR_OFFLINE_FALLBACK` | `true` | Deterministic fallback per step on a Foundry error (appears as a warning in the report) |
| `QRADAR_JSON_MODE` | `true` | Asks Foundry for JSON objects; falls back automatically if the model does not support it |
| `WORKFLOW_AGENT_NAME` | `qradar-linear-workflow` | Name of the linear workflow that `deploy.py` (Part B) creates itself |
| `QRADAR_WORKFLOW_POLL_S` | `240` | Maximum number of seconds that `deploy.py` (Part B) polls the workflow run |

> [!CAUTION]
> Never put keys in code or in git. `.env` is in `.gitignore` (in the repo root and in `qradar/`).

### Increase capacity (TPM)

Except for `PROJECT_NAME`, `deploy.sh` is identical to the template and deploys the model with `--sku-capacity 10`.
For GlobalStandard that is roughly **10K tokens per minute**. That is enough for the two small factory agents,
but not for Q-Radar: one run makes dozens of model calls (six agents, up to three iterations) with payloads of
thousands of tokens.

So raise the limit after deploying:

1. [Foundry portal](https://ai.azure.com/nextgen) → `qradar-project` → **Models** (or *Deployments*) → `gpt-5.4`
   → **Edit**.
2. Set **Tokens per Minute Rate Limit** as high as your quota allows (guideline: at least 100K).
3. If there is no room, request quota via **Quota** in the portal.

For a deployment billed per token, the TPM limit is a ceiling and not a fixed amount. Do check
this for your own subscription: that is **not verified**.

With too little capacity you get 429 errors. Q-Radar waits and retries. If that still fails, that one step
falls back to the deterministic variant and a warning appears in the report.

## Check the resources

1. [Azure Portal](https://portal.azure.com/): the resource group contains Foundry, Log Analytics and App Insights.
2. [Foundry portal](https://ai.azure.com/nextgen): open `qradar-project` → **Build** → **Models** (or
   *Deployments*) and check that `gpt-5.4` is there.
3. Test the model in the playground.
4. Check that Q-Radar sees your project:

```bash
python -m qradar_core.agents   # run from qradar/backend      # backend: foundry if .env is correct
```

## Success criteria

- [ ] The Foundry project `qradar-project` is visible in the Azure Portal
- [ ] The model deployment `gpt-5.4` has status "Succeeded"
- [ ] You get an answer in the Model Playground
- [ ] `qradar/.env` contains both the Azure values and the Q-Radar block
- [ ] The TPM limit of `gpt-5.4` has been raised (guideline: at least 100K)
