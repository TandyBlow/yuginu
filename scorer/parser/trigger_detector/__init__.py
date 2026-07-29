"""trigger_detector — 拆分包, 公开面保持不变。"""


from ._registry import detect_trigger, detect_rule_declaration, trigger_constraint, QUICK_EFFECT_PATTERNS, TriggerRule, ConstraintRule, register_rule, register_constraint

from .effect_attributes import spell_speed, timing_word, is_mandatory, is_quick_effect, targeting

from .frequency import frequency

from .compound_trigger import classify_trigger_subject, restriction_duration, build_compound_trigger

from .alternative_trigger import build_alternative_trigger

from .effect_parsing import parse_effect_parts

from . import rules_passive_stat  # 触发注册副作用

from . import rules_passive_combat  # 触发注册副作用

from . import rules_passive_material  # 触发注册副作用

from . import rules_passive_restrict  # 触发注册副作用

from . import rules_cardtype  # 触发注册副作用

from . import rules_passive_generic  # 触发注册副作用

from . import rules_event_a  # 触发注册副作用

from . import rules_leave_field  # 触发注册副作用

from . import rules_ignition  # 触发注册副作用

from . import constraint_rules_a  # 触发注册副作用

from . import constraint_rules_b  # 触发注册副作用

from . import constraint_rules_c  # 触发注册副作用

