"""azd を使わずに、azure-ai-projects SDK で Hosted Agent をデプロイする代替スクリプト。

azd (azd deploy) が使えない場合のフォールバックです。src/ を zip にして Foundry にアップロードし、
リモート ビルドで新しいエージェント バージョンを作成、エンドポイントのトラフィックをそのバージョンに向けます。

使い方 (リポジトリのルートで、仮想環境を有効化して実行):
    python solutions/deploy_sdk.py

必要な環境変数 (src/.env から読み込み):
    FOUNDRY_PROJECT_ENDPOINT, AZURE_AI_MODEL_DEPLOYMENT_NAME, HOSTED_AGENT_NAME
"""

import os
import tempfile
import time
import zipfile
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    AgentEndpointConfig,
    CodeConfiguration,
    CodeDependencyResolution,
    FixedRatioVersionSelectionRule,
    HostedAgentDefinition,
    ProtocolConfiguration,
    ProtocolVersionRecord,
    ResponsesProtocolConfiguration,
    VersionSelector,
)
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
load_dotenv(SRC / ".env")

EXCLUDED_PARTS = {".venv", "__pycache__", ".env", ".env.template", "devui.py", "client.py", ".pytest_cache"}


def create_code_zip() -> Path:
    zip_path = Path(tempfile.gettempdir()) / "helpdesk-ops-assistant.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in SRC.rglob("*"):
            if not path.is_file() or any(part in EXCLUDED_PARTS for part in path.relative_to(SRC).parts):
                continue
            zf.write(path, path.relative_to(SRC))
    return zip_path


def wait_for_active(project: AIProjectClient, agent_name: str, version: str) -> None:
    for attempt in range(60):
        time.sleep(10)
        details = project.agents.get_version(agent_name=agent_name, agent_version=version)
        status = details["status"]
        print(f"  プロビジョニング状況: {status} ({attempt + 1}/60)")
        if status == "active":
            return
        if status == "failed":
            raise RuntimeError(f"Hosted Agent のプロビジョニングに失敗しました: {dict(details)}")
    raise RuntimeError("Hosted Agent がアクティブになるのを待機中にタイムアウトしました")


def main() -> None:
    endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
    model = os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"]
    agent_name = os.environ.get("HOSTED_AGENT_NAME", "helpdesk-ops-assistant")

    zip_path = create_code_zip()
    print(f"ソースを zip にしました: {zip_path} ({zip_path.stat().st_size // 1024} KB)")

    with (
        zip_path.open("rb") as code_stream,
        DefaultAzureCredential() as credential,
        AIProjectClient(endpoint=endpoint, credential=credential) as project,
    ):
        created = project.agents.create_version_from_code(
            agent_name=agent_name,
            description="ヘルプデスク運用アシスタント (Agent Framework マルチエージェント ワークフロー)",
            definition=HostedAgentDefinition(
                cpu="0.5",
                memory="1Gi",
                code_configuration=CodeConfiguration(
                    runtime="python_3_13",
                    entry_point=["python", "main.py"],
                    dependency_resolution=CodeDependencyResolution.REMOTE_BUILD,
                ),
                environment_variables={"AZURE_AI_MODEL_DEPLOYMENT_NAME": model},
                protocol_versions=[ProtocolVersionRecord(protocol="responses", version="2.0.0")],
            ),
            code=code_stream,
        )
        print(f"バージョン {created.version} を作成しました。ビルドとプロビジョニングを待ちます...")
        wait_for_active(project, agent_name, created.version)

        project.agents.update_details(
            agent_name=agent_name,
            agent_endpoint=AgentEndpointConfig(
                version_selector=VersionSelector(
                    version_selection_rules=[
                        FixedRatioVersionSelectionRule(agent_version=created.version, traffic_percentage=100)
                    ]
                ),
                protocol_configuration=ProtocolConfiguration(responses=ResponsesProtocolConfiguration()),
            ),
        )
        print(f"エンドポイントをバージョン {created.version} に向けました")

        with project.get_openai_client(agent_name=agent_name) as openai_client:
            response = openai_client.responses.create(input="TCK-1003 の状況を教えてください。")
        print(f"\n動作確認の応答:\n{response.output_text}")


if __name__ == "__main__":
    main()
