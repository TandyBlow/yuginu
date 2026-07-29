"""split_regex_library.py — 把 parser/regex_library.py 切成 regex_library/ 包。

数据重型文件(三语正则表)。按职责拆 2 个子模块(<200 行):
  zh_patterns:  REGEX_ZH (中文正则表, 140 行)
  en_jp_amp:    REGEX_EN/REGEX_JP + PATTERN_OPPONENT_AMPLIFICATION/
                PATTERN_SELF_GY_AMPLIFICATION/PATTERN_LP_AMPLIFICATION + get_regex
get_regex 引用 REGEX_ZH/EN/JP, 但 ZH 在另一子模块 -> 给 en_jp_amp 加 sibling 导入 ZH。
公开面保持不变: REGEX_ZH/REGEX_EN/REGEX_JP/get_regex + 三个 PATTERN_* (text_parser 等下游用)。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'regex_library.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'regex_library')

BASE = "import re\n"

# en_jp_amp 的 get_regex 引用 REGEX_ZH, 而 ZH 在 zh_patterns 子模块 -> sibling 导入
ENJP_SIB = ['from .zh_patterns import REGEX_ZH']

MODULES = {
    'zh_patterns': (
        ['REGEX_ZH'],
        [],
    ),
    'en_jp_amp': (
        ['PATTERN_OPPONENT_AMPLIFICATION', 'PATTERN_SELF_GY_AMPLIFICATION',
         'PATTERN_LP_AMPLIFICATION', 'REGEX_EN', 'REGEX_JP', 'get_regex'],
        ENJP_SIB,
    ),
}

INIT_REEXPORTS = {
    'zh_patterns': ['REGEX_ZH'],
    'en_jp_amp': ['REGEX_EN', 'REGEX_JP', 'get_regex',
                  'PATTERN_OPPONENT_AMPLIFICATION', 'PATTERN_SELF_GY_AMPLIFICATION',
                  'PATTERN_LP_AMPLIFICATION'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 regex_library.py 拆出')
