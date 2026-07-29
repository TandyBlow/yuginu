"""split_template_regex.py — 把 parser/template_regex.py 切成 template_regex/ 包。

分两个子模块, 各 <200 行:
- templates.py: RegexTemplate (dataclass) + TEMPLATES (框架§2.0 主模板注册表)
- generator.py: RegexGenerator + _generator 单例 + generate_regex/match_template/
  find_templates_by_category/find_template_by_id 便利函数

generator.py 需要 from .templates import TEMPLATES, RegexTemplate (RegexGenerator 读 TEMPLATES;
find_templates_by_category 返回 list[RegexTemplate])。无注册副作用, 无 side-effect 导入。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'template_regex.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'template_regex')

BASE = (
    "import re\n"
    "from dataclasses import dataclass, field\n"
)

GEN_SIBLINGS = ['from .templates import TEMPLATES, RegexTemplate']

MODULES = {
    'templates': (
        ['RegexTemplate', 'TEMPLATES'],
        [],
    ),
    'generator': (
        ['RegexGenerator', '_generator', 'generate_regex', 'match_template',
         'find_templates_by_category', 'find_template_by_id'],
        GEN_SIBLINGS,
    ),
}

INIT_REEXPORTS = {
    'templates': ['RegexTemplate', 'TEMPLATES'],
    'generator': ['RegexGenerator', 'generate_regex', 'match_template',
                  'find_templates_by_category', 'find_template_by_id'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 template_regex.py 拆出')
