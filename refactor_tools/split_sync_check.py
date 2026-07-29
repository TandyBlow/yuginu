"""split_sync_check.py — 把 scorer/sync_check.py 切成 sync_check/ 包。

三个子模块按职责切 (避免单模块超 200 行):
- enum_doc:   SECTION_MAP / _find_section_start / extract_enum_from_doc  (文档侧枚举提取)
- enum_code:  _extract_enum_from_code_or_catalog / extract_enum_from_code  (代码侧枚举提取)
- check_cli:  check_sync / main  (差异检测 + CLI 入口)

跨模块调用:
- enum_code._extract_enum_from_code_or_catalog 调 extract_enum_from_code (同模块, 无 sibling)
- check_cli.check_sync 调 extract_enum_from_doc (enum_doc) +
  _extract_enum_from_code_or_catalog / extract_enum_from_code (enum_code) → sibling import
- check_cli.main 调 check_sync (同模块, 无 sibling)

__init__.py 保持公开面 (check_sync, extract_enum_from_doc, extract_enum_from_code, main, SECTION_MAP)。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'sync_check.py')
PKG = os.path.join(ROOT, 'scorer', 'sync_check')

# 源文件顶层 import 原样复制到每个子模块
BASE = (
    "import re\n"
    "import sys\n"
    "import os\n"
    "from collections import defaultdict\n"
)

# check_sync 跨模块调用 enum_doc + enum_code 的函数 → sibling imports
SIB_CHECK_CLI = [
    "from .enum_doc import extract_enum_from_doc",
    "from .enum_code import (_extract_enum_from_code_or_catalog, extract_enum_from_code)",
]

MODULES = {
    'enum_doc': (
        ['SECTION_MAP', '_find_section_start', 'extract_enum_from_doc'],
        [],
    ),
    'enum_code': (
        ['_extract_enum_from_code_or_catalog', 'extract_enum_from_code'],
        [],
    ),
    'check_cli': (
        ['check_sync', 'main'],
        SIB_CHECK_CLI,
    ),
}

INIT_REEXPORTS = {
    'enum_doc': ['SECTION_MAP', 'extract_enum_from_doc'],
    'enum_code': ['extract_enum_from_code'],
    'check_cli': ['check_sync', 'main'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 sync_check.py 拆出')
