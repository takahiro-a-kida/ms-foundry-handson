# 発展課題

本編に入りきらなかったテーマです。持ち帰って試せるように、コードの断片と参考リンクをまとめています。

> 本編のコードとは異なり、以下のスニペットは動作確認を前提とした「出発点」です。API の細部は
> [Agent Framework のドキュメント](https://learn.microsoft.com/agent-framework/) で最新の内容を確認してください。

## A. チケットのステータス更新ツールを追加する

`TicketStore.update_ticket_status` は実装済みですが、ツールとして登録していません。
`TicketAgent` の `tools` に追加し、指示文 (`prompts/ticket_agent.md`) に「対応完了の報告があれば closed にする」ルールを足してみてください。

```python
tools=[
    ticket_store.list_tickets,
    ticket_store.get_ticket,
    ticket_store.create_ticket,
    ticket_store.update_ticket_status,
],
```

Dev UI で `TCK-1007 は対応が完了したので closed にしてください。` と依頼して確認します。

## B. 社内ガイドラインを RAG で参照させる

「チケットの件名は『[分類] 事象』の形式にする」といった社内ルールを Markdown で用意し、Foundry のベクターストア (Foundry IQ) に登録して、
TicketAgent が起票前に参照するようにします。

1. `src/files/ticket_guidelines.md` などにガイドラインを書く
2. Foundry ポータルでベクターストアを作成してファイルをアップロードし、ベクターストア ID を控える
   (SDK で作成することもできます)
3. `FoundryChatClient` のファイル検索ツールを TicketAgent に追加する

```python
file_search_tool = client.get_file_search_tool(vector_store_ids=[os.environ["VECTOR_STORE_ID"]])

agents["ticket"] = Agent(
    client=client,
    name="TicketAgent",
    instructions=load_prompt("ticket_agent") + "\n\n起票前に必ずファイル検索でチケット作成ガイドラインを確認し、それに従ってください。",
    tools=[file_search_tool, ticket_store.list_tickets, ticket_store.get_ticket, ticket_store.create_ticket],
)
```

Hosted Agent からベクターストアにアクセスする場合は、エージェント ID にプロジェクトへの適切なロールが必要になることがあります。
[Hosted agent permissions reference](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agent-permissions) を参照してください。

## C. Application Insights でトレースを確認する

**Hosted Agent の場合**: プロジェクトに Application Insights が接続されていれば、基盤が接続文字列と
`APPLICATIONINSIGHTS_AUTH_MODE=entra` を自動注入し、プロトコル ライブラリがエージェント ID で OpenTelemetry のトレースを送信します。
追加のコードは不要ですが、エージェント ID に App Insights の **Monitoring Metrics Publisher** ロールが必要です
(付与手順はモジュール 5-4 の「デプロイ後に」を参照。無いとログに `Forbidden` が出続けます)。
Azure ポータルの Application Insights → **調査 > トランザクションの検索** で、リクエストごとのモデル呼び出しやツール呼び出しを確認できます。

**ローカル (Dev UI) の場合**: 明示的に構成します。

```python
import os
from agent_framework.observability import create_resource, enable_instrumentation
from azure.monitor.opentelemetry import configure_azure_monitor

configure_azure_monitor(
    connection_string=os.environ["APPLICATIONINSIGHTS_CONNECTION_STRING"],
    resource=create_resource(),
)
enable_instrumentation(enable_sensitive_data=True)
```

`pip install azure-monitor-opentelemetry` が必要です。Dev UI の `serve(..., instrumentation_enabled=True)` も併用できます。

## D. Foundry Toolbox 経由で MCP サーバーに接続する

Hosted Agent で複数の MCP / OpenAPI ツールを扱う場合、Foundry の **Toolbox** に登録して 1 つの MCP エンドポイントから利用する方法が推奨されています。
認証 (OAuth パススルー、エージェント ID、API キー) を Toolbox 側で一元管理できます。

```yaml
# azure.yaml に追加する例
services:
  learn-conn:
    host: azure.ai.connection
    uses: [ai-project]
    category: RemoteTool
    target: https://learn.microsoft.com/api/mcp
    authType: CustomKeys
    credentials: {}
  helpdesk-tools:
    host: azure.ai.toolbox
    uses: [ai-project, learn-conn]
    tools:
      - type: mcp
        connection: learn-conn
```

Python 側では `agent_framework.foundry.FoundryToolbox` を使って Toolbox のエンドポイントに接続します。
詳細: [Create and manage a toolbox](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/toolbox)

## E. チケットストアを外部化する

インメモリの `TicketStore` を、次のいずれかに差し替えてみてください。

- **Azure Cosmos DB** や **Azure Table Storage** に保存する (エージェント ID に RBAC を付与する)
- 社内のチケット システムの REST API を呼ぶ (`httpx` でラップ)
- **Azure DevOps Remote MCP Server** (`https://mcp.dev.azure.com/{organization}`) の Work Item ツールに置き換える
  (Entra 認証が必要。[ドキュメント](https://learn.microsoft.com/azure/devops/mcp-server/remote-mcp-server))

## F. Teams / Microsoft 365 に公開する

Responses プロトコルの Hosted Agent は、Foundry ポータルから Teams や Microsoft 365 Copilot に公開できます (Activity プロトコルへ自動ブリッジ)。
詳細: [Hosted agents の概念](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents)

## G. ワークフローのバリエーション

- DocsAgent と IssueAnalyzerAgent を **並列** に実行してから TicketAgent に渡す (`ConcurrentBuilder`)
- 状況に応じて担当エージェントに引き継ぐ **ハンドオフ** パターン (`HandoffBuilder`)
- `max_rounds` や `termination_condition` でグループ チャットの上限を設ける

## H. 指示文を Foundry のプロンプト エージェントとして登録する

本ハンズオンでは指示文をコード側 (`prompts/*.md`) に置いていますが、`AIProjectClient.agents.create_version(PromptAgentDefinition(...))` で
Foundry に登録すると、ポータルの **ビルド > エージェント** に表示され、ポータル上で指示文やバージョンを管理できます。

```python
import os

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition
from azure.identity import DefaultAzureCredential

from prompts import load_prompt

project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
detail = project.agents.create_version(
    agent_name="IssueAnalyzerAgent",
    definition=PromptAgentDefinition(
        model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
        instructions=load_prompt("issue_analyzer"),
    ),
)
print(detail.name, detail.version)
```

呼び出すたびに新しいバージョンが作られる点と、Hosted Agent の起動時に実行する場合はエージェント ID に登録権限が必要になる点に注意してください。
