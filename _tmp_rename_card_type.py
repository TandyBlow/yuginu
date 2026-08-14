"""一次性重构脚本：card_type 枚举字段 → 位掩码字段（type_val 改名 card_type）。

规则（逐行）：
1. `.type_val`        → `.card_type`          （字段合并，值不变）
2. `.card_type.name`  → `.card_type_name`     （Card 新 property，返回 "MONSTER"/"SPELL"/"TRAP"）
3. `== CardType.X`    → `& TYPE_X`
4. `!= CardType.X`    → `not (... & TYPE_X)`
5. `in (CardType.X, CardType.Y)` → `& (TYPE_X | TYPE_Y)`
6. import 语句移除 `CardType` token
7. 替换后新引入的 TYPE_MONSTER/SPELL/TRAP 自动补 import（from database.card_db）

用法：python _tmp_rename_card_type.py [--dry]
"""
import os
import re
import sys

APPLY = "--apply" in sys.argv

SKIP_DIRS = {"refactor_tools", "__pycache__"}
SKIP_SUFFIX = (".bak",)

ROOT_PY = {
    "auto_pi_framework_review.py", "auto_pi_card_review.py",
    "card_inspector_gui.py", "precompute_all_cards.py", "refactor_equiv.py",
    "test_card_365213.py", "_tmp_bet_soul_icp.py", "_tmp_icp_decomp.py",
}


def collect_files():
    files = []
    for dirpath, dirnames, filenames in os.walk("scorer"):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn.endswith(".py") and not fn.endswith(SKIP_SUFFIX):
                files.append(os.path.join(dirpath, fn))
    for fn in ROOT_PY:
        if os.path.exists(fn):
            files.append(fn)
    # 只保留含关键词的文件
    files = [f for f in files if _needs_touch(f)]
    return files


def _needs_touch(path):
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError):
        return False
    return any(k in text for k in ("card_type", "type_val", "CardType"))


PAT_TYPEVAL = re.compile(r"\b(\w+)\.type_val\b")
PAT_CTNAME = re.compile(r"\b(\w+\.card_type)\.name\b")
PAT_EQ = re.compile(r"(\b\w+\.card_type)\s*==\s*CardType\.(MONSTER|SPELL|TRAP)\b")
PAT_NE = re.compile(r"(\b\w+\.card_type)\s*!=\s*CardType\.(MONSTER|SPELL|TRAP)\b")
PAT_IN = re.compile(r"(\b\w+\.card_type)\s+in\s+\(CardType\.(SPELL|TRAP),\s*CardType\.(SPELL|TRAP)\)")
TYPE_NEEDED = {"TYPE_MONSTER", "TYPE_SPELL", "TYPE_TRAP"}


def strip_import_token(line):
    """从 import 语句行移除 CardType token，返回 (new_line_or_None, changed)"""
    orig = line
    line = re.sub(r"\bCardType\s*,", "", line)          # "CardType, "
    line = re.sub(r",\s*CardType\b", "", line)          # ", CardType"
    line = re.sub(r"(\bimport\s+|\()\s*CardType\b", r"\1", line)  # "import CardType" / "(CardType"
    if line == orig:
        return line, False
    # 空 import 判定
    if re.match(r"^\s*from\s+\S+\s+import\s*$", line):
        return None, True
    if re.match(r"^\s*from\s+\S+\s+import\s*\(\s*\)\s*$", line):
        return None, True
    return line, True


