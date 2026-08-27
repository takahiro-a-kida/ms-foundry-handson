"""チケット管理システムを模したインメモリ ストアと、それを操作するネイティブツール。

ハンズオンでは外部サービス (GitHub Issues など) の代わりに、このクラスのメソッドをそのまま
エージェントの tools に登録します。データはプロセスのメモリ上にのみ保持されます
(プロセスを再起動すると初期データに戻ります。Hosted Agent ではセッションごとのサンドボックス単位になります)。
"""

import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Annotated

from pydantic import Field

from data.sample_tickets import SAMPLE_TICKETS
from models.issue_analyzer import Complexity

_JST = timezone(timedelta(hours=9))
_VALID_STATUS = ("open", "in_progress", "closed")

# 検索語の切り出し: 英数字の語 (504, API, Azure, Functions ...)、カタカナ語、漢字語 (2 文字以上)
_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*|[゠-ヿ]{2,}|[一-鿿]{2,}")
# どのチケットにも現れやすい一般的な語は一致数に数えない (重複判定のノイズを減らす)
_STOPWORDS = {
    "azure", "microsoft", "api", "app", "web", "service", "python", "システム", "アプリ", "エラー", "社内",
    "断続的", "報告者", "対応", "確認", "発生", "利用", "問題", "状況", "以上", "以下", "部門", "部署", "依頼",
}
_SUMMARY_LENGTH = 80


def _dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower()


def _tokens(text: str) -> set[str]:
    """検索語 (または問い合わせ文) から、比較に使う語を取り出す。"""
    tokens = {token.lower() for token in _TOKEN_RE.findall(unicodedata.normalize("NFKC", text)) if len(token) >= 2}
    return tokens - _STOPWORDS


def _match_keywords(ticket: dict, tokens: set[str]) -> list[str]:
    haystack = _normalize(f"{ticket['title']} {ticket['description']}")
    return sorted(token for token in tokens if token in haystack)


def _summarize(ticket: dict, matched: list[str] | None = None) -> dict:
    description = ticket["description"]
    summary = description if len(description) <= _SUMMARY_LENGTH else description[:_SUMMARY_LENGTH] + "…"
    item = {
        "id": ticket["id"],
        "title": ticket["title"],
        "status": ticket["status"],
        "category": ticket["category"],
        "complexity": ticket["complexity"],
        "summary": summary,
    }
    if matched is not None:
        item["matched_keywords"] = matched
        item["match_count"] = len(matched)
    return item


class TicketStore:
    """インメモリのチケット ストア。初期状態としてテストデータ (data/sample_tickets.py) を持つ。"""

    def __init__(self) -> None:
        self._tickets: dict[str, dict] = {t["id"]: dict(t) for t in SAMPLE_TICKETS}
        self._next_number = 1000 + len(self._tickets) + 1

    # ---- ツールとして登録するメソッド --------------------------------------------------

    def list_tickets(
        self,
        status: Annotated[
            str | None,
            Field(description="絞り込むステータス: open / in_progress / closed。省略時は全件"),
        ] = None,
        keyword: Annotated[
            str | None,
            Field(
                description=(
                    "類似チケットを探すための検索語。対象システム名・エラーコード・症状などを複数並べて指定できる "
                    "(例: '在庫照会 API 504 タイムアウト')。問い合わせ文をそのまま渡してもよい。"
                    "いずれかの語が件名・説明に含まれるチケットが、一致した語の多い順に返る。省略時は検索しない"
                ),
            ),
        ] = None,
    ) -> str:
        """チケットの一覧を取得します。新しいチケットを起票する前に、keyword を指定して同じ事象の既存チケットがないか必ず確認してください。

        keyword を指定すると、各チケットに matched_keywords (一致した語) と match_count が付き、一致数の多い順に並びます。
        """
        items = list(self._tickets.values())
        if status:
            items = [t for t in items if t["status"] == status]

        if not keyword:
            return _dump({"count": len(items), "tickets": [_summarize(t) for t in items]})

        tokens = _tokens(keyword)
        if not tokens:
            # 1 文字だけなど語に分解できない場合は単純な部分一致にフォールバック
            kw = _normalize(keyword)
            matched_items = [(t, [keyword]) for t in items if kw in _normalize(f"{t['title']} {t['description']}")]
        else:
            matched_items = [(t, _match_keywords(t, tokens)) for t in items]
            matched_items = [(t, m) for t, m in matched_items if m]
            matched_items.sort(key=lambda pair: len(pair[1]), reverse=True)

        results = [_summarize(t, matched) for t, matched in matched_items]
        return _dump(
            {
                "count": len(results),
                "search_keywords": sorted(tokens) if tokens else [keyword],
                "tickets": results,
            }
        )

    def get_ticket(
        self,
        ticket_id: Annotated[str, Field(description="チケット ID (例: TCK-1003)")],
    ) -> str:
        """チケット ID を指定して詳細を取得します。"""
        ticket = self._tickets.get(ticket_id.strip().upper())
        if ticket is None:
            return _dump({"error": f"チケット {ticket_id} は見つかりませんでした"})
        return _dump(ticket)

    def create_ticket(
        self,
        title: Annotated[str, Field(description="チケットの件名 (日本語、40 文字以内)")],
        description: Annotated[str, Field(description="事象の詳細・推定原因・参考情報 (日本語)")],
        complexity: Annotated[Complexity, Field(description="複雑度: NA / LOW / MEDIUM / HIGH")],
        time_estimate_hours: Annotated[float, Field(description="見積もり時間 (時間)。不明な場合は 0")],
        category: Annotated[
            str, Field(description="分類: network / m365 / app / identity / request / other")
        ] = "other",
        reporter: Annotated[str, Field(description="報告者 (不明な場合は helpdesk-bot)")] = "helpdesk-bot",
    ) -> str:
        """新しいチケットを起票します。起票が完了すると作成されたチケットの内容 (ID を含む) を返します。"""
        ticket_id = f"TCK-{self._next_number}"
        self._next_number += 1
        ticket = {
            "id": ticket_id,
            "title": title.strip(),
            "description": description.strip(),
            "status": "open",
            "category": category,
            "complexity": Complexity(complexity).value,
            "time_estimate_hours": time_estimate_hours,
            "reporter": reporter,
            "created_at": datetime.now(_JST).isoformat(timespec="seconds"),
        }
        self._tickets[ticket_id] = ticket
        return _dump({"result": "created", "ticket": ticket})

    def update_ticket_status(
        self,
        ticket_id: Annotated[str, Field(description="チケット ID (例: TCK-1003)")],
        status: Annotated[str, Field(description="新しいステータス: open / in_progress / closed")],
    ) -> str:
        """チケットのステータスを更新します (発展課題用。既定では tools に登録していません)。"""
        ticket = self._tickets.get(ticket_id.strip().upper())
        if ticket is None:
            return _dump({"error": f"チケット {ticket_id} は見つかりませんでした"})
        if status not in _VALID_STATUS:
            return _dump({"error": "status は open / in_progress / closed のいずれかを指定してください"})
        ticket["status"] = status
        return _dump({"result": "updated", "ticket": ticket})

    # ---- テスト・デバッグ用 ------------------------------------------------------------

    def all(self) -> list[dict]:
        return list(self._tickets.values())
