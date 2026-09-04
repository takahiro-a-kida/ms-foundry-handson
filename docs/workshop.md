# Microsoft Agent Framework × Microsoft Foundry ハンズオン

**ヘルプデスク運用アシスタントをマルチエージェントで作り、Foundry Hosted Agent としてデプロイする**

- 対象: Python の基本文法が分かる開発者・アーキテクト
- 前提: [事前準備](00_prework.md) が完了し、`python scripts/check_env.py` が「すべて OK」になっていること

## このハンズオンで作るもの

Contoso 株式会社 情報システム部のヘルプデスクを想定します。社員からの問い合わせを受け取ると、
5 つのエージェントが協調して **Microsoft Learn の調査 → 司会による経路の振り分け → 分析・起票 / 直接回答 / 既存チケットの参照** を行い、
その結果を返すアシスタントです。最後に、このワークフロー全体を 1 つのエージェントとして Foundry Hosted Agent に公開します。

![システム構成図](./assets/構成図.png)

| エージェント | 役割 | 作るモジュール |
|---|---|---|
| IssueAnalyzerAgent | 障害・依頼を分析し、複雑度と見積もり時間を JSON (構造化出力) で返す | 1〜2 |
| TicketAgent | 類似チケットを確認して起票する / 既存チケットを案内する | 2 |
| ResponderAgent | 使い方・手順の質問にチケットを作らず回答する | 3 |
| OrchestratorAgent | グループ チャットの司会。問い合わせの性質で経路 (起票 / 回答 / 参照) を選び、対応が済んだら終了する | 3 |
| DocsAgent | Microsoft Learn を MCP で検索し、問い合わせに要約と参考情報 (URL) を付けてグループ チャットへ渡す | 4 |

## 学ぶこと

| モジュール | 学ぶこと | Agent Framework の要素 |
|---|---|---|
| 1 | エージェントの基本と構造化出力 | `Agent`, `FoundryChatClient`, `response_format` |
| 2 | ネイティブツール (関数呼び出し) | `tools=[...]`, `Annotated` + `Field` |
| 3 | 複数エージェントの協調とルーティング (グループ チャット) | `GroupChatBuilder`, オーケストレーター (ルーティング + 終了判断) |
| 4 | MCP ツールとワークフローの合成 | `MCPStreamableHTTPTool`, `SequentialBuilder`, カスタム `Executor`, `Workflow.as_agent()` |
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
- うまく動かないときは [troubleshooting.md](troubleshooting.md) を見てください (環境準備・Dev UI・Hosted Agent の症状別)。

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
| `src/main.py` | **モジュール 5 で作成**。Hosted Agent のエントリポイント (初期状態には無い) |
| `src/client.py` | デプロイ後に OpenAI SDK で Hosted Agent を呼び出すサンプル (モジュール 5) |
| `src/PROMPT_ISSUE_SAMPLE.md` | Dev UI / Playground に貼るサンプル問い合わせ (経路別) |
| `src/prompts/*.md` | 各エージェントの指示文 (日本語)。中身を読んでおくと動作が理解しやすい |
| `src/tools/ticket_tools.py` | インメモリ チケットストア。`list_tickets` / `get_ticket` / `create_ticket` |
| `src/tools/time_tools.py` | 複雑度 → 見積もり時間の計算ツール |
| `src/models/issue_analyzer.py` | 構造化出力用の Pydantic モデル |
| `src/workflows/helpers.py` | ワークフロー用ヘルパー。モジュール 4 で使うカスタム Executor (`DocsResearchExecutor`) |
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

![Dev UI のスクリーンショット (IssueAnalyzerAgent)](assets/devui_issue_analyzer.png)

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

![Dev UI のスクリーンショット2 (IssueAnalyzerAgent)](assets/devui_issue_analyzer_2.png)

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

