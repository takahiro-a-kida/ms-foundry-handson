"""Foundry Hosted Agent のエントリポイント (モジュール 5)。

ヘルプデスク ワークフロー全体を 1 つのエージェントとして、Responses プロトコル
(OpenAI Responses API 互換の POST /responses) で公開します。ポートは 8088 固定です。

- ローカル: `azd ai agent run` または `python main.py`
- Foundry:  `azd deploy` でこのファイルがコンテナのエントリポイントになります
"""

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
