"""_group1 — 由 atom_missing.py 拆出"""


def _waiver_degree(text: str) -> str:
    """4b-20: 祭品减免程度（conditional_isd 同款：'不用解放' 后无 '解放' → full，否则 partial）。"""
    if '不用解放' in text:
        idx = text.index('不用解放')
        return 'full' if '解放' not in text[idx + 4:] else 'partial'
    return 'partial'


def _extract_atoms_group1(atoms, text, card, original_text, existing, scopes):
    import re
    from model.card import AtomEffect
    # ===== P50-FIX-1: NEGATIVE_AURA =====
    # 「只要这张卡在怪兽区域存在，其他的自己怪兽不能攻击宣言」
    # 「只要这张卡在场上存在，对方不能把魔法卡发动」
    # P50-FIX-1a: {0,10}→{0,12} — 「只要这张卡在魔法与陷阱区域存在」(11chars)超出原上限
    # PXX-FIX: 当"对方不能"（限制对方）时效果对己方是正面的，不创建NEGATIVE_AURA（负值原子）
    # 应让 ANTI_CHAIN / LOCK_ACTIVATE_* 等正面原子处理
    _negative_aura_match = re.search(r'只要.{0,12}(?:存在|限).{0,20}(?:其他的|其他|对方|自己).{0,15}(?:不能|不可以)', text)
    if _negative_aura_match:
        # 检查匹配到的限制主体是否为"对方"——限制对方是正面效果，跳过NEGATIVE_AURA
        _matched_region = _negative_aura_match.group(0)
        if re.search(r'对方.{0,20}不能', _matched_region):
            pass  # 限制对方 → 是正面封锁效果，不创建NEGATIVE_AURA
        elif '这张卡' in text[:50]:
            # 推断aura_type：检查文本是否涉及"攻击宣言"关键词
            _aura_type = ""
            if re.search(r'不能攻击', text):
                _aura_type = "CANNOT_ATTACK"
            elif re.search(r'不能(?:把|将).{0,10}(?:魔法|陷阱|效果)', text):
                _aura_type = "CANNOT_ACTIVATE"
            atoms.append(AtomEffect(type='NEGATIVE_AURA', base_value=-1.5,
                                    aura_type=_aura_type,
                                    scopes_groups=scopes, data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== P50-ARCH-1: PASSIVE_CONDITIONAL_SELF_DESTROY / RULE_DESTROY =====
    # 「没有场地魔法存在的场合这张卡/这只怪兽破坏」 → 己方损失（PASSIVE_CONDITIONAL_SELF_DESTROY, -2.0）
    if re.search(r'(?:没有|不存在).{0,20}(?:场合|时).{0,5}(?:这张卡|这只怪兽|此卡)破坏', text):
        atoms.append(AtomEffect(type='PASSIVE_CONDITIONAL_SELF_DESTROY', base_value=-2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 「没有XX存在的场合这只怪兽送去墓地」 → 己方损失（PASSIVE_CONDITIONAL_SELF_SEND_TO_GY, -2.0）
    if re.search(r'(?:没有|不存在).{0,25}(?:场合|时).{0,5}(?:这张卡|这只怪兽|此卡)送去墓地', text):
        atoms.append(AtomEffect(type='PASSIVE_CONDITIONAL_SELF_SEND_TO_GY', base_value=-2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 「没有XX存在的场合，那只/对方怪兽破坏」 → 对方去除（RULE_DESTROY, +2.5）
    # 由游戏规则而非效果触发的破坏，不可被代破/效果破坏免疫
    if re.search(r'(?:没有|不存在).{0,30}(?:场合|时).{0,10}(?:那只|那些|对方).{0,10}破坏', text):
        atoms.append(AtomEffect(type='RULE_DESTROY', base_value=2.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== SELF_LP_DAMAGE =====
    if re.search(r'(?:自己|自身)[^。，；\n]{0,12}?受到\d+[分点]?的?伤害', text) and '给与' not in text[:30]:
        m = re.search(r'(\d+)伤害', text)
        dmg = int(m.group(1)) if m else 500
        atoms.append(AtomEffect(type='SELF_LP_DAMAGE', base_value=-min(dmg/1000*0.3, 1.5),
                                quantity=dmg, data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「自己失去…基本分」句式（如幻之召唤神 艾克佐迪亚⑤）
    m2 = re.search(r'(?:自己|自身)失去(\d+)(?:基本分|LP|lp)', text)
    if m2:
        dmg = int(m2.group(1))
        if not any(a.type == 'SELF_LP_DAMAGE' for a in atoms):
            atoms.append(AtomEffect(type='SELF_LP_DAMAGE', base_value=-min(dmg/1000*0.3, 1.5),
                                    quantity=dmg, data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「自己支付…基本分」句式——支付LP作为效果惩罚/条件（非发动代价）
    # 如卡通恶魔②：「这张卡的攻击宣言之际，自己必须支付500基本分。」
    m3 = re.search(r'(?:自己)?(?:必须|可以)?支付(\d+)(?:基本分|LP|lp)', text)
    if m3:
        dmg = int(m3.group(1))
        if not any(a.type == 'SELF_LP_DAMAGE' for a in atoms):
            atoms.append(AtomEffect(type='SELF_LP_DAMAGE', base_value=-min(dmg/1000*0.3, 1.5),
                                    quantity=dmg, data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「对对方的战斗伤害由自己代受」——自己承受本应给予对方的战斗伤害
    # 逆转版BATTLE_DAMAGE_REFLECT：伤害方向从"给予对方"转为"由自己承受"
    # 卡例：让步小快马(97637162) ③
    if not any(a.type == 'SELF_LP_DAMAGE' for a in atoms):
        if re.search(r'对(?:方|对手)的?[^。，\n]{0,40}(?:战斗)?伤害(?:由|让|使)(?:自己|自身)(?:代受|承受|承担)', text):
            dmg = 2000
            atoms.append(AtomEffect(type='SELF_LP_DAMAGE', base_value=-min(dmg/1000*0.3, 1.5),
                                    quantity=dmg, data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 注意：照应词解析器可能已移去 "这张卡" （P54-ARCH-3），因此用 (?:这张卡)? 使其可选
    m_sbr = re.search(r'(?:自己|己方)场上没有其他的?.{0,10}存在的场合[,，](?:这张卡)?不能(攻击|发动|作为)', text)
    if m_sbr:
        behavior = m_sbr.group(1)
        sub_map = {'攻击': 'SELF_CANNOT_ATTACK', '发动': 'SELF_CANNOT_ACTIVATE', '作为': 'SELF_CANNOT_BE_USED_AS_MATERIAL'}
        atoms.append(AtomEffect(type='SELF_BEHAVIOR_RESTRICTION', base_value=-1.2,
                                sub_type=sub_map.get(behavior, ''),
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== SELF_BEHAVIOR_RESTRICTION (must attack) =====
    # 「这张卡可以攻击的场合必须作出攻击」——强制攻击（自肃：不能选择不攻击）
    # 卡例：75690317 机巧蛤蟆 四六二四 ①
    # 注意：照应词解析器可能已移去 "这张卡"（P54-ARCH-3），因此用 (?:这张卡)? 使其可选
    # 注意：parse_effect_parts 会在「的场合」+「,」/「发动」处拆分，因此 effect_text 可能仅含「必须作出攻击」
    must_attack = (
        re.search(r'(?:这张卡)?可以攻击的场合必须(?:作出)?攻击', text)
        or (re.search(r'必须(?:作出)?攻击', text) and '必须向' not in text)
    )
    if must_attack:
        if not any(a.type == 'SELF_BEHAVIOR_RESTRICTION' and a.sub_type == 'SELF_MUST_ATTACK' for a in atoms):
            atoms.append(AtomEffect(type='SELF_BEHAVIOR_RESTRICTION', base_value=-0.8,
                                    sub_type='SELF_MUST_ATTACK',
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== P51-ARCH-1: NORMAL_SUMMON_COST_REDUCTION =====
    # 「自己场上有「XX」卡2张以上存在的场合，这张卡可以不用解放作召唤」
    # 注意：照应词解析器可能已移去 "这张卡" （P54-ARCH-3），因此用 (?:这张卡)? 使其可选
    if re.search(r'(?:存在的场合|时)[,，](?:(?:这张|这个)卡)?可以不用解放作(?:通常)?召唤', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 免解放通常召唤句型（条件已在parse_effect_parts中被剥离到condition_text）
    # 「这张卡可以不用解放作召唤」——不含「存在的场合」前缀（条件文本已被parse_effect_parts拆分）
    # 如「时械神 拉法恩」①效果：自己场上没有怪兽存在的场合，这张卡可以不用解放作召唤。
    # 注意用 'NORMAL_SUMMON_COST_REDUCTION' not in existing 防重复，因上方第一行模式
    # 在完整文本（条件未拆分时）已可能命中同一原子。
    if 'NORMAL_SUMMON_COST_REDUCTION' not in existing and re.search(r'(?:这张卡|这个卡)可以不用解放(?:作|并作为)(?:\d*星?怪兽?)?(?:通常)?召唤', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「召唤的场合需要的解放可以不用」→祭品减免（如「古代的进军」③：省略上级召唤的解放）
    # 匹配「XX召唤的场合需要的解放可以不用」句式，与上方「可以不用解放作召唤」结构互补
    if re.search(r'召唤的场合需要的解放可以不用', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「召唤的场合需要的解放可以减少X只」→祭品减免变体
    # 如卡4756629（入魔双蛇杖使）③效果：「入魔」怪兽召唤的场合需要的解放可以减少1只
    if re.search(r'召唤的场合需要的解放可以减少', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「召唤的场合需要的解放减少X只」句式变体——「可以」在「召唤」之前非「解放可以减少」语序
    # 如卡83108603（阳炎柱）：「阳炎兽」怪兽召唤的场合需要的解放减少1只
    if 'NORMAL_SUMMON_COST_REDUCTION' not in existing and re.search(r'召唤的场合需要的解放减少\d+只', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