Dev UI を再起動 (ターミナルで `Ctrl+C` → もう一度 `python src/devui.py`) し、`IssueAnalyzerAgent` を選んでサンプル 1 を送信します。
右側パネルで次の 3 点を確認してください。

1. ツール呼び出し `calculate_time_based_on_complexity` が表示され、引数 `complexity` がモデルの判定した複雑度と一致している
2. ツールの戻り値が `見積もり: 6 時間 (複雑度 MEDIUM)` のような文字列になっている
3. 応答 JSON の `time_estimate_hours` がその戻り値の時間と一致している

![Dev UI のスクリーンショット3 (IssueAnalyzerAgent)](assets/devui_issue_analyzer_3.png)

ツールが返す時間は `src/tools/time_tools.py` の対応表で決まります。応答がこの表と一致していれば、値を推測ではなくツールから取っています。

| complexity | ツールの戻り値 | time_estimate_hours |
|---|---|---|
| NA | `見積もり: 0 時間 (機能要望・依頼のため見積もり対象外)` | `"0"` |
| LOW | `見積もり: 2 時間 (複雑度 LOW)` | `"2"` |
| MEDIUM | `見積もり: 6 時間 (複雑度 MEDIUM)` | `"6"` |
| HIGH | `見積もり: 16 時間 (複雑度 HIGH)` | `"16"` |

続けてサンプル 2 (機能要望) も送信してみてください。`complexity` は `"NA"` になり、ツールが `NA` で呼ばれれば `time_estimate_hours` は `"0"` になります。
モデルが見積もり不要と判断してツールを呼ばず、`null` を返すこともあります。

> ツールが呼ばれていないのに `time_estimate_hours` に数値が入っている場合は、モデルが推測しています。
> Dev UI を再起動して `tools=` の変更が反映されているか、`src/prompts/issue_analyzer.md` の「必ずそのツールを呼び出して」の指示が残っているかを確認してください。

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

![Dev UI のスクリーンショット (TicketAgent)](assets/devui_ticket_agent.png)

| 入力 | 期待する動き |
|---|---|
| `未対応 (open) のチケットを一覧にして、複雑度が高い順に教えてください。` | `list_tickets(status="open")` が呼ばれ 4 件が返る |

![Dev UI のスクリーンショット (TicketAgent 一覧)](assets/devui_ticket_agent_list.png)

| 入力 | 期待する動き |
|---|---|
| サンプル 1 を貼り付けて `このチケットを起票してください。` | `list_tickets(keyword=...)` で類似確認 → `create_ticket` → `TCK-1009` が作成される |

![Dev UI のスクリーンショット (TicketAgent 起票)](assets/devui_ticket_agent_create.png)

| 入力 | 期待する動き |
|---|---|
| サンプル 3 (504 タイムアウト) | 既存の `TCK-1006` と重複と判断し、起票せずに ID を案内する |

![Dev UI のスクリーンショット (TicketAgent 重複確認)](assets/devui_ticket_agent_duplicate.png)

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
- **参照経路**: 既存チケットの状況確認・一覧 (サンプル 5) → TicketAgent (分析はせずに参照)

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

![Dev UI のスクリーンショット (TicketCreationGroup サンプル1-1)](assets/ticket_creation_group_sample1-1.png)
![Dev UI のスクリーンショット (TicketCreationGroup サンプル1-3)](assets/ticket_creation_group_sample1-3.png)
![Dev UI のスクリーンショット (TicketCreationGroup サンプル1-5)](assets/ticket_creation_group_sample1-5.png)


> IssueAnalyzerAgent の分析 (手順 2) は内部でのみ使われ、回答には表示されません。`intermediate_output_from` で
> 表に出す担当を TicketAgent / ResponderAgent に絞っているため、IssueAnalyzer の生の JSON は混ざりません。

**サンプル 4 (使い方の質問) — 回答経路** の期待する流れ:

