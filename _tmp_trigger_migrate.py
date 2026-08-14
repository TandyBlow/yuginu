"""临时脚本：Phase B 消费方迁移 codemod（trigger_condition → get_trigger_condition 原子读取）

只处理消费方文件（scoring/synergy/aggregator/coherence + 根脚本），parser 内部字段读取
留到 Phase C。两类替换：
  1. <var>.trigger_condition → get_trigger_condition(<var>)   （opt/option 黑名单：TriggerOption 字符串字段）
  2. <var>.(compound_trigger|alternative_trigger|alt_largest_window_enum|trigger_constraint|trigger_subject|on_targeted_sub_type)
     → get_trigger_decl(<var>).<field>                        （空安全：get_trigger_decl 无原子返回空 TriggerDecl）

所有替换记录到日志，改完输出 diff 供人工复核。
"""
import os, sys, io, re, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))

DENYLIST = {"opt", "option", "topt", "op"}  # TriggerOption 实例变量名（.trigger_condition 是 str 字段）
FAMILY_FIELDS = ("compound_trigger", "alternative_trigger", "alt_largest_window_enum",
                 "trigger_constraint", "trigger_subject", "on_targeted_sub_type")

# 目标文件（消费方；parser 内部 + .bak 排除）
CONSUMER_DIRS = ("scorer/scoring", "scorer/synergy", "scorer/probability_tables")
EXTRA_FILES = ["scorer/audit_parser.py", "scorer/main.py", "scorer/scan_anomalies.py",
               "scorer/_tmp_syn_diag.py", "refactor_equiv.py"]


def collect_targets():
    files = set()
    for d in CONSUMER_DIRS:
        for root, _, fns in os.walk(os.path.join(ROOT, d)):
            for fn in fns:
                if fn.endswith(".py") and not fn.startswith("__"):
                    files.add(os.path.join(root, fn))
    for f in EXTRA_FILES:
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            files.add(p)
    # 只保留含触发字段引用的文件
    out = []
    for p in sorted(files):
        try:
            with open(p, encoding="utf-8") as f:
                t = f.read()
        except Exception:
            continue
        if ".trigger_condition" in t or ".alternative_trigger" in t or ".compound_trigger" in t \
           or ".trigger_constraint" in t or ".trigger_subject" in t or ".alt_largest_window_enum" in t \
           or ".on_targeted_sub_type" in t:
            out.append(p)
    return out


def repl_tc(m):
    var = m.group(1)
    if var in DENYLIST:
        return m.group(0)
    return f"get_trigger_condition({var})"


def repl_family(m):
    var, field = m.group(1), m.group(2)
    if var in DENYLIST:
        return m.group(0)
    return f"get_trigger_decl({var}).{field}"


def migrate(text: str) -> tuple[str, list[str]]:
    """返回 (新文本, 变更行号日志)。"""
    logs = []
    lines = text.split("\n")
    for i, line in enumerate(lines):
        orig = line
        # 1. trigger_condition
        line = re.sub(r"\b([a-zA-Z_]\w*)\.trigger_condition\b", repl_tc, line)
        # 2. 家族字段
        line = re.sub(r"\b([a-zA-Z_]\w*)\.(compound_trigger|alternative_trigger|alt_largest_window_enum|trigger_constraint|trigger_subject|on_targeted_sub_type)\b",
                      repl_family, line)
        if line != orig:
            logs.append(f"  L{i+1}: {orig.strip()} -> {line.strip()}")
        lines[i] = line
    return "\n".join(lines), logs


def main():
    targets = collect_targets()
    print(f"targets: {len(targets)} files")
    total_repl = 0
    for p in targets:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        new_text, logs = migrate(text)
        if new_text != text:
            rel = os.path.relpath(p, ROOT)
            print(f"\n=== {rel} ({len(logs)} changes) ===")
            for l in logs:
                print(l)
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            total_repl += len(logs)
    print(f"\ntotal replacements: {total_repl}")
    # 剩余未迁移的 .trigger_condition 引用（应只有 parser 内部 / opt 黑名单 / 新 helper）
    print("\n=== remaining .trigger_condition in consumer files ===")
    r = subprocess.run(["python", "-c", "pass"], capture_output=True)
    for p in targets:
        with open(p, encoding="utf-8") as f:
            t = f.read()
        for i, line in enumerate(t.split("\n"), 1):
            if ".trigger_condition" in line or ".compound_trigger" in line or ".alternative_trigger" in line \
               or ".trigger_constraint" in line or ".trigger_subject" in line or ".on_targeted_sub_type" in line:
                print(f"  {os.path.relpath(p, ROOT)}:{i}: {line.strip()}")


if __name__ == "__main__":
    main()
