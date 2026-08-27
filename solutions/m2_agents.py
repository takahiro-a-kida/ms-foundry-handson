"""エージェントとワークフローの定義 — モジュール 2 完了時点 (ネイティブツール + TicketAgent)。"""

import os
from typing import Any

from agent_framework import Agent, AgentExecutor, MCPStreamableHTTPTool
from agent_framework.foundry import FoundryChatClient
from agent_framework_orchestrations import GroupChatBuilder, SequentialBuilder
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

from models.issue_analyzer import IssueAnalyzer
from prompts import load_prompt
from tools.ticket_tools import TicketStore
from tools.time_tools import TimeEstimateTools
from workflows.helpers import flatten_to_user_message

load_dotenv()

LEARN_MCP_URL = "https://learn.microsoft.com/api/mcp"


def create_client() -> FoundryChatClient:
    return FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
        credential=DefaultAzureCredential(),
    )


def _options(base: dict[str, Any], **extra: Any) -> dict[str, Any] | None:
    merged = {**base, **extra}
    return merged or None


def build_agents(client: FoundryChatClient, *, hosted: bool = False) -> dict[str, Agent]:
    base_options: dict[str, Any] = {"store": False} if hosted else {}
    agents: dict[str, Agent] = {}

    # ---- モジュール 1: 問い合わせ分析エージェント (構造化出力) --------------------------
    # ---- モジュール 2: 見積もりツールを追加 ------------------------------------------
    time_tools = TimeEstimateTools()
    agents["issue_analyzer"] = Agent(
        client=client,
        name="IssueAnalyzerAgent",
        instructions=load_prompt("issue_analyzer"),
        tools=[time_tools.calculate_time_based_on_complexity],
        default_options=_options(base_options, response_format=IssueAnalyzer),
    )

    # ---- モジュール 2: チケット管理エージェント (ネイティブツール) -----------------------
    ticket_store = TicketStore()
    agents["ticket"] = Agent(
        client=client,
        name="TicketAgent",
        instructions=load_prompt("ticket_agent"),
        tools=[ticket_store.list_tickets, ticket_store.get_ticket, ticket_store.create_ticket],
        default_options=_options(base_options),
    )

    return agents


def build_group_workflow(agents: dict[str, Agent]):
    # TODO(M3)
    return None


def build_helpdesk_workflow(agents: dict[str, Agent], group_workflow):
    # TODO(M4)
    return None


def build_all(*, hosted: bool = False) -> dict[str, Any]:
    client = create_client()
    agents = build_agents(client, hosted=hosted)

    group_workflow = None
    if all(key in agents for key in ("issue_analyzer", "ticket", "orchestrator")):
        group_workflow = build_group_workflow(agents)

    helpdesk_workflow = None
    if group_workflow is not None and "docs" in agents:
        helpdesk_workflow = build_helpdesk_workflow(agents, group_workflow)

    return {
        "agents": agents,
        "group_workflow": group_workflow,
        "helpdesk_workflow": helpdesk_workflow,
    }
