"""aggregator — 拆分包, 公开面保持不变。"""


from .score_card import score_card

from .score_deck import score_deck

# 2026-10-02: score_all_cards_iteratively（iterative.py）删除——全仓库无调用者，
# score_card docstring 声称的"定点迭代收敛"从未启用，真实管线为单遍 score_deck。
