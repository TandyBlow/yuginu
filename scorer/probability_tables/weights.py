"""weights — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost

WEIGHTS_WITH_OPPONENT = [0.20, 0.25, 0.30, 0.15, 0.10]   # D₁~D₅


WEIGHTS_WITHOUT_OPPONENT = [0.235, 0.294, 0.353, 0, 0.118]

# ===== timing_word 乘数 =====


ICP_SCALE_FACTOR = 1.0

# ICP 未缩放 raw 值的下限:ACC 低价值折扣路径消费(scoring/acc/_isd_calc、eff._calculate_icp_raw)。
# score_card 传入 EFF 的 raw 无此下限——两条路径语义不同,勿在此"统一"。
ICP_RAW_FLOOR = 0.5

# §9.6: 同名卡1回合1次 expected uses — 已迁至 utils.py
from utils import expected_uses_per_turn, resolve_unknown_atk  # noqa: F401 — 后向兼容

# §9.7: ATK/DEF='?' 处理 — 已迁至 utils.py (见上方 import)

# ===== 附录A: 三语正则库 ====
# 已迁移至 parser/regex_library.py
from parser.regex_library import REGEX_ZH, REGEX_EN, REGEX_JP, get_regex  # noqa: F401 — 后向兼容

# §6.4: 概率期望阈值
