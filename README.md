# Microsoft Agent Framework × Microsoft Foundry ハンズオン

**ヘルプデスク運用アシスタントをマルチエージェントで作り、Foundry Hosted Agent としてデプロイする**

[microsoft/hands-on-lab-agent-framework-with-microsoft-foundry](https://github.com/microsoft/hands-on-lab-agent-framework-with-microsoft-foundry) をベースに、
日本語・ローカル VS Code・事前構築済み Foundry プロジェクト向けに再構成したハンズオンです。

## ゴール

社員からの問い合わせを受け取り、次の 3 つのエージェントが協調してチケットを起票するアシスタントを作ります。

![システム構成図](docs/assets/構成図.png)

## 構成

| # | モジュール |
|---|---|
| 1 | 最初のエージェント + 構造化出力 |
| 2 | ネイティブツール (見積もり・チケット管理) |
| 3 | グループ チャット |
| 4 | MCP ツール + シーケンシャル ワークフロー |
| 5 | Foundry Hosted Agent としてデプロイ |
| 6 | まとめ・発展課題 |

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
├─ docs/                      # ドキュメント
├─ src/                       # ハンズオンで編集するコード (= Hosted Agent のデプロイ対象)
│   ├─ agents.py              # ★ 受講者が TODO(M1)〜(M4) を埋める
│   ├─ devui.py               # Dev UI 起動 (http://localhost:8090)
│   ├─ main.py                # ★ モジュール 5 で作成する Hosted Agent のエントリポイント (ポート 8088)
│   ├─ client.py              # デプロイ後に OpenAI SDK で呼び出すサンプル
│   ├─ models/issue_analyzer.py   # 構造化出力の Pydantic モデル
│   ├─ tools/ticket_tools.py      # インメモリ チケットストア (ネイティブツール)
│   ├─ tools/time_tools.py        # 見積もりツール
│   ├─ data/sample_tickets.py     # チケットのテストデータ (日本語)
│   ├─ prompts/*.md               # 各エージェントの指示文 (日本語)
│   ├─ workflows/helpers.py       # ワークフロー用ヘルパー (DocsResearchExecutor)
│   ├─ PROMPT_ISSUE_SAMPLE.md     # Dev UI / Playground に貼るサンプル問い合わせ
│   ├─ requirements.txt           # 実行時依存 (Hosted Agent のリモート ビルドで使用)
│   └─ requirements-dev.txt       # ローカル開発用 (Dev UI など)
├─ solutions/                 # 各モジュール完了時点のコード + azd を使わないデプロイ スクリプト
└─ scripts/
    ├─ check_env.py           # 事前準備の確認
    ├─ azd_env_setup.py       # src/.env から azd 環境を設定 (モジュール 5)
    ├─ grant_monitoring_role.py # エージェント ID に App Insights のロールを付与 (モジュール 5、デプロイ後)
    └─ catchup.py             # 遅れたときに solutions をコピー (0 で初期状態に戻す)
```

## 参考リンク

- [Microsoft Agent Framework](https://learn.microsoft.com/agent-framework/)
- [Foundry Hosted Agents (Agent Framework)](https://learn.microsoft.com/agent-framework/hosting/foundry-hosted-agent)
- [Hosted agents in Foundry Agent Service](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents)
- [Quickstart: Deploy your first hosted agent](https://learn.microsoft.com/azure/foundry/agents/quickstarts/quickstart-hosted-agent)
- [azure.yaml reference for hosted agents](https://learn.microsoft.com/azure/foundry/agents/concepts/azure-yaml-reference)
- [元ワークショップ (英語)](https://github.com/microsoft/hands-on-lab-agent-framework-with-microsoft-foundry)
