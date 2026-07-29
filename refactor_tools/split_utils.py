"""split_utils.py — 把 scorer/utils.py 切成 utils/ 包。

纯结构重构, 拆为两个子模块:
- norm.py: 归一化/clamp/统计归一化相关数值助手 (lookup_norm 被 get_atk/get_def
  调用, 必须同模块; get_*_normalized 内部用函数级 from probability_tables import)。
- cost.py: 可变费用/折扣/中点消歧/?-ATK 解析/期望使用次数/解放估算 助手。
  _STAT_FUNC_TO_TYPE 仅被 estimate_tributes_for_threshold 使用, 必须同模块。

公开面 (13 个名字) 经 __init__.py 重导出, 保持 `from utils import X` 不变。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'utils.py')
PKG = os.path.join(ROOT, 'scorer', 'utils')

# 顶层 import: 源文件仅 `import re` (函数内 re import 与 probability_tables 延迟 import
# 各自留在函数体内)。
BASE = "import re\n"

MODULES = {
    'norm': (
        [
            'estimate_variable_cost',
            'converge_factor_for_threshold',
            'clamp',
            'normalize_to_range',
            'lookup_norm',
            'get_atk_normalized',
            'get_def_normalized',
            'get_level_normalized',
        ],
        [],  # 无 sibling import: lookup_norm 与 get_*_normalized 同模块
    ),
    'cost': (
        [
            'composite_discount',
            'resolve_mid_dot',
            'resolve_unknown_atk',
            'expected_uses_per_turn',
            '_STAT_FUNC_TO_TYPE',
            'estimate_tributes_for_threshold',
        ],
        [],  # 无 sibling import: _STAT_FUNC_TO_TYPE 与 estimate_tributes_for_threshold 同模块
    ),
}

INIT_REEXPORTS = {
    'norm': [
        'estimate_variable_cost',
        'converge_factor_for_threshold',
        'clamp',
        'normalize_to_range',
        'lookup_norm',
        'get_atk_normalized',
        'get_def_normalized',
        'get_level_normalized',
    ],
    'cost': [
        'composite_discount',
        'resolve_mid_dot',
        'resolve_unknown_atk',
        'expected_uses_per_turn',
        'estimate_tributes_for_threshold',
    ],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 utils.py 拆出')