1. OrchestratorAgent が `next_speaker: "ResponderAgent"` を返す (直接回答できる質問と判断)
2. ResponderAgent が手順を回答する (チケットは作らない)
3. OrchestratorAgent が `terminate: true` と `final_message` (直接回答した旨) を返して会話が終了する

![Dev UI のスクリーンショット (TicketCreationGroup サンプル4-1)](assets/ticket_creation_group_sample4-1.png)
![Dev UI のスクリーンショット (TicketCreationGroup サンプル4-2)](assets/ticket_creation_group_sample4-3.png)

### 解説

- `GroupChatBuilder` は「参加者」と「司会 (オーケストレーター)」からワークフローを作ります。
  司会は毎ターン、会話履歴を見て `next_speaker` / `terminate` を決めます。**このルーティングこそがグループ チャットの中心**です。
- 司会の判断はプロンプト (`prompts/orchestrator.md`) で制御しています。問い合わせの性質で起票経路 (IssueAnalyzerAgent → TicketAgent)、
  回答経路 (ResponderAgent)、参照経路 (TicketAgent) に振り分け、**終端の担当 (TicketAgent / ResponderAgent) が応答したら `terminate: true` と `final_message` で会話を終える**、
  **直前に発言した参加者を続けて指名しない**、という 2 つがルールになっています。最終的な出力は司会の `final_message` (結果の要約) です。
- 司会には `response_format` を指定していませんが、応答は常に JSON になります。`GroupChatBuilder` が司会を呼び出すとき、内部で
  `terminate` / `reason` / `next_speaker` / `final_message` の 4 キーを持つ Pydantic モデルを `response_format` に付け、
  「次に何をするか JSON で答えよ」という指示と参加者一覧も毎ターン自動で会話に追加するためです。
  ユーザー側で `response_format` を指定する必要はなく、プロンプト (`prompts/orchestrator.md`) は形式ではなく
  「どの経路を選ぶか」「いつ終了するか」「final_message に何を書くか」という値の決め方に集中させています。
- 司会が受け取る会話には **発言者の名前が付いていません**。参加者の応答は `author_name` 付きの assistant メッセージとして司会に渡りますが、
  FoundryChatClient (Responses API) はメッセージの `author_name` を送信しないため、モデルには名前の無い assistant メッセージとして届きます。
  司会自身の過去の判断 (JSON) も同じ会話に並ぶので、司会は「誰の発言か」を内容から推測するしかありません。
  そのため `prompts/orchestrator.md` には、キーの構成 (`terminate` を含む JSON は自分の判断、`title` / `complexity` を含む JSON は IssueAnalyzerAgent、
  `TCK-` を含む報告は TicketAgent) で発言者を見分ける基準を書いています。小さいモデルでは、この基準が無いと
  IssueAnalyzerAgent の直後に `terminate: true` で終了してしまうことがあります。
  参加者側も同じで、TicketAgent には IssueAnalyzerAgent の分析 JSON が名前なしの assistant として届きます。これを自分の発言と誤認して
  「検索せずに返答してしまった」と謝るだけで終わったり、ツールを呼ばずに架空のチケット ID を報告したりすることがあるため、
  `prompts/ticket_agent.md` にも「分析 JSON は自分の発言ではない。必ず list_tickets から始め、ツールの結果に無いチケット ID を書かない」と書いています。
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
- [ ] 参照経路 (サンプル 5): TicketAgent が既存チケット TCK-1003 の状況を案内して終了する
- [ ] Traces タブで、司会の判断 (`next_speaker` / `terminate`) と参加者の実行順を追える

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

![Dev UI のスクリーンショット (DocsAgent の回答例)](assets/docs_agent_example.png)

### 4-2. シーケンシャル ワークフローを組み立てる

`build_helpdesk_workflow()` の `return None` を次に置き換えます。

```python
    group_agent = group_workflow.as_agent(name="TicketCreationGroup")
    return SequentialBuilder(
        participants=[
            DocsResearchExecutor(agents["docs"]),
            group_agent,
        ],
    ).build()
```

