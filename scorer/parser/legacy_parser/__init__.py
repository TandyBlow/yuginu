"""legacy_parser — 拆分包, 公开面保持不变。"""


from .cost_detect import COST_VERB_PATTERNS, detect_legacy_cost_need

from .parse_apply import legacy_parse_cost_effect, legacy_is_mandatory, apply_legacy_fallback

