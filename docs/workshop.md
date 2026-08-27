# Microsoft Agent Framework × Microsoft Foundry ハンズオン

**ヘルプデスク運用アシスタントをマルチエージェントで作り、Foundry Hosted Agent としてデプロイする**

- 対象: Python の基本文法が分かる開発者・アーキテクト
- 前提: [事前準備](00_prework.md) が完了し、`python scripts/check_env.py` が「すべて OK」になっていること

## このハンズオンで作るもの

Contoso 株式会社 情報システム部のヘルプデスクを想定します。社員からの問い合わせを受け取ると、
3 つのエージェントが協調して **調査 → 分析 → チケット起票** を行い、その結果を返すアシスタントです。

![システム構成図](./assets/構成図.png)

## 学ぶこと

| モジュール | 学ぶこと | Agent Framework の要素 |
|---|---|---|
| 1 | エージェントの基本と構造化出力 | `Agent`, `FoundryChatClient`, `response_format` |
| 2 | ネイティブツール (関数呼び出し) | `tools=[...]`, `Annotated` + `Field` |
| 3 | 複数エージェントの協調とルーティング (グループ チャット) | `GroupChatBuilder`, オーケストレーター (ルーティング + 終了判断) |
| 4 | MCP ツールとワークフローの合成 | `MCPStreamableHTTPTool`, `SequentialBuilder`, `Workflow.as_agent()` |
| 5 | マネージド ホスティングへのデプロイ | `ResponsesHostServer`, `azd ai agent`, Responses プロトコル |

## 進め方

- 編集するファイルは基本的に **`src/agents.py` の 1 つ**です。`TODO(M1)` 〜 `TODO(M4)` の順に埋めていきます。
- 動作確認は **Dev UI** (`python src/devui.py` → ブラウザ) で行います。
- 各モジュールの末尾に **チェックポイント**があります。途中で詰まった場合は、次のコマンドで完了時点のコードをコピーして先に進んでください。

  ```powershell
  python scripts/catchup.py <モジュール番号>     # 例: python scripts/catchup.py 3
  python scripts/catchup.py 0                  # 初期状態 (TODO だけのスケルトン) に戻す
  ```

- コマンドはすべて **リポジトリのルート** で、仮想環境を有効化した状態 (`.\.venv\Scripts\Activate.ps1`) で実行します。
- Dev UI に貼り付けるサンプル問い合わせは [`src/PROMPT_ISSUE_SAMPLE.md`](../src/PROMPT_ISSUE_SAMPLE.md) にあります。

---

## モジュール 0: イントロと環境チェック

