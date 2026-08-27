"""src/.env の値から azd 環境 (.azure/<env>/.env) を設定する (モジュール 5 で使用)。

使い方 (リポジトリのルートで実行):
    python scripts/azd_env_setup.py            # 環境名 ws で設定
    python scripts/azd_env_setup.py myenv      # 環境名を指定

設定される値:
    FOUNDRY_PROJECT_ENDPOINT         src/.env から
    AZURE_AI_MODEL_DEPLOYMENT_NAME   src/.env から
    AZURE_SUBSCRIPTION_ID            Foundry アカウントが属するサブスクリプション (Resource Graph で解決)
    AZURE_RESOURCE_GROUP             Foundry アカウントのリソース グループ (Resource Graph で解決)
    AZURE_LOCATION                   Foundry アカウントのリージョン (Resource Graph で解決)
    AZURE_AI_PROJECT_ID              Foundry プロジェクトの ARM リソース ID (Resource Graph で解決)
    ENABLE_HOSTED_AGENTS             true

Foundry アカウントの解決には Azure Resource Graph (az graph query) を使います。
サブスクリプション横断の列挙権限が絞られたテナントでも、アカウント名から確実に解決できます。
"""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def run(cmd: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode != 0:
        print(f"コマンドに失敗しました: {cmd}\n{result.stderr}")
        raise SystemExit(1)
    return result


def ensure_resource_graph() -> None:
    """az の resource-graph 拡張を有効化する (未導入なら追加)。"""
    check = run("az extension show --name resource-graph -o none", check=False)
    if check.returncode != 0:
        print("Azure CLI の resource-graph 拡張を追加します...")
        run("az extension add --name resource-graph --only-show-errors", check=False)


def resolve_account(account_name: str) -> dict:
    """Foundry アカウント (Microsoft.CognitiveServices/accounts) を名前から解決する。

    Resource Graph で全アクセス可能サブスクリプションを横断検索する。
    列挙権限が絞られたテナントでも取得できるのが az resource list との違い。
    """
    ensure_resource_graph()
    # 名前は KQL のリテラルに埋め込む。account_name は URL のサブドメイン由来で英数字とハイフンのみ。
    safe_name = "".join(ch for ch in account_name if ch.isalnum() or ch in "-_")
    kql = (
        "resources "
        "| where type =~ 'microsoft.cognitiveservices/accounts' "
        f"and name =~ '{safe_name}' "
        "| project id, name, resourceGroup, location, subscriptionId"
    )
    result = run(f'az graph query -q "{kql}" -o json', check=False)
    data: list[dict] = []
    if result.returncode == 0 and result.stdout.strip():
        try:
            data = json.loads(result.stdout).get("data", [])
        except json.JSONDecodeError:
            data = []

    # フォールバック: 従来の az resource list (列挙権限があるテナント向け)
    if not data:
        fallback = run(
            f'az resource list --resource-type Microsoft.CognitiveServices/accounts --name "{account_name}" -o json',
            check=False,
        )
        if fallback.returncode == 0 and fallback.stdout.strip():
            try:
                items = json.loads(fallback.stdout)
            except json.JSONDecodeError:
                items = []
            for item in items:
                rid = item.get("id", "")
                data.append(
                    {
                        "id": rid,
                        "name": item.get("name"),
                        "resourceGroup": rid.split("/resourceGroups/")[1].split("/")[0] if "/resourceGroups/" in rid else "",
                        "location": item.get("location"),
                        "subscriptionId": rid.split("/subscriptions/")[1].split("/")[0] if "/subscriptions/" in rid else "",
                    }
                )

    if not data:
        print(
            f"Foundry アカウント '{account_name}' を解決できませんでした。\n"
            "  - src/.env の FOUNDRY_PROJECT_ENDPOINT のホスト名 (先頭ラベル) がアカウント名と一致しているか\n"
            "  - `az login` のアカウントがそのリソースにアクセスできるか\n"
            "を確認してください。次のコマンドで存在を確認できます:\n"
            f'    az graph query -q "resources | where name =~ \'{account_name}\' | project name, type, resourceGroup, subscriptionId" -o table'
        )
        raise SystemExit(1)

    if len(data) > 1:
        print(f"警告: 同名のアカウントが {len(data)} 件見つかりました。最初の 1 件を使用します: {data[0]['id']}")
    return data[0]


def read_dotenv() -> dict[str, str]:
    env_path = SRC / ".env"
    if not env_path.exists():
        print("src/.env がありません。先に事前準備 (docs/00_prework.md) を完了してください。")
        raise SystemExit(1)
    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main() -> None:
    env_name = sys.argv[1] if len(sys.argv) > 1 else "ws"
    values = read_dotenv()
    endpoint = values["FOUNDRY_PROJECT_ENDPOINT"]
    model = values["AZURE_AI_MODEL_DEPLOYMENT_NAME"]

    parsed = urlparse(endpoint)
    account_name = parsed.hostname.split(".")[0]
    project_name = parsed.path.rstrip("/").split("/")[-1]
    print(f"Foundry アカウント: {account_name} / プロジェクト: {project_name}")

    account = resolve_account(account_name)
    account_id = account["id"]
    subscription_id = account["subscriptionId"]
    resource_group = account["resourceGroup"]
    location = account["location"]
    project_id = f"{account_id}/projects/{project_name}"
    print(f"サブスクリプション: {subscription_id}")
    print(f"リソース グループ: {resource_group} / リージョン: {location}")

    # 解決したサブスクリプションが現在アクティブなものと違う場合は切り替える (azd/az のコンテキストを合わせる)
    active = run("az account show --query id -o tsv", check=False)
    if active.returncode == 0 and active.stdout.strip() and active.stdout.strip() != subscription_id:
        print(f"アクティブなサブスクリプションを {subscription_id} に切り替えます")
        run(f'az account set --subscription "{subscription_id}"', check=False)

    existing = run("azd env list -o json", check=False)
    names = []
    if existing.returncode == 0 and existing.stdout.strip():
        try:
            names = [e.get("Name") or e.get("name") for e in json.loads(existing.stdout)]
        except json.JSONDecodeError:
            names = []
    if env_name not in names:
        print(f"azd 環境 '{env_name}' を作成します")
        run(f'azd env new "{env_name}" --subscription "{subscription_id}" --location "{location}" --no-prompt')
    else:
        run(f'azd env select "{env_name}"')

    settings = {
        "FOUNDRY_PROJECT_ENDPOINT": endpoint,
        "AZURE_AI_MODEL_DEPLOYMENT_NAME": model,
        "AZURE_SUBSCRIPTION_ID": subscription_id,
        "AZURE_RESOURCE_GROUP": resource_group,
        "AZURE_LOCATION": location,
        "AZURE_AI_PROJECT_ID": project_id,
        "ENABLE_HOSTED_AGENTS": "true",
    }
    for key, value in settings.items():
        run(f'azd env set {key} "{value}"')
        print(f"  azd env set {key}")

    # 検証: FOUNDRY_PROJECT_ENDPOINT が実 URL に解決されるか (プレースホルダのまま残っていないか)。
    # azure.yaml が ${FOUNDRY_PROJECT_ENDPOINT} を参照しているため、azd provision を実行すると
    # この変数が自己参照プレースホルダ "${FOUNDRY_PROJECT_ENDPOINT}" で上書きされることがある。
    resolved = run("azd env get-value FOUNDRY_PROJECT_ENDPOINT", check=False).stdout.strip()
    if not resolved.startswith("https://"):
        print(
            "\n[警告] FOUNDRY_PROJECT_ENDPOINT が実 URL に解決されていません "
            f"(現在値: {resolved!r})。\n"
            "  azd provision を実行するとこの値がプレースホルダで上書きされることがあります。\n"
            "  この azd_env_setup.py を再実行してから、azd provision は行わずに azd deploy を実行してください。"
        )
        raise SystemExit(1)

    print("\n設定後の azd 環境:")
    print(run("azd env get-values").stdout)
    print(
        "\n次のステップ:\n"
        "  azd deploy        # 既存プロジェクトにデプロイ (azd provision は不要 / 再実行しないこと)\n"
        "\n注意: azure.yaml が ${FOUNDRY_PROJECT_ENDPOINT} を参照しているため、azd provision を実行すると\n"
        "この変数がプレースホルダで上書きされ、azd deploy が『no Host in request URL』で失敗します。\n"
        "もし provision してしまった場合は、この azd_env_setup.py を再実行してから azd deploy してください。"
    )


if __name__ == "__main__":
    main()
