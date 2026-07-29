"""split_lock_extractor.py — 把 parser/lock_extractor.py 切成 lock_extractor/ 包。

无装饰器/无注册副作用。extract_locks(190行) 是入口大函数,调用 classify_*/detect_lock_subject
/classify_self_lock/classifiy_opponent_lock/extract_post_activation_lock/_parse_* 全部 helper。
按职责分组: classify(分类+主语检测) / post_activation(后置自肃+其PATTERNS) / parse(duration+timing)
各自独立子模块; extract_locks 单独成 core 模块, 通过 sibling import 引用上面三组的函数。
init_reexports 保留全部公开名(classify_*/detect_lock_subject/classify_self_lock/classifiy_opponent_lock/
extract_locks/extract_post_activation_lock/POST_ACTIVATION_LOCK_PATTERNS)。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'lock_extractor.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'lock_extractor')

BASE = (
    "import re\n"
    "from typing import Optional\n"
    "from model.card import Lock\n"
)

# siblings: 各子模块对同包内其它子模块的引用
CLASSIFY_SIB = []  # classify_lock_from_text / detect_lock_subject 是底层,无内部依赖
POST_ACT_SIB = [
    'from .classify import classify_lock_from_text, detect_lock_subject, '
    'classifiy_opponent_lock, classify_self_lock',
]
PARSE_SIB = []  # _parse_duration/_parse_timing 互不依赖, _parse_duration_and_timing 依赖前两者(同模块)
CORE_SIB = [
    'from .classify import detect_lock_subject, classifiy_opponent_lock, classify_self_lock, classify_lock_from_text',
    'from .post_activation import extract_post_activation_lock',
    'from .parse import _parse_duration_and_timing',
]

MODULES = {
    'classify': (
        ['classify_lock_from_text', 'detect_lock_subject', 'classifiy_opponent_lock',
         'classify_self_lock'],
        CLASSIFY_SIB),
    'post_activation': (
        ['POST_ACTIVATION_LOCK_PATTERNS', 'extract_post_activation_lock'],
        POST_ACT_SIB),
    'parse': (
        ['_parse_duration', '_parse_timing', '_parse_duration_and_timing'],
        PARSE_SIB),
    'core': (
        ['extract_locks'],
        CORE_SIB),
}

INIT_REEXPORTS = {
    'classify': ['classify_lock_from_text', 'detect_lock_subject', 'classifiy_opponent_lock',
                 'classify_self_lock'],
    'post_activation': ['POST_ACTIVATION_LOCK_PATTERNS', 'extract_post_activation_lock'],
    'parse': ['_parse_duration', '_parse_timing', '_parse_duration_and_timing'],
    'core': ['extract_locks'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  init_side_effect_imports=(),
                  header_doc='由 lock_extractor.py 拆出')