Dev UI を再起動すると、シーケンシャル ワークフローをエージェント化した **`HelpdeskOpsAssistant`** が表示されます。そちらを選んで **サンプル 1** を送信します。

期待する流れ:

1. DocsAgent が Learn を検索し、問い合わせの要約 + 参考情報 (URL) を返す
2. その内容が 1 つの user メッセージにまとめられ、グループ チャットへ渡る
3. モジュール 3 と同じルーティングが働き、起票経路なら分析・起票され (description に「参考情報」が含まれる)、
   回答経路なら ResponderAgent が Learn の調査結果を使って回答し、参照経路 (サンプル 5) なら TicketAgent が既存チケットを案内する

### 解説

- `MCPStreamableHTTPTool(name, url)` で、リモート MCP サーバーのツール群をまとめてエージェントに渡せます。
  認証が必要なサーバーには `http_client=AsyncClient(headers={...})` でヘッダーを付けます。
- ワークフローを `.as_agent()` で **1 つのエージェントとして扱える**ため、ワークフローを別のワークフローの参加者にできます (合成)。
  モジュール 3 で Dev UI に登録したときと同じ仕組みで、モジュール 5 ではワークフロー全体を 1 つの Hosted Agent として公開するために使います。
- `DocsResearchExecutor` (`src/workflows/helpers.py`) は、SequentialBuilder に Agent の代わりに渡せる**カスタム Executor** です。
  `@handler` を付けたメソッドが前の工程から `list[Message]` を受け取り、`ctx.send_message()` で次の工程へ `list[Message]` を渡します。
  ここでは DocsAgent を実行し、MCP ツール呼び出しの痕跡 (function call / result) を落として、元の問い合わせと調査結果の本文だけを
  1 つの user メッセージにまとめています。
- Agent をそのまま `participants` に渡すこともできます (内部で `AgentExecutor` に包まれます) が、その場合は検索結果 (1 回で約 40 KB) が
  会話履歴としてワークフローの状態に残ります。モジュール 5 の Hosted Agent ではこの状態がチェックポイントとして保存され、
  1 項目 1 MiB の上限を超えると保存に失敗するため、状態を持たないカスタム Executor にしています。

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
| **注入される環境変数** | `FOUNDRY_PROJECT_ENDPOINT`、`AZURE_AI_MODEL_DEPLOYMENT_NAME` (azure.yaml の `env`)、`APPLICATIONINSIGHTS_CONNECTION_STRING` と `APPLICATIONINSIGHTS_AUTH_MODE=entra` (プロジェクトに App Insights が接続されている場合。テレメトリはエージェント ID で送られる) |
| **チェックポイント** | ワークフローの状態 (各 Executor の会話履歴・セッション・送信中のメッセージ) は、スーパーステップごとに Foundry のステート ストアへ保存される (1 項目 1 MiB 上限)。同じ会話の 2 ターン目以降は、最新のチェックポイントを復元してから新しい入力を渡す |
| **プロトコル** | `responses` = OpenAI Responses API 互換。会話履歴・ストリーミング・バックグラウンド実行を基盤が管理する。独自ペイロードが必要なら `invocations` |
| **エンドポイント** | `{project_endpoint}/agents/{name}/endpoint/protocols/openai/responses` |

デプロイが完了すると、出力に **Agent playground (portal)** と **Agent endpoint** のリンクが表示されます。

#### デプロイ後に: App Insights へのテレメトリ送信を許可する

プロジェクトに Application Insights が接続されていると、Hosted Agent は**エージェント ID** を使ってトレース・ログ・ライブ メトリックを
App Insights に送ります (基盤が `APPLICATIONINSIGHTS_CONNECTION_STRING` と `APPLICATIONINSIGHTS_AUTH_MODE=entra` を注入します)。
エージェント ID はデプロイ時に作られるため、初回の `azd deploy` の後に App Insights の **Monitoring Metrics Publisher** ロールを付与します。
付与しないと、ログに `Forbidden` が 1 秒おきに出続けます (エージェントの応答には影響しません)。

