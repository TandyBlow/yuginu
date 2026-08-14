"""_identity — 由 scope_extractor.py 拆出"""


from database.card_db import TYPE_MONSTER
import re
from typing import Set
from model.card import Card, ScopeCondition

def _extract_identity_scopes(text, card):
    primary = []
    # SELF_ONLY — 触发条件主语不应污染效果scope
    is_passive_aura = bool(re.search(r'(?:只要|若)(?:这张卡|此卡).{0,30}(?:存在|限).{0,10}(?:自己|对方|场上)', text))
    if not is_passive_aura:
        # 检测"这张卡"是否为触发条件的主语（被/送去/除外/解放/作为素材/回到）
        is_trigger_subject = bool(re.search(
            r'(?:这张卡|此卡).{0,15}(?:被|送去|除外|解放|作为|回到|成为|召唤|特殊召唤|反转)', text))
        if re.search(r'(?:这张卡|此卡)(?:自身|本身)', text):
            primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.cname))
        elif re.search(r'(?:这张卡|此卡)', text) and '对方' not in text[:20] and '场上的' not in text[:20]:
            # 仅当"这张卡"不是触发主语时才添加SELF_ONLY
            if not is_trigger_subject:
                primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.cname))

    # EXACT_NAME — 字段引用(名字带有「XX」)不应同时加EXACT_NAME
    archetype_ref_names: Set[str] = set()
    archetype_keywords = ['字段', '卡名带有', '名字带有']
    for kw in archetype_keywords:
        if kw in text:
            for m in re.finditer(r'「([^」]+)」', text):
                archetype_ref_names.add(m.group(1))
                primary.append(ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))

    # EXACT_NAME — 仅当「名称」不是字段引用时才添加
    # P56-FIX-4修复：「XX」怪兽/「XX」卡=字段引用，不是精确卡名
    # 补充：允许召唤方式修饰词（「XX」超量怪兽/「XX」同调怪兽/「XX」XYZ怪兽 等）——修正把字段引用误提成精确卡名
    _ARCHETYPE_AFTER_RE = re.compile(
        r'(?:超量|XYZ|同调|融合|连接|链接|仪式|灵摆|同步)?(怪兽|卡(?!组|片)|魔法|陷阱)')
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        if name != card.cname and name not in archetype_ref_names:
            # 检查后面是否紧跟"怪兽"/"卡"/"魔法"/"陷阱"（允许召唤方式修饰词） → 字段引用
            after = text[m.end():m.end()+10]
            card_type_m = _ARCHETYPE_AFTER_RE.match(after)
            if card_type_m:
                # 「XX」怪兽 / 「XX」超量怪兽 / 「XX」卡 = 字段引用，非精确卡名
                if name not in archetype_ref_names:
                    archetype_ref_names.add(name)
                    ct = card_type_m.group(1)
                    # 区分ARCHETYPE_CARD（"字段卡"含魔陷） vs ARCHETYPE_MONSTER（"字段怪兽"仅怪兽）
                    if ct == '卡':
                        # 「XX」卡 → ARCHETYPE_CARD（含怪兽+魔法+陷阱，范围更广）
                        primary.append(ScopeCondition(scope_type="ARCHETYPE_CARD", value=name))
                    elif ct == '怪兽':
                        # 「XX」怪兽 → ARCHETYPE_MONSTER（仅字段怪兽，范围较窄）
                        primary.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=name))
                    else:
                        # 「XX」魔法 / 「XX」陷阱 等 → 保持ARCHETYPE通用
                        primary.append(ScopeCondition(scope_type="ARCHETYPE", value=name))
            else:
                primary.append(ScopeCondition(scope_type="EXACT_NAME", value=name))

    return primary
