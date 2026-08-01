#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 framework/icp.md §3.2.1 目录的「留白」标记是否真实。

2026-08-02 假留白回填后的守护脚本：目录里标「留白」= 框架与代码均无值。
本脚本对每个留白行查代码（atom_catalog / lock_penalties / atom_extractor / atom_missing /
cost_extractor），发现代码里有值 → 判定为假留白，报错退出 1。

真留白白名单：已知文档与代码都无值的原子（如 SELF_LP_PAYMENT），需人工确认后加入。

用法：python refactor_tools/check_blank_catalog.py
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICP = os.path.join(REPO, 'framework', 'icp.md')

# 真留白白名单（文档与代码均无值，待补设计）
TRUE_BLANKS = {'SELF_LP_PAYMENT'}


def _scan_atom_catalog():
    hits = set()
    for root, _, files in os.walk(os.path.join(REPO, 'scorer', 'registry', 'atom_catalog')):
        for fn in files:
            if not fn.endswith('.py'):
                continue
            for line in open(os.path.join(root, fn), encoding='utf-8', errors='replace'):
                if re.search(r'AtomSpec\(', line):
                    m = re.match(r'\s*"([A-Z][A-Z_0-9]+)"\s*:\s*AtomSpec\(', line)
                    if m:
                        hits.add(m.group(1))
    return hits


def _scan_lock_penalties():
    hits = set()
    p = os.path.join(REPO, 'scorer', 'probability_tables', 'lock_penalties.py')
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            for m in re.finditer(r'"([A-Z][A-Z_0-9]+)"\s*:\s*-?[\d.]+', line):
                hits.add(m.group(1))
    return hits


def _scan_extractors():
    """AtomEffect(type=..., base_value=...) 与 options.append(("SYM", N)) 与 (r'..', "SYM", N)"""
    hits = set()
    dirs = [os.path.join(REPO, 'scorer', 'parser', 'atom_extractor'),
            os.path.join(REPO, 'scorer', 'parser', 'atom_missing'),
            os.path.join(REPO, 'scorer', 'parser', 'cost_extractor')]
    pats = [
        re.compile(r'type\s*=\s*[\'"]([A-Z][A-Z_0-9]+)[\'"]\s*,\s*base_value\s*=\s*-?[\d.]+'),
        re.compile(r'options\.append\(\s*\(\s*["\']([A-Z][A-Z_0-9]+)["\']\s*,\s*-?[\d.]+'),
        re.compile(r'\(r\'[^\']*\'[^,]*,\s*["\']([A-Z][A-Z_0-9]+)["\']\s*,\s*-?[\d.]+\)'),
    ]
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fn in files:
                if not fn.endswith('.py'):
                    continue
                for line in open(os.path.join(root, fn), encoding='utf-8', errors='replace'):
                    for pat in pats:
                        for m in pat.finditer(line):
                            hits.add(m.group(1))
    return hits


def main():
    code_values = _scan_atom_catalog() | _scan_lock_penalties() | _scan_extractors()

    blanks = []
    for i, line in enumerate(open(ICP, encoding='utf-8'), 1):
        if not line.startswith('|') or '留白' not in line:
            continue
        m = re.match(r'\|\s*([A-Z][A-Z_0-9]+)\s*\|', line)
        if m:
            blanks.append((i, m.group(1), line.strip()))

    false_blanks = []
    for ln, sym, text in blanks:
        if sym in TRUE_BLANKS:
            continue
        if sym in code_values:
            false_blanks.append((ln, sym, text))

    if false_blanks:
        print(f"发现 {len(false_blanks)} 个假留白（代码有值但目录标留白）：")
        for ln, sym, text in false_blanks:
            print(f"  icp.md:{ln} {sym}")
        print(f"\n修复：将目录该行改引代码值（见 docs/tasks/framework-fuzz-audit.md 回填规范），"
              f"或确认为真留白后加入 TRUE_BLANKS。")
        return 1

    print(f"校验通过：{len(blanks)} 个留白行均为真留白（代码无值）。")
    return 0


if __name__ == '__main__':
    sys.exit(main())
