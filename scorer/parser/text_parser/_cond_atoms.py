"""_cond_atoms — ACC COND 条件原子发射（_cond_table combined_text 扫描的语义化）。

2026-08-15 完整语义模型：旧消费端 acc/_cond_table 扫 combined_text = cdesc + ROW_MAIN 条件句，
存在跨效果假阳性（如 18548966：GY 模式把效果③"墓地存在"与效果①"场上有战士族2只"经 `.*?`
跨效果配对命中，cdesc 单独扫不出）。因此本发射必须在效果解析+声明过滤后按同一 text 扫描，
不能放 _declaration.py（声明提取先于效果分段）。

本模块发射 FIELD_PRESENCE_REQUIREMENT；后续 GY_CONTENT/BANISH_STATE 等 COND 原子同挂此处。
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


def _region_prefixed(text: str, start: int) -> bool:
    prefix = text[max(0, start - 16):start]
    return any(r.search(prefix) for r in _REGION_PREFIX_RE)


def _payload(kind: str, **kw):
    p = {"kind": kind}
    p.update({k: v for k, v in kw.items() if v is not None and v != "" and v != 0})
    return p


def extract_cond_table_atoms(card, main_metas) -> list:
    """复刻 _cond_table combined_text（cdesc + ROW_MAIN 条件句）扫描，发 FIELD_PRESENCE_REQUIREMENT。

    main_metas = ROW_MAIN 效果组 EffectMeta 列表（声明过滤后，与消费端 effect_heads 一致）。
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

    for a in atoms:
        a.category = "declaration"
    return atoms
