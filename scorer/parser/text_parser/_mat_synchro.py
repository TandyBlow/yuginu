"""_mat_synchro — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

def __extract_material_synchro(text: str):
    # ---- 3. 同调素材行 ----

    # 格式: [种族][属性][「字段」][怪兽类型]调整＋...

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族)?'         # 捕获组1: 种族前缀

        r'(?:([\u4e00-\u9fff]+)属性)?'        # 捕获组2: 属性前缀

        r'(?:「([^」]+)」)?'                     # 捕获组3: 字段前缀

        r'(?:([\u4e00-\u9fff]+)怪兽)?'         # 捕获组4: 怪兽类型前缀

        r'调整[^＋+]*[＋+](.+)',                        # 捕获组5: 调整以外的部分

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=2,  # 至少1调整+1非调整

            requires_tuner=True,

            requires_non_tuner=True,

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if m.group(3):

            req.archetype_restriction = m.group(3)

        if m.group(4):

            monster_type_str = m.group(4)

            type_map = {

                '同调': MonsterType.SYNCHRO, '融合': MonsterType.FUSION, '超量': MonsterType.XYZ,

                '链接': MonsterType.LINK, '灵摆': MonsterType.PENDULUM, '仪式': MonsterType.RITUAL,

            }

            for kw, enum_val in type_map.items():

                if kw in monster_type_str:

                    req.required_monster_card_type = enum_val
                    if enum_val in (MonsterType.SYNCHRO, MonsterType.FUSION, MonsterType.XYZ, MonsterType.LINK):
                        req.requires_extra_deck_monster = True
                        req.extra_deck_material_count += 1
                    break

        # 解析调整以外部分（捕获组5）

        after = m.group(5)

        # 提取素材数

        count_m = re.search(r'(\d+)只(以上)?', after)

        if count_m:

            non_tuner_count = int(count_m.group(1))

            req.min_count = 1 + non_tuner_count

            req.max_count = None if count_m.group(2) else req.min_count

        # 提取字段约束

        arch_m = re.search(r'「([^」]+)」', after)

        if arch_m and not req.archetype_restriction:

            req.archetype_restriction = arch_m.group(1)

        # 提取怪兽类型约束

        for kw, enum_val in [('同调怪兽', MonsterType.SYNCHRO), ('融合怪兽', MonsterType.FUSION),

                              ('超量怪兽', MonsterType.XYZ), ('链接怪兽', MonsterType.LINK),

                              ('灵摆怪兽', MonsterType.PENDULUM), ('仪式怪兽', MonsterType.RITUAL)]:

            if kw in after and req.required_monster_card_type is None:

                req.required_monster_card_type = enum_val
                if enum_val in (MonsterType.SYNCHRO, MonsterType.FUSION, MonsterType.XYZ, MonsterType.LINK):
                    req.requires_extra_deck_monster = True
                    req.extra_deck_material_count += 1
                break

        # P28: "包含调整的怪兽" → at_least_one_must_match

        if '包含调整的怪兽' in after or '包含调整' in after:

            req.at_least_one_must_match = 'ABILITY("TUNER")'

        # 提取种族/属性

        race_m = re.search(r'([\u4e00-\u9fff]+)族', after)

        if race_m and not req.race_restriction:

            req.race_restriction = race_m.group(1)

        attr_m = re.search(r'([\u4e00-\u9fff]+)属性', after)

        if attr_m and not req.attribute_restriction:

            req.attribute_restriction = attr_m.group(1)

        return req



    # ---- 3b. 同调素材行·等级合计前缀（P9修复） ----
    # 格式: 等级合计N(以上|以下)的? [族][属性][字段]调整...[＋+]...
    m = re.match(
        r'^等级合计(\d+)'
        r'(以上|以下)?'
        r'的?'
        r'(?:([\u4e00-\u9fff]+)族)?'
        r'(?:([\u4e00-\u9fff]+)属性)?'
        r'(?:「([^」]+)」)?'
        r'调整.*?[＋+](.+)',
        text, re.MULTILINE
    )
    if m:
        level_val = int(m.group(1))
        level_suffix = m.group(2)
        if level_suffix == '以上':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_GE
        elif level_suffix == '以下':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_LE
        else:
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_EQ

        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=2,
            requires_tuner=True,
            requires_non_tuner=True,
            monsters_only=True,
        )
        req.relational_constraints.append(RelationalConstraint(constraint_type=rel_type, sum_value=level_val))

        if m.group(3):
            req.race_restriction = m.group(3)
        if m.group(4):
            req.attribute_restriction = m.group(4)
        if m.group(5):
            req.archetype_restriction = m.group(5)

        after = m.group(6)
        # 提取素材数
        count_m = re.search(r'(\d+)只(以上)?', after)
        if count_m:
            non_tuner_count = int(count_m.group(1))
            req.min_count = 1 + non_tuner_count
            req.max_count = None if count_m.group(2) else req.min_count
        # 提取字段约束（覆盖前置字段）
        arch_m = re.search(r'「([^」]+)」', after)
        if arch_m and not req.archetype_restriction:
            req.archetype_restriction = arch_m.group(1)
        return req
