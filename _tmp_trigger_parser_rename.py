"""临时脚本：Phase C parser 端字段重命名 codemod。

Effect 的 7 个触发字段迁移为解析期私有槽（_trigger_condition 等，init=False）。
parser 目录内所有实例访问 `.trigger_condition` → `._trigger_condition` 等。
TriggerOption 实例（largest/opt/option 等）的 `.trigger_condition`（字符串字段）不迁移。
"""
import os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
PARSER_DIR = os.path.join(ROOT, "scorer", "parser")

DENYLIST_TC = {"largest", "opt", "option", "topt", "op", "o"}  # TriggerOption 实例变量
FAMILY = ("compound_trigger", "alternative_trigger", "alt_largest_window_enum",
          "trigger_constraint", "trigger_subject", "on_targeted_sub_type")


def repl_tc(m):
    var = m.group(1)
    if var in DENYLIST_TC:
        return m.group(0)
    return f"{var}._trigger_condition"


def repl_family(m):
    var, field = m.group(1), m.group(2)
    return f"{var}._{field}"


def main():
    changed = 0
    total = 0
    for root, _, fns in os.walk(PARSER_DIR):
        for fn in fns:
            if not fn.endswith(".py") or fn.endswith(".bak"):
                continue
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8") as f:
                text = f.read()
            new_text = re.sub(r"\b([a-zA-Z_]\w*)\.trigger_condition\b", repl_tc, text)
            new_text = re.sub(
                r"\b([a-zA-Z_]\w*)\.(compound_trigger|alternative_trigger|alt_largest_window_enum|trigger_constraint|trigger_subject|on_targeted_sub_type)\b",
                repl_family, new_text)
            if new_text != text:
                rel = os.path.relpath(p, ROOT)
                n = sum(1 for a, b in zip(text.split("\n"), new_text.split("\n")) if a != b)
                print(f"  {rel}: {n} line(s)")
                with open(p, "w", encoding="utf-8", newline="") as f:
                    f.write(new_text)
                changed += 1
                total += n
    print(f"renamed in {changed} files, {total} line-changes")
    # 报告剩余 .trigger_condition 引用（应为黑名单或定义）
    print("\n=== remaining .trigger_condition in parser ===")
    for root, _, fns in os.walk(PARSER_DIR):
        for fn in fns:
            if not fn.endswith(".py") or fn.endswith(".bak"):
                continue
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8") as f:
                for i, line in enumerate(f.read().split("\n"), 1):
                    if ".trigger_condition" in line and ". _trigger_condition" not in line and "._trigger_condition" not in line:
                        print(f"  {os.path.relpath(p, ROOT)}:{i}: {line.strip()}")


if __name__ == "__main__":
    main()
