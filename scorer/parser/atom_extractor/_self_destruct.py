"""_self_destruct — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _extract_self_destruct_consequence(atoms: list, text: str, card):
    """提取"那之后，这张卡破坏"——post-success self-destruct
    
    框架指定的精确正则：
    - 那之后，这张卡破坏
    - 那之后，那些怪兽破坏  
    - 发动后这张卡破坏
    - 那之后，这张卡破坏，对方不能...
    P??-FIX: 自身从怪兽区域送去墓地——「怪兽区域的这张卡送去墓地」
    这种自身送去墓地的效果是主动进入墓地以触发墓地效果的机制，
    与SEND_TO_GY（对方去除）不同，归类为自身后果式自毁。
    """
    patterns = [
        r'那之后[,，]这张卡破坏',
        r'那之后[,，]那些怪兽破坏',
        r'发动后这张卡破坏',
        r'那之后[,，]这张卡破坏[,，]',
        # P62: 触发条件自毁——[条件]的场合发动。这张卡破坏
        r'的场合发动[。．.]这张卡破坏',
    ]
    for pat in patterns:
        if re.search(pat, text):
            # 确认主语为C自身（避免误判"那些怪兽破坏"为主动DESTROY）
            if '这张卡' in pat or ('这张卡' in text[:text.find('破坏')] if '破坏' in text else True):
                atoms.append(AtomEffect(
                    type='SELF_DESTRUCT_AS_CONSEQUENCE',
                    base_value=-1.5,
                    self_destruct_consequence=True,
                    data_source_layer='L0_TEXT_EXTRACTABLE'
                ))
                return
    # P??-FIX: 自身从怪兽区域/场上送去墓地（非破坏）
    # 匹配「怪兽区域的这张卡送去墓地」「怪兽区的这张卡送去墓地」等句式
    # 这是卡片主动从场上送入墓地以触发墓地效果的自毁机制，区别于SEND_TO_GY（对方去除）。
    # 排除条件：
    #   ① 非cost语境（才能发动不在文本中）
    #   ② 非从卡组/手卡/墓地来源的送墓（这些由MILL/RECOVER等模式处理）
    #   ③ 非被动触发条件（送去墓地后面跟的场合/時/时属于条件描述）
    _self_send_m = re.search(
        r'(?:怪兽区域|怪兽区|场上)[^。，\n]{0,30}这张卡送去墓地(?!的(?:场合|時)|时)',
        text
    )
    if _self_send_m and '才能发动' not in text:
        # 确认不是从卡组/手卡/墓地的来源送墓（这些由MILL/RECOVER等模式处理）
        if not re.search(r'(?:从卡组|从手卡|从墓地)', text):
            atoms.append(AtomEffect(
                type='SELF_DESTRUCT_AS_CONSEQUENCE',
                base_value=-1.5,
                self_destruct_consequence=True,
                data_source_layer='L0_TEXT_EXTRACTABLE'
            ))
            return

    # P??-FIX: 自身在特定阶段/时机送去墓地——「这张卡在结束阶段时送去墓地」等句式
    # 不要求"场上"前缀，通过"在[时机]"短语隐含场上位置
    # 例：光神机-轰龙(95701283) "这张卡在结束阶段时送去墓地"
    _self_send_phase = re.search(
        r'这张卡[^。，\n]{0,30}?在[^。，\n]{0,40}?送去墓地(?!的(?:场合|時)|时)',
        text
    )
    if _self_send_phase and '才能发动' not in text:
        if not re.search(r'(?:从卡组|从手卡|从墓地)', text):
            atoms.append(AtomEffect(
                type='SELF_DESTRUCT_AS_CONSEQUENCE',
                base_value=-1.5,
                self_destruct_consequence=True,
                data_source_layer='L0_TEXT_EXTRACTABLE'
            ))
            return


# ===== P56-FIX-2: RETURN_TO_DECK 位置子类型标记 =====
