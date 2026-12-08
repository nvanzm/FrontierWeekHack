"""
Part B: a simplified, LINEAR Foundry portal workflow (WorkflowAgentDefinition, YAML).

Research -> Trend -> Validation -> Strategy, with the data inline in the prompt: portal workflows run sequentially and
cannot handle function-call loops. According to the SDK docstring Foundry retires workflows on 1 December 2026, so
creating this may fail; that is reported and does not affect the full Q-Radar run (pipeline.py). The documented
migration path is Microsoft Agent Framework (see qradar/workflow/).
"""

import contextlib
import json
import math
import os
import time

from qradar_core import agents as A
from qradar_core.pipeline import ClaimSelector


class PortalWorkflowDeployer:
    """Creates the linear portal workflow agent, runs it on the data of a finished report and reports failures."""

    DEFAULT_AGENT_NAME = "qradar-linear-workflow"
    INLINE_CLAIM_KEYS = ("claim_id", "value", "ci95", "significant", "label", "source_ids")  # the ID names the rest
    POLL_INTERVAL_S = 8
    TERMINAL_STATUSES = ("completed", "failed", "cancelled", "incomplete")
    MIGRATION_URL = "https://learn.microsoft.com/azure/foundry/agents/concepts/workflow#migration-guide"

    def __init__(self, claim_selector: ClaimSelector | None = None):
        self._claims = claim_selector or ClaimSelector()

    @staticmethod
    def _client():
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential

        return AIProjectClient(endpoint=A.PROJECT_CONNECTION_STRING, credential=DefaultAzureCredential(),
                               allow_preview=True)

    @staticmethod
    def poll_window_s() -> float:
        """How long run_portal_workflow polls the background run: QRADAR_WORKFLOW_POLL_S, default 240 seconds."""
        try:
            return max(0.0, float(os.getenv("QRADAR_WORKFLOW_POLL_S") or 240))
        except ValueError:
            return 240.0

    @staticmethod
    def _workflow_yaml(workflow_agent_name: str) -> str:
        steps = [("step_research", A.AGENTS["research"].name), ("step_trend", A.AGENTS["trend"].name),
                 ("step_validation", A.AGENTS["validation"].name), ("step_strategy", A.AGENTS["strategy"].name)]
        workflow_yaml = (
            "kind: Workflow\n"
            f"name: {workflow_agent_name}\n"
            "description: Q-Radar linear demo - research, trend, validation, strategy (data inline)\n"
            "trigger:\n"
            "  kind: OnConversationStart\n"
            "  id: trigger_start\n"
            "  actions:\n"
        )
        for step_id, agent_name in steps:
            workflow_yaml += (
                "    - kind: InvokeAzureAgent\n"
                f"      id: {step_id}\n"
                "      agent:\n"
                f"        name: {agent_name}\n"
                "      conversationId: =System.ConversationId\n"
                "      input:\n"
                '        messages: ""\n'
                "      output:\n"
                "        autoSend: true\n"
            )
        return workflow_yaml + "    - kind: EndConversation\n      id: step_end\n"

    def create_workflow_agent(self, workflow_agent_name: str = DEFAULT_AGENT_NAME) -> str:
        """
        Create a LINEAR workflow agent: Research -> Trend -> Validation -> Strategy.
        No parallel branch, no feedback loop and no tool calls (data inline): that is what portal workflows
        support today. The full orchestration is run_qradar() in pipeline.py.
        """
        from azure.ai.projects.models import WorkflowAgentDefinition

        client = self._client()
        workflow_yaml = self._workflow_yaml(workflow_agent_name)
        try:
            result = client.agents.create_version(agent_name=workflow_agent_name,
                                                  definition=WorkflowAgentDefinition(workflow=workflow_yaml),
                                                  description="Q-Radar linear workflow (SDK-created)")
        finally:
            client.close()
        print(f"  Workflow agent: {result.name} (version {result.version})")
        print("  Visible in Foundry portal → Build → Agents (kind: workflow)")
        return result.name

    def build_inline_query(self, report: dict) -> str:
        """All data inline so the workflow steps do not need tool calls. Claims: the validated key claims per
        dataset and metric (same selection as the Strategy payload) in their most compact form, to keep the prompt
        small."""
        vac, tnd = report["vacancies"], report["tenders"]
        claims = self._claims.strategy_view([c for c in report.get("claims") or [] if c.get("validated")],
                                            self.INLINE_CLAIM_KEYS)
        data = {
            "data_mode": report["data_mode"],
            "vacancies": [{k: r[k] for k in ("role_id", "n_eff", "demand_index", "growth_pct", "growth_ci95",
                                             "uncertainty")} for r in vac["roles"] if r["n"]],
            "tenders": [{k: r[k] for k in ("role_id", "n_eff", "growth_pct", "uncertainty")}
                        for r in tnd["roles"] if r["n"]],
            "claims": claims,
            "rules": report["assumptions"]["rules"],
            "bias_notes": vac["bias_notes"],
        }
        return ("All data of this run is below — call NO tools and work exclusively with this data. "
                "Write all human-readable text in English.\n"
                "Market Research Agent: summarize the coverage. Trend Analysis Agent: interpret with claim_refs. "
                "Validation Agent: assess the evidence. Strategy Agent: give advice with claim_refs and source_ids.\n"
                "Claim IDs: C-VAC-<role>-count|index|growth = vacancies, C-TND-<role>-growth = contract-staff "
                "tenders, C-FIN-<role>-margin_pct-base = indicative margin in the base scenario.\n\n"
                "PAYLOAD (JSON):\n" + json.dumps(data, ensure_ascii=False))

    def run_portal_workflow(self, workflow_name: str, report: dict) -> str:
        """Invoke the workflow agent with background=True and poll until a terminal status or the end of the window."""
        client = self._client()
        try:
            openai_client = client.get_openai_client()
            print(f"\n=== Portal Workflow: {workflow_name} ===")
            print("  Steps: research → trend → validation → strategy (linear, data inline, no tools)")
            conversation = openai_client.conversations.create()
            window = self.poll_window_s()
            latest = None  # last known state of the background run; None = no run was started
            try:
                latest = resp = openai_client.responses.create(
                    conversation=conversation.id,
                    extra_body={"agent_reference": {"name": workflow_name, "type": "agent_reference"}},
                    input=self.build_inline_query(report), background=True)
                print(f"  Response ID : {resp.id}  status={resp.status}")
                for attempt in range(max(1, math.ceil(window / self.POLL_INTERVAL_S))):
                    if latest.status in self.TERMINAL_STATUSES:
                        break
                    time.sleep(self.POLL_INTERVAL_S)
                    latest = openai_client.responses.retrieve(resp.id)
                    tokens = getattr(getattr(latest, "usage", None), "total_tokens", 0)
                    print(f"  [{attempt + 1}] status={latest.status}  tokens={tokens}")
            finally:
                # A background run still uses its conversation: delete it only once the run stopped (or never started)
                stopped = latest is None or latest.status in self.TERMINAL_STATUSES
                if stopped:
                    with contextlib.suppress(Exception):
                        openai_client.conversations.delete(conversation_id=conversation.id)
            error = getattr(latest, "error", None)
            if error:
                print(f"  Error       : {getattr(error, 'code', None) or '-'} — "
                      f"{getattr(error, 'message', None) or error}")
            details = getattr(latest, "incomplete_details", None)
            if details:
                print(f"  Incomplete  : {getattr(details, 'reason', None) or details}")
            if not stopped:
                print(f"  Workflow not finished after ~{window:.0f}s (status={latest.status}); the run may still be "
                      f"going. Conversation {conversation.id} was therefore not deleted. Check the run in the portal "
                      "or raise QRADAR_WORKFLOW_POLL_S.")
            output_text = (getattr(latest, "output_text", None) or "") if stopped else ""
            print("\nWorkflow output:\n"
                  + (output_text[:3000] or "  (no text output via the API; check the run in the portal)"))
            return output_text
        finally:
            client.close()

    def print_failure(self, exc: Exception):
        """Part B is optional: explain the likely cause (portal workflows retired) and keep the Part A result."""
        print(f"\n⚠️  Part B (portal workflow) failed: {type(exc).__name__}: {str(exc)[:500]}")
        print("    Likely cause: according to the SDK (docstring of WorkflowAgentDefinition) portal workflows "
              "have been retired in Microsoft Foundry since 1 December 2026.")
        print("    Part A above is the complete Q-Radar: the report is saved and remains usable.")
        print(f"    Migration path: Microsoft Agent Framework — {self.MIGRATION_URL}")


WORKFLOW_AGENT_NAME = os.getenv("WORKFLOW_AGENT_NAME", "") or PortalWorkflowDeployer.DEFAULT_AGENT_NAME
WORKFLOW_MIGRATION_URL = PortalWorkflowDeployer.MIGRATION_URL
_DEPLOYER = PortalWorkflowDeployer()
create_workflow_agent = _DEPLOYER.create_workflow_agent
build_inline_query = _DEPLOYER.build_inline_query
run_portal_workflow = _DEPLOYER.run_portal_workflow
print_part_b_failure = _DEPLOYER.print_failure
workflow_poll_window_s = PortalWorkflowDeployer.poll_window_s
