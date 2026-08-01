"""enum_code — 由 sync_check.py 拆出"""

import re
import sys
import os
from collections import defaultdict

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
                # 过滤节分隔注释（如 `# LP ──`）：token 后紧跟 ─/-/— 分隔符的是小节头注释，非枚举成员
                after = line[m2.end():]
                if re.match(r'^\s*[─\-—]', after):
                    continue
                members.add(val)
    
    return members


# ===== 差异检测 =====