def transform(path):
    with open(path, encoding="utf-8") as fh:
        orig_lines = fh.readlines()
    orig_text = "".join(orig_lines)

    out = []
    in_paren_import = False
    new_type_uses = set()
    stats = {"typeval": 0, "ctname": 0, "eq": 0, "ne": 0, "inn": 0, "imp": 0}

    for line in orig_lines:
        # 先做名字/字段替换（非 import 行）
        if "type_val" in line:
            nl, n = PAT_TYPEVAL.subn(lambda m: f"{m.group(1)}.card_type", line)
            if n:
                stats["typeval"] += n
                line = nl
        if ".card_type.name" in line:
            nl, n = PAT_CTNAME.subn(lambda m: f"{m.group(1)}_name", line)
            if n:
                stats["ctname"] += n
                line = nl
        if "CardType." in line:
            nl, n = PAT_EQ.subn(lambda m: f"{m.group(1)} & {m.group(2) and 'TYPE_' + m.group(2)}", line)
            if n:
                stats["eq"] += n
                line = nl
            nl, n = PAT_NE.subn(lambda m: f"not ({m.group(1)} & TYPE_{m.group(2)})", line)
            if n:
                stats["ne"] += n
                line = nl
            nl, n = PAT_IN.subn(lambda m: f"{m.group(1)} & (TYPE_{m.group(2)} | TYPE_{m.group(3)})", line)
            if n:
                stats["inn"] += n
                line = nl

        # import 语句处理
        is_import_line = bool(re.match(r"^\s*from\s+\S+\s+import", line))
        if is_import_line:
            in_paren_import = "(" in line and ")" not in line
            if "CardType" in line:
                nl, changed = strip_import_token(line)
                if nl is None:
                    stats["imp"] += 1
                    line = None
                elif changed:
                    stats["imp"] += 1
                    line = nl
        elif in_paren_import:
            if "CardType" in line:
                nl, changed = strip_import_token(line)
                if nl is None:
                    stats["imp"] += 1
                    line = None
                elif changed:
                    stats["imp"] += 1
                    line = nl
            if ")" in line:
                in_paren_import = False

        if line is None:
            continue
        out.append(line)

    new_text = "".join(out)

    # 补 TYPE_* import（仅 MONSTER/SPELL/TRAP）：只补"已使用但未 import"的
    if not path.startswith(os.path.join("scorer", "database", "card_db")):
        used = {f"TYPE_{m}" for m in re.findall(r"TYPE_(MONSTER|SPELL|TRAP)\b", new_text)}
        imported = collect_imported_names(new_text)
        need = {t for t in used if t in TYPE_NEEDED and t not in imported}
        if need:
            new_text = ensure_type_import(path, new_text, need)

    return orig_text, new_text, stats


def collect_imported_names(text):
    """收集 text 中所有 import 语句引入的名字（含多行括号）"""
    names = set()
    for m in re.finditer(r"^from\s+\S+\s+import\s*([^\n]*)", text, re.M):
        chunk = m.group(1)
        j = m.end()
        while chunk.count("(") > chunk.count(")"):
            nxt = text[j:].split("\n", 1)
            if not nxt[0]:
                break
            chunk += nxt[0]
            j += len(nxt[0]) + 1
        for tok in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", chunk):
            names.add(tok)
    return names


def ensure_type_import(path, text, need):
    lines = text.splitlines(keepends=True)
    extra = ", ".join(sorted(need))
    for idx, line in enumerate(lines):
        m = re.match(r"^(\s*from\s+database\.card_db\s+import\s*)([^\n]*)$", line)
        if not m:
            if re.match(r"^\s*(from|import)\s", line):
                lines.insert(idx, f"from database.card_db import {extra}\n")
                return "".join(lines)
            continue
        head, names = m.group(1), m.group(2).rstrip()
        if "(" in names:
            # 多行：找闭合行
            j = idx
            while j < len(lines) and ")" not in lines[j]:
                j += 1
            if j < len(lines):
                lines[j] = lines[j].replace(")", f", {extra})", 1)
                return "".join(lines)
            return text
        if names.endswith(","):
            lines[idx] = head + names + " " + extra + "\n"
        else:
            lines[idx] = head + names + ", " + extra + "\n"
        return "".join(lines)
    # 无 import：插在文件首行
    lines.insert(0, f"from database.card_db import {extra}\n")
    return "".join(lines)


def main():
    files = collect_files()
    changed_files = []
    for path in files:
        orig, new, stats = transform(path)
        if orig == new:
            continue
        changed_files.append((path, stats, orig, new))
        if APPLY:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)
    print(f"总文件 {len(files)}，改动 {len(changed_files)}")
    for path, stats, _, _ in changed_files:
        parts = [f"{k}={v}" for k, v in stats.items() if v]
        print(f"  {path}: {', '.join(parts)}")
    if not APPLY:
        print("\n(dry-run，加 --apply 写入)")


if __name__ == "__main__":
    main()
