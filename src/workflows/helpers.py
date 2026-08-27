"""ワークフローで使うヘルパー関数。"""

from agent_framework import Message


def flatten_to_user_message(messages: list[Message]) -> list[Message]:
    """前の工程のメッセージ群をテキストだけの user メッセージ 1 件にまとめる。

    SequentialBuilder で DocsAgent の出力をグループ チャットへ渡すときに使います。
    MCP ツール呼び出しの痕跡 (function call / result) を次の工程に持ち込まないようにするのが目的です。
    """
    combined_text = "\n\n".join(message.text for message in messages if message.text)
    return [Message(role="user", contents=[combined_text])] if combined_text else messages
