# トラブルシューティング

ハンズオン中に起きやすい症状と対処を、段階ごとにまとめています。
コマンドはすべてリポジトリのルートで、仮想環境を有効化した状態 (`.\.venv\Scripts\Activate.ps1`) で実行します。

- [1. 環境準備 (事前準備〜モジュール 0)](#1-環境準備-事前準備モジュール-0)
- [2. Dev UI での動作確認 (モジュール 1〜4)](#2-dev-ui-での動作確認-モジュール-14)
- [3. Hosted Agent (モジュール 5)](#3-hosted-agent-モジュール-5)
- [4. Hosted Agent のログの読み方](#4-hosted-agent-のログの読み方)

---

## 1. 環境準備 (事前準備〜モジュール 0)

| 症状 | 対処 |
|---|---|
| `python` が 3.14 など別バージョンを指す | `py -3.13 -m venv .venv` で仮想環境を作り直す |
| `pip install` で `aiohttp` / `cryptography` などのビルドに失敗する (Windows ARM64) | 事前ビルド済み wheel が無い環境です。x64 の PC を使うか、講師に相談してください |
| `az login` でブラウザが開かない | `az login --use-device-code --tenant <テナント>` |
| `azd ext install` がプロキシで失敗する | `HTTPS_PROXY` 環境変数を設定してから再実行 |
| `check_env.py` の `[4]` で拡張が見つからない | `azd ext install microsoft.foundry` を実行後、`azd ext list` で確認 |
| `check_env.py` の `[6]` で `AuthorizationFailed` / 403 | Foundry プロジェクトの **Azure AI User** ロールが未付与の可能性。講師に連絡 |
| `check_env.py` の `[6]` で `DeploymentNotFound` | `src/.env` の `AZURE_AI_MODEL_DEPLOYMENT_NAME` がポータルのデプロイ名と一致しているか確認 |
| `DefaultAzureCredential` のエラー | `az login` をやり直す。azd も使う場合は `azd auth logout` → `azd auth login` |
| ターミナルの日本語 (JSON など) が文字化けする | PowerShell で `$env:PYTHONUTF8 = "1"` を設定してから実行 (事前準備の「6. Windows での文字化け対策」) |

---

## 2. Dev UI での動作確認 (モジュール 1〜4)

### 起動と反映

| 症状 | 対処 |
|---|---|
| `agents.py` を編集したのに Dev UI の動きが変わらない | Dev UI はコードを読み込み直しません。ターミナルで `Ctrl+C` → `python src/devui.py` で再起動する |
| Dev UI にエンティティが増えない (例: `TicketAgent` が出ない) | `agents["ticket"]` などへの代入が `build_agents()` の中にあるか、再起動したかを確認。起動時のターミナルに `Dev UI に登録するエンティティ: [...]` が出ます |
| ブラウザが開かない | `http://localhost:8090` を手動で開く。8090 が使用中なら前回の `devui.py` を終了する |
| 起票したチケットが消えた | チケットストアはプロセスのメモリ上にあります。Dev UI を再起動するとテストデータ 8 件に戻ります (仕様) |

### エージェントの振る舞い

| 症状 | 対処 |
|---|---|
| ツールが呼ばれていないのに `time_estimate_hours` に数値が入る (モジュール 2) | モデルが推測しています。`tools=[time_tools.calculate_time_based_on_complexity]` が反映されているか (再起動したか)、`src/prompts/issue_analyzer.md` の「必ずそのツールを呼び出して」の指示が残っているか確認 |
| 重複のはずのサンプル 3 が新規起票されてしまう (モジュール 2) | 右側パネルで `list_tickets` の検索結果 (`matched_keywords`) を確認し、`src/prompts/ticket_agent.md` の「同じ事象かどうかの判断」の基準を調整する |
| DocsAgent が「Microsoft Learn に該当する情報は見つかりませんでした」と答える (モジュール 4) | 検索結果が無い場合の正常な応答のこともあります。右側パネルで `microsoft_docs_search` が呼ばれているか確認。呼ばれていなければ MCP 接続の失敗。`learn.microsoft.com` への HTTPS 通信がプロキシで止まっていないか確認 |

### グループ チャット (モジュール 3〜4)

| 症状 | 対処 |
|---|---|
| 応答の末尾が `The group chat has reached the maximum number of rounds.` になる | 司会か参加者が期待どおりに動かず、`max_rounds=6` に達しました。Traces タブで司会の `next_speaker` / `terminate` と各参加者の応答を追います。TicketAgent が `list_tickets` を呼ばずに「検索せずに返答してしまいました」のような謝罪だけを返している場合は、`src/prompts/ticket_agent.md` の「会話の読み方」が残っているか確認 |
| `The conversation has been terminated by the agent.` だけが返る | 司会が `final_message` を書かずに終了しました。`src/prompts/orchestrator.md` の「terminate が true の場合は final_message に結果をまとめる」が残っているか確認 |
| 司会が参加者を誰も呼ばずに終了する (例: 「TCK-1003 の状況は?」に「確認できませんでした」) | 司会が問い合わせ文を参加者の発言と誤認しています。`src/prompts/orchestrator.md` の「発言者の見分け方」(role が user のメッセージは問い合わせ) と「参照経路 → TicketAgent」が残っているか確認 |
| TicketAgent がツールを呼ばずに架空のチケット ID (例: `TCK-10482`) を報告する | 同上。`src/prompts/ticket_agent.md` の「ツールの結果に無いチケット ID を書かない」を確認。テストデータの ID は `TCK-1001`〜`TCK-1008`、新規起票は `TCK-1009` から採番されます |
| IssueAnalyzerAgent の生の JSON が回答に混ざる | `GroupChatBuilder(intermediate_output_from=[agents["ticket"], agents["responder"]])` になっているか確認 |

### ターミナルに出るが無害なログ

| ログ | 意味 |
|---|---|
| `Dead-end executors detected (no outgoing edges): ['TicketCreationGroup']` | シーケンシャル ワークフローの最後の Executor に出る警告。正常 |
| `GET https://learn.microsoft.com/api/mcp "HTTP/1.1 405 Method Not Allowed"` / `GET stream disconnected, reconnecting` | MCP クライアントがサーバーからの通知用ストリームを試しているだけ。ツール呼び出し (POST) には影響しない |
| `Content type 'usage' is not supported yet. This is usually safe to ignore.` | トークン使用量の項目を Dev UI が扱わないだけ |
| `Class ... is an experimental class, and may change at any time.` | Hosted 用ライブラリの警告。無視してよい |

---

## 3. Hosted Agent (モジュール 5)

### ローカル実行 (`azd ai agent run`)

| 症状 | 対処 |
|---|---|
| `Connection refused` / ポート競合 | 8088 を使っている他のプロセス (前回の `main.py` など) を終了する |
| `ワークフローが未完成です` で終了する | `main.py` は `build_all()` の `helpdesk_workflow` を使います。モジュール 4 まで完了しているか、`python scripts/catchup.py 4` で確認 |
| Inspector が開かない | 別のターミナルから `azd ai agent invoke --local "TCK-1003 の状況を教えてください。"` で直接呼び出せます |

### デプロイ (`azd deploy`)

| 症状 | 対処 |
|---|---|
| `no Host in request URL` | `FOUNDRY_PROJECT_ENDPOINT` がプレースホルダで上書きされています (多くは `azd provision` を実行したため)。`python scripts/azd_env_setup.py` を再実行し、`azd provision` は行わずに `azd deploy` する |
| `AuthorizationFailed` | Foundry プロジェクトの **Foundry Project Manager** ロールが必要。講師に連絡 |
| デプロイ後にエージェントが `failed` | `azd ai agent monitor` でログを確認。`requirements.txt` と `main.py` が `src/` 直下にあるか確認 |
| azd が使えない | `python solutions/deploy_sdk.py` (azure-ai-projects SDK で同じデプロイを行う代替スクリプト) |
| 原因が分からない | `azd ai agent doctor` で azd プロジェクト・認証・ロール・エンドポイントを一括診断できる |

> **`azd provision` は実行しないでください。** `azure.yaml` は既存プロジェクトを `${FOUNDRY_PROJECT_ENDPOINT}` で参照しています。
> `azd provision` を実行すると、この環境変数が自己参照プレースホルダで上書きされ、次の `azd deploy` が `no Host in request URL` で失敗します。

### 呼び出し (Playground / `azd ai agent invoke` / `client.py`)

| 症状 | 対処 |
|---|---|
| Playground で応答が返らない / タイムアウト | 初回はコールド スタート (コンテナ起動) に時間がかかります。`azd ai agent monitor --follow` で進行を確認 |
| `azd ai agent invoke` が `404` / `Conversation '...' not found` | azd が保存した会話 ID がサーバーに無い状態です (再デプロイ後などに起きる)。`--new-conversation` を付けて新しい会話で送る。`--new-session` だけでは会話 ID が引き継がれます |
| `client.py` (OpenAI SDK) で `400 invalid_payload` / `Expected string, got Null` (`previous_response_id`) | `previous_response_id=None` を渡すと JSON の `null` として送られ、エンドポイントが拒否します。1 ターン目は引数自体を渡さない (`src/client.py` はそのようにしています) |
| 起票した `TCK-1009` が「見つからない」と言われる | チケットストアはセッション (サンドボックス) ごとのメモリ上にあります。`--new-session` や別の会話からは見えません (5-7 の仕様)。同じセッションで続けるか、起票からやり直す |
| 応答の末尾が `The group chat has reached the maximum number of rounds.` になる | Dev UI の場合と同じです (上の「グループ チャット」を参照)。Hosted ではログに `Function name: list_tickets` / `create_ticket` が出ているかで、TicketAgent がツールを呼んだか分かります |

### ログに出るエラー

| ログ | 対処 |
|---|---|
| `Forbidden` / `The Agent/SDK does not have permissions to send telemetry to this resource` が 1 秒おきに出る | エージェント ID に App Insights の **Monitoring Metrics Publisher** ロールが無い状態です。ハンズオン 5-4 の「デプロイ後に」の手順 (`azd env get-value` → `az rest` → `az role assignment create`) で付与する。反映まで数分。エージェントの応答には影響しません |
| `Failed to create checkpoint at iteration N: Field 'value' must be at most 1048576 bytes` | ワークフローの状態が 1 MiB を超え、そのスーパーステップのチェックポイントを保存できていません。4-2 のとおり DocsAgent を `DocsResearchExecutor` で包んでいるか確認 (Agent のまま渡すと Learn の検索結果が状態に残ります)。放置すると同じ会話の 2 ターン目以降で古い状態が復元されます |
| `Cannot find an existing workflow checkpoint for previous_response_id=...` | 別のセッションやデプロイ前の応答 ID を `previous_response_id` に渡しています。新しい会話として送り直す |

---

## 4. Hosted Agent のログの読み方

### ログの取り方

```powershell
azd ai agent monitor --follow                    # 直前に invoke したセッションをリアルタイムに追う
azd ai agent sessions list                       # セッション一覧 (agent_session_id と agent_version)
azd ai agent monitor --session-id <id> --tail 300   # 特定セッションの末尾 300 行 (上限 300)
```

Playground や `client.py` から呼んだ場合はセッション ID が手元に残らないので、`sessions list` で `created_at` が新しいものを選びます。
App Insights のロールを付与していない間は、ログの半分以上が `Forbidden` の繰り返しになるので、`--tail 300` で 1 ターン分が収まらないことがあります。

### 正常なときに出る行

| 行 | 意味 |
|---|---|
| `Inbound POST /responses started` … `completed with status 200 in NNNNN ms` | 1 回の呼び出しの開始と終了。サンプル 1 は 50〜90 秒かかります |
| `Creating response caresp_...: ... conversation_id=conv_... previous_response_id=None` | 会話 ID と直前の応答 ID。2 ターン目以降はどちらかが入ります |
| `Successfully restored workflow from checkpoint: <id>` | 2 ターン目以降で、前回の状態を復元した |
| `Starting superstep N` / `Completed superstep N` | 外側 (DocsAgent → グループ) と内側 (グループ チャット) のスーパーステップ。内側の `Starting superstep 1` が入れ子で出ます |
| `Function name: microsoft_docs_search` / `calculate_time_based_on_complexity` / `list_tickets` / `create_ticket` / `get_ticket` | ツール呼び出し。起票経路なら `list_tickets` と `create_ticket` の両方が出るのが正常 |
| `Foundry storage PUT .../state_stores/*/items/*?api-version=v1 -> 201` / `Created checkpoint: ...` | スーパーステップごとのチェックポイント保存に成功 |
| `Workflow completed after N supersteps` | 内側 (グループ) と外側 (全体) でそれぞれ 1 回出ます |

### 問題があるときに出る行

| 行 | 参照 |
|---|---|
| `Foundry storage PUT ... -> 400` と `Failed to create checkpoint` | 上の「ログに出るエラー」 |
| `Forbidden` / `Exception occurred while publishing live metrics.` の繰り返し | 上の「ログに出るエラー」 |
| `Function name:` に `list_tickets` / `create_ticket` が無いのに「起票しました」と応答している | TicketAgent がツールを呼ばずに答えています。上の「グループ チャット」 |
| `Workflow completed after 1 supersteps` (内側) | 司会が参加者を呼ばずに終了しています。上の「グループ チャット」 |
