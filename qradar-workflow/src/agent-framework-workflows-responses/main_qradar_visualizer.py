# Copyright (c) Microsoft. All rights reserved.
"""
Open the Q-Radar workflow in the Agent Framework DevUI to see it visually.

    cd qradar-workflow/src/agent-framework-workflows-responses
    uv run --no-sync python main_qradar_visualizer.py

Then type in the chat box, for example:
    Start marktonderzoek
    Start marktonderzoek --inject-error          (a deliberate error: watch Validation catch it and loop back)
    Start marktonderzoek vraag: Waar moeten we in investeren?

Same options as main_visualizer.py: host 127.0.0.1, port 8090, token from DEVUI_AUTH_TOKEN in .env.
Extra environment variables:
    QRADAR_BACKEND=offline|foundry   (default offline: no Azure, no cost)
    QRADAR_DEVUI_PORT=8090           QRADAR_DEVUI_OPEN=true|false
    QRADAR_DEVUI_AUTH=true|false     (default true when DEVUI_AUTH_TOKEN is set, otherwise false)
"""

import os

from agent_framework.devui import serve
from dotenv import load_dotenv

from qradar_workflow import HERE, build_workflow

load_dotenv(HERE / ".env")


def main():
    workflow = build_workflow()
    token = os.getenv("DEVUI_AUTH_TOKEN")
    auth = os.getenv("QRADAR_DEVUI_AUTH", "true" if token else "false").strip().lower() == "true"
    if auth and not token:
        raise SystemExit("QRADAR_DEVUI_AUTH=true vereist DEVUI_AUTH_TOKEN in .env")

    serve(
        entities=[workflow],
        port=int(os.getenv("QRADAR_DEVUI_PORT", "8090")),
        host="127.0.0.1",
        auto_open=os.getenv("QRADAR_DEVUI_OPEN", "true").strip().lower() == "true",
        auth_enabled=auth,
        auth_token=token if auth else None,
    )


if __name__ == "__main__":
    main()
