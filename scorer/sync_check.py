#!/usr/bin/env python3
"""
sync_check.py — 文档←代码单向同步管线（P52-ARCH-5）

自动比对框架文档中的枚举表与代码中Enum的差异，输出缺失/冗余报告。
文档中的枚举表为Single Source of Truth，代码Enum通过此工具自动验证一致性。
"""

import re
import sys
from collections import defaultdict

# ===== 文档枚举表提取 =====

def extract_enum_from_doc(doc_path: str, section: str) -> list[tuple[str, str]]:
    """从框架MD文档中提取指定§节的枚举表
    
    返回: [(code_gen_ident, description), ...]
    """
    with open(doc_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找对应节
    section_pattern = re.escape(section)
    section_match = re.search(rf'{section_pattern}', content)
    if not section_match:
        return []
    
    # 从该节开始提取表格行
    start = section_match.end()
    section_content = content[start:start + 5000]  # 取足够大的范围
    
    entries = []
    # 匹配表格行: | code_gen_ident | description | ...
    table_pattern = r'\|\s*([A-Za-z_][A-Za-z0-9_]*)\s*\|\s*([^|\n]+?)\s*\|'
    for m in re.finditer(table_pattern, section_content):
        ident = m.group(1).strip()
        desc = m.group(2).strip()
        if ident and ident not in ('enum', '值', 'code_gen_ident', 'Value'):
            entries.append((ident, desc))
    
    return entries


# ===== 代码Enum提取 =====

def extract_enum_from_code(code_path: str, enum_name: str) -> set[str]:
    """从Python代码中提取指定Enum的成员名"""
    with open(code_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找enum定义
    pattern = rf'class {re.escape(enum_name)}\(Enum\):.*?(?=\nclass |\n@dataclass|\n# =|$)' 
    enum_match = re.search(pattern, content, re.DOTALL)
    if not enum_match:
        return set()
    
    enum_content = enum_match.group(0)
    members = set()
    for line in enum_content.split('\n'):
        m = re.match(r'\s+([A-Z][A-Z0-9_]+)\s*=', line)
        if m:
            members.add(m.group(1))
        # 处理注释中声明的值
        m2 = re.match(r'\s+#\s+([A-Z][A-Z0-9_]+)', line)
        if m2:
            members.add(m2.group(1))
    
    return members


# ===== 差异检测 =====

def check_sync(doc_path: str, code_path: str,
                checks: list[tuple[str, str]]) -> dict:
    """执行同步检查
    
    checks: [(doc_section, code_enum_name), ...]
    
    返回: {section: {'missing_in_code': [...], 'missing_in_doc': [...], 'ok': True/False}}
    """
    results = {}
    
    for doc_section, enum_name in checks:
        doc_entries = extract_enum_from_doc(doc_path, doc_section)
        code_members = extract_enum_from_code(code_path, enum_name)
        
        doc_idents = {ident for ident, _ in doc_entries}
        
        missing_in_code = doc_idents - code_members
        missing_in_doc = code_members - doc_idents
        
        # 尝试小写匹配（文档可能使用不同大小写）
        code_lower = {m.lower() for m in code_members}
        doc_lower = {d.lower() for d in doc_idents}
        missing_in_code_lower = doc_lower - code_lower
        missing_in_doc_lower = code_lower - doc_lower
        
        results[doc_section] = {
            'doc_entries': len(doc_entries),
            'code_entries': len(code_members),
            'missing_in_code': list(missing_in_code),
            'missing_in_doc': list(missing_in_doc),
            'ok': len(missing_in_code) == 0 and len(missing_in_doc) == 0,
        }
    
    return results


# ===== 主入口 =====

def main():
    """默认检查TriggerCondition、FrequencyRestriction、ScopeCondition等枚举
    P52-ARCH-5: 输出 sync_report.json 供CI审查
    """
    import os
    import json
    
    # 默认路径
    doc_path = os.path.join(os.path.dirname(__file__), '..', 'ygo_card_scoring_framework.md')
    code_path = os.path.join(os.path.dirname(__file__), 'model', 'card.py')
    
    if not os.path.exists(doc_path):
        print(f"Warning: Framework doc not found at {doc_path}")
        doc_path = os.path.join(os.path.dirname(__file__), '..', '..', 'ygo_card_scoring_framework.md')
    if not os.path.exists(code_path):
        print(f"Warning: model/card.py not found at {code_path}")
        code_path = os.path.join(os.path.dirname(__file__), '..', 'scorer', 'model', 'card.py')
    
    # 定义检查项：(文档§节, 代码Enum名)
    checks = [
        # P52-ARCH-5规范：枚举表需含code_gen_ident列
        ("§2.4 触发条件枚举", "TriggerCondition"),
        ("§2.5 频率限制枚举", "FrequencyRestriction"),
        ("§3.2.1 原子类型枚举", "AtomEffect"),  # ATOM_CATALOG keys
        ("§3.2.2 cost类型枚举", "CostAtom"),     # COST_* types
        ("§3.1 scope条件枚举", "ScopeCondition"),
        ("§5.5 角色类型枚举", "role_scores"),    # classify_roles_full
    ]
    
    if not os.path.exists(doc_path) or not os.path.exists(code_path):
        print("Cannot find required files. Skipping sync check.")
        print(f"  doc:  {doc_path}")
        print(f"  code: {code_path}")
        sys.exit(0)
    
    results = check_sync(doc_path, code_path, checks)
    
    # 生成JSON报告 (P52-ARCH-5)
    json_report = {
        "generated_at": __import__('datetime').datetime.now().isoformat(),
        "checks": [],
    }
    
    all_ok = True
    for section, result in results.items():
        status = 'OK' if result['ok'] else 'MISMATCH'
        print(f"\n[{status}] {section}")
        print(f"  doc_entries: {result['doc_entries']}, code_entries: {result['code_entries']}")
        if result['missing_in_code']:
            print(f"  MISSING_IN_CODE: {result['missing_in_code'][:10]}{'...' if len(result['missing_in_code']) > 10 else ''}")
        if result['missing_in_doc']:
            print(f"  MISSING_IN_DOC: {result['missing_in_doc'][:10]}{'...' if len(result['missing_in_doc']) > 10 else ''}")
        if not result['ok']:
            all_ok = False
        
        json_report["checks"].append({
            "section": section,
            "status": "ok" if result['ok'] else "mismatch",
            "doc_entries": result['doc_entries'],
            "code_entries": result['code_entries'],
            "missing_in_code": result['missing_in_code'],
            "missing_in_doc": result['missing_in_doc'],
        })
    
    # 写入sync_report.json
    report_path = os.path.join(os.path.dirname(__file__), 'sync_report.json')
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(json_report, f, indent=2, ensure_ascii=False)
    print(f"\nSync report written to: {report_path}")
    
    if all_ok:
        print("\nAll checks passed — doc and code are in sync.")
    else:
        print("\nSome checks failed — see above for details.")
    
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
