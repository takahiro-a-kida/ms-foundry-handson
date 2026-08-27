"""IssueAnalyzerAgent の構造化出力 (response_format) に使う Pydantic モデル。"""

from enum import Enum

from pydantic import BaseModel, Field


class Complexity(str, Enum):
    """問い合わせの複雑度。機能要望など見積もり対象外のものは NA。"""

    NA = "NA"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class IssueAnalyzer(BaseModel):
    """問い合わせ分析結果。

    構造化出力の strict モードに対応するため、既定値は持たせず null 許容にしています。
    """

    title: str | None = Field(description="チケットの件名 (日本語、40 文字以内)")
    description: str | None = Field(description="事象の要約と推定原因 (日本語)")
    reason: str | None = Field(description="複雑度をそのように判定した理由")
    complexity: Complexity | None = Field(description="NA = 機能要望・見積もり対象外 / LOW / MEDIUM / HIGH")
    time_estimate_hours: str | None = Field(
        description="対応の見積もり時間 (時間単位)。ツールで算出した値をそのまま入れる"
    )
