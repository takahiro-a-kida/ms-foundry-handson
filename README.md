# Microsoft Agent Framework × Microsoft Foundry ハンズオン

**ヘルプデスク運用アシスタントをマルチエージェントで作り、Foundry Hosted Agent としてデプロイする**

[microsoft/hands-on-lab-agent-framework-with-microsoft-foundry](https://github.com/microsoft/hands-on-lab-agent-framework-with-microsoft-foundry) をベースに、
日本語・ローカル VS Code・事前構築済み Foundry プロジェクト向けに再構成したハンズオンです。

## ゴール

Contoso 株式会社 情報システム部のヘルプデスクを想定し、社員からの問い合わせに対して
**Microsoft Learn の調査 → 司会による経路の振り分け → 分析・起票 / 直接回答 / 既存チケットの参照** を行うアシスタントを作ります。
「DocsAgent → グループ チャット」のシーケンシャル ワークフロー全体を 1 つのエージェントとして、Foundry Hosted Agent に公開します。

![システム構成図](docs/assets/構成図.png)

| エージェント | 役割 | 使う要素 |
|---|---|---|
| DocsAgent | Microsoft Learn を検索し、問い合わせに要約と参考情報 (URL) を付ける | `MCPStreamableHTTPTool` (Learn MCP サーバー) |
| OrchestratorAgent | グループ チャットの司会。問い合わせの性質で経路を選び、対応が済んだら終了する | `GroupChatBuilder(orchestrator_agent=...)` |
| IssueAnalyzerAgent | 障害・依頼を分析し、複雑度と見積もり時間を JSON で返す | `response_format`、見積もりツール |
| TicketAgent | 類似チケットを確認して起票する / 既存チケットを案内する | インメモリ チケットストアのネイティブツール |
| ResponderAgent | 使い方・手順の質問にチケットを作らず回答する | 指示文のみ |

司会が選ぶ経路は 3 つです: **起票経路** (IssueAnalyzerAgent → TicketAgent)、**回答経路** (ResponderAgent)、**参照経路** (TicketAgent)。

## 前提

- Python 3.13、Git、VS Code、Azure CLI、Azure Developer CLI 1.27.1 以上と Foundry 拡張 (`azd ext install microsoft.foundry`)
- 事前構築済みの Foundry プロジェクトとモデル デプロイ (例: `gpt-5.4-mini`)。受講者にはプロジェクトの **Azure AI User** ロール、デプロイには **Foundry Project Manager** ロールが必要
- Docker は不要です。Hosted Agent は `src/` をそのままアップロードし、Foundry 側でビルドします (code deploy)
- 主なパッケージ: `agent-framework-foundry` / `agent-framework-orchestrations` / `agent-framework-foundry-hosting` / `agent-framework-devui` (バージョンは `src/requirements*.txt` で固定)

詳細な手順は [docs/00_prework.md](docs/00_prework.md) を参照してください。

## 進め方

1. **事前準備** ([docs/00_prework.md](docs/00_prework.md)): インストール → Azure サインイン → 仮想環境 → `src/.env` の作成 → `python scripts/check_env.py` が「すべて OK」になること
2. **本編** ([docs/workshop.md](docs/workshop.md)): `src/agents.py` の `TODO(M1)`〜`TODO(M4)` を順に埋め、Dev UI で動作確認。モジュール 5 で `src/main.py` を作成し、`azd deploy` で Foundry にデプロイ
3. 詰まったら [docs/troubleshooting.md](docs/troubleshooting.md)、遅れたら `python scripts/catchup.py <モジュール番号>` で完了時点のコードをコピー

よく使うコマンド (リポジトリのルートで実行):

```powershell
.\.venv\Scripts\Activate.ps1          # 仮想環境の有効化 (macOS: source .venv/bin/activate)
python scripts/check_env.py           # 環境チェック
python src/devui.py                   # Dev UI (http://localhost:8090)
azd ai agent run                      # Hosted Agent をローカルで実行 (http://localhost:8088)
azd deploy                            # Foundry にデプロイ (azd provision は実行しない)
azd ai agent invoke --new-conversation "TCK-1003 の状況を教えてください。"
azd ai agent monitor --follow         # Hosted Agent のログ
python src/client.py                  # OpenAI SDK から呼び出し
```

## 構成

| # | モジュール | 学ぶ要素 |
|---|---|---|
| 0 | イントロと環境チェック | リポジトリ構成、`check_env.py` |
| 1 | 最初のエージェントと構造化出力 | `Agent`, `FoundryChatClient`, `response_format` |
| 2 | ネイティブツール (見積もり・チケット管理) | `tools=[...]`, `Annotated` + `Field` |
| 3 | グループ チャット (3 経路のルーティング) | `GroupChatBuilder`, オーケストレーター (ルーティング + 終了判断) |
| 4 | MCP ツールとシーケンシャル ワークフロー | `MCPStreamableHTTPTool`, `SequentialBuilder`, カスタム `Executor`, `Workflow.as_agent()` |
| 5 | Foundry Hosted Agent としてデプロイ | `ResponsesHostServer`, `azd ai agent`, Responses プロトコル |
| 6 | まとめ・発展課題 | [docs/appendix.md](docs/appendix.md) |

## ドキュメント

| ファイル | 対象 | 内容 |
|---|---|---|
| [docs/00_prework.md](docs/00_prework.md) | 受講者 | **当日までに済ませる事前準備** (インストール・サインイン・環境チェック) |
| [docs/workshop.md](docs/workshop.md) | 受講者 | ハンズオン本編 (モジュール 0〜6) |
| [docs/appendix.md](docs/appendix.md) | 受講者 | 発展課題 (RAG・可観測性・Toolbox など) |
| [docs/troubleshooting.md](docs/troubleshooting.md) | 受講者 | 症状別のトラブルシューティング (環境準備・Dev UI・Hosted Agent・ログの読み方) |

## リポジトリ構成

```
workshop-lab/
├─ azure.yaml                 # azd プロジェクト定義 (既存 Foundry プロジェクトへ code deploy)
├─ docs/
│   ├─ 00_prework.md / workshop.md / appendix.md / troubleshooting.md
│   └─ assets/                # 構成図・Dev UI のスクリーンショット
├─ src/                       # ハンズオンで編集するコード (= Hosted Agent のデプロイ対象)
│   ├─ agents.py              # ★ 受講者が TODO(M1)〜(M4) を埋める (初期状態はスケルトン)
│   ├─ main.py                # ★ モジュール 5 で作成する Hosted Agent のエントリポイント (ポート 8088)。初期状態には無い
│   ├─ devui.py               # Dev UI 起動 (http://localhost:8090)
│   ├─ client.py              # デプロイ後に OpenAI SDK で呼び出すサンプル
│   ├─ .env.template          # src/.env の雛形 (エンドポイント・モデル デプロイ名・エージェント名)
│   ├─ models/issue_analyzer.py   # 構造化出力の Pydantic モデル
│   ├─ tools/ticket_tools.py      # インメモリ チケットストア (list_tickets / get_ticket / create_ticket)
│   ├─ tools/time_tools.py        # 複雑度 → 見積もり時間のツール
│   ├─ data/sample_tickets.py     # チケットのテストデータ 8 件 (TCK-1001〜TCK-1008)
│   ├─ prompts/*.md               # 5 エージェントの指示文 (日本語)
│   ├─ workflows/helpers.py       # DocsResearchExecutor (DocsAgent の調査結果をテキストだけ次工程へ渡すカスタム Executor)
│   ├─ PROMPT_ISSUE_SAMPLE.md     # Dev UI / Playground に貼るサンプル問い合わせ (経路別)
│   ├─ requirements.txt           # 実行時依存 (Hosted Agent のリモート ビルドで使用)
│   └─ requirements-dev.txt       # ローカル開発用 (上記 + Dev UI・OpenAI SDK)。事前準備でインストールする
├─ solutions/
│   ├─ m0_agents.py 〜 m4_agents.py   # 各モジュール完了時点の agents.py (m0 = 初期スケルトン)
│   ├─ m5_main.py                     # モジュール 5 で作成する main.py
│   └─ deploy_sdk.py                  # azd を使わずに azure-ai-projects SDK でデプロイする代替スクリプト
└─ scripts/
    ├─ check_env.py           # 事前準備の確認 (Python・パッケージ・az/azd・.env・モデル疎通)
    ├─ azd_env_setup.py       # src/.env から azd 環境 (.azure/<env>/.env) を設定 (モジュール 5)
    ├─ catchup.py             # 遅れたときに solutions をコピー (0 で初期状態に戻す)
    └─ grant_monitoring_role.py # エージェント ID に App Insights のロールを付与 (5-4 の手順をまとめたもの)
```

## 参考リンク

- [Microsoft Agent Framework](https://learn.microsoft.com/agent-framework/)
- [Foundry Hosted Agents (Agent Framework)](https://learn.microsoft.com/agent-framework/hosting/foundry-hosted-agent)
- [Hosted agents in Foundry Agent Service](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents)
- [Quickstart: Deploy your first hosted agent](https://learn.microsoft.com/azure/foundry/agents/quickstarts/quickstart-hosted-agent)
- [azure.yaml reference for hosted agents](https://learn.microsoft.com/azure/foundry/agents/concepts/azure-yaml-reference)
- [元ワークショップ (英語)](https://github.com/microsoft/hands-on-lab-agent-framework-with-microsoft-foundry)
