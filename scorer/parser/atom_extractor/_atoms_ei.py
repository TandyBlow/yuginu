"""_atoms_ei — 由 _atoms_a_n.py 拆出: SS/PLACE/NORMAL+REMOVAL+NEGATE+LOCK+LP"""

import re
from model.card import AtomEffect
from parser.scope_extractor import extract_scope

from ._ss import _extract_ss
from ._place import _extract_place
from ._removal import _extract_removal
from ._negate import _extract_negate
from ._lock import _extract_lock

def _extract_atoms_e(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    _has_formal_summon = bool(re.search(r'融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|仪式召唤|灵摆召唤|上级召唤', text))
    if '特殊召唤' in text or _has_formal_summon:
        if not is_negate:
            _extract_ss(atoms, text, card, condition_text)
    if not is_negate and re.search(r'(?:这张卡|此卡)只能通过「[^」]+」的效果(?:才能)?上场', text):
        scopes_e5 = extract_scope(text, card)
        atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.5, source_locations={'HAND', 'UNKNOWN'}, quantity=1, scopes_groups=scopes_e5))
    if re.search(r'(?:表侧表示放置|盖放|放置).{0,10}(?:魔法与陷阱区域|魔陷区|场上|场地区域)|(?:魔法与陷阱区域|魔陷区|场上|场地区域).{0,15}(?:表侧表示放置|盖放|放置)', text) \
       or re.search(r'从(?:自己)?的?(?:手卡(?:[·・]墓地)?|卡组|墓地).{0,40}(?:把|将|选).*?发动', text) \
       or re.search(r'从(?:自己)?卡组[^。，\n]{0,60}给[^。，\n]{0,30}装备', text) \
       or re.search(r'把[^。，\n]{0,80}从(?:自己)?卡组装备', text) \
       or re.search(r'从(?:自己)?的?(?:手卡(?:[·・]卡组)?|卡组|墓地).{0,60}让.{0,40}在自己的(?:魔法与陷阱区域|场上(?:表侧表示)?)(?:出现|放置)', text) \
       or re.search(r'从(?:自己)?(?:的)?(?:卡组|墓地|手卡).{0,80}(?:盖放|表侧表示放置)', text):
        _extract_place(atoms, text, card)
    if re.search(r'(?:在(?:自己)?的?灵摆区域放置|放置到(?:自己)?的?灵摆区域)', text):
        if not any(a.type == 'PLACE_IN_PENDULUM_ZONE' for a in atoms):
            atoms.append(AtomEffect(type='PLACE_IN_PENDULUM_ZONE', base_value=2.0, source_locations={'FIELD'}))
    if not is_negate and re.search(r'(?:把|进行)\D*?(?:\d+|那)只.{0,30}怪兽(?:的)?.{0,20}(?:通常)?召唤', text) and '特殊召唤' not in text:
        _qty_m = re.search(r'(\d+)只', text)
        _ss_qty = int(_qty_m.group(1)) if _qty_m else 1
        _normal_ss_scopes = extract_scope(text, card)
        atoms.append(AtomEffect(type='SS_FROM_HAND', base_value=1.0 * _ss_qty, quantity=_ss_qty, source_locations={'HAND'}, scopes_groups=_normal_ss_scopes))
    if not is_negate and re.search(r'(?:通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|可以进行通常召唤(?:最多)?\d+次)', text):
        _extra_ns_scopes = extract_scope(text, card)
        atoms.append(AtomEffect(type='EXTRA_NORMAL_SUMMON', base_value=2.5, quantity=1, scopes_groups=_extra_ns_scopes))


def _extract_atoms_f(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    _extract_removal(atoms, text, is_negate, card, condition_text)


def _extract_atoms_g(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1, trigger_condition=None):
    _extract_negate(atoms, text, card, trigger_condition)


def _extract_atoms_h(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    _extract_lock(atoms, text, card)
    if (_anaphoric_pos >= 0
        and '不能攻击' in text
        and not any(a.type == 'ATTACK_LOCK_TARGET' for a in atoms)
        and re.search(r'(?:那只|那些|那个).{0,5}(?:怪兽|卡).{0,20}不能攻击', _original_text)):
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))


def _extract_atoms_i(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # 自己/自身受到伤害走 SELF_LP_DAMAGE 负分，不再按"给予伤害"正分计
    m = re.search(r'(?:给予|给与|造成)(?:\D*?)(\d+)(?:[分点])?[^。，；\n]{0,4}伤害', text)
    if not m:
        m = re.search(r'受到(?:\D*?)(\d+)(?:[分点])?[^。，；\n]{0,4}伤害', text)
        if m and re.search(r'自己|自身', text[max(0, m.start() - 12):m.start()]):
            m = None  # 自己受伤
    if m:
        damage = int(m.group(1))
        atoms.append(AtomEffect(type="LP_DAMAGE", base_value=0.5, quantity=damage))
    if re.search(r'攻击力或守备力.{0,40}(?:回复|基本分)', text):
        atoms.append(AtomEffect(type="LP_RECOVER", base_value=1.5))
    elif '回复' in text and '基本分' in text: atoms.append(AtomEffect(type="LP_RECOVER", base_value=0.3))
    if re.search(r'攻击力数值的伤害', text): atoms.append(AtomEffect(type="LP_DAMAGE_EQUAL_TO_ATK", base_value=1.0))
    if re.search(r'基本分变[成]?[^。]{0,40}一半', text) or re.search(r'基本分.{0,10}减半', text):
        atoms.append(AtomEffect(type="LP_HALVE", base_value=4.0))
    if re.search(r'(?:战斗|受到的)?伤害变成一半', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_HALVE", base_value=1.2))
    if re.search(r'战斗伤害由双方玩家承受', text):
        atoms.append(AtomEffect(type="BATTLE_DAMAGE_REFLECT", base_value=2.0, data_source_layer='L0_TEXT_EXTRACTABLE'))
    if re.search(r'战斗伤害的?数值?(?:变[成位为]|成为)(\d+)点', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_SET", base_value=1.2))
    if re.search(r'战斗伤害.{0,30}变成(\d+)倍', text):
        atoms.append(AtomEffect(type="BATTLE_DAMAGE_DOUBLE", base_value=1.0))
    if re.search(r'(?:不(?:需|需要|用)?|无[需须])支付基本分|基本分(?:不支付|を支払わない)|不用[需需要]?支付基本分', text):
        atoms.append(AtomEffect(type="LP_COST_NEGATE", base_value=2.0, quantity=1))
