"""_cond_atoms — ACC COND 条件原子发射（_cond_table combined_text 扫描的语义化）。

2026-08-15 完整语义模型：旧消费端 acc/_cond_table 扫 combined_text = cdesc + ROW_MAIN 条件句，
存在跨效果假阳性（如 18548966：GY 模式把效果③"墓地存在"与效果①"场上有战士族2只"经 `.*?`
跨效果配对命中，cdesc 单独扫不出）。因此本发射必须在效果解析+声明过滤后按同一 text 扫描，
不能放 _declaration.py（声明提取先于效果分段）。

本模块发射 FIELD_PRESENCE_REQUIREMENT 及 4b-8..13 其余 COND 原子
（GY_CONTENT/BANISH_STATE/ALL_RESOURCE/PHASE_BOUND/RITUAL_MATERIAL/CARD_CONDITION_CLASS）。
各模式一律 re.search 首匹配单发（旧消费端同 first-match，findall 会致双计）。
"""

import re

from model.card import AtomEffect

# 复刻 _cond_table 区域前缀排除（Group A 密度型站点专用）
_REGION_PREFIX_RE = [
    re.compile(r'这张卡在(?:手卡|墓地|灵摆区|手卡·墓地)[·,，]?存在'),
    re.compile(r'这张卡在除外状态[·,，]?'),
]

# Group A 密度型（有区域前缀排除）：(regex, kind)
_DENSITY_PATTERNS = [
    (r'自己场上有([一-鿟]+族)怪兽(\d+)只以上(?:存在)?的场合才能发动', 'RACE_N'),
    (r'自己场上有(\d+)星以上的([一-鿟]+族)怪兽(?:存在)?的场合才能发动', 'LEVEL_RACE'),
    (r'自己场上有([一-鿟]+族)怪兽(?:存在)?的场合才能发动', 'RACE'),
    (r'自己场上有([光暗地水炎风神])属性怪兽(\d+)只以上(?:存在)?的场合才能发动', 'ATTR_N'),
    (r'自己场上有([光暗地水炎风神])属性怪兽(?:存在)?的场合才能发动', 'ATTR'),
    (r'自己场上有「([^」]+)」怪兽(\d+)只以上(?:存在)?的场合才能发动', 'ARCH_N'),
    (r'自己场上有「([^」]+)」怪兽(?:存在)?的场合才能发动', 'ARCH'),
    (r'自己场上有(?:超量|XYZ|同调|融合)(?:怪兽)?(?:存在)?的场合才能发动', 'SUMMON_TYPE'),
    (r'自己场上有(\d+)星(?:以上|以下)?的?怪兽(?:存在)?的场合才能发动', 'LEVEL'),
]

# Group B 区域型（无区域排除，自带区域）：(regex, kind)
_REGION_PATTERNS = [
    (r'这张卡在手卡存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', 'HAND'),
    (r'这张卡在墓地存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', 'GY'),
    (r'这张卡在手卡·墓地存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', 'HAND_GY'),
    (r'这张卡在灵摆区存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', 'PENDULUM'),
]

# 4b-8: 墓地有卡正则（GY_CONTENT ANY + per-effect GY_CONTENT_MENTION 守卫共用）。
# join 顺序 [condition_text, cdesc] 须与 _cond_table TARGETS_HOW 循环守卫逐字一致。
GY_CONTENT_ANY_RE = re.compile(r'自己墓地(?:有|有\d+张以上).{0,5}卡的场合才能发动')


def _region_prefixed(text: str, start: int) -> bool:
    prefix = text[max(0, start - 16):start]
    return any(r.search(prefix) for r in _REGION_PREFIX_RE)


def _payload(kind: str, **kw):
    p = {"kind": kind}
    p.update({k: v for k, v in kw.items() if v is not None and v != "" and v != 0})
    return p