3 つの値を集めてロールを割り当てます (PowerShell):

```powershell
# 1. エージェント ID のプリンシパル ID (azd deploy が azd 環境に書き込んでいる)
$principalId = azd env get-value AGENT_HELPDESK_AGENT_INSTANCE_IDENTITY_PRINCIPAL_ID

# 2. プロジェクトに接続されている App Insights のリソース ID (プロジェクトの接続一覧から category=AppInsights を探す)
$projectId = azd env get-value AZURE_AI_PROJECT_ID
$appInsightsId = az rest --method get --url "https://management.azure.com$projectId/connections?api-version=2025-06-01" `
  --query "value[?properties.category=='AppInsights'].properties.target | [0]" -o tsv

# 3. エージェント ID に App Insights のロールを付与する
az role assignment create --assignee-object-id $principalId --assignee-principal-type ServicePrincipal `
  --role "Monitoring Metrics Publisher" --scope $appInsightsId
```

付与できたことを確認します。

```powershell
az role assignment list --assignee $principalId --scope $appInsightsId -o table
```

| 手順 | 何をしているか |
|---|---|
| 1 | `azd deploy` は、作成したエージェント ID のプリンシパル ID を azd 環境 (`.azure/<env>/.env`) に保存している。`azd env get-values` で全体を確認できる |
| 2 | Foundry プロジェクトの「接続」一覧を ARM API で取得し、App Insights 接続の `target` (リソース ID) を取り出す。ポータルで App Insights の概要ページを開き、リソース ID をコピーしても良い |
| 3 | エージェント ID はサービス プリンシパルの一種 (`ServiceIdentity`)。App Insights のリソース スコープで、テレメトリ送信に必要な最小ロールを付与する |

反映まで数分かかります。`azd ai agent monitor --follow` で `Forbidden` が止まることを確認してください。
同じ手順をまとめたスクリプトが `scripts/grant_monitoring_role.py` にあります (ハンズオン後に別環境へ再デプロイするときなどに使えます)。

### 5-5. デプロイしたエージェントを呼び出す

**Foundry ポータル (Playground)**: 出力のリンクを開き、サンプル 1 を送信します。DocsAgent の調査からチケット起票まで、
Hosted Agent 上で実行されて結果が返ります。

**azd から**:

```powershell
azd ai agent invoke "TCK-1003 の状況を教えてください。"
azd ai agent invoke "未対応のチケットを一覧にしてください。"
```

どちらも参照経路で、TicketAgent が `get_ticket` / `list_tickets` の結果を案内します。

`azd ai agent invoke` は既定で直前のセッションと会話を再利用します。新しいセッション (別のサンドボックス) で始めるには `--new-session`、
会話履歴だけを新しくするには `--new-conversation` を付けます。再デプロイ後に `404 Conversation not found` が出た場合も `--new-conversation` で解消します。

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
| ワークフローの合成 | `SequentialBuilder([DocsResearchExecutor(docs), group.as_agent()])` |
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
| App Insights ロール付与 (デプロイ後) | 5-4 の手順: `azd env get-value` → `az rest` → `az role assignment create` (まとめて行うなら `python scripts/grant_monitoring_role.py`) |
| ローカルで Hosted Agent 実行 | `azd ai agent run` (→ `http://localhost:8088`) |
| デプロイ | `azd deploy` (既存プロジェクトのため `azd provision` は不要・実行しない) |
| 呼び出し | `azd ai agent invoke "..."` / `--new-session` / `--local` |
| ログ | `azd ai agent monitor --follow` |
| デプロイ情報 | `azd ai agent endpoint show` |
| SDK から呼び出し | `python src/client.py` |
