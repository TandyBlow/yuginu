"""_group2 — 由 atom_missing.py 拆出"""


def _extract_atoms_group2(atoms, text, card, original_text, existing, scopes):
    import re
    from model.card import AtomEffect, TargetOwner
    # ===== 光环型免疫 (AURA variants) =====
    # 「只要这张卡在场上存在，自己场上的XX怪兽不会被战斗破坏」
    is_aura = bool(re.search(r'(?:只要|若).{0,40}(?:存在|限).{0,10}(?:自己|对方)', text))
    if is_aura:
        if re.search(r'不会被[^。，\n]{0,12}?战斗破坏', text) and 'BATTLE_DESTROY_IMMUNE_AURA' not in existing:
            atoms.append(AtomEffect(type='BATTLE_DESTROY_IMMUNE_AURA', base_value=2.2,
                                    protection_target='SCOPE_OTHERS', data_source_layer='L0_TEXT_EXTRACTABLE'))
        if re.search(r'不会被[^。，\n]{0,15}效果破坏', text) and 'EFFECT_DESTROY_IMMUNE_AURA' not in existing:
            atoms.append(AtomEffect(type='EFFECT_DESTROY_IMMUNE_AURA', base_value=3.0,
                                    protection_target='SCOPE_OTHERS', data_source_layer='L0_TEXT_EXTRACTABLE'))
        if re.search(r'不会成为[^。，\n]{0,20}对象', text) and 'TARGET_IMMUNE_AURA' not in existing:
            atoms.append(AtomEffect(type='TARGET_IMMUNE_AURA', base_value=2.5,
                                    protection_target='SCOPE_OTHERS', data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== ANTI_CHAIN =====
    # 「不能对应这张卡的发动把效果发动」
    # PXX-FIX: 放宽间隔限制——实际文本间隔可达15+字符（如「不能对应自己的「玄化」怪兽的效果的发动」）
    if re.search(r'不能对应[^。]*?发动', text):
        atoms.append(AtomEffect(type='ANTI_CHAIN', base_value=3.5, data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== NEGATE_ACTIVATION_AND_DESTROY vs NEGATE_EFFECT_AND_DESTROY 精确区分 =====
    # 「发动无效并破坏」vs「效果无效并破坏」
    if re.search(r'发动无效.{0,5}破坏', text) and 'NEGATE_ACTIVATION_AND_DESTROY' not in existing:
        atoms.append(AtomEffect(type='NEGATE_ACTIVATION_AND_DESTROY', base_value=4.0,
                                scopes_groups=scopes, data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== UNAFFECTED_BY_EFFECTS (完全不受影响) =====
    if re.search(r'不受.{0,5}效果影响', text) and 'UNAFFECTED_BY_EFFECTS' not in existing:
        if re.search(r'不受(?:其他|这张卡以外的)卡的效果影响', text):
            atoms.append(AtomEffect(type='UNAFFECTED_BY_EFFECTS', base_value=3.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
        elif re.search(r'不受.{0,10}怪兽的效果影响', text):
            atoms.append(AtomEffect(type='UNAFFECTED_BY_SPECIFIC_CARD', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== UNAFFECTED_BY_SPECIFIC_CARD (不受特定卡影响) =====
    if re.search(r'不受「[^」]+」的效果影响', text) and 'UNAFFECTED_BY_SPECIFIC_CARD' not in existing:
        atoms.append(AtomEffect(type='UNAFFECTED_BY_SPECIFIC_CARD', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # ===== UNAFFECTED_BY_SPECIFIC_CARD — 「XX」的效果对[自己/这张卡]不适用 (does not apply) =====
    # e.g. 「清透世界」的效果对自己不适用  (card 7102732 清透狂怒石人)
    if re.search(r'「([^」]+)」的效果对(?:自己|这张卡)不适用', text) and 'UNAFFECTED_BY_SPECIFIC_CARD' not in existing:
        atoms.append(AtomEffect(type='UNAFFECTED_BY_SPECIFIC_CARD', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== CANNOT_BE_ATTACK_TARGET =====
    # P??-FIX: Expanded to also match "不能选择...作为攻击对象" (e.g. card 675319
    # 十二阵·签订 effect ②: "对方不能选择除...以外的...作为攻击对象")
    if re.search(r'不能(?:被|选择.{0,60}作为|作为)攻击对象', text):
        atoms.append(AtomEffect(type='CANNOT_BE_ATTACK_TARGET', base_value=0.8,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== GY_BANISH_MACRO: 墓地除外宏效果 =====
    # 「被送去墓地的怪兽不去墓地而除外」(次元的裂缝/大宇宙等)
    # Continuous replacement: monsters sent to GY are banished instead
    if 'GY_BANISH_MACRO' not in existing:
        if re.search(r'不去墓地[^。，\n]{0,40}(?:除外|banish)', text):
            atoms.append(AtomEffect(type='GY_BANISH_MACRO', base_value=3.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== TRIBUTE_SUBSTITUTE_DOUBLE =====
    # 「这张卡可以作为2只解放的代替」
    if re.search(r'可以作为(\d)只(?:份)?(?:的?(?:数量)?的?(?:解放|祭品))', text):
        atoms.append(AtomEffect(type='TRIBUTE_SUBSTITUTE_DOUBLE', base_value=1.2,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== CHANGE_BATTLE_POSITION =====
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
        r'(?:変更|变更|变).{0,60}表示形式',
    ]
    if any(re.search(p, text) for p in pos_patterns):
        atoms.append(AtomEffect(type='CHANGE_BATTLE_POSITION', base_value=0.8,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== 装备类 =====
    # EQUIP_OPPONENT: 「把这张卡当作装备卡使用给对方场上的怪兽装备」
    # P??-FIX: 扩展匹配「当作装备卡使用给那只怪兽装备」句式——当对方出现在文本任意处时
    #          （条件分句中已确立对方怪兽为目标，效果分句用照应词「那只」回指），仍应归类EQUIP_OPPONENT
    if re.search(r'(?:给|对).{0,10}对方.{0,10}(?:怪兽|场上).{0,10}装备', text):
        atoms.append(AtomEffect(type='EQUIP_OPPONENT', base_value=1.5,
                                target_owner=TargetOwner.OPPONENT, data_source_layer='L0_TEXT_EXTRACTABLE'))
    elif re.search(r'当作装备(?:魔法)?卡使用给.{0,30}装备', text) and '对方' in text:
        atoms.append(AtomEffect(type='EQUIP_OPPONENT', base_value=1.5,
                                target_owner=TargetOwner.OPPONENT, data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # EQUIP_FROM_FIELD_TO_SELF: 「把自己场上1只怪兽当作装备卡使用给这张卡装备」
    if re.search(r'把自己场上.{0,10}(?:怪兽|卡).{0,10}当作装备卡.{0,5}给这张卡装备', text):
        atoms.append(AtomEffect(type='EQUIP_FROM_FIELD_TO_SELF', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # EQUIP_TRANSFER: 「把这张卡装备的装备卡转移到正确对象」
    # 全池审计#7: 补"转换"动词（善变的裁缝师"装备卡，转换给"）
    if re.search(r'装备卡.{0,5}(?:转移|转换)', text):
        atoms.append(AtomEffect(type='EQUIP_TRANSFER', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # EQUIP_OPPONENT_TO_SELF: 对方怪兽给这张卡装备（吸收对方怪兽为装备卡）
    # 例: 「那只对方同调怪兽给这张卡装备」（机皇帝 神陆∞）
    if re.search(r'(?:对方|对手).{0,30}给(?:这张卡|此卡)装备', text):
        atoms.append(AtomEffect(type='EQUIP_FROM_FIELD_TO_SELF', base_value=1.0,
                                 target_owner=TargetOwner.OPPONENT,
                                 data_source_layer='L0_TEXT_EXTRACTABLE'))

    # EQUIP_SELF: 自身当作装备卡使用给己方怪兽装备（P100-FIX: 新增自装备原子）
    # 例: 「这张卡当作装备卡使用给那只自己怪兽装备」(1295442 冰水艇 霓石海神盔虾①)
    # 与EQUIP_OPPONENT互斥——EQUIP_SELF仅匹配目标为己方怪兽、无"对方"关键词的情况
    # 注意: 仅检查效果部分（"才能发动"之后）的"对方"，避免条件中"自己·对方回合"等干扰
    # P??-FIX: 使用正则分割以处理「才能把这张卡发动」「才能从手卡把这张卡发动」等变体
    _equip_activation_m = re.search(r'才能.*?发动', text)
    _equip_text = text[_equip_activation_m.end():] if _equip_activation_m else text
    if re.search(r'当作装备(?:魔法)?卡使用给.{0,30}装备', text) and '对方' not in _equip_text:
        # 防止 EQUIP_OPPONENT 已匹配时再添加 EQUIP_SELF（互斥关系）
        if not any(a.type in ('EQUIP_OPPONENT',) for a in atoms):
            atoms.append(AtomEffect(type='EQUIP_SELF', base_value=1.0,
                                     target_owner=TargetOwner.OWN,
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))

    # P??-FIX: EQUIP_FROM_GY — 从墓地装备装备卡到己方怪兽
    # 例: 「传说的战士 吉尔福德」69933858：把自己墓地存在的装备卡尽可能装备到自己场上的战士族怪兽上。
    # 匹配句式：把[自己]墓地存在的装备卡...装备到（无「从」字结构）
    # P??-FIX: 扩展匹配「将...存在于自己墓地里的...装备在」句式
    # 例: 「蹴杀者」90407382：将1张存在于自己墓地里的装备魔法卡装备在这张卡身上。
    if (re.search(r'把(?:自己)?墓地存在的装备卡[^。，\n]*?装备到', text) or
        re.search(r'(?:把|将)[^。，\n]*?存在于(?:自己)?墓地里的[^。，\n]*?装备[在到]', text) or
        re.search(r'从(?:自己)?的?墓地(?:里|中)?(?:选择|选)[^。，\n]*?装备[在到]', text)):
        if not any(a.type in ('EQUIP_OPPONENT',) for a in atoms):
            atoms.append(AtomEffect(type='EQUIP_SELF', base_value=1.0,
                                     source_locations={'GY'},
                                     target_owner=TargetOwner.OWN,
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))

    # P??-FIX: EQUIP_SELF_FROM_GY — 「把这张卡装备」「把此卡装备」句式
    # 例: 「光之圣剑 丹内尔」③：那只自己怪兽把这张卡装备。
    # 与EQUIP_OPPONENT互斥——仅匹配目标为己方怪兽、无"对方"关键词的情况
    if re.search(r'把(?:这张卡|此卡)装备', text) and '对方' not in text:
        if not any(a.type in ('EQUIP_OPPONENT',) for a in atoms):
            atoms.append(AtomEffect(type='EQUIP_SELF', base_value=1.0,
                                     target_owner=TargetOwner.OWN,
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))

    # P??-FIX: EQUIP_SELF_FROM_GY_V2 — 「把作为对象的卡装备」句式
    # 例: 大日球体(75886890) ②：这张卡装备过的怪兽把作为对象的卡装备。
    # 「作为对象的」回指前文取对象从句（如「以...为对象才能发动」），
    # 描述将已取对象的装备卡（通常从墓地）装备到指定怪兽的动作。
    if re.search(r'把作为对象的.{0,20}装备', text) and '对方' not in text:
        if not any(a.type in ('EQUIP_OPPONENT', 'EQUIP_FROM_FIELD_TO_SELF', 'EQUIP_SELF', 'EQUIP_TRANSFER') for a in atoms):
            atoms.append(AtomEffect(type='EQUIP_SELF', base_value=1.0,
                                     target_owner=TargetOwner.OWN,
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))

    # P??-FIX: EQUIP_MONSTER — equip one field monster to another monster (intra-field equipment)
    # Pattern: "给[monster]怪兽装备" (equip X to monster Y)
    # Does NOT match patterns already caught by EQUIP_OPPONENT (requires 对方),
    # EQUIP_FROM_FIELD_TO_SELF (requires 这张卡), or EQUIP_SELF (requires 当作装备卡使用).
    # Example: "选择的1只怪兽给另1只怪兽装备" (64038662 可变形态)
    # P??-FIX: Also check original_text (before anaphoric resolution) for patterns where
    # anaphoric pronouns like "那只怪兽" were removed by the resolver, leaving "给装备"
    # with no "怪兽" keyword to match against. (Card 78527720 灰姑娘 ②)
    if not any(a.type in ('EQUIP_OPPONENT', 'EQUIP_FROM_FIELD_TO_SELF', 'EQUIP_SELF', 'EQUIP_TRANSFER') for a in atoms):
        _equip_search_text = original_text if (original_text and not re.search(r'给[^。，]{0,30}怪兽装备', text)) else text
        if re.search(r'给[^。，]{0,30}怪兽装备', _equip_search_text):
            atoms.append(AtomEffect(type='EQUIP_FROM_FIELD_TO_SELF', base_value=1.0,
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))
