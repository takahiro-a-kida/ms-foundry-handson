"""エージェントとワークフローの定義。

ハンズオンの各モジュールで、このファイルの TODO(M1)〜TODO(M4) を順番に実装していきます。
完成形は solutions/m1_agents.py 〜 m4_agents.py を参照してください。
遅れたときは `python scripts/catchup.py <モジュール番号>` で solutions をコピーできます。
"""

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
    """Foundry プロジェクトのモデル デプロイに接続するチャット クライアントを作成する。

    ローカルでは az login の資格情報、Hosted Agent ではエージェント自身の Entra ID が
    DefaultAzureCredential 経由で使われる。
    """
    return FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
        credential=DefaultAzureCredential(),
    )


def _options(base: dict[str, Any], **extra: Any) -> dict[str, Any] | None:
    """default_options を組み立てる (空なら None)。"""
    merged = {**base, **extra}
    return merged or None


def build_agents(client: FoundryChatClient, *, hosted: bool = False) -> dict[str, Agent]:
    """3 つの業務エージェントとオーケストレーターを作成する。

    hosted=True のときは store=False を付け、会話履歴の管理を Hosted Agent 基盤に任せる (モジュール 5)。
    """
    base_options: dict[str, Any] = {"store": False} if hosted else {}
    agents: dict[str, Agent] = {}

    # ==========================================================================
    # TODO(M1): 問い合わせ分析エージェント IssueAnalyzerAgent を作成する
    #   1. Agent(
    #          client=client,
    #          name="IssueAnalyzerAgent",
    #          instructions=load_prompt("issue_analyzer"),
    #          default_options=_options(base_options),
    #      )
    #      を作成して agents["issue_analyzer"] に代入する
    #   2. Dev UI で動作を確認したら、default_options を
    #          _options(base_options, response_format=IssueAnalyzer)
    #      に変更して、応答が JSON (構造化出力) になることを確認する
    # ==========================================================================

    # ==========================================================================
    # TODO(M2): ネイティブツールを追加する
    #   1. time_tools = TimeEstimateTools() を作成し、IssueAnalyzerAgent に
    #          tools=[time_tools.calculate_time_based_on_complexity]
    #      を追加する
    #   2. ticket_store = TicketStore() を作成し、チケット管理エージェント TicketAgent を作成して
    #      agents["ticket"] に代入する
    #          name="TicketAgent"
    #          instructions=load_prompt("ticket_agent")
    #          tools=[ticket_store.list_tickets, ticket_store.get_ticket, ticket_store.create_ticket]
    #          default_options=_options(base_options)
    # ==========================================================================

    # ==========================================================================
    # TODO(M3): 回答エージェント ResponderAgent とオーケストレーター OrchestratorAgent を作成する
    #   1. agents["responder"] = Agent(
    #          client=client, name="ResponderAgent",
    #          instructions=load_prompt("responder_agent"),
    #          default_options=_options(base_options))
    #   2. agents["orchestrator"] = Agent(
    #          client=client, name="OrchestratorAgent",
    #          instructions=load_prompt("orchestrator"),
    #          default_options=_options(base_options))
    # ==========================================================================

    # ==========================================================================
    # TODO(M4): ドキュメント調査エージェント DocsAgent を作成して agents["docs"] に代入する
    #          name="DocsAgent"
    #          instructions=load_prompt("docs_agent")
    #          tools=[MCPStreamableHTTPTool(name="Microsoft Learn MCP", url=LEARN_MCP_URL, terminate_on_close=False)]
    #          default_options=_options(base_options)
    # ==========================================================================

    return agents


def build_group_workflow(agents: dict[str, Agent]):
    """モジュール 3: IssueAnalyzerAgent と TicketAgent をオーケストレーターが司会するグループ チャット。"""
    # ==========================================================================
    # TODO(M3): GroupChatBuilder でグループ チャット ワークフローを組み立てて返す
    #   return GroupChatBuilder(
    #       participants=[agents["issue_analyzer"], agents["ticket"], agents["responder"]],
    #       orchestrator_agent=agents["orchestrator"],
    #       intermediate_output_from=[agents["ticket"], agents["responder"]],
    #       max_rounds=6,
    #   ).build()
    # ==========================================================================
    return None


def build_helpdesk_workflow(agents: dict[str, Agent], group_workflow):
    """モジュール 4: DocsAgent → グループ チャット の順に実行するシーケンシャル ワークフロー。"""
    # ==========================================================================
    # TODO(M4): グループ チャットを as_agent() でエージェント化し、SequentialBuilder で DocsAgent の後ろに接続する
    #   group_agent = group_workflow.as_agent(name="TicketCreationGroup")
    #   return SequentialBuilder(
    #       participants=[
    #           agents["docs"],
    #           AgentExecutor(group_agent, context_mode="custom", context_filter=flatten_to_user_message),
    #       ],
    #   ).build()
    # ==========================================================================
    return None


def build_all(*, hosted: bool = False) -> dict[str, Any]:
    """devui.py / main.py から呼ばれる組み立て関数。未実装の要素は None になる。"""
    client = create_client()
    agents = build_agents(client, hosted=hosted)

    group_workflow = None
    if all(key in agents for key in ("issue_analyzer", "ticket", "responder", "orchestrator")):
        group_workflow = build_group_workflow(agents)

    helpdesk_workflow = None
    if group_workflow is not None and "docs" in agents:
        helpdesk_workflow = build_helpdesk_workflow(agents, group_workflow)

    return {
        "agents": agents,
        "group_workflow": group_workflow,
        "helpdesk_workflow": helpdesk_workflow,
    }