### 0-1. 環境チェック

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/check_env.py
```

すべて `[OK]` であることを確認します。NG がある場合は講師に知らせてください。

### 0-2. リポジトリの構成

| パス | 役割 |
|---|---|
| `src/agents.py` | **編集対象**。エージェントとワークフローの定義 |
| `src/devui.py` | Dev UI の起動 (モジュール 1〜4) |
| `src/main.py` | **モジュール 5 で作成**。Hosted Agent のエントリポイント |
| `src/prompts/*.md` | 各エージェントの指示文 (日本語)。中身を読んでおくと動作が理解しやすい |
| `src/tools/ticket_tools.py` | インメモリ チケットストア。`list_tickets` / `get_ticket` / `create_ticket` |
| `src/tools/time_tools.py` | 複雑度 → 見積もり時間の計算ツール |
| `src/models/issue_analyzer.py` | 構造化出力用の Pydantic モデル |
| `src/data/sample_tickets.py` | チケットのテストデータ (8 件) |
| `azure.yaml` | azd のプロジェクト定義 (モジュール 5) |

### 0-3. 主要な登場人物

- **Microsoft Agent Framework** — エージェント、ツール、ワークフローを Python で組み立てる SDK
- **Microsoft Foundry** — モデル デプロイ、エージェントのホスティング、可観測性を提供するプラットフォーム
- **Foundry Hosted Agent** — 自分のコードをコンテナとして Foundry 上で動かすマネージド ホスティング。専用エンドポイントと Entra ID (エージェント ID) が自動付与される
- **MCP (Model Context Protocol)** — ツールをサーバーとして公開し、エージェントから接続する標準プロトコル

---

## モジュール 1: 最初のエージェントと構造化出力

問い合わせを分析する **IssueAnalyzerAgent** を作り、Dev UI で対話します。

### 1-1. エージェントを作成する

`src/agents.py` を開き、`build_agents()` 内の `TODO(M1)` の位置に次のコードを追加します。

```python
    # ---- モジュール 1: 問い合わせ分析エージェント --------------------------------------
    agents["issue_analyzer"] = Agent(
        client=client,
        name="IssueAnalyzerAgent",
        instructions=load_prompt("issue_analyzer"),
        default_options=_options(base_options),
    )
```

- `client` は `create_client()` が作る `FoundryChatClient` です。`.env` のプロジェクト エンドポイントとモデル デプロイに接続します。
- `instructions` は `src/prompts/issue_analyzer.md` の内容です。開いて確認してみてください。

Dev UI を起動します。

```powershell
python src/devui.py
```

ブラウザで `http://localhost:8090` が開き、左側に `IssueAnalyzerAgent` が表示されます。
`src/PROMPT_ISSUE_SAMPLE.md` の **サンプル 1** (スタックトレース付きの障害報告) を貼り付けて送信し、
推定原因と複雑度が日本語で返ってくることを確認します。

> Dev UI の右側パネルでは、モデルへのリクエスト、ツール呼び出し、トークン数などを確認できます。

### 1-2. 構造化出力を有効にする

自由文の応答は後段のエージェントやプログラムから扱いにくいため、応答を **JSON に固定**します。
`src/models/issue_analyzer.py` の `IssueAnalyzer` (Pydantic モデル) を `response_format` に指定します。

`default_options` の行を次のように変更します。

```python
        default_options=_options(base_options, response_format=IssueAnalyzer),
```

Dev UI を再起動 (ターミナルで `Ctrl+C` → もう一度 `python src/devui.py`) し、サンプル 1 を送信します。
応答が次のような JSON になります。

```json
{
  "title": "売上集計アプリの月次レポートで 500 エラー (ZeroDivisionError)",
  "description": "...",
  "reason": "...",
  "complexity": "LOW",
  "time_estimate_hours": "2"
}
```

続けて **サンプル 2** (機能要望) を送信し、`complexity` が `"NA"` になることも確認してください。

### 解説

- `Agent(client, instructions, name, tools, default_options)` がエージェントの基本形です。
- `response_format` に Pydantic モデルを渡すと、モデルの応答が JSON Schema に従うよう制約されます (structured outputs)。
  フィールドの `description` はモデルへのヒントとして使われます。
- `_options(base_options, ...)` はモジュール 5 で `store=False` を足すための小さなヘルパーです。今は空の辞書です。

### チェックポイント 1

- [ ] Dev UI で IssueAnalyzerAgent と対話できる
- [ ] 応答が `IssueAnalyzer` の JSON になっている

遅れた場合: `python scripts/catchup.py 1`

---

## モジュール 2: ネイティブツール

エージェントに **Python の関数を呼ばせる**方法を学びます。見積もり計算とチケット操作をツールにします。

### 2-1. 見積もりツールを IssueAnalyzerAgent に追加する

`src/tools/time_tools.py` の `TimeEstimateTools.calculate_time_based_on_complexity` は、複雑度から標準の見積もり時間を返す決定的な関数です。
LLM に数値を「推測」させる代わりに、この関数を呼ばせます。

`TODO(M1)` で書いたコードを次のように変更します (`time_tools` の作成と `tools=` の追加)。

```python
    # ---- モジュール 1: 問い合わせ分析エージェント --------------------------------------
    # ---- モジュール 2: 見積もりツールを追加 ------------------------------------------
    time_tools = TimeEstimateTools()
    agents["issue_analyzer"] = Agent(
        client=client,
        name="IssueAnalyzerAgent",
        instructions=load_prompt("issue_analyzer"),
        tools=[time_tools.calculate_time_based_on_complexity],
        default_options=_options(base_options, response_format=IssueAnalyzer),
    )
```

### 2-2. チケット管理エージェント TicketAgent を作成する

`src/tools/ticket_tools.py` の `TicketStore` は、テストデータ 8 件を **メモリ上**に持つチケット管理システムです。
そのメソッドをそのままツールとして登録した **TicketAgent** を作ります。`TODO(M2)` の位置に追加します。

```python
    # ---- モジュール 2: チケット管理エージェント (ネイティブツール) -----------------------
    ticket_store = TicketStore()
    agents["ticket"] = Agent(
        client=client,
        name="TicketAgent",
        instructions=load_prompt("ticket_agent"),
        tools=[ticket_store.list_tickets, ticket_store.get_ticket, ticket_store.create_ticket],
        default_options=_options(base_options),
    )
```

Dev UI を再起動すると、エンティティが 2 つになります。`TicketAgent` を選んで試します。

| 入力 | 期待する動き |
|---|---|
| `TCK-1003 の状況を教えてください。` | `get_ticket` が呼ばれ、413 エラーのチケットの詳細が返る |
| `未対応 (open) のチケットを一覧にして、複雑度が高い順に教えてください。` | `list_tickets(status="open")` が呼ばれ 4 件が返る |
| サンプル 1 を貼り付けて `このチケットを起票してください。` | `list_tickets(keyword=...)` で類似確認 → `create_ticket` → `TCK-1009` が作成される |
| サンプル 3 (504 タイムアウト) | 既存の `TCK-1006` と重複と判断し、起票せずに ID を案内する |

`IssueAnalyzerAgent` でもサンプル 1 を再送し、右側パネルで `calculate_time_based_on_complexity` が呼ばれ、
`time_estimate_hours` がその戻り値になっていることを確認してください。

### 解説

- `tools=[関数, ...]` に Python の関数 (バウンド メソッドでも可) を渡すだけでツールになります。
  関数名・docstring・引数の型と `Annotated[..., Field(description=...)]` から JSON Schema が自動生成され、モデルに提示されます。
- ツールの戻り値は文字列としてモデルに返ります。`TicketStore` は JSON 文字列を返しています。
- `list_tickets` の `keyword` は複数の語 (システム名・エラーコード・症状) で指定でき、いずれかの語が件名・説明に含まれるチケットが
  一致した語 (`matched_keywords`) の多い順に返ります。「同じ事象かどうか」の最終判断はモデルが行うため、
  判断基準 (対象と症状が同じなら同じ事象) を指示文に書いています。
- 「起票する前に類似チケットを確認する」「ツールを呼ばずに起票したと言わない」といった **振る舞いは指示文 (`prompts/ticket_agent.md`) で制御**しています。
  重複と判断されずに起票されてしまう場合は、右側パネルで `list_tickets` の検索結果 (`matched_keywords`) を確認し、指示文の判断基準を調整してみてください。
- 状態はプロセスのメモリ上にあります。Dev UI を再起動するとテストデータに戻ります (モジュール 5 でこの性質を再確認します)。

### チェックポイント 2

- [ ] `TicketAgent` がチケットを参照・起票できる
- [ ] `IssueAnalyzerAgent` の見積もりがツールの値になっている

遅れた場合: `python scripts/catchup.py 2`

---

## モジュール 3: グループ チャット

複数のエージェントを オーケストレーターが司会するグループ チャットとして協調させます。
ここでのポイントは、オーケストレーターが問い合わせの内容に応じて担当を動的に振り分ける (ルーティング)ことです。

- **起票経路**: バグ・障害・追跡が必要な依頼 → IssueAnalyzerAgent (分析) → TicketAgent (起票 / 既存チケット案内)
- **回答経路**: 使い方・手順の質問 → ResponderAgent (チケットを作らず直接回答)

> 参加者が固定の 1 本道なら `SequentialBuilder` で十分です。グループ チャットが活きるのは、このように
> **司会が状況を見て複数の担当から選ぶ**ときです。

### 3-1. 回答エージェントとオーケストレーターを作成する

`TODO(M3)` の位置に、2 つのエージェントを追加します。指示文 (`prompts/responder_agent.md`,
`prompts/orchestrator.md`) を開いて、それぞれの役割とルーティングの方針を確認しておいてください。

```python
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
```

### 3-2. グループ チャット ワークフローを組み立てる

`build_group_workflow()` の `return None` を次に置き換えます。参加者は 3 体です。

```python
    return GroupChatBuilder(
        participants=[agents["issue_analyzer"], agents["ticket"], agents["responder"]],
        orchestrator_agent=agents["orchestrator"],
        # 終端の担当 (TicketAgent / ResponderAgent) の発言だけを中間出力として表に出す。
        # IssueAnalyzerAgent は response_format の JSON を返すため、含めると生の JSON が回答に混ざる。
        intermediate_output_from=[agents["ticket"], agents["responder"]],
        # 無限ループ防止の保険 (最大 6 ターン)
        max_rounds=6,
    ).build()
```

Dev UI を再起動すると、エージェント 4 つに加えて **`TicketCreationGroup`** が表示されます。これはグループ チャット ワークフローを `as_agent()` でエージェント化したものです。
`TicketCreationGroup` を選び、経路の違うサンプルを送って**ルーティングが変わる**ことを確認します。

**サンプル 1 (障害報告) — 起票経路** の期待する流れ:

1. OrchestratorAgent が `{"terminate": false, "next_speaker": "IssueAnalyzerAgent", ...}` を返す (バグと判断)
2. IssueAnalyzerAgent が分析結果 (JSON) を返す
3. OrchestratorAgent が `next_speaker: "TicketAgent"` を返す
4. TicketAgent が類似チケットを確認し、`create_ticket` で起票して ID を報告する (この報告は中間出力として表示される)
5. OrchestratorAgent が `terminate: true` と `final_message` (チケット ID・件名・複雑度・見積もり) を返して会話が終了する

> IssueAnalyzerAgent の分析 (手順 2) は内部でのみ使われ、回答には表示されません。`intermediate_output_from` で
> 表に出す担当を TicketAgent / ResponderAgent に絞っているため、IssueAnalyzer の生の JSON は混ざりません。

**サンプル 4 (使い方の質問) — 回答経路** の期待する流れ:

1. OrchestratorAgent が `next_speaker: "ResponderAgent"` を返す (直接回答できる質問と判断)
2. ResponderAgent が手順を回答する (チケットは作らない)
3. OrchestratorAgent が `terminate: true` と `final_message` (直接回答した旨) を返して会話が終了する

**サンプル 3 (重複)** も試し、起票経路に入って TicketAgent が既存の `TCK-1006` を案内して終了することを確認してください。
同じワークフローでも、入力によって IssueAnalyzer→Ticket と Responder のどちらに流れるかが変わります。

### 解説

- `GroupChatBuilder` は「参加者」と「司会 (オーケストレーター)」からワークフローを作ります。
  司会は毎ターン、会話履歴を見て `next_speaker` / `terminate` を決めます。**このルーティングこそがグループ チャットの中心**です。
- 司会の判断はプロンプト (`prompts/orchestrator.md`) で制御しています。問い合わせの性質で起票経路 (IssueAnalyzerAgent → TicketAgent) と
  回答経路 (ResponderAgent) に振り分け、**終端の担当 (TicketAgent / ResponderAgent) が応答したら `terminate: true` と `final_message` で会話を終える**、
  **直前に発言した参加者を続けて指名しない**、という 2 つがルールになっています。最終的な出力は司会の `final_message` (結果の要約) です。
- なぜ「直前の参加者を続けて指名しない」が重要かというと、グループ チャットのフレームワークは直前に発言した参加者をブロードキャストの
  対象から外すため、司会が同じ参加者を 2 ターン連続で指名すると、その参加者に渡るメッセージが空になり
  「Messages are required for chat completions」エラーになります。本ハンズオンでは終端の担当が応答したら司会が終了するので、この状況は起きません。
- `max_rounds=6` は万一の無限ループに対する保険です。司会が終了しそこねても、6 ターンで打ち切られます。
- `intermediate_output_from` は、どの参加者の発言を回答 (中間出力) に含めるかを指定します。ここでは
  `[agents["ticket"], agents["responder"]]` に絞り、TicketAgent / ResponderAgent の結果だけを表に出しています。
  IssueAnalyzerAgent は `response_format` で JSON を返すため、含めると生の JSON が回答に混ざってしまうので外しています。
  (すべての参加者を表示したいなら `"all_other"`、逆に司会の `final_message` だけにしたいなら `intermediate_output_from` を省略します。)
- ワークフローは `.as_agent()` で **1 つのエージェントとして扱える**ようになります。`devui.py` はこの性質を使って Dev UI に登録しており、
  モジュール 4 ではワークフローを別のワークフローの参加者にするために、モジュール 5 では Hosted Agent として公開するために使います。
- `TicketStore` は外部のチケット管理システム (GitHub Issues や Azure DevOps など) を模したものです。
  実運用ではこの部分を API 呼び出しや MCP サーバーに差し替えます。

### チェックポイント 3

- [ ] 起票経路 (サンプル 1): 分析 → 起票 → 終了 の流れが完了する
- [ ] 回答経路 (サンプル 4): ResponderAgent が直接回答して終了する (チケットは作られない)

遅れた場合: `python scripts/catchup.py 3`

---

## モジュール 4: MCP ツールとシーケンシャル ワークフロー

Microsoft Learn を検索する **DocsAgent** を MCP ツールで作り、「調査 → グループ チャット」の順に実行する
シーケンシャル ワークフローに合成します。

### 4-1. DocsAgent を作成する (MCP ツール)

`TODO(M4)` の位置に追加します。Microsoft Learn MCP サーバーは認証不要の公開エンドポイントです。

```python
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
```

Dev UI を再起動し、`DocsAgent` に `Azure App Service の Python アプリで 500 エラーの原因を調べる方法は？` と聞いてみてください。
右側パネルで MCP ツール (`microsoft_docs_search` など) が呼ばれ、Learn の URL 付きで回答されます。

### 4-2. シーケンシャル ワークフローを組み立てる

`build_helpdesk_workflow()` の `return None` を次に置き換えます。

```python
    group_agent = group_workflow.as_agent(name="TicketCreationGroup")
    return SequentialBuilder(
        participants=[
            agents["docs"],
            AgentExecutor(
                group_agent,
                context_mode="custom",
                context_filter=flatten_to_user_message,
            ),
        ],
    ).build()
```

Dev UI を再起動すると、シーケンシャル ワークフローをエージェント化した **`HelpdeskOpsAssistant`** が表示されます。そちらを選んで **サンプル 1** を送信します。

期待する流れ:

1. DocsAgent が Learn を検索し、問い合わせの要約 + 参考情報 (URL) を返す
2. その内容が 1 つの user メッセージにまとめられ、グループ チャットへ渡る
3. モジュール 3 と同じルーティングが働き、起票経路なら分析・起票され (description に「参考情報」が含まれる)、
   回答経路なら ResponderAgent が Learn の調査結果を使って回答する

### 解説

- `MCPStreamableHTTPTool(name, url)` で、リモート MCP サーバーのツール群をまとめてエージェントに渡せます。
  認証が必要なサーバーには `http_client=AsyncClient(headers={...})` でヘッダーを付けます。
- ワークフローを `.as_agent()` で **1 つのエージェントとして扱える**ため、ワークフローを別のワークフローの参加者にできます (合成)。
  モジュール 3 で Dev UI に登録したときと同じ仕組みで、モジュール 5 ではワークフロー全体を 1 つの Hosted Agent として公開するために使います。
- `AgentExecutor(..., context_mode="custom", context_filter=...)` で、前の工程から次の工程へ渡す内容を制御しています。
  `flatten_to_user_message` (`src/workflows/helpers.py`) は、MCP ツール呼び出しの痕跡を落としてテキストだけを渡します。

### チェックポイント 4

- [ ] DocsAgent が Learn MCP を呼んで回答する
- [ ] シーケンシャル ワークフローで「調査 → 分析 → 起票」が完了する

遅れた場合: `python scripts/catchup.py 4`

---

## モジュール 5: Foundry Hosted Agent としてデプロイ

ここまでローカルの Dev UI で動かしていたワークフローを、**Foundry Hosted Agent** として Azure にデプロイします。

### 5-1. Hosted Agent のエントリポイント `main.py` を作成する

`src/main.py` を新規作成し、次の内容を書きます (`solutions/m5_main.py` と同じです)。

```python
"""Foundry Hosted Agent のエントリポイント。ワークフロー全体を Responses プロトコルで公開する (ポート 8088)。"""

import logging

from agent_framework_foundry_hosting import ResponsesHostServer

from agents import build_all


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    # hosted=True: 各エージェントに store=False を付けて、会話履歴の管理を Hosted Agent 基盤に任せる
    bundle = build_all(hosted=True)

    if bundle["helpdesk_workflow"] is None:
        raise SystemExit("ワークフローが未完成です。モジュール 4 まで完了してから実行してください。")

    # ワークフローを as_agent() で 1 つのエージェントに変換し、Responses プロトコルで公開する
    helpdesk_agent = bundle["helpdesk_workflow"].as_agent(name="HelpdeskOpsAssistant")

    server = ResponsesHostServer(helpdesk_agent)
    server.run()


if __name__ == "__main__":
    main()
```

ポイント:

- `ResponsesHostServer(agent).run()` の 1 行で、OpenAI Responses API 互換の `POST /responses` エンドポイント (ポート 8088) が立ち上がります。
  Foundry はこのエンドポイントに対してリクエストを転送します。
- `hosted=True` にすると `agents.py` の各エージェントに `store=False` が付きます。会話履歴は Hosted Agent 基盤が
  管理するため、モデル側 (Responses API) に二重に保存しないようにする設定です。
- 認証は `DefaultAzureCredential` のままです。ローカルでは `az login` の資格情報、Foundry 上では
  **エージェントに自動付与される Entra ID** が使われます。コードの変更は不要です。

### 5-2. azd の環境を設定する

`azure.yaml` は「事前構築済みの Foundry プロジェクトに接続し、`src/` をソースコードのままアップロードして
Foundry 側でビルドする (code deploy)」ように書かれています。**Docker は不要**です。

必要な値を `src/.env` から azd の環境に取り込みます。

```powershell
python scripts/azd_env_setup.py
```

最後に表示される `azd env get-values` に、`FOUNDRY_PROJECT_ENDPOINT`、`AZURE_AI_MODEL_DEPLOYMENT_NAME`、
`AZURE_AI_PROJECT_ID`、`AZURE_SUBSCRIPTION_ID`、`AZURE_LOCATION` が含まれていることを確認します。

`azure.yaml` を開いて、次の 2 つのサービスを確認しておきましょう。

| サービス | 役割 |
|---|---|
| `ai-project` (`host: azure.ai.project`) | `endpoint:` で既存プロジェクトに接続する。`deployments` を書いていないので新しいモデルはデプロイしない |
| `helpdesk-agent` (`host: azure.ai.agent`) | `project: src` をアップロードし、`main.py` を `python_3_13` で起動する Hosted Agent。プロトコルは `responses` |

### 5-3. ローカルで Hosted Agent として動かす

Foundry にデプロイする前に、同じエントリポイントをローカルで起動して確認します。

```powershell
azd ai agent run
```

`azd ai agent run` は `azure.yaml` の設定に従って `python main.py` を起動し (`http://localhost:8088`)、
ブラウザで **Agent Inspector** を開きます。Inspector からサンプル 1 を送信して、Dev UI と同じ結果になることを確認してください。

> Inspector が開かない場合は、別のターミナルから直接呼び出せます (PowerShell):
>
> ```powershell
> (Invoke-WebRequest -Uri http://localhost:8088/responses -Method POST -ContentType "application/json" -Body '{"input": "TCK-1003 の状況を教えてください。"}').Content
> ```
>
> あるいは `azd ai agent invoke --local "TCK-1003 の状況を教えてください。"`

確認できたら `Ctrl+C` で停止します。

### 5-4. Foundry にデプロイする

既存プロジェクトへのデプロイなので、**`azd provision` は実行せず、`azd deploy` だけ**を実行します。

```powershell
azd deploy
```

`azd deploy` は `src/` を zip にして Foundry にアップロードし、Foundry 側で依存関係を解決してコンテナをビルドし、
Hosted Agent のバージョンを作成します。**完了まで数分かかります**。その間に次の「仕組み」を確認しておきましょう。

> **重要: `azd provision` は実行しないでください。** `azure.yaml` は既存プロジェクトを `${FOUNDRY_PROJECT_ENDPOINT}` で
> 参照しています。`azd provision` を実行すると、この環境変数が自己参照プレースホルダで上書きされ、次の `azd deploy` が
> **`no Host in request URL`** で失敗します。もし実行してしまった場合は、`python scripts/azd_env_setup.py` を再実行して
> エンドポイントを実値に戻してから `azd deploy` してください。

#### デプロイ中に: Hosted Agent の仕組み

| 概念 | 内容 |
|---|---|
| **バージョン** | `azd deploy` のたびにイミュータブルなバージョンが作られる。エンドポイントは 1 つのバージョンに 100% ルーティングされる |
| **エージェント ID** | デプロイ時に専用の Entra ID が自動作成され、モデル呼び出しなどに使われる。手動でマネージド ID を設定する必要はない |
| **セッションとサンドボックス** | 会話 (セッション) ごとに VM 分離されたサンドボックスが起動し、`$HOME` が永続化される。アイドル (既定 15 分) で停止し、次のリクエストで復元される |
| **注入される環境変数** | `FOUNDRY_PROJECT_ENDPOINT`、`AZURE_AI_MODEL_DEPLOYMENT_NAME` (azure.yaml の `env`)、`APPLICATIONINSIGHTS_CONNECTION_STRING` (プロジェクトに App Insights が接続されている場合) |
| **プロトコル** | `responses` = OpenAI Responses API 互換。会話履歴・ストリーミング・バックグラウンド実行を基盤が管理する。独自ペイロードが必要なら `invocations` |
| **エンドポイント** | `{project_endpoint}/agents/{name}/endpoint/protocols/openai/responses` |

デプロイが完了すると、出力に **Agent playground (portal)** と **Agent endpoint** のリンクが表示されます。

### 5-5. デプロイしたエージェントを呼び出す

**Foundry ポータル (Playground)**: 出力のリンクを開き、サンプル 1 を送信します。DocsAgent の調査からチケット起票まで、
Hosted Agent 上で実行されて結果が返ります。

**azd から**:

```powershell
azd ai agent invoke "TCK-1003 の状況を教えてください。"
azd ai agent invoke "未対応のチケットを一覧にしてください。"
```

`azd ai agent invoke` は既定で直前のセッションを再利用します。新しいセッションで始めるには `--new-session` を付けます。

**ログを追う** (別ターミナルで):

```powershell
azd ai agent monitor --follow
```

コンテナのログ (`logging.INFO` の出力やツール呼び出し) がストリーミングされます。

### 5-6. OpenAI SDK から呼び出す

Hosted Agent のエンドポイントは Responses API 互換なので、アプリケーションからは OpenAI SDK で呼び出せます。

```powershell
python src/client.py
```

```
Hosted Agent 'helpdesk-ops-assistant' に接続します (...)
You> TCK-1003 の状況を教えてください。
Agent> TCK-1003 は「経費精算システムで領収書のアップロードに失敗する (413 エラー)」で、現在 in_progress です。...
You> exit
```

`src/client.py` の中身を確認してください。`AIProjectClient.get_openai_client(agent_name=...)` が返す OpenAI クライアントで
`responses.create(input=...)` を呼んでいるだけです。`previous_response_id` を渡すと直前の応答に続く会話になります。

### 5-7. インメモリ状態とセッションの関係を確かめる

チケットストアはプロセスのメモリ上にあります。Hosted Agent では **セッションごとにサンドボックス (プロセス) が分かれる**ため、
あるセッションで起票したチケットは別のセッションからは見えません。

```powershell
azd ai agent invoke "サンプル 1 の内容を貼り付け" # -> TCK-1009 が起票される
azd ai agent invoke "TCK-1009 の状況を教えてください。"                 # 同じセッション -> 見つかる
azd ai agent invoke --new-session "TCK-1009 の状況を教えてください。"   # 新しいセッション -> 見つからない
```

実運用では、チケットのような共有状態は外部のデータストア (Cosmos DB、既存のチケット システムの API など) に置きます。
本ハンズオンで「ツールをネイティブ関数で実装した」部分を、外部 API 呼び出しや MCP サーバーに差し替えるのが次のステップです。

### トラブルシューティング

| 症状 | 対処 |
|---|---|
| `azd ai agent run` で `Connection refused` / ポート競合 | 8088 を使っている他のプロセス (前回の `main.py` など) を終了する |
| `azd deploy` が `no Host in request URL` | `FOUNDRY_PROJECT_ENDPOINT` がプレースホルダで上書きされている (多くは `azd provision` を実行したため)。`python scripts/azd_env_setup.py` を再実行し、`azd provision` は行わずに `azd deploy` する |
| `azd deploy` が `AuthorizationFailed` | Foundry プロジェクトの **Foundry Project Manager** ロールが必要。講師に連絡 |
| `azd deploy` 後にエージェントが `failed` | `azd ai agent monitor` でログを確認。`requirements.txt` と `main.py` が `src/` 直下にあるか確認 |
| Playground で応答が返らない / タイムアウト | 初回はコールド スタートで時間がかかる。`azd ai agent monitor --follow` で進行を確認 |
| `DefaultAzureCredential` のエラー (ローカル) | `az login` をやり直す。`azd auth logout` → `azd auth login` |
| 原因が分からない | `azd ai agent doctor` で azd プロジェクト・認証・ロール・エンドポイントを一括診断できる |
| azd が使えない | `python solutions/deploy_sdk.py` (azure-ai-projects SDK で同じデプロイを行う代替スクリプト) |

### チェックポイント 5

- [ ] `azd ai agent run` でローカルの Hosted Agent を呼び出せる
- [ ] `azd deploy` が完了し、Playground または `azd ai agent invoke` で応答が返る
- [ ] `python src/client.py` から呼び出せる

遅れた場合: `python scripts/catchup.py 5` (モジュール 4 完了時点の `agents.py` と `main.py` を配置)

---

## モジュール 6: まとめ

### 今日作ったもの

| 要素 | コード上の場所 |
|---|---|
| 構造化出力を返す分析エージェント | `IssueAnalyzerAgent` + `response_format=IssueAnalyzer` |
| ネイティブツールを使うエージェント | `TicketAgent` + `TicketStore` のメソッド |
| MCP ツールを使うエージェント | `DocsAgent` + `MCPStreamableHTTPTool` |
| グループ チャット | `GroupChatBuilder(participants, orchestrator_agent)` |
| ワークフローの合成 | `SequentialBuilder([docs, AgentExecutor(group.as_agent())])` |
| マネージド ホスティング | `ResponsesHostServer(workflow.as_agent())` + `azd deploy` |

### 発展課題

持ち帰って続けたい方は [appendix.md](appendix.md) を参照してください。

- チケットのステータス更新ツールを追加する
- 社内ガイドラインを RAG (Foundry IQ のファイル検索) で参照させる
- Application Insights でトレースを確認する
- Foundry Toolbox 経由で MCP サーバーに接続する
- Teams に公開する

### クリーンアップ

Hosted Agent はセッションがアクティブな間のみ課金されます。不要になったら次のコマンドで削除できます (Foundry ポータルの **ビルド > エージェント** からも削除できます)。

```powershell
azd ai agent delete            # azure.yaml のエージェントを削除 (アクティブなセッションがある場合は --force)
```

削除のタイミングは講師の案内に従ってください。

---

## コマンド早見表

| 目的 | コマンド |
|---|---|
| 仮想環境の有効化 | `.\.venv\Scripts\Activate.ps1` (macOS: `source .venv/bin/activate`) |
| 環境チェック | `python scripts/check_env.py` |
| Dev UI 起動 | `python src/devui.py` → `http://localhost:8090` |
| 遅れを取り戻す | `python scripts/catchup.py <1-5>` |
| azd 環境設定 | `python scripts/azd_env_setup.py` |
| ローカルで Hosted Agent 実行 | `azd ai agent run` (→ `http://localhost:8088`) |
| デプロイ | `azd deploy` (既存プロジェクトのため `azd provision` は不要・実行しない) |
| 呼び出し | `azd ai agent invoke "..."` / `--new-session` / `--local` |
| ログ | `azd ai agent monitor --follow` |
| デプロイ情報 | `azd ai agent endpoint show` |
| SDK から呼び出し | `python src/client.py` |
