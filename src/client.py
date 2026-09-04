"""デプロイ済みの Hosted Agent を OpenAI SDK (Responses API 互換) から呼び出すサンプル (モジュール 5)。

使い方:
    python client.py                      # .env の HOSTED_AGENT_NAME を使用
    python client.py <agent-name>         # エージェント名を指定

Hosted Agent のエンドポイントは OpenAI Responses API と互換なので、
azure-ai-projects が返す OpenAI クライアントをそのまま使えます。
"""

import os
import sys

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()


def main() -> None:
    agent_name = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("HOSTED_AGENT_NAME", "helpdesk-ops-assistant")
    endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]

    print(f"Hosted Agent '{agent_name}' に接続します ({endpoint})")
    print("問い合わせを入力してください (空行または exit で終了)\n")

    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(endpoint=endpoint, credential=credential) as project,
        project.get_openai_client(agent_name=agent_name) as openai_client,
    ):
        previous_response_id: str | None = None
        while True:
            try:
                text = input("You> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not text or text.lower() in {"exit", "quit"}:
                break

            # previous_response_id を渡すと、直前の応答に続く会話として扱われます。
            # 1 ターン目は渡しません (None を渡すと JSON の null として送られ、エンドポイントが 400 で拒否します)
            options = {"previous_response_id": previous_response_id} if previous_response_id else {}
            response = openai_client.responses.create(input=text, **options)
            previous_response_id = response.id
            print(f"\nAgent> {response.output_text}\n")


if __name__ == "__main__":
    main()
