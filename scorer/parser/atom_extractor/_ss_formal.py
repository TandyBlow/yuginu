"""_ss_formal — 由 _ss.py 拆出: 正规召唤(融合/同调/超量/链接/仪式/灵摆/上级)"""

import re
from model.card import AtomEffect, Rider

def _extract_ss_formal(atoms: list[AtomEffect], text: str, scopes):
    """提取正规召唤原子（融合/同调/超量/链接/仪式/灵摆/上级/无视条件）"""
    def _is_trigger_context_only(text, keyword):
        for m in re.finditer(keyword, text):
            after = text[m.end():m.end()+10]
            if re.match(r'成功时|成功の?時|成功した|する|の?场合|の?場合|の?際|した', after):
                return True
        return False

    if '融合召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '融合召唤'):
        atoms.append(AtomEffect(type="FUSION_SUMMON", base_value=1.8, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif '同调召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '同调召唤'):
        atoms.append(AtomEffect(type="SYNCHRO_SUMMON", base_value=1.8, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif '超量召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '超量召唤'):
        atoms.append(AtomEffect(type="XYZ_SUMMON", base_value=2.0, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif re.search(r'(?:链接召唤|连接召唤)', text) and '无视召唤条件' not in text and not _is_trigger_context_only(text, '链接召唤') and not _is_trigger_context_only(text, '连接召唤'):
        atoms.append(AtomEffect(type="LINK_SUMMON", base_value=1.8, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif '仪式召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '仪式召唤'):
        if '无需' in text and '仪式魔法' in text:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND_NO_SPELL", base_value=2.0, source_locations={"HAND"}, source_multiplier_bonus=1.10, scopes_groups=scopes))
        elif '从手卡' in text or re.search(r'(?:这张卡|此卡).{0,10}(?:仪式|仪式召唤)', text):
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND", base_value=1.8, source_locations={"HAND"}, scopes_groups=scopes))
        elif '从卡组' in text:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_DECK", base_value=2.2, source_locations={"DECK"}, scopes_groups=scopes))
        else:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND", base_value=1.8, source_locations={"HAND"}, scopes_groups=scopes))
    elif '灵摆召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '灵摆召唤'):
        atoms.append(AtomEffect(type="PENDULUM_SUMMON", base_value=1.5, source_locations={"HAND", "EXTRA_DECK"}, scopes_groups=scopes))
    elif '上级召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '上级召唤'):
        atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.8, source_locations={'HAND'}, scopes_groups=scopes))
    elif '无视召唤条件' in text and \
         any(kw in text for kw in ['融合召唤', '同调召唤', '超量召唤', '链接召唤', '连接召唤', '仪式召唤', '灵摆召唤']):
        rider = Rider.RIDER_IGNORE_SUMMON_COND
        atoms.append(AtomEffect(type="SS_FROM_EXTRA_DECK", base_value=2.2, source_locations={"EXTRA_DECK"}, scopes_groups=scopes, rider=rider))
