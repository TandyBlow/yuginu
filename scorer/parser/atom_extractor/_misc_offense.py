"""_misc_offense — 由 _misc_atoms.py 拆出: 弹回/伤害/贯穿/直击/连击/守备攻击/守备力代攻"""

import re
from model.card import AtomEffect, TargetOwner

def _extract_misc_offense(atoms: list[AtomEffect], text: str, card,
                          _anaphoric_pos: int = -1, _original_text: str = ""):
    """提取弹回、LP伤害/回复、贯穿、直击、连击、守备攻击等进攻类原子"""
    # BOUNCE简化措辞
    if not any(a.type in ('BOUNCE', 'BOUNCE_MASS') for a in atoms):
        if re.search(r'(?:那只|那些|这些|那张|对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        elif re.search(r'回到持有者手卡', text) \
             and not re.search(r'(?:从墓地|从除外).{0,30}回到持有者手卡', text) \
             and not re.search(r'(?:装备卡|当作装备|装备魔法).{0,20}回到持有者手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        elif _anaphoric_pos >= 0 \
             and re.search(r'回到手卡', text) \
             and re.search(r'(?:那只|那些|这些|那张|对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', _original_text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        elif re.search(r'场上[^。，\n]{0,30}(?:回到|返回|弹回).{0,8}手卡', text) \
             and '这张卡' not in text:
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))

    # LP_DAMAGE无具体数值（自己/自身受到伤害走 SELF_LP_DAMAGE，不计正分）
    _lp = re.search(r'(?:给与|受到).*?(?:伤害|效果伤害)', text)
    if _lp and _lp.group().startswith('受到') and re.search(r'自己|自身', text[max(0, _lp.start() - 12):_lp.start()]):
        _lp = None  # 自己受伤
    if _lp and not any(
        a.type in ('LP_DAMAGE', 'LP_DAMAGE_EQUAL_TO_ATK') for a in atoms):
        m = re.search(r'(\d+)', text)
        if m:
            damage = int(m.group(1))
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.5, quantity=damage))
        else:
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.8))

    # LP_RECOVER双向语序
    if (re.search(r'回复.*?基本分', text) or re.search(r'基本分.*?回复', text)) and \
       not any(a.type == 'LP_RECOVER' for a in atoms):
        atoms.append(AtomEffect(type='LP_RECOVER', base_value=0.3))

    # PIERCING_DAMAGE
    if (re.search(r'贯穿', text) or
        re.search(r'(?:守备力|守备|防御).{0,10}(?:超过|大于|高于).{0,10}(?:给与|给予)', text) or
        re.search(r'(?:攻击力|ATK).{0,10}(?:超过|大于|高于).{0,10}(?:守备力|守备|防御).{0,30}(?:给与|给予)', text)) and \
       not any(a.type == 'PIERCING_DAMAGE' for a in atoms):
        atoms.append(AtomEffect(type='PIERCING_DAMAGE', base_value=0.5))

    # DIRECT_ATTACK
    if (re.search(r'可以直接攻击', text) or
        (not re.search(r'不能.{0,20}直接攻击', text) and re.search(r'直接攻击(?:对方)?(?:玩家)?', text))) and \
       not any(a.type == 'DIRECT_ATTACK' for a in atoms):
        atoms.append(AtomEffect(type='DIRECT_ATTACK', base_value=1.0))

    # MULTI_ATTACK
    if (re.search(r'(?:向|对).{0,5}(?:怪兽|对方).{0,5}(?:攻击|次).{0,5}(?:2|两|3|三|多)', text) or
        re.search(r'(?:可以|进行|能|作).{0,10}(?:[2-9]|两|多)\d?(?:次|回).{0,5}攻击', text) or
        re.search(r'(?:最多|可以|进行|能).{0,10}(?:[2-9]|两|多)\d?(?:次|回).{0,20}(?:攻击|战斗阶段)', text) or
        re.search(r'(?:可以|能|进行).{0,30}(?:同样|相同).{0,15}(?:数量|数目).{0,15}攻击', text) or
        re.search(r'(?:最多|可以|有).{0,30}(?:那个|此|这).{0,5}(?:数量|数目).{0,15}(?:攻击|次)', text) or
        re.search(r'(?:战斗阶段|攻击).{0,20}(?:进行|能|变成).{0,10}(?:[2-9]|两|多)\d?(?:次|回)', text) or
        re.search(r'(?:可以|能).{0,30}各.{0,10}(?:作|进行).{0,10}\d次.{0,5}攻击', text) or
        re.search(r'(?:追加|追加的).{0,60}(?:数量|数目).{0,20}(?:攻击次数|攻击|次)', text) or
        re.search(r'再.{0,5}(?:\d+|[一二两三四五六七八九十百])(?:次|回|度).{0,20}(?:可以|能).{0,15}(?:继续攻击|攻击)', text) or
        re.search(r'(?:可以|能).{0,10}(?:继续).{0,10}攻击', text) or
        re.search(r'(?:通常攻击外|通常攻击之外).{0,30}(?:追加|加上).{0,50}(?:最多).{0,50}(?:数量|数目).{0,30}(?:攻击|次)', text)) and \
       not any(a.type == 'MULTI_ATTACK' for a in atoms):
        if re.search(r'(?:同样|相同).{0,15}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5 * 3.0, quantity=3.0))
        elif re.search(r'(?:那个|此|这).{0,5}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5 * 2.0, quantity=2.0))
        elif re.search(r'各.{0,10}(?:作|进行).{0,10}\d次.{0,5}攻击', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5 * 3.0, quantity=3.0))
        elif re.search(r'(?:追加|追加的).{0,60}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5 * 2.0, quantity=2.0))
        elif re.search(r'通常攻击外.{0,80}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5 * 3.0, quantity=3.0))
        else:
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5))

    # EXTRA_ATTACK: 再攻击（利刃保镖"只有1次可以向对方怪兽再攻击"，11 个 MULTI_ATTACK 分支未覆盖）
    if not any(a.type in ('MULTI_ATTACK', 'EXTRA_ATTACK') for a in atoms):
        if re.search(r'(?<!不能)再[^。，\n]{0,8}攻击(?!无效)', text):
            atoms.append(AtomEffect(type='EXTRA_ATTACK', base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ATTACK_WHILE_DEFENSE
    if not any(a.type == 'ATTACK_WHILE_DEFENSE' for a in atoms):
        if re.search(r'可以用.{0,20}(?:守备表示).{0,10}(?:作出攻击|攻击)', text):
            atoms.append(AtomEffect(type='ATTACK_WHILE_DEFENSE', base_value=0.8))

    # DEF_AS_ATK
    if not any(a.type == 'DEF_AS_ATK' for a in atoms):
        if re.search(r'守备力当作攻击力使用', text):
            atoms.append(AtomEffect(type='DEF_AS_ATK', base_value=0.7))
