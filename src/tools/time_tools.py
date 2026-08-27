"""複雑度から見積もり時間を算出するネイティブツール。"""

from typing import Annotated

from pydantic import Field

from models.issue_analyzer import Complexity

_HOURS_BY_COMPLEXITY: dict[Complexity, int] = {
    Complexity.NA: 0,
    Complexity.LOW: 2,
    Complexity.MEDIUM: 6,
    Complexity.HIGH: 16,
}


class TimeEstimateTools:
    """決定的 (deterministic) な計算を LLM に任せず、コードで行うためのツール群。"""

    def calculate_time_based_on_complexity(
        self,
        complexity: Annotated[Complexity, Field(description="問い合わせの複雑度: NA / LOW / MEDIUM / HIGH")],
    ) -> str:
        """複雑度に応じた標準の見積もり時間 (時間) を返します。見積もりが必要なときは必ずこのツールを使ってください。"""
        level = Complexity(complexity)
        hours = _HOURS_BY_COMPLEXITY[level]
        if hours == 0:
            return "見積もり: 0 時間 (機能要望・依頼のため見積もり対象外)"
        return f"見積もり: {hours} 時間 (複雑度 {level.value})"
