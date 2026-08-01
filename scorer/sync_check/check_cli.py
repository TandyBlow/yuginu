"""check_cli — 由 sync_check.py 拆出"""

import re
import sys
import os
from collections import defaultdict

from .enum_doc import extract_enum_from_doc
from .enum_code import (_extract_enum_from_code_or_catalog, extract_enum_from_code)

def check_sync(doc_path: str, code_path: str,
                checks: list[tuple[str, str, str, str]]) -> dict:
    """执行同步检查

    checks: [(doc_section, code_enum_name, enum_file_path, doc_file_path), ...]
    doc_path / code_path 为回退路径：doc_file / enum_file 缺失时使用。

    返回: {section: {'missing_in_code': [...], 'missing_in_doc': [...], 'ok': True/False}}
    """
    results = {}

    for doc_section, enum_name, enum_file, doc_file in checks:
        doc_entries = extract_enum_from_doc(doc_file, doc_section)
        # 尝试从指定文件提取枚举，若为空则回退到atom_catalog
        actual_file = enum_file if os.path.exists(enum_file) else code_path
        code_members = _extract_enum_from_code_or_catalog(actual_file, enum_name)
        if not code_members:
            # 回退到标准提取
            code_members = extract_enum_from_code(actual_file, enum_name)
        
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

    # 拆分后的框架文档文件（Phase A：framework/ 各维度独立文件）
    doc_parser = os.path.join(os.path.dirname(__file__), '..', '..', 'framework', 'parser.md')
    doc_icp    = os.path.join(os.path.dirname(__file__), '..', '..', 'framework', 'icp.md')
    doc_syn    = os.path.join(os.path.dirname(__file__), '..', '..', 'framework', 'syn.md')
    # 代码枚举文件（具体 _enums_*.py，非目录；extract_enum_from_code 直接 open 该文件）
    enum_trigger = os.path.join(os.path.dirname(__file__), '..', 'model', 'card', '_enums_trigger.py')
    enum_base    = os.path.join(os.path.dirname(__file__), '..', 'model', 'card', '_enums_base.py')
    enum_atom    = os.path.join(os.path.dirname(__file__), '..', 'model', 'card', '_enums_atom.py')
    enum_cost    = os.path.join(os.path.dirname(__file__), '..', 'model', 'card', '_enums_cost.py')
    enum_scope   = os.path.join(os.path.dirname(__file__), '..', 'model', 'card', '_enums_scope.py')

    # 定义检查项：(文档§节key, 代码Enum名, 代码文件路径, 文档文件路径)
    checks = [
        # P52-ARCH-5规范：枚举表需含code_gen_ident列
        ("§2.4 触发条件枚举", "TriggerCondition", enum_trigger, doc_parser),
        ("§2.5 频率限制枚举", "FrequencyRestriction", enum_base, doc_parser),
        ("§3.2.1 原子类型枚举", "AtomType", enum_atom, doc_icp),
        ("§3.2.2 cost类型枚举", "CostType", enum_cost, doc_icp),
        ("§3.1 scope条件枚举", "ScopeConditionType", enum_scope, doc_icp),
        ("§5.5 角色类型枚举", "RoleType", enum_scope, doc_syn),
    ]

    # 任一框架文档缺失则优雅跳过（保持原 graceful-skip 行为）
    missing_docs = [d for d in (doc_parser, doc_icp, doc_syn) if not os.path.exists(d)]
    if missing_docs:
        print("Cannot find required framework doc file(s). Skipping sync check.")
        for d in missing_docs:
            print(f"  doc:  {d}")
        sys.exit(0)

    results = check_sync(doc_parser, enum_trigger, checks)
    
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
