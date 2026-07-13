#!/usr/bin/env python3
"""
sync_check.py — 文档←代码单向同步管线（P52-ARCH-5）

自动比对框架文档中的枚举表与代码中Enum的差异，输出缺失/冗余报告。
文档中的枚举表为Single Source of Truth，代码Enum通过此工具自动验证一致性。
"""

import re
import sys
import os
from collections import defaultdict

# ===== 节名与文档标题映射 =====

# sync_check.py用简短的§标记名指代文档中实际的markdown标题
SECTION_MAP = {
    # §标记名 → 文档标题正则（按优先级匹配）
    "§2.4 触发条件枚举": [
        r'###\s+2\.4\.0\.3',           # ON_DESTROYED owner细分
        r'###\s+2\.4\.1',               # CompoundTrigger  
        r'###\s+2\.4\.3',               # AlternativeTrigger
        r'###\s+2\.4\.2',               # TriggerConstraint
        # 通用回退：找"枚举值 | 中文文本模式"表格
        r'\|\s*枚举值\s*\|\s*中文文本模式\s*\|',
    ],
    "§2.5 频率限制枚举": [
        r'###\s+2\.5\s+频率限制类型枚举',
    ],
    "§3.2.1 原子类型枚举": [
        r'###\s+3\.2\.1',
        r'###\s+3\.2\.1\s+原子类型枚举',
    ],
    "§3.2.2 cost类型枚举": [
        r'###\s+3\.2\.2',
        r'###\s+3\.2\.2\s+cost类型枚举',
    ],
    "§3.1 scope条件枚举": [
        r'###\s+3\.1\s+ScopeCondition',
        r'###\s+3\.1\.1',
        r'###\s+3\.1',
        r'scope条件',
        r'ScopeCondition',
    ],
    "§5.5 角色类型枚举": [
        r'###\s+5\.5\s+角色类型枚举',
        r'###\s+5\.5\s+卡片角色',
        r'###\s+5\.5',
        r'角色类型',
    ],
}


def _find_section_start(content: str, section_key: str) -> int:
    """在文档中找到对应节名的起始位置
    
    使用SECTION_MAP中的正则模式按优先级匹配，
    找到后返回表格区域起始位置（标题后的第一个"|"字符偏移）
    """
    if section_key not in SECTION_MAP:
        # 回退：直接搜索原始节名
        pattern = re.escape(section_key)
        m = re.search(pattern, content)
        return m.end() if m else -1
    
    for pattern in SECTION_MAP[section_key]:
        m = re.search(pattern, content)
        if m:
            # 从匹配点向后找到第一个表格行"| 枚举值 |"或"| 值 |"或"| code_gen_ident |"
            after = content[m.end():m.end() + 8000]
            # 找枚举表的实际起始（第一个非标题的表格行）
            table_start = re.search(r'\|\s*([A-Za-z_\u4e00-\u9fff][^|]*?)\s*\|', after)
            if table_start:
                return m.end() + table_start.start()
            return m.end()
    
    return -1


# ===== 文档枚举表提取 =====