def extract_cond_table_atoms(card, main_metas) -> list:
    """复刻 _cond_table combined_text（cdesc + ROW_MAIN 条件句）扫描，发 FIELD_PRESENCE 与 4b-8..13 COND 原子。

    main_metas = ROW_MAIN 效果组 EffectMeta 列表（声明过滤后，parser 内部 EFFECT_HEAD payload）。
    payload kind 分派惩罚公式；region_prefixed 供消费端跳过密度型站点（区域型由本组单独发）。
    """
    text = card.cdesc or ''
    for m in main_metas:
        if getattr(m, 'condition_text', None):
            text += ' ' + m.condition_text

    atoms = []
    # 扁平站点（无区域排除）
    if re.search(r'自己场上没有怪兽存在的场合才能发动', text):
        atoms.append(AtomEffect(type="FIELD_PRESENCE_REQUIREMENT", declaration_payload=_payload('NO_MONSTER')))
    if re.search(r'自己场上有(?:魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡)存在的场合才能发动', text):
        atoms.append(AtomEffect(type="FIELD_PRESENCE_REQUIREMENT", declaration_payload=_payload('CARD_TYPE')))
    if re.search(r'对方场上有怪兽存在[，,].{0,10}自己场上没有怪兽存在的场合', text):
        atoms.append(AtomEffect(type="FIELD_PRESENCE_REQUIREMENT", declaration_payload=_payload('OPP_NO_MONSTER')))

    # 密度型（区域前缀排除：_cond_table 由 Group B 区域行单独计分）
    for pat, kind in _DENSITY_PATTERNS:
        mm = re.search(pat, text)
        if mm is None:
            continue
        p = _payload(kind, region_prefixed=_region_prefixed(text, mm.start()))
        if kind in ('RACE_N', 'ATTR_N', 'ARCH_N'):
            p['scope'] = mm.group(1)
            p['quantity'] = int(mm.group(2))
        elif kind == 'LEVEL_RACE':
            p['level'] = int(mm.group(1))
            p['scope'] = mm.group(2)
        elif kind in ('RACE', 'ATTR'):
            p['scope'] = mm.group(1)
        elif kind in ('ARCH',):
            p['scope'] = mm.group(1)
        elif kind == 'SUMMON_TYPE':
            p['summon_type'] = ('FUSION' if '融合' in mm.group(0)
                                else 'SYNCRO' if '同调' in mm.group(0) else 'XYZ')
        elif kind == 'LEVEL':
            p['level'] = int(mm.group(1))
        atoms.append(AtomEffect(type="FIELD_PRESENCE_REQUIREMENT", declaration_payload=p))

    # 区域型（手卡/墓地/手卡·墓地/灵摆区 + 场上有）
    for pat, kind in _REGION_PATTERNS:
        mm = re.search(pat, text)
        if mm is None:
            continue
        scope_val = mm.group(1)
        p = _payload(kind,
                     scope_type='ARCHETYPE' if '「' in scope_val else 'RACE',
                     scope=scope_val.strip('「」'),
                     quantity=int(mm.group(2)))
        atoms.append(AtomEffect(type="FIELD_PRESENCE_REQUIREMENT", declaration_payload=p))

    # ===== 4b-8..13: _cond_table 余下 COND 扣分项原子（同 combined_text，re.search 首匹配单发） =====
    # GY_CONTENT_REQUIREMENT（墓地有卡 ANY；墓地有「XX」卡 ARCHETYPE，card_desc 可能为空串被 _payload 丢弃）
    if GY_CONTENT_ANY_RE.search(text):
        atoms.append(AtomEffect(type="GY_CONTENT_REQUIREMENT", declaration_payload=_payload('ANY')))
    m = re.search(r'自己墓地有「([^」]+)」(.{0,15})卡存在的场合', text)
    if m is not None:
        atoms.append(AtomEffect(type="GY_CONTENT_REQUIREMENT",
                                declaration_payload=_payload('ARCHETYPE', scope=m.group(1), card_desc=m.group(2).strip())))
    # BANISH_STATE_REQUIREMENT（除外区自己的卡；这张卡除外状态）
    if re.search(r'从游戏中除外的自己的卡.{0,10}(?:\d+张以上|存在的场合)', text):
        atoms.append(AtomEffect(type="BANISH_STATE_REQUIREMENT", declaration_payload=_payload('EXILED_OWN')))
    if re.search(r'这张卡在除外状态.{0,40}的场合才能发动', text):
        atoms.append(AtomEffect(type="BANISH_STATE_REQUIREMENT", declaration_payload=_payload('SELF_EXILED')))
    # ALL_RESOURCE_ACTIVATION_COST（手卡全部丢弃；场上怪兽全部解放）
    if re.search(r'将手卡全部丢弃才能发动|把手卡全部丢弃才能发动', text):
        atoms.append(AtomEffect(type="ALL_RESOURCE_ACTIVATION_COST", declaration_payload=_payload('DISCARD_ALL_HAND')))
    if re.search(r'将自己场上怪兽全部解放才能发动|把自己场上怪兽全部解放才能发动', text):
        atoms.append(AtomEffect(type="ALL_RESOURCE_ACTIVATION_COST", declaration_payload=_payload('TRIBUTE_ALL_MONSTERS')))
    # PHASE_BOUND_ACTIVATION（准备/结束阶段才可发动）
    if re.search(r'(?:我方的|自己的)?(?:准备阶段|结束阶段).{0,20}才能发动', text):
        atoms.append(AtomEffect(type="PHASE_BOUND_ACTIVATION", declaration_payload=_payload('PHASE')))
    # RITUAL_MATERIAL_TYPE_RESTRICTION（仪式召唤只使用仪式/通常怪兽，无 TYPE_RITUAL 门控——旧代码不判型）
    if re.search(r'只使用仪式怪兽作仪式召唤的这张卡', text):
        atoms.append(AtomEffect(type="RITUAL_MATERIAL_TYPE_RESTRICTION", declaration_payload=_payload('RITUAL_ONLY')))
    if re.search(r'只使用通常怪兽作仪式召唤的这张卡', text):
        atoms.append(AtomEffect(type="RITUAL_MATERIAL_TYPE_RESTRICTION", declaration_payload=_payload('NORMAL_ONLY')))
    # CARD_CONDITION_CLASS（卡级 ACC 条件惩罚；独立类型名，勿与逐效果 CONDITION_CLASS(ICP timing) 混淆）
    if re.search(r'自己手卡[是]?0张的场合才能发动', text):
        atoms.append(AtomEffect(type="CARD_CONDITION_CLASS", declaration_payload=_payload('HAND_EMPTY', penalty=-3.0)))
    if re.search(r'自己基本分比对方少的场合才能发动', text):
        atoms.append(AtomEffect(type="CARD_CONDITION_CLASS", declaration_payload=_payload('LP_LOWER_THAN_OPPONENT', penalty=-1.5)))
    if re.search(r'自己基本分[是]?1000以下的场合才能发动', text):
        atoms.append(AtomEffect(type="CARD_CONDITION_CLASS", declaration_payload=_payload('LP_LOW', penalty=-3.0)))
    # _cond_table L166/L186 残留原文正则（跨会话遗留的最后两条）：atom 化承接
    # L166: 不能通常召唤[。，].{0,30}从自己墓地把.{0,10}除外[可]?[以]?特殊召唤 → +1.0
    if re.search(r'不能通常召唤[。，].{0,30}从自己墓地把.{0,10}除外[可]?[以]?特殊召唤', text):
        atoms.append(AtomEffect(type="COND_GY_BANISH_SS", declaration_payload=_payload('GY_BANISH_SS')))
    # L186: 自己场上有「XX」怪兽存在的场合[，,].{0,20}这张卡从灵摆区特殊召唤 → 2.0 - d*2.0
    m_pend = re.search(r'自己场上有「([^」]+)」怪兽存在的场合[，,].{0,20}这张卡从灵摆区特殊召唤', text)
    if m_pend is not None:
        atoms.append(AtomEffect(type="COND_PENDULUM_ARCH_SS",
                                declaration_payload=_payload('PENDULUM_ARCH_SS', scope=m_pend.group(1))))

    for a in atoms:
        a.category = "declaration"
    return atoms
