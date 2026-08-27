"""solutions のコードを src にコピーして、指定モジュール完了時点の状態にする。

使い方 (リポジトリのルートで実行):
    python scripts/catchup.py 0    # 初期状態 (TODO だけのスケルトン) に戻す。src/main.py があれば退避して取り除く
    python scripts/catchup.py 1    # モジュール 1 完了時点の agents.py にする
    python scripts/catchup.py 4    # モジュール 4 完了時点 (ワークフロー完成) にする
    python scripts/catchup.py 5    # 4 と同じ + src/main.py (Hosted Agent エントリポイント) を配置する

上書き・削除される既存ファイルは <ファイル名>.bak に退避されます。
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SOLUTIONS = ROOT / "solutions"


def backup(path: Path) -> None:
    if path.exists():
        bak = path.with_suffix(path.suffix + ".bak")
        shutil.copyfile(path, bak)
        print(f"  退避: {path.relative_to(ROOT)} -> {bak.relative_to(ROOT)}")


def copy(src: Path, dst: Path) -> None:
    backup(dst)
    shutil.copyfile(src, dst)
    print(f"  コピー: {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")


def remove(path: Path) -> None:
    if path.exists():
        backup(path)
        path.unlink()
        print(f"  削除: {path.relative_to(ROOT)}")


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in {"0", "1", "2", "3", "4", "5"}:
        print(__doc__)
        raise SystemExit(1)

    module = int(sys.argv[1])

    if module == 0:
        print("初期状態 (スケルトン) に戻します")
        copy(SOLUTIONS / "m0_agents.py", SRC / "agents.py")
        remove(SRC / "main.py")
        print("完了")
        return

    agents_module = min(module, 4)
    print(f"モジュール {module} 完了時点の状態にします")
    copy(SOLUTIONS / f"m{agents_module}_agents.py", SRC / "agents.py")
    if module == 5:
        copy(SOLUTIONS / "m5_main.py", SRC / "main.py")
    print("完了")


if __name__ == "__main__":
    main()
