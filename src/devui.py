"""Dev UI (http://localhost:8090) でエージェント / ワークフローを対話的に試すための起動スクリプト。

モジュール 1〜4 で使います。src/agents.py の実装が進むにつれて、Dev UI に表示される
エンティティ (エージェント・ワークフロー) が増えていきます。
"""

import logging

from agent_framework_devui import serve

from agents import build_all


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    bundle = build_all()

    entities: list = list(bundle["agents"].values())

    # ワークフローは as_agent() でエージェント化してから登録する。
    # Dev UI はワークフローをそのまま登録すると Message 型の構造化フォームを入力に要求するが、
    # エージェント化すると通常のチャット入力 (文字列) で対話でき、参加者の発言 (中間出力) も表示される。
    for key, name in (("group_workflow", "TicketCreationGroup"), ("helpdesk_workflow", "HelpdeskOpsAssistant")):
        if bundle[key] is not None:
            entities.append(bundle[key].as_agent(name=name))

    if not entities:
        raise SystemExit(
            "エージェントがまだ定義されていません。src/agents.py の TODO(M1) を実装してから再実行してください。"
        )

    names = [getattr(entity, "name", None) or type(entity).__name__ for entity in entities]
    print(f"Dev UI に登録するエンティティ: {names}")
    # auth_enabled=False: ローカル検証専用のため Bearer トークン認証を無効化 (ハンズオンの手間を減らす)
    # instrumentation_enabled=True: Agent Framework の OpenTelemetry 計装を有効化する。
    #   エージェント呼び出し (invoke_agent)・モデル リクエスト (chat)・ツール実行 (execute_tool) がスパンとして
    #   右側パネルの Traces タブに表示され、グループ チャットの内部の流れを追える (モジュール 3 で使う)。
    #   メッセージ本文もスパンに記録されるため、ローカル検証専用の設定。
    serve(entities=entities, port=8090, auto_open=True, auth_enabled=False, instrumentation_enabled=True)


if __name__ == "__main__":
    main()
