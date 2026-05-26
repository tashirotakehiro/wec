"""WeChat メインウィンドウの UIA ツリーを pretty print する開発補助スクリプト.

Step 1.2 で selector を発見するために使う。 出力は機密 (相手の表示名等を含む可能性) なので
コミットせず、 ローカル保存 (inspect_dump/) に留めること。 `inspect_dump/` は .gitignore 済み。

使い方:
    uv run python scripts/inspect_tree.py
    uv run python scripts/inspect_tree.py --out inspect_dump/tree.txt
    uv run python scripts/inspect_tree.py --max-depth 8 --title "WeChat"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# src/ レイアウト対応
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from wechat_bridge.wechat._uia import import_pywinauto


def dump_element(elem, depth: int, max_depth: int, lines: list[str]) -> None:
    indent = "  " * depth
    info = elem.element_info
    try:
        rect = elem.rectangle()
    except Exception:
        rect = None
    lines.append(
        f"{indent}- ctrl={info.control_type!s} "
        f"class={info.class_name!r} "
        f"name={info.name!r} "
        f"auto_id={info.automation_id!r} "
        f"rect={rect}"
    )
    if depth >= max_depth:
        if list(elem.children()):
            lines.append(f"{indent}  ... (truncated at depth {max_depth})")
        return
    for child in elem.children():
        dump_element(child, depth + 1, max_depth, lines)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--title", default="WeChat", help="WeChat メインウィンドウのタイトル")
    p.add_argument(
        "--class-name",
        default="mmui::MainWindow",
        help="title で見つからなかった時のフォールバック class 名",
    )
    p.add_argument(
        "--max-depth",
        type=int,
        default=14,
        help="ツリーの最大深さ (深いほど中身が見えるが、 個人情報も載りやすい)",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=None,
        help="出力先 (省略時は stdout)",
    )
    args = p.parse_args()

    Application, _ = import_pywinauto()
    try:
        app = Application(backend="uia").connect(title=args.title, timeout=10)
        main_window = app.window(title=args.title).wrapper_object()
    except Exception as exc:
        print(f"title='{args.title}' で接続失敗 ({exc}), class='{args.class_name}' でリトライ")
        app = Application(backend="uia").connect(class_name=args.class_name, timeout=10)
        main_window = app.window(class_name=args.class_name).wrapper_object()

    lines: list[str] = []
    lines.append(f"# UIA tree of '{args.title}' (max_depth={args.max_depth})")
    dump_element(main_window, depth=0, max_depth=args.max_depth, lines=lines)

    output = "\n".join(lines)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        print(f"wrote {args.out} ({len(lines)} lines)")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
