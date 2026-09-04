"""エージェントとワークフローの定義 — モジュール 4 完了時点の完成版。

src/agents.py にコピーすると、モジュール 4 まで完了した状態になります。
"""

import os
from typing import Any

from agent_framework import Agent, MCPStreamableHTTPTool
from agent_framework.foundry import FoundryChatClient
from agent_framework_orchestrations import GroupChatBuilder, SequentialBuilder
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

from models.issue_analyzer import IssueAnalyzer
from prompts import load_prompt
from tools.ticket_tools import TicketStore
from tools.time_tools import TimeEstimateTools
from workflows.helpers import DocsResearchExecutor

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
    merged = {**base, **extra}
    return merged or None


def build_agents(client: FoundryChatClient, *, hosted: bool = False) -> dict[str, Agent]:
    """3 つの業務エージェントとオーケストレーターを作成する。

    hosted=True のときは store=False を付け、会話履歴の管理を Hosted Agent 基盤に任せる。
    """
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

    # ---- モジュール 3: 回答エージェント (チケットを作らず質問に直接回答する) -----------------
    agents["responder"] = Agent(
        client=client,
        name="ResponderAgent",
        instructions=load_prompt("responder_agent"),
        default_options=_options(base_options),
    )

    # ---- モジュール 3: オーケストレーター (問い合わせを経路に振り分ける司会) ------------------
    agents["orchestrator"] = Agent(
        client=client,
        name="OrchestratorAgent",
        instructions=load_prompt("orchestrator"),
        default_options=_options(base_options),
    )

    # ---- モジュール 4: ドキュメント調査エージェント (MCP ツール) --------------------------
    agents["docs"] = Agent(
        client=client,
        name="DocsAgent",
        instructions=load_prompt("docs_agent"),
        tools=[
            MCPStreamableHTTPTool(
                name="Microsoft Learn MCP",
                url=LEARN_MCP_URL,
                terminate_on_close=False,
            )
        ],
        default_options=_options(base_options),
    )

    return agents


def build_group_workflow(agents: dict[str, Agent]):
    """モジュール 3: オーケストレーターが問い合わせを経路に振り分けるグループ チャット。

    起票経路: IssueAnalyzerAgent → TicketAgent / 回答経路: ResponderAgent
    """
    return GroupChatBuilder(
        participants=[agents["issue_analyzer"], agents["ticket"], agents["responder"]],
        orchestrator_agent=agents["orchestrator"],
        # 終端の担当 (TicketAgent / ResponderAgent) の発言だけを中間出力として表に出す。
        # IssueAnalyzerAgent は response_format の JSON を返すため、ここに含めると
        # その生の JSON が回答に混ざってしまう。最終的な回答は司会の final_message。
        intermediate_output_from=[agents["ticket"], agents["responder"]],
        # 無限ループ防止の保険 (最大 6 ターン)
        max_rounds=6,
    ).build()


def build_helpdesk_workflow(agents: dict[str, Agent], group_workflow):
    """モジュール 4: DocsAgent → グループ チャット の順に実行するシーケンシャル ワークフロー。"""
    group_agent = group_workflow.as_agent(name="TicketCreationGroup")
    return SequentialBuilder(
        participants=[
            # DocsAgent はカスタム Executor で包み、調査結果のテキストだけを次の工程に渡す。
            # Agent をそのまま渡すと MCP の検索結果 (数十 KB × 検索回数) がワークフローの状態に残り、
            # Hosted Agent のチェックポイント (1 項目 1 MiB) を超えて保存に失敗する (モジュール 5)。
            DocsResearchExecutor(agents["docs"]),
            group_agent,
        ],
    ).build()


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
