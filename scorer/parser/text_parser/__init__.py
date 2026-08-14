"""text_parser — 拆分包, 公开面保持不变。"""


from ._core import segment_card
# deprecated 兼容别名：遗留 _tmp_*.py 一次性脚本仍 import segment_effects，迁移后删除
segment_effects = segment_card

