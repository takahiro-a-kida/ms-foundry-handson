"""prompts/*.md を読み込むヘルパー。プロンプトはコードから分離して日本語で管理する。"""

from pathlib import Path

_PROMPT_DIR = Path(__file__).parent


def load_prompt(name: str) -> str:
    """prompts/<name>.md の内容を返す (前後の空白は除去)。"""
    path = _PROMPT_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"プロンプト ファイルが見つかりません: {path}")
    return path.read_text(encoding="utf-8").strip()