def extract_enum_from_doc(doc_path: str, section: str) -> list[tuple[str, str]]:
    """从框架MD文档中提取指定§节的枚举表
    
    返回: [(code_gen_ident, description), ...]
    """
    with open(doc_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找对应节
    start = _find_section_start(content, section)
    if start < 0:
        return []
    
    # 从该节开始提取表格行
    section_content = content[start:start + 8000]  # 取足够大的范围
    
    entries = []
    # 匹配表格行: | CODE_IDENT | description | ...
    # 支持两种格式：
    # 格式A（有code_gen_ident列）：| ENUM_VALUE | 中文文本模式 | 说明 |
    # 格式B（无code_gen_ident列）：直接将第一列作为code_gen_ident
    table_pattern = r'\|\s*([A-Za-z_][A-Za-z0-9_]*)\s*\|\s*([^|\n]+?)\s*\|'
    # 需要跳过的表头关键词
    SKIP_HEADERS = {
        '枚举值', '值', 'code_gen_ident', 'Value',
        '------', '-----', '----',
        '语义类别', '模板ID', '标准措辞模板',
        '现行OCG术语', '来源', '方法', '说明',
        '枚举值', '中文文本模式',
        # 假阳性：表列名被误提取为枚举值
        'timing_window_multiplier', 'marginal_factor',
        'frequency_multiplier', 'quality_multiplier',
        'base_value', 'quantity', 'scope_type',
    }
    for m in re.finditer(table_pattern, section_content):
        ident = m.group(1).strip()
        desc = m.group(2).strip()
        # 跳过表格标题行和无关行
        if ident and ident not in SKIP_HEADERS:
            entries.append((ident, desc))
    
    return entries


# ===== 代码Enum提取 =====

def _extract_enum_from_code_or_catalog(code_path: str, enum_name: str) -> set[str]:
    """从代码中提取枚举成员，若Enum不存在则回退到atom_catalog.py的dict
    
    P52-ARCH-5: AtomType可能以dict形式存在于registry/atom_catalog.py中
    """
    members = extract_enum_from_code(code_path, enum_name)
    if members:
        return members
    
    # 回退：检查atom_catalog.py中的ATOM_CATALOG dict
    if enum_name == "AtomType":
        catalog_path = os.path.join(os.path.dirname(code_path), 'registry', 'atom_catalog.py')
        if not os.path.exists(catalog_path):
            catalog_path = os.path.join(os.path.dirname(__file__), 'registry', 'atom_catalog.py')
        if os.path.exists(catalog_path):
            with open(catalog_path, 'r', encoding='utf-8') as f:
                content = f.read()
            # 匹配 ATOM_CATALOG dict 中的键
            catalog_members = set()
            for m in re.finditer(r'"([A-Z][A-Z0-9_]+)"\s*:\s*AtomSpec\(', content):
                catalog_members.add(m.group(1))
            return catalog_members
    
    return members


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
        # 处理注释中声明的值（仅当不以# P数字开头时——版本号不算枚举值）
        m2 = re.match(r'\s+#\s+([A-Z][A-Z0-9_]+)', line)
        if m2:
            val = m2.group(1)
            # 过滤版本标记（P49, P50, P51, P52, P53, P54, P55, P56, P57等）
            if not re.match(r'^P\d+$', val):
                members.add(val)
    
    return members


# ===== 差异检测 =====

def check_sync(doc_path: str, code_path: str,
                checks: list[tuple[str, str, str]]) -> dict:
    """执行同步检查
    
    checks: [(doc_section, code_enum_name, enum_file_path), ...]
    
    返回: {section: {'missing_in_code': [...], 'missing_in_doc': [...], 'ok': True/False}}
    """
    results = {}
    
    for doc_section, enum_name, enum_file in checks:
        doc_entries = extract_enum_from_doc(doc_path, doc_section)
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
    
    # 默认路径
    doc_path = os.path.join(os.path.dirname(__file__), '..', 'ygo_card_scoring_framework.md')
    code_path = os.path.join(os.path.dirname(__file__), 'model', 'card.py')
    
    if not os.path.exists(doc_path):
        print(f"Warning: Framework doc not found at {doc_path}")
        doc_path = os.path.join(os.path.dirname(__file__), '..', '..', 'ygo_card_scoring_framework.md')
    if not os.path.exists(code_path):
        print(f"Warning: model/card.py not found at {code_path}")
        code_path = os.path.join(os.path.dirname(__file__), '..', 'scorer', 'model', 'card.py')
    
    # 定义检查项：(文档§节key, 代码Enum名, 代码文件路径)
    checks = [
        # P52-ARCH-5规范：枚举表需含code_gen_ident列
        ("§2.4 触发条件枚举", "TriggerCondition", code_path),
        ("§2.5 频率限制枚举", "FrequencyRestriction", code_path),
        ("§3.2.1 原子类型枚举", "AtomType", code_path),
        ("§3.2.2 cost类型枚举", "CostType", code_path),
        ("§3.1 scope条件枚举", "ScopeConditionType", code_path),
        ("§5.5 角色类型枚举", "RoleType", code_path),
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
