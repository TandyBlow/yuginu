"""_mat_link — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
from database.card_db import TYPE_SYNCHRO, TYPE_FUSION, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM
T = TriggerCondition  # shorthand

def __extract_material_link(text: str):
    # ---- 2. 链接素材行（优先级次高：包含「怪兽N只」模式，需在融合/同调前检测） ----

    # 格式: [种族][·属性][「字段」][排除][召唤方式][「第二字段」][卡名不同][怪兽类型][效果]怪兽N只[以上]

    # 注意：排除/召唤前缀不可含「＋」字符（含「＋」的文本属于融合或同调素材）

    # P28扩展：支持·分隔的种族+属性复合（如"龙族·暗属性怪兽3只"）

    # P28扩展：支持怪兽卡类型前缀（如"电子界族连接怪兽1只"）和第二字段前缀（如"连接怪兽以外的「英雄」怪兽1只"）

    m = re.match(

        r'^(?:([一-鿿]+)族)?'         # 捕获组1: 种族前缀

        r'(?:·?([一-鿿]+)属性)?'        # 捕获组2: 属性前缀（可选·分隔）

        r'(?:「([^」]+)」)?'                     # 捕获组3: 第一字段前缀（排除前）

        r'(?:([^「\n＋]{1,20})以外的)?'  # 捕获组4: 排除前缀（排除「＋」以防误匹配同调'调整以外'）

        r'(?:([^「\n＋]{1,20})召唤的)?' # 捕获组5: 召唤方式前缀

        r'(?:「([^」]+)」)?'                     # 捕获组6: 第二字段前缀（排除后，如"以外的「英雄」"）

        r'(?:卡名不同的)?'                       # 卡名不同

        r'(?:连接|灵摆|融合|同调|超量|仪式)?'    # 怪兽卡类型前缀（匹配仅，不捕获）

        r'(?:效果)?'                             # 效果怪兽

        r'怪兽(\d+)只'                          # 捕获组7: 素材数

        r'(以上)?',                              # 捕获组8: 以上标记

        text, re.MULTILINE

    )

    if m:

        min_count = int(m.group(7))

        max_count = None if m.group(8) else min_count

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=min_count,

            max_count=max_count,

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if m.group(3):

            req.archetype_restriction = m.group(3)

        if m.group(4):

            exclusion = m.group(4).strip()

            req.extra_constraints = [f'不能使用{exclusion}']

        if m.group(5):

            raw_method = m.group(5).strip()
            # P56-FIX-6: 召唤起源约束结构化（替代字符串兜底extra_constraints）
            # 注意：由于分支2正则r'([^「\n＋]{1,20})召唤的'中'召唤'是字面量前缀，
            # group(5)不含'召唤'二字（例：'从额外卡组特殊召唤的'→group(5)='从额外卡组特殊'）
            summon_method = raw_method + '召唤'
            _origin_map = {
                '从额外卡组特殊召唤': 'FROM_EXTRA_DECK',
                '从手卡特殊召唤': 'FROM_HAND',
                '仪式召唤': 'RITUAL_SUMMONED',
            }
            if summon_method in _origin_map:
                req.summon_origin_constraints.append(
                    ScopeCondition(scope_type="SUMMON_ORIGIN", value=_origin_map[summon_method])
                )
            else:
                req.extra_constraints.append(f'必须是{raw_method}召唤的怪兽')

        # P28扩展：第二字段前缀（排除后的字段，覆盖第一字段）

        if m.group(6):

            req.archetype_restriction = m.group(6)

        if '卡名不同的' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_DIFFERENT_NAME))

        # P9修复/P22扩展：其他关系性约束检测
        if '属性相同' in m.group(0) or '相同属性' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_ATTRIBUTE))

        if '种族不同' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_DIFFERENT_RACE))

        if '等级相同' in m.group(0) or '相同等级' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_LEVEL))

        if '效果' in m.group(0) and '效果怪兽' in m.group(0):

            req.extra_constraints.append('必须是效果怪兽（不能是通常怪兽/TOKEN）')

        # P28扩展：怪兽卡类型前缀检测（连接/灵摆/融合/同调/超量/仪式）

        _MONSTER_CARD_TYPE_MAP = {

            '连接': TYPE_LINK, '灵摆': TYPE_PENDULUM, '融合': TYPE_FUSION,

            '同调': TYPE_SYNCHRO, '超量': TYPE_XYZ, '仪式': TYPE_RITUAL,

        }

        for kw, mt in _MONSTER_CARD_TYPE_MAP.items():

            if kw in m.group(0):

                req.required_monster_card_type = mt
                if mt & (TYPE_SYNCHRO | TYPE_FUSION | TYPE_XYZ | TYPE_LINK):
                    req.requires_extra_deck_monster = True
                    req.extra_deck_material_count += 1
                break

        return req
