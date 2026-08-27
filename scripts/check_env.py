"""事前準備の確認スクリプト。

使い方 (仮想環境を有効化した状態で、リポジトリのルートで実行):
    python scripts/check_env.py               # すべて確認 (モデルへの疎通テストを含む)
    python scripts/check_env.py --skip-model  # モデルへの疎通テストを省略

確認内容:
  1. Python のバージョンと仮想環境
  2. 必要なパッケージ
  3. Azure CLI (az login 済みか)
  4. Azure Developer CLI (azd) と Foundry 拡張
  5. src/.env の内容
  6. Foundry のモデル デプロイに 1 回問い合わせる (RBAC・エンドポイント・モデル名の確認)
"""

import asyncio
import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

_failures: list[str] = []


def ok(msg: str) -> None:
    print(f"  [OK]   {msg}")


def ng(msg: str) -> None:
    print(f"  [NG]   {msg}")
    _failures.append(msg)


def warn(msg: str) -> None:
    print(f"  [WARN] {msg}")


def run(cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")


def check_python() -> None:
    print("\n[1] Python")
    v = sys.version_info
    if v >= (3, 13):
        ok(f"Python {v.major}.{v.minor}.{v.micro}")
    elif v >= (3, 10):
        warn(f"Python {v.major}.{v.minor} です。Hosted Agent のランタイムに合わせて 3.13 を推奨します")
    else:
        ng(f"Python {v.major}.{v.minor} は古すぎます。3.13 をインストールしてください")
    if sys.prefix != sys.base_prefix:
        ok(f"仮想環境が有効です: {sys.prefix}")
    else:
        warn("仮想環境が有効になっていません (.venv を有効化してから実行することを推奨)")


def check_packages() -> None:
    print("\n[2] パッケージ")
    for module, package in [
        ("agent_framework", "agent-framework-foundry"),
        ("agent_framework.foundry", "agent-framework-foundry"),
        ("agent_framework_orchestrations", "agent-framework-orchestrations"),
        ("agent_framework_devui", "agent-framework-devui"),
        ("agent_framework_foundry_hosting", "agent-framework-foundry-hosting"),
        ("azure.ai.projects", "azure-ai-projects"),
        ("azure.identity", "azure-identity"),
        ("dotenv", "python-dotenv"),
        ("openai", "openai"),
    ]:
        try:
            importlib.import_module(module)
            ok(f"{package}")
        except Exception as exc:  # noqa: BLE001
            ng(f"{package} が見つかりません ({exc}) -> pip install -r src/requirements-dev.txt")


def check_az() -> None:
    print("\n[3] Azure CLI")
    result = run("az account show -o json")
    if result.returncode != 0:
        ng("az account show に失敗しました -> `az login` を実行してください")
        return
    try:
        account = json.loads(result.stdout)
        ok(f"サインイン済み: {account.get('user', {}).get('name')} / サブスクリプション: {account.get('name')}")
    except json.JSONDecodeError:
        ng("az account show の結果を読み取れませんでした")


def check_azd() -> None:
    print("\n[4] Azure Developer CLI (azd)")
    result = run("azd version")
    if result.returncode != 0:
        ng("azd が見つかりません -> https://aka.ms/azd からインストールしてください")
        return
    ok(result.stdout.strip().splitlines()[0])

    ext = run("azd ext list")
    text = ext.stdout + ext.stderr
    if "azure.ai.agents" in text or "microsoft.foundry" in text:
        ok("Foundry 拡張 (azure.ai.agents) がインストールされています")
    else:
        ng("Foundry 拡張が見つかりません -> `azd ext install microsoft.foundry` を実行してください")

    auth = run("azd auth login --check-status")
    if auth.returncode == 0:
        ok("azd auth login 済み")
    else:
        warn("azd にサインインしていない可能性があります -> `azd auth login` を実行してください")


def check_dotenv() -> dict[str, str]:
    print("\n[5] src/.env")
    env_path = SRC / ".env"
    if not env_path.exists():
        ng("src/.env がありません -> src/.env.template をコピーして値を設定してください")
        return {}
    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")

    endpoint = values.get("FOUNDRY_PROJECT_ENDPOINT", "")
    if re.match(r"^https://[^/]+\.services\.ai\.azure\.com/api/projects/[^/]+$", endpoint):
        ok(f"FOUNDRY_PROJECT_ENDPOINT = {endpoint}")
    else:
        ng("FOUNDRY_PROJECT_ENDPOINT の形式が不正です (https://<account>.services.ai.azure.com/api/projects/<project>)")

    model = values.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "")
    if model and "<" not in model:
        ok(f"AZURE_AI_MODEL_DEPLOYMENT_NAME = {model}")
    else:
        ng("AZURE_AI_MODEL_DEPLOYMENT_NAME が設定されていません")
    return values


async def _ping_model(endpoint: str, model: str) -> str:
    from agent_framework import Agent
    from agent_framework.foundry import FoundryChatClient
    from azure.identity import DefaultAzureCredential

    client = FoundryChatClient(project_endpoint=endpoint, model=model, credential=DefaultAzureCredential())
    agent = Agent(client=client, name="EnvCheckAgent", instructions="1 文で日本語で答えてください。")
    response = await agent.run("疎通確認です。「準備OK」とだけ返してください。")
    return response.text


def check_model(values: dict[str, str]) -> None:
    print("\n[6] Foundry モデル疎通")
    endpoint = values.get("FOUNDRY_PROJECT_ENDPOINT")
    model = values.get("AZURE_AI_MODEL_DEPLOYMENT_NAME")
    if not endpoint or not model:
        ng("エンドポイントまたはモデル名が未設定のため疎通テストを省略しました")
        return
    try:
        text = asyncio.run(_ping_model(endpoint, model))
        ok(f"モデル応答: {text.strip()[:60]}")
    except Exception as exc:  # noqa: BLE001
        ng(f"モデル呼び出しに失敗しました: {type(exc).__name__}: {str(exc)[:200]}")
        print("         -> az login 済みか、Foundry プロジェクトの『Azure AI User』ロールがあるか、モデル デプロイ名が正しいか確認してください")


def main() -> None:
    print(f"ハンズオン環境チェック (リポジトリ: {ROOT})")
    check_python()
    check_packages()
    check_az()
    check_azd()
    values = check_dotenv()
    if "--skip-model" in sys.argv:
        print("\n[6] Foundry モデル疎通: --skip-model のため省略")
    else:
        check_model(values)

    print()
    if _failures:
        print(f"NG が {len(_failures)} 件あります。上記のメッセージに従って対処してください。")
        raise SystemExit(1)
    print("すべて OK です。当日はこの環境でそのまま進められます。")


if __name__ == "__main__":
    main()
