"""ワークフローで使うヘルパー。"""

from agent_framework import Agent, Executor, Message, WorkflowContext, handler


def flatten_to_user_message(messages: list[Message]) -> list[Message]:
    """メッセージ群をテキストだけの user メッセージ 1 件にまとめる。

    MCP ツール呼び出しの痕跡 (function call / result) を落とし、本文だけを次の工程に渡すために使います。
    """
    combined_text = "\n\n".join(message.text for message in messages if message.text)
    return [Message(role="user", contents=[combined_text])] if combined_text else messages


class DocsResearchExecutor(Executor):
    """DocsAgent を実行し、調査結果をテキストだけの user メッセージ 1 件にして次の工程へ渡すカスタム Executor。

    SequentialBuilder に Agent をそのまま渡すと AgentExecutor に包まれ、MCP ツールの呼び出し結果
    (Learn 検索 1 回で約 40 KB) が会話履歴・セッションとしてワークフローの状態に残ります。
    Hosted Agent ではワークフローの状態がスーパーステップごとにチェックポイント (1 項目 1 MiB 上限) として
    保存されるため、検索が数回走るだけで上限を超えて保存に失敗します。
    この Executor は状態を持たず、次の工程に渡すテキストだけを送ります。
    """

    def __init__(self, agent: Agent) -> None:
        super().__init__(id=agent.name or "DocsResearch")
        self._agent = agent

    @handler
    async def research(self, messages: list[Message], ctx: WorkflowContext[list[Message]]) -> None:
        # セッションを渡さず毎回新しく実行する (前のターンの検索結果を持ち越さない)
        response = await self._agent.run(messages)
        # 元の問い合わせ + 調査結果の本文を 1 つの user メッセージにまとめて次の工程 (グループ チャット) へ
        await ctx.send_message(flatten_to_user_message([*messages, *response.messages]))
