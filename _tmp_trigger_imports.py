"""临时脚本 v2：给迁移后的消费方注入 get_trigger_condition / get_trigger_decl import。

先移除 v1 注入在错误位置的独立行，再在模块 docstring 之后（无 docstring 则文件顶部）
插入独立 import 行。该位置总是语法合法。
"""
import os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
HELPERS = ("get_trigger_condition", "get_trigger_decl")
INJECTED_PAT = re.compile(r"^from model\.card import get_trigger_(?:condition|decl)(?:, get_trigger_(?:condition|decl))?\s*$", re.M)


def strip_old_injected(text: str) -> str:
    return INJECTED_PAT.sub("", text)


def already_imported(text: str, helper: str) -> bool:
    # 任何 import 语句里包含 helper 名
    for line in text.split("\n"):
        if line.startswith(("import ", "from ")) and re.search(rf"\b{helper}\b", line):
            return True
    return False


def insert_after_docstring(text: str, line: str) -> str:
    lines = text.split("\n")
    if lines and lines[0].startswith(('"""', "'''")) and lines[0].count('"""' if lines[0].startswith('"""') else "'''") == 1:
        # 多行 docstring：找闭合行
        q = '"""' if lines[0].startswith('"""') else "'''"
        for i in range(1, len(lines)):
            if q in lines[i]:
                return "\n".join(lines[: i + 1] + [line, ""] + lines[i + 1 :])
    return "\n".join([line, ""] + lines)


def main():
    changed = 0
    for root, _, fns in os.walk(os.path.join(ROOT, "scorer")):
        if "__pycache__" in root or "model" in root or "parser" in root:
            continue
        for fn in fns:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8") as f:
                text = f.read()
            text2 = strip_old_injected(text)
            used = {h for h in HELPERS if re.search(rf"\b{h}\b", text2)}
            missing = {h for h in used if not already_imported(text2, h)}
            if not missing:
                if text2 != text:
                    with open(p, "w", encoding="utf-8", newline="") as f:
                        f.write(text2)
                    print(f"  {os.path.relpath(p, ROOT)}: removed broken injected lines")
                continue
            new_line = f"from model.card import {', '.join(sorted(missing))}"
            out = insert_after_docstring(text2, new_line)
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(out)
            print(f"  {os.path.relpath(p, ROOT)}: +{', '.join(sorted(missing))}")
            changed += 1
    # 根脚本
    for fn in ("refactor_equiv.py",):
        p = os.path.join(ROOT, fn)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            text = f.read()
        text2 = strip_old_injected(text)
        used = {h for h in HELPERS if re.search(rf"\b{h}\b", text2)}
        missing = {h for h in used if not already_imported(text2, h)}
        if not missing:
            continue
        out = insert_after_docstring(text2, f"from model.card import {', '.join(sorted(missing))}")
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(out)
        print(f"  {fn}: +{', '.join(sorted(missing))}")
        changed += 1
    print(f"fixed {changed} files")


if __name__ == "__main__":
    main()
