"""synergy/combo_search/ — §8 Combo 发现机制（因果图 BFS 搜索）。

由原 combo_search.py(918行) 按 §5 规范拆分为包：
  state    — 游戏状态与数据类
  atoms    — atom 类型 / scope 匹配 helper
  cost     — cost 支付判定
  classify — Starter/Extender/Handtrap 分类 + 检索范围
  moves    — 合法移动生成（公开API + BFS内部）
  scoring  — 终场质量 / 阻抗 / 一致性 / combo bonus
  search   — BFS combo 搜索入口
  apply    — 操作描述→状态转换

外部 import 零改动：本 __init__ re-export 原 22 个公开符号。
"""
from .state import (
    Phase,
    TrapInput, TrapOutput,
    CardInput, CardOutput,
    GameState, ComboPath,
    ComboSearchResult,
)
from .atoms import (
    has_atom_type,
    has_any_atom_type,
)
from .cost import can_pay_cost
from .classify import (
    resolve_search_scope,
    classify_starters,
    classify_extenders,
    classify_handtraps,
)
from .moves import generate_legal_moves
from .search import search_combos
from .scoring import (
    is_end_board,
    calculate_path_consistency,
    calculate_end_board_quality,
    combo_bonus_for_card,
)
from .apply import apply_move

__all__ = [
    "Phase",
    "TrapInput", "TrapOutput",
    "CardInput", "CardOutput",
    "GameState", "ComboPath",
    "ComboSearchResult",
    "generate_legal_moves",
    "search_combos",
    "has_atom_type",
    "has_any_atom_type",
    "can_pay_cost",
    "resolve_search_scope",
    "classify_starters",
    "classify_extenders",
    "classify_handtraps",
    "is_end_board",
    "calculate_path_consistency",
    "calculate_end_board_quality",
    "apply_move",
    "combo_bonus_for_card",
]
