"""_misc_atoms — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _extract_misc_atoms(atoms: list[AtomEffect], text: str, card: Card, _anaphoric_pos: int = -1, _original_text: str = ""):
    """补充24：提取杂项原子类型"""
    # LEVEL_CHANGE（等级变更）
    # spec: (这张卡的)?(等级|星级)(变成|变为)(\d+)星
    #       (这张卡的)?(等级|星级)(上升|下降)(\d+)
    #       (this card's )?[Ll]evel becomes (\d+)
    #       (このカードの)?レベルは(\d+)になる
    #   LEVEL_MODULATION: 等级变成(1~\d+的任意等级|任意等级)
    #   时间性区分：含时间限制关键词 → LEVEL_CHANGE_SELF_UNTIL_END（价值×0.7）
    level_change_self = re.search(
        r'(?:这张卡的)?(?:等级|星级)[^。\n]{0,20}(?:变成|变为)(\d+)星|'
        r'(?:这张卡的)?(?:等级|星级)[^。\n]{0,20}(?:上升|下降)(\d+)|'
        r'(?:把)?(?:这张卡的)?(?:等级|星级).{0,15}当作(\d+)星|'
        r"(?:this card's )?[Ll]evel becomes (\d+)|"
        r'(?:このカードの)?レベルは(\d+)になる',
        text
    )
    # LEVEL_MODULATION: 等级变为任意值
    level_mod = re.search(r'等级变成(?:1~\d+的任意等级|任意等级)', text)
    if level_mod:
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.6 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_MODULATION', base_value=base_val))
    elif level_change_self:
        # 自身等级变更
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.5 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_CHANGE_SELF', base_value=base_val))
    # "当作N星" without explicit "等级/星级" keyword (OCG: "当作2星怪兽" = treat as Level 2)
    elif re.search(r'当作(\d+)星', text):
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.5 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=base_val))
    # 其他怪兽等级变更
    elif re.search(r'(?:选择|选).{0,10}(?:等级|星级)(?:变成|变为|上升|下降)(\d+)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE_OTHER', base_value=0.3))
    # 回退：任意等级变更
    elif re.search(r'(?:等级|星级)[^。\n]{0,20}(?:变成|上升|下降|变化|变更)', text) or \
         re.search(r'(?:变成|变为)[^。\n]{0,20}(?:等级|星级)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=0.5))
    # ATTRIBUTE_GRANT（属性赋予/变更）
    # spec: (这张卡的)?属性(也?)(变成|变为|当作|也当作|视为)([光暗地水炎风神])属性
    #       这张卡(也?)(有|拥有).*属性
    #       (this card's )?[Aa]ttribute (also )?(becomes|is also treated as)
    # ATTRIBUTE_GRANT_ALL: (自己场上|场上)的怪兽(也?)当作([光暗地水炎风神])属性
    if not any(a.type in ('ATTRIBUTE_GRANT', 'ATTRIBUTE_GRANT_ALL') for a in atoms):
        attr_self_m = re.search(
            # P??-FIX: 支持「当作「暗」使用」等带括号的格式（如光与暗之龙王）
            r'(?:这张卡的)?属性(?:也?)(?:变成|变为|当作|也当作|视为)(?:\u300c)?([光暗地水炎风神])(?:\u300d)?(?:属性|使用)|'
            r'这张卡(?:也?)(?:有|拥有).*属性|'
            r"(?:this card's )?[Aa]ttribute (?:also )?(?:becomes|is also treated as)",
            text
        )
        if attr_self_m:
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))
        elif re.search(r'(?:自己场上|场上)的怪兽(?:也?)当作([光暗地水炎风神])属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT_ALL', base_value=0.6))
        elif re.search(r'(?:选择|选).{0,10}属性(?:变成|变为)([光暗地水炎风神])属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))
        elif re.search(r'(?:当作|变成)(?:宣言的)?属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))
    # RACE_GRANT（种族赋予/变更）
    # spec: (这张卡的)?种族(也?)(变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族
    #       (this card's )?[Tt]ype (also )?(becomes|is also treated as)
    # RACE_GRANT_ALL: (自己场上|场上)的怪兽(也?)当作([\u4e00-\u9fff]+)族
    if not any(a.type in ('RACE_GRANT', 'RACE_GRANT_ALL') for a in atoms):
        race_self_m = re.search(
            r'(?:这张卡的)?种族(?:也?)(?:变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族|'
            r"(?:this card's )?[Tt]ype (?:also )?(?:becomes|is also treated as)",
            text
        )
        if race_self_m:
            atoms.append(AtomEffect(type='RACE_GRANT', base_value=0.4))
        elif re.search(r'(?:自己场上|场上)的怪兽(?:也?)当作([\u4e00-\u9fff]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT_ALL', base_value=1.2))
        elif re.search(r'(?:场上|自己场上)[^，。\n]{0,30}(?:变成|变为)([\u4e00-\u9fff]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT_ALL', base_value=1.2))
        elif re.search(r'(?:选择|选).{0,10}种族(?:变成|变为)([\u4e00-\u9fff]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT', base_value=0.4))
    # ATTRIBUTE_CHANGE — 补充24: 纯属性变更（"变成光属性"等，非"当作/视为"）
    if not any(a.type in ('ATTRIBUTE_CHANGE', 'ATTRIBUTE_GRANT', 'ATTRIBUTE_GRANT_ALL') for a in atoms):
        if re.search(r'(?:变成|变为)([光暗地水炎风神])属性', text) and not re.search(r'(?:也|当作|视为)', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_CHANGE', base_value=0.3))
    # RACE_CHANGE — 补充24: 纯种族变更（"变成战士族"等，非"当作/视为"）
    if not any(a.type in ('RACE_CHANGE', 'RACE_GRANT', 'RACE_GRANT_ALL') for a in atoms):
        if re.search(r'(?:变成|变为)([\u4e00-\u9fff]+)族', text) and not re.search(r'(?:也|当作|视为)', text):
            atoms.append(AtomEffect(type='RACE_CHANGE', base_value=0.3))
    # SET_FACEDOWN
    if re.search(r'变成里侧', text):
        atoms.append(AtomEffect(type='SET_FACEDOWN', base_value=1.2))
    # RETURN_TO_EXTRA_DECK
    if re.search(r'回到(?:持有者)?(?:的)?额外卡组', text):
        atoms.append(AtomEffect(type='RETURN_TO_EXTRA_DECK', base_value=1.5))
    # DICE_ROLL / COIN_TOSS
    if re.search(r'(?:掷|丢出).*?骰子', text):
        atoms.append(AtomEffect(type='DICE_ROLL', base_value=0.4))
    if re.search(r'(?:猜|投|掷|丢).*?硬币', text):
        atoms.append(AtomEffect(type='COIN_TOSS', base_value=0.4))
    # BATTLE_POSITION_CHANGE（表示形式变更）
    # spec: (变成|变为|变更)(守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)
    #       (攻击表示|守备表示)的怪兽(变成|变为)(守备表示|攻击表示)
    #       (全部|所有).*变成(守备表示|攻击表示)
    #       change.*to (Attack|Defense) Position / change.*to face-down Defense Position
    #       (守備表示|攻撃表示)にする / 裏側守備表示にする
    # P??-FIX: 增加「表示形式变更」模式——不含目标位置词的通用变更
    #         「那只对方怪兽的表示形式变更」等句式，原模式因没指定变成什么表示而漏配
    pos_patterns = [
        r'(?:变成|变为|变更)(?:守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)',
        r'(?:攻击表示|守备表示)的怪兽(?:变成|变为)(?:守备表示|攻击表示)',
        r'(?:全部|所有).*变成(?:守备表示|攻击表示)',
        r'change.*to (?:Attack|Defense) Position',
        r'change.*to face-down Defense Position',
        r'(?:守備表示|攻撃表示)にする',
        r'裏側守備表示にする',
        r'表示形式(?:を)?(?:変更|变更|变)',
    ]
    if any(re.search(p, text) for p in pos_patterns):
        atoms.append(AtomEffect(type='BATTLE_POSITION_CHANGE', base_value=0.6))
    # COUNTER_PLACE
    # P??-FIX: match both 「放置1个指示物」(counter after place) and
    # 「指示物给这张卡放置」(counter before place) word orders
    if (re.search(r'放置.*?指示物', text) or re.search(r'指示物.*?放置', text)) and not any(a.type == 'COUNTER_PLACE' for a in atoms):
        qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
        atoms.append(AtomEffect(type='COUNTER_PLACE', base_value=0.3, quantity=qty))
    # COUNTER_REMOVE — 上下文感知（对方/双方→正收益，仅自身→负收益）
    # P??-FIX: 魔力枯竭(95451366)「将自己与对方场上存在的所有魔力指示物全部除去」
    # 当文本含「对方」时，指示物去除干扰对方引擎为正收益；无「对方」时为负收益
    if re.search(r'(?:取除.*?指示物|指示物.*?取除|除去.*?指示物|指示物.*?除去)', text):
        _qty_m = re.search(r'(\d+)个', text)
        qty = int(_qty_m.group(1)) if _qty_m else (3 if '全部' in text else 1)
        # 判定对方/双方→正收益（干扰），仅自身→负收益
        _has_opponent = '对方' in text or '对手' in text or '双方' in text or '各自' in text
        _base_val = 0.5 if _has_opponent else -0.3
        atoms.append(AtomEffect(type='COUNTER_REMOVE', base_value=_base_val, quantity=qty))
    # DETACH_XYZ_MATERIAL: 超量素材取除（作为效果动作，非cost）
    # 匹配「超量素材取除」或「N个超量素材取除」等句式。
    # 排除：DESTROY_SUBSTITUTE_DETACH（代替取除，K节处理）和cost模式（把...取除，cost_extractor处理）
    if re.search(r'超量素材.{0,20}取除', text) and 'DETACH_XYZ_MATERIAL' not in {a.type for a in atoms}:
        if not re.search(r'(?:代替).{0,10}取除', text):
            _m_qty = re.search(r'(?:最多)?(\d+)个(?:超量|XYZ|エクシーズ)素材|(?:超量|XYZ|エクシーズ)素材(?:最多)?(\d+)个', text)
            _qty = int(_m_qty.group(1) or _m_qty.group(2)) if _m_qty else 1
            atoms.append(AtomEffect(type='DETACH_XYZ_MATERIAL', base_value=1.2, quantity=_qty,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
    # BOUNCE简化措辞
    if not any(a.type in ('BOUNCE', 'BOUNCE_MASS') for a in atoms):
        if re.search(r'(?:那只|那些|这些|那张|对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        # P??-FIX: Handle bounce after anaphoric resolver removes "那只/那些/这些" prefix.
        # e.g. "那只怪兽回到持有者手卡" → after removal: "回到持有者手卡"
        # The anaphoric resolver strips the pronoun but the bounce action remains.
        # 仅当未匹配常规用法的"从墓地回到持有者手卡"（RECOVER）时触发。
        elif re.search(r'回到持有者手卡', text) \
             and not re.search(r'(?:从墓地|从除外).{0,30}回到持有者手卡', text) \
             and not re.search(r'(?:装备卡|当作装备|装备魔法).{0,20}回到持有者手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        # P??-FIX: 照应词解析器移除"那张卡"等前缀后弹回补完
        # 当照应词解析器移除"那只/那些/这张/那张"等前缀后，"回到手卡"的BOUNCE模式无法匹配
        # 使用 _original_text 恢复前缀检测，类似 P65-FIX ATTACK_LOCK_TARGET 补完模式
        elif _anaphoric_pos >= 0 \
             and re.search(r'回到手卡', text) \
             and re.search(r'(?:那只|那些|这些|那张|对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', _original_text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        # P??-FIX: Generic field bounce — "场上最多N张卡回到手卡" pattern
        # where "回到手卡" refers to returning field cards to hand without
        # explicit "对象/那些/对方" prefix. Exclude texts with "这张卡" to
        # avoid conflating with self-return (SELF_RETURN_TO_HAND).
        elif re.search(r'场上[^。，\n]{0,30}(?:回到|返回|弹回).{0,8}手卡', text) \
             and '这张卡' not in text:
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
    # LP_DAMAGE无具体数值
    if re.search(r'(?:给与|受到).*?(?:伤害|效果伤害)', text) and not any(
        a.type in ('LP_DAMAGE', 'LP_DAMAGE_EQUAL_TO_ATK') for a in atoms):
        m = re.search(r'(\d+)', text)
        if m:
            damage = int(m.group(1))
            # P52-FIX-2: LP_DAMAGE按damage_amount分段——分段缩放由icp.py统一处理
            # 此处仅设置catalog基准值0.5 + 伤害量，避免与icp.py双重应用
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.5, quantity=damage))
        else:
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.8))
    # LP_RECOVER双向语序
    if (re.search(r'回复.*?基本分', text) or re.search(r'基本分.*?回复', text)) and \
       not any(a.type == 'LP_RECOVER' for a in atoms):
        atoms.append(AtomEffect(type='LP_RECOVER', base_value=0.3))
    # PIERCING_DAMAGE
    # P??-FIX: 增加逆序模式——「攻击力超过那个守备力，给与」
    # 如「狮头短吻鳄」：若攻击力超过那个守备力，给与对方基本分那个数值的战斗伤害
    if (re.search(r'贯穿', text) or
        re.search(r'(?:守备力|守备|防御).{0,10}(?:超过|大于|高于).{0,10}(?:给与|给予)', text) or
        re.search(r'(?:攻击力|ATK).{0,10}(?:超过|大于|高于).{0,10}(?:守备力|守备|防御).{0,30}(?:给与|给予)', text)) and \
       not any(a.type == 'PIERCING_DAMAGE' for a in atoms):
        atoms.append(AtomEffect(type='PIERCING_DAMAGE', base_value=0.5))
    # DIRECT_ATTACK
    # P??-FIX: 否定词前置检测——「不能直接攻击」语境不匹配为正面效果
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
        # PXX-FIX: "追加...数量...攻击/次" pattern — additional attacks equal to a variable quantity
        # e.g. "在通常攻击之上追加、装备卡数量的攻击次数" (card 84430950 重装武者-弁庆)
        re.search(r'(?:追加|追加的).{0,60}(?:数量|数目).{0,20}(?:攻击次数|攻击|次)', text) or
        # P??-FIX: "再N次可以[继续]攻击" pattern — additional attack(s) after an initial attack
        # e.g. "那只攻击怪兽只再1次可以继续攻击" (card 91434208 白之轮回)
        re.search(r'再.{0,5}(?:\d+|[一二两三四五六七八九十百])(?:次|回|度).{0,20}(?:可以|能).{0,15}(?:继续攻击|攻击)', text) or
        # P??-FIX: "可以继续攻击" pattern — continue attacking (no explicit count, implies 1 more attack)
        # e.g. "这张卡可以继续攻击" (card 95735217 古代的机械巨人-究极重击)
        re.search(r'(?:可以|能).{0,10}(?:继续).{0,10}攻击', text) or
        # P??-FIX: "在通常攻击外加上...最多有...数量的攻击" pattern — additional attacks in battle phase
        # e.g. card 95697223 龙之斗志: "在同1次的战斗阶段中在通常攻击外加上可以作出最多有对方场上的这个回合特殊召唤的怪兽数量的攻击"
        re.search(r'(?:通常攻击外|通常攻击之外).{0,30}(?:追加|加上).{0,50}(?:最多).{0,50}(?:数量|数目).{0,30}(?:攻击|次)', text)) and \
       not any(a.type == 'MULTI_ATTACK' for a in atoms):
        # P??-FIX: "同样数目" pattern → attacks equal to number of monsters on field
        # Typical field size is 3, so set quantity=3 for this variable-count multi-attack
        if re.search(r'(?:同样|相同).{0,15}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=3.0))
        elif re.search(r'(?:那个|此|这).{0,5}(?:数量|数目)', text):
            # P??-FIX: "那个数量" pattern → attacks equal to number of Xyz materials/counters
            # Typical Xyz material count is 2, so set quantity=2 for this variable-count multi-attack
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=2.0))
        elif re.search(r'各.{0,10}(?:作|进行).{0,10}\d次.{0,5}攻击', text):
            # P??-FIX: "各作N次攻击" pattern → attacks each opponent monster N times
            # Typical opponent field has 3 monsters, so set quantity=3
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=3.0))
        # PXX-FIX: "追加...数量" pattern — variable count (e.g. equal to number of equipped cards)
        # Expected average is ~2 (similar to Xyz material count)
        elif re.search(r'(?:追加|追加的).{0,60}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=2.0))
        # P??-FIX: "通常攻击外...数量" pattern — variable attacks (e.g. equal to opponent's special summoned monsters)
        # e.g. card 95697223 龙之斗志: "...在通常攻击外加上可以作出最多有对方场上的这个回合特殊召唤的怪兽数量的攻击"
        # Expected average is ~3 (opponent typically special summons 2-3 monsters per turn)
        elif re.search(r'通常攻击外.{0,80}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=3.0))
        else:
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5))
    # ATTACK_WHILE_DEFENSE: 可以用表侧守备表示的状态作出攻击
    if not any(a.type == 'ATTACK_WHILE_DEFENSE' for a in atoms):
        if re.search(r'可以用.{0,20}(?:守备表示).{0,10}(?:作出攻击|攻击)', text):
            atoms.append(AtomEffect(type='ATTACK_WHILE_DEFENSE', base_value=0.8))
    # DEF_AS_ATK: 守备力当作攻击力使用进行伤害计算
    if not any(a.type == 'DEF_AS_ATK' for a in atoms):
        if re.search(r'守备力当作攻击力使用', text):
            atoms.append(AtomEffect(type='DEF_AS_ATK', base_value=0.7))
    # EFFECT_COPY: 效果复制——得到和对象怪兽的原本的卡名·效果相同的卡名·效果
    # 常见句式："得到和那只怪兽的原本的卡名·效果相同的卡名·效果"
    # 或 "这张卡的效果变成和那只怪兽的原本效果相同"
    if not any(a.type == 'EFFECT_COPY' for a in atoms):
        _copy_pat = re.search(
            r'(?:得到[^。]*?相同的卡名[·・]效果|'
            r'效果[^。]*?变成[^。]*?相同的[^。]*?效果|'
            r'卡名[^。]*?效果[^。]*?变成[^。]*?相同|'
            r'效果[^。]*?变成[^。]*?效果相同|'
            r'得到相同效果)',
            text
        )
        if _copy_pat:
            atoms.append(AtomEffect(type='EFFECT_COPY', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # EFFECT_APPLY: 适用另一张卡的效果——发动的效果适用
    # 常见句式："那只怪兽的反转的场合发动的效果适用"（影依翻转效果委托）
    # 与EFFECT_COPY的区别：EFFECT_COPY永久获得卡名+效果，
    # EFFECT_APPLY仅单次适用另一张卡的效果
    if not any(a.type in ('EFFECT_COPY', 'EFFECT_APPLY') for a in atoms):
        if re.search(r'发动的效果适用', text):
            atoms.append(AtomEffect(type='EFFECT_APPLY', base_value=1.8,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # TURN_COUNT_ADVANCE: 回合计算前进（如「1张卡的回合计算前进1回合」）
    _turn_m = re.search(r'(\d+)张卡的回合计算前进(\d+)回合', text)
    if _turn_m:
        qty = int(_turn_m.group(1))
        turns = int(_turn_m.group(2))
        atoms.append(AtomEffect(type='TURN_COUNT_ADVANCE', base_value=1.0,
                                quantity=qty, data_source_layer='L0_TEXT_EXTRACTABLE'))

    # TURN_SKIP_OPPONENT: 跳过对方回合
    # 匹配中文模式如「下次的对方回合跳过」「跳过对方回合」「对方回合跳过」「跳过对手回合」
    if not any(a.type == 'TURN_SKIP_OPPONENT' for a in atoms):
        if re.search(r'(?:跳过|跳過).{0,20}(?:对方|對手|对手).{0,10}(?:回合|ターン)', text) or \
           re.search(r'(?:对方|對手|对手).{0,10}(?:回合|ターン).{0,5}(?:跳过|跳過)', text) or \
           re.search(r'(?:把|将)回合(?:跳过|跳過|跳到|跳转).{0,60}(?:战斗阶段|バトルフェイズ)', text):
            atoms.append(AtomEffect(type='TURN_SKIP_OPPONENT', base_value=5.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_SKIP_SELF: 跳过自己回合的战斗阶段（自肃/弱点）
    # 匹配中文模式如「自己的战斗阶段跳过」「下次的自己回合的战斗阶段跳过」「跳过战斗阶段」
    if not any(a.type == 'BATTLE_PHASE_SKIP_SELF' for a in atoms):
        if re.search(r'(?:跳过|跳過).{0,20}(?:自己(?:回合)?)?.{0,5}(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:自己(?:回合)?).{0,10}(?:战斗阶段|バトルフェイズ).{0,5}(?:跳过|跳過)', text):
            atoms.append(AtomEffect(type='BATTLE_PHASE_SKIP_SELF', base_value=-1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_LOCK_OPPONENT: 封锁对方本回合的战斗阶段（对方不能进行战斗阶段）
    # 匹配中文模式如「对方本回合不能进行战斗阶段」「对方不能进行战斗阶段」
    if not any(a.type == 'BATTLE_PHASE_LOCK_OPPONENT' for a in atoms):
        if re.search(r'(?:对方|對手|对手).{0,30}不能.{0,20}(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:对方|對手|对手).{0,30}(?:战斗阶段|バトルフェイズ).{0,20}不能', text):
            atoms.append(AtomEffect(type='BATTLE_PHASE_LOCK_OPPONENT', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # LOCK_SKIP_MAIN_PHASE_1/_2: 跳过对方主要阶段
    # 匹配中文模式如「跳过对方的主要阶段1」「对方回合的主要阶段跳过」
    # 如：下次的对方回合的主要阶段1跳过 → LOCK_SKIP_MAIN_PHASE_1
    if not any(a.type in ('LOCK_SKIP_MAIN_PHASE_1', 'LOCK_SKIP_MAIN_PHASE_2') for a in atoms):
        _main_phase_skip = re.search(
            r'(?:对方|對手|对手).{0,30}(?:主要阶段)(\d?).{0,30}(?:跳过|跳過)', text
        )
        if not _main_phase_skip:
            _main_phase_skip = re.search(
                r'(?:跳过|跳過).{0,30}(?:对方|對手|对手).{0,30}(?:主要阶段)(\d?)', text
            )
        if _main_phase_skip:
            _phase_num = _main_phase_skip.group(1)
            if _phase_num == '2':
                atoms.append(AtomEffect(type='LOCK_SKIP_MAIN_PHASE_2', base_value=2.5,
                                        data_source_layer='L0_TEXT_EXTRACTABLE'))
            else:
                atoms.append(AtomEffect(type='LOCK_SKIP_MAIN_PHASE_1', base_value=2.5,
                                        data_source_layer='L0_TEXT_EXTRACTABLE'))

    # SKIP_TO_END_PHASE: 变成这个回合的结束阶段（跳过剩余阶段直接进入结束阶段）
    # 匹配「变成这个回合的结束阶段」「结束阶段跳转」「回合变成结束阶段」等模式
    if not any(a.type == 'SKIP_TO_END_PHASE' for a in atoms):
        if re.search(r'变成[^。，\n]{0,20}(?:这个回合)?的?结束阶段', text):
            atoms.append(AtomEffect(type='SKIP_TO_END_PHASE', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # PXX-FIX: 从额外卡组选怪兽作为解放（提供额外卡组资源供解放之用）
    # 匹配「从额外卡组选...为...发动...解放」句式
    # 如卡91002901「决斗进化-爆裂区域」③：从额外卡组选自己要为「爆裂模式」发动而解放的同调怪兽
    if not any(a.type in ('MATERIAL_ROLE_FLEX', 'SS_FROM_EXTRA_DECK') for a in atoms):
        if re.search(r'从额外卡组选[^。，\n]*?为[^。，\n]*?发动[^。，\n]*?解放', text):
            atoms.append(AtomEffect(type='MATERIAL_ROLE_FLEX', base_value=1.3,
                                     source_locations={'EXTRA_DECK'},
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))
