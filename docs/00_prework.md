# 事前準備 (受講者向け)

ハンズオンでは「マルチエージェントの構築」から「Foundry Hosted Agent へのデプロイ」までを行います。
最後の環境チェックが「すべて OK」になることを確認してください。

## 0. 必要な情報の確認

| 項目 | 例 | 使う場所 |
|---|---|---|
| Foundry プロジェクトのエンドポイント | `https://<account>.services.ai.azure.com/api/projects/<project>` | `src/.env` |
| モデル デプロイ名 | `gpt-5.4-mini` | `src/.env` |
| サインインに使う Azure アカウント / テナント | `xxxx.onmicrosoft.com` | `az login` |

## 1. ソフトウェアのインストール

### Windows (PowerShell)

```powershell
winget install --id Python.Python.3.13 -e
winget install --id Git.Git -e
winget install --id Microsoft.VisualStudioCode -e
winget install --id Microsoft.AzureCLI -e
winget install --id Microsoft.Azd -e
```

インストール後、**PowerShell を開き直して**バージョンを確認します。

```powershell
python --version      # Python 3.13.x  (3.14 などが表示される場合は「py -3.13 --version」)
git --version
az version
azd version           # 1.27.1 以上
```

### macOS (Homebrew)

```bash
brew install python@3.13 git azure-cli azd
brew install --cask visual-studio-code
python3.13 --version
azd version           # 1.27.1 以上
```

### VS Code 拡張機能

- **Python** (Microsoft)
- (任意) **Microsoft Foundry Toolkit** — Hosted Agent をローカルでデバッグしたい場合

### azd の Foundry 拡張

Hosted Agent のデプロイに使う `azd ai agent` コマンドを追加します。

```powershell
azd ext install microsoft.foundry
azd ext list           # azure.ai.agents / azure.ai.projects が表示されれば OK
```

> 既にインストール済みの場合は `azd ext upgrade --all` で最新化してください。

## 2. Azure へのサインイン

```powershell
az login --tenant <テナント ID または xxxx.onmicrosoft.com>
az account show        # 講師から指定されたサブスクリプションが表示されることを確認
azd auth login --tenant-id <テナント ID>
```

複数のサブスクリプションがある場合は `az account set --subscription <サブスクリプション ID>` で切り替えます。

## 3. リポジトリの取得と Python 環境

```powershell
git clone <このリポジトリの URL> workshop-lab
cd workshop-lab
python -m venv .venv                # 3.14 が既定の場合: py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r src/requirements-dev.txt
```

> `Activate.ps1` が「スクリプトの実行が無効」で失敗する場合は、次を実行してから再試行してください。
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

> 仮想環境は **リポジトリのルート** (`workshop-lab/.venv`) に作ります。`src/` の中に作らないでください
> (モジュール 5 で `src/` をそのままデプロイするため)。

## 4. `.env` の作成

`src/.env.template` をコピーして `src/.env` を作り、値を設定します。

```powershell
Copy-Item src\.env.template src\.env    # macOS: cp src/.env.template src/.env
```

```dotenv
FOUNDRY_PROJECT_ENDPOINT=https://<account>.services.ai.azure.com/api/projects/<project>
AZURE_AI_MODEL_DEPLOYMENT_NAME=gpt-5.4-mini
HOSTED_AGENT_NAME=helpdesk-ops-assistant
```

値は Foundry ポータル ([https://ai.azure.com](https://ai.azure.com)) でも確認できます。

- エンドポイント: プロジェクトの **概要** ページ
- モデル デプロイ名: **ビルド > デプロイ** (Build > Deployments)

## 5. 環境チェック

仮想環境を有効化した状態で、リポジトリのルートから実行します。

```powershell
python scripts/check_env.py
```

次のように、すべての項目が `[OK]` になり、最後に「すべて OK です」と表示されれば完了です。

```
[1] Python
  [OK]   Python 3.13.x
  [OK]   仮想環境が有効です
[2] パッケージ
  [OK]   agent-framework-foundry
  ...
[3] Azure CLI
  [OK]   サインイン済み: you@contoso.com / サブスクリプション: ...
[4] Azure Developer CLI (azd)
  [OK]   azd version 1.xx.x
  [OK]   Foundry 拡張 (azure.ai.agents) がインストールされています
[5] src/.env
  [OK]   FOUNDRY_PROJECT_ENDPOINT = https://...
  [OK]   AZURE_AI_MODEL_DEPLOYMENT_NAME = gpt-5.4-mini
[6] Foundry モデル疎通
  [OK]   モデル応答: 準備OK
すべて OK です。当日はこの環境でそのまま進められます。
```

`[6]` のモデル疎通で失敗する場合は、`az login` のアカウント、Foundry プロジェクトのロール、モデル デプロイ名を確認し、
解決しない場合は **エラーメッセージをそのまま講師に共有**してください (当日の混乱を避けるため、事前解決が重要です)。

## 6. (推奨) Windows での文字化け対策

ターミナルに日本語の JSON が化けて表示される場合は、PowerShell で次を設定してください。

```powershell
$env:PYTHONUTF8 = "1"
```

恒久的に設定する場合は、システムの環境変数に `PYTHONUTF8=1` を追加します。

## トラブルシューティング

| 症状 | 対処 |
|---|---|
| `python` が 3.14 など別バージョンを指す | `py -3.13 -m venv .venv` で仮想環境を作る |
| `pip install` で `aiohttp` / `cryptography` などのビルドに失敗する (Windows ARM64) | 事前ビルド済み wheel が無い環境です。x64 の PC を使うか、講師に相談してください |
| `az login` でブラウザが開かない | `az login --use-device-code --tenant <テナント>` |
| `azd ext install` がプロキシで失敗する | `HTTPS_PROXY` 環境変数を設定してから再実行 |
| `check_env.py` の `[4]` で拡張が見つからない | `azd ext install microsoft.foundry` を実行後、`azd ext list` で確認 |
| `[6]` で `AuthorizationFailed` / 403 | Foundry プロジェクトの「Azure AI User」ロールが未付与の可能性。講師に連絡 |
| `[6]` で `DeploymentNotFound` | `AZURE_AI_MODEL_DEPLOYMENT_NAME` がポータルのデプロイ名と一致しているか確認 |
