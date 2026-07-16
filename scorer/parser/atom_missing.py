"""
一次性补完：缺失的15个原子提取 + 15条框架精确正则
追加到 atom_extractor.py 末尾
"""

def _extract_missing_atoms(atoms: list, text: str, card):
    """
    P50-P57 所有遗漏的原子提取逻辑，精确对应框架指定的正则。
    
    覆盖:
    - NEGATIVE_AURA: 「只要这张卡在怪兽区域存在，其他的自己怪兽不能攻击宣言」
    - PASSIVE_CONDITIONAL_SELF_DESTROY: 「没有场地魔法存在的场合这张卡破坏」
    - SELF_LP_DAMAGE / SELF_BEHAVIOR_RESTRICTION
    - 光环型免疫 (AURA variants)
    - 装备类 (EQUIP_OPPONENT / EQUIP_FROM_FIELD_TO_SELF / EQUIP_TRANSFER)
    - 战斗表示变更 (CHANGE_BATTLE_POSITION)
    - 祭品减免 (NORMAL_SUMMON_COST_REDUCTION)
    - 代替2只解放 (TRIBUTE_SUBSTITUTE_DOUBLE)
    - SET_IN_SLOT / MATERIAL_ROLE_FLEX
    - CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    - PASSIVE_CONDITIONAL_SELF_RESTRICTION
    - ANTI_CHAIN / NEGATE_ACTIVATION_AND_DESTROY 精确区分
    - UNAFFECTED_BY_EFFECTS / UNAFFECTED_BY_SPECIFIC_CARD
    - CANNOT_BE_ATTACK_TARGET
    """
    import re
    from model.card import AtomEffect, ScopeCondition, CardType, MonsterType, TargetOwner, MetaEffectType
    
    existing = {a.type for a in atoms if a.type}
    scopes = _get_scopes_for_extraction(text, card)
    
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
    # 「没有场地魔法存在的场合这张卡破坏」 → 己方损失（PASSIVE_CONDITIONAL_SELF_DESTROY, -2.0）
    if re.search(r'(?:没有|不存在).{0,20}(?:场合|时).{0,5}这张卡破坏', text):
        atoms.append(AtomEffect(type='PASSIVE_CONDITIONAL_SELF_DESTROY', base_value=-2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 「没有XX存在的场合这张卡送去墓地」 → 己方损失（PASSIVE_CONDITIONAL_SELF_SEND_TO_GY, -2.0）
    if re.search(r'(?:没有|不存在).{0,25}(?:场合|时).{0,5}这张卡送去墓地', text):
        atoms.append(AtomEffect(type='PASSIVE_CONDITIONAL_SELF_SEND_TO_GY', base_value=-2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 「没有XX存在的场合，那只/对方怪兽破坏」 → 对方去除（RULE_DESTROY, +2.5）
    # 由游戏规则而非效果触发的破坏，不可被代破/效果破坏免疫
    if re.search(r'(?:没有|不存在).{0,30}(?:场合|时).{0,10}(?:那只|那些|对方).{0,10}破坏', text):
        atoms.append(AtomEffect(type='RULE_DESTROY', base_value=2.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== SELF_LP_DAMAGE =====
    if re.search(r'(?:自己|自身)受到\d+伤害', text) and '给与' not in text[:30]:
        m = re.search(r'(\d+)伤害', text)
        dmg = int(m.group(1)) if m else 500
        atoms.append(AtomEffect(type='SELF_LP_DAMAGE', base_value=-min(dmg/1000*0.3, 1.5),
                                quantity=dmg, data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== P51-ARCH-2: SELF_BEHAVIOR_RESTRICTION =====
    # 「自己场上没有其他的「XX」卡存在的场合，这张卡不能攻击」
    # 注意：照应词解析器可能已移去 "这张卡" （P54-ARCH-3），因此用 (?:这张卡)? 使其可选
    m_sbr = re.search(r'(?:自己|己方)场上没有其他的?.{0,10}存在的场合[,，](?:这张卡)?不能(攻击|发动|作为)', text)
    if m_sbr:
        behavior = m_sbr.group(1)
        sub_map = {'攻击': 'SELF_CANNOT_ATTACK', '发动': 'SELF_CANNOT_ACTIVATE', '作为': 'SELF_CANNOT_BE_USED_AS_MATERIAL'}
        atoms.append(AtomEffect(type='SELF_BEHAVIOR_RESTRICTION', base_value=-1.2,
                                sub_type=sub_map.get(behavior, ''),
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== P51-ARCH-1: NORMAL_SUMMON_COST_REDUCTION =====
    # 「自己场上有「XX」卡2张以上存在的场合，这张卡可以不用解放作召唤」
    # 注意：照应词解析器可能已移去 "这张卡" （P54-ARCH-3），因此用 (?:这张卡)? 使其可选
    if re.search(r'(?:存在的场合|时)[,，](?:这张卡)?可以不用解放作召唤', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「召唤的场合需要的解放可以不用」→祭品减免（如「古代的进军」③：省略上级召唤的解放）
    # 匹配「XX召唤的场合需要的解放可以不用」句式，与上方「可以不用解放作召唤」结构互补
    if re.search(r'召唤的场合需要的解放可以不用', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 「召唤的场合需要的解放可以减少X只」→祭品减免变体
    # 如卡4756629（入魔双蛇杖使）③效果：「入魔」怪兽召唤的场合需要的解放可以减少1只
    if re.search(r'召唤的场合需要的解放可以减少', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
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
    
    # ===== TRIBUTE_SUBSTITUTE_DOUBLE =====
    # 「这张卡可以作为2只解放的代替」
    if re.search(r'可以作为(\d)只(?:的?(?:数量)?(?:解放|祭品))', text):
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
    ]
    if any(re.search(p, text) for p in pos_patterns):
        atoms.append(AtomEffect(type='CHANGE_BATTLE_POSITION', base_value=0.8,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== 装备类 =====
    # EQUIP_OPPONENT: 「把这张卡当作装备卡使用给对方场上的怪兽装备」
    # P??-FIX: 扩展匹配「当作装备卡使用给那只怪兽装备」句式——当对方出现在文本任意处时
    #          （条件分句中已确立对方怪兽为目标，效果分句用照应词「那只」回指），仍应归类EQUIP_OPPONENT
    if re.search(r'(?:给|对)对方.{0,10}(?:怪兽|场上).{0,10}装备', text):
        atoms.append(AtomEffect(type='EQUIP_OPPONENT', base_value=1.5,
                                target_owner=TargetOwner.OPPONENT, data_source_layer='L0_TEXT_EXTRACTABLE'))
    elif re.search(r'当作装备卡使用给.{0,30}装备', text) and '对方' in text:
        atoms.append(AtomEffect(type='EQUIP_OPPONENT', base_value=1.5,
                                target_owner=TargetOwner.OPPONENT, data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # EQUIP_FROM_FIELD_TO_SELF: 「把自己场上1只怪兽当作装备卡使用给这张卡装备」
    if re.search(r'把自己场上.{0,10}(?:怪兽|卡).{0,10}当作装备卡.{0,5}给这张卡装备', text):
        atoms.append(AtomEffect(type='EQUIP_FROM_FIELD_TO_SELF', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # EQUIP_TRANSFER: 「把这张卡装备的装备卡转移到正确对象」
    if re.search(r'装备卡.{0,5}转移', text):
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
    if re.search(r'当作装备卡使用给.{0,30}装备', text) and '对方' not in _equip_text:
        # 防止 EQUIP_OPPONENT 已匹配时再添加 EQUIP_SELF（互斥关系）
        if not any(a.type in ('EQUIP_OPPONENT',) for a in atoms):
            atoms.append(AtomEffect(type='EQUIP_SELF', base_value=1.0,
                                     target_owner=TargetOwner.OWN,
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== SET_IN_SLOT =====
    # 魔法/陷阱卡直接在场上盖放（非发动）
    if re.search(r'(?:从卡组|从手卡).{0,10}(?:在场上盖放|当作.{0,5}盖放|放置到魔陷)', text):
        atoms.append(AtomEffect(type='SET_IN_SLOT', base_value=1.2,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P88-FIX-3: 可以不送去墓地直接盖放（如虫惑魔系列）
    # 发动后的陷阱卡可以不送去墓地直接盖放在场上
    if re.search(r'可以不送去墓地直接盖放', text):
        atoms.append(AtomEffect(type='SET_IN_SLOT', base_value=1.2,
                                placement_face_down=True,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # ===== MATERIAL_ROLE_FLEX 由下方正则匹配（# 可以当作调整以外的怪兽使用）=====
    # NOTE: "在规则上也当作「XX」卡使用" 是 NAME_TREATED_AS_ARCHETYPE 字段声明，
    #       非 MATERIAL_ROLE_FLEX 素材角色翻转（§2.4.1.9 vs §2.4.1.5b）
    

    
    # ===== MATERIAL_ARCHETYPE_GRANT: 当作「字段」怪兽使用（融合素材的字段赋予） =====
    # 例：「神艺学的破坏-袭击-」②：这个回合，把那只表侧表示怪兽作为融合素材的场合，可以当作「神艺」怪兽使用。
    if re.search(r'当作「([^」]+)」怪兽使用', text):
        atoms.append(AtomEffect(type='MATERIAL_ARCHETYPE_GRANT', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== MATERIAL_FROM_HAND: 素材位置灵活化——手卡的这张卡也能作为素材 =====
    # 例：「微码编码员」①：…手卡的这张卡也能作为连接素材。
    # 匹配「手卡(的)这张卡也能作为...素材」句式
    if re.search(r'手卡的?这张卡也?能作为.{0,20}(?:连接|链接|融合|同调|超量|仪式)素材', text):
        atoms.append(AtomEffect(type='MATERIAL_FROM_HAND', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== 本轮补充：16条缺失正则 =====
    # FIELD_ARCHETYPE_LIMIT——字段级场上数量锁
    # 匹配「XX」怪兽在场上只能有N只表侧表示存在
    # 约束由card_db.py通过field_slot_limits捕获，icp.py通过FIELD_STATE_CONSTRAINT单独扣分
    # 此处生成标记原子（base_value=0）以通过ANOMALY_PARTIAL_ATOMS检查
    if re.search(r'「([^」]+)」怪兽在场上只能有(\d+)只表侧表示存在', text):
        atoms.append(AtomEffect(type='FIELD_ARCHETYPE_LIMIT', base_value=0.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # NAME_ON_FIELD_LIMIT——同名在场限制
    # 匹配「XX」在自己场上/场上只能有N只表侧表示存在（自名在场限制）
    # 约束由icp.py通过NAME_ON_FIELD_LIMIT trigger_condition单独扣分
    # 此处生成标记原子以通过ANOMALY_PARTIAL_ATOMS检查
    if re.search(r'「([^」]+)」在(?:自己)?场上只能有(\d+)[张只]表侧表示存在', text):
        atoms.append(AtomEffect(type='FIELD_ARCHETYPE_LIMIT', base_value=0.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # 可以作为N只的解放
    m = re.search(r'这张卡可以作为(\d+)只的(?:数量解放|解放|祭品)', text)
    if m:
        atoms.append(AtomEffect(type='TRIBUTE_SUBSTITUTE_DOUBLE', base_value=1.2,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # MATERIAL_ROLE_FLEX: 素材角色翻转——§2.4.1.5b 子类型B
    # 模式1: 「可以当作调整以外的怪兽使用」「把这张卡当作调整以外的怪兽使用」
    # 模式2: 「可以当作调整怪兽使用/当作非调整怪兽使用/作为素材」
    # 模式3: 「当作调整使用」（无「怪兽」或「的怪兽」中缀，如「白森林的魔女」③）
    if (re.search(r'(?:可以)?(?:把这张卡)?当作调整(?:以外)?的怪兽使用', text)
            or re.search(r'(?:可以)?当作(?:调整|非调整)怪兽(?:使用|作为素材)', text)
            or re.search(r'当作调整使用', text)):
        atoms.append(AtomEffect(type='MATERIAL_ROLE_FLEX', base_value=1.3,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 1回合1次，从以下效果选N个发动
    if re.search(r'1回合1次.*从以下效果中?(?:选择|选)(\d+)个(?:发动|适用)', text):
        atoms.append(AtomEffect(type='CHOOSE_ONE', base_value=0.8,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 这张卡也能通过...来发动
    if re.search(r'(?:这张卡|此卡)也能.{0,30}(?:解放|送去墓地|除外)来发动', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 也能通过...来发动
    if re.search(r'也能通过.{0,20}来发动', text) and 'NORMAL_SUMMON_COST_REDUCTION' not in str([a.type for a in atoms]):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 选择两方/双方适用
    m = re.search(r'可以选(两方|双方|全部|(\d+)方)(?:适用|发动)', text)
    if m:
        atoms.append(AtomEffect(type='CHOOSE_ONE', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 装备转移：把这张卡装备的N张给M只装备
    m = re.search(r'装备的(\d+)张「([^」]+)」给.{0,10}(\d+)只', text)
    if m:
        atoms.append(AtomEffect(type='EQUIP_TRANSFER', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 双方全部/所有破坏
    if re.search(r'双方.{0,10}(?:全部|所有).{0,5}破坏', text):
        atoms.append(AtomEffect(type='DESTROY_MASS', base_value=3.5, quantity=3,
                                target_owner=TargetOwner.BOTH,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 回到手卡（完整语境——非cost）
    if re.search(r'选.{0,20}(?:回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)', text) and '对方' in text:
        atoms.append(AtomEffect(type='BOUNCE', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 不受「XX」的效果影响
    if re.search(r'不受「([^」]+)」的效果影响', text):
        atoms.append(AtomEffect(type='UNAFFECTED_BY_SPECIFIC_CARD', base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 不能为上级召唤/仪式召唤/特殊召唤而解放
    if re.search(r'不能为(?:上级召唤|仪式召唤|特殊召唤)而解放', text):
        atoms.append(AtomEffect(type='TRIBUTE_IMMUNE', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 攻击力上升指示物数量×N
    m = re.search(r'(?:攻击力|守备力)上升(?:这张卡的)?(.+?)指示物数量×?(\d+)', text)
    if m:
        atoms.append(AtomEffect(type='ATK_GAIN', base_value=float(m.group(2))*0.3,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 原本卡名是「XX」的
    if re.search(r'原本卡名是「([^」]+)」的', text):
        atoms.append(AtomEffect(type='NAME_CHANGE', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 合计直到N以上
    m = re.search(r'(?:合计|总计|攻击力合计|守备力合计).{0,10}直到(\d+)以上', text)
    if m:
        atoms.append(AtomEffect(type='COST_TRIBUTE_VARIABLE_EXPECTED', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    
    # RITUAL_TRIBUTE_SUBSTITUTE: 仪式召唤的解放代替——超量素材取除
    # 例：「自己进行仪式召唤的场合，也能把那些解放的怪兽从这张卡的超量素材取除」
    # 这是将仪式召唤的解放cost替换为超量素材取除的代替效果
    if re.search(r'把那些解放的怪兽从(?:这张卡|此卡)的超量素材取除', text):
        atoms.append(AtomEffect(type='RITUAL_TRIBUTE_SUBSTITUTE', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # P??-FIX: 从手卡发动Quick Effect权限授予
    # 如「自己·对方回合自己可以把「魔弹」魔法·陷阱卡从手卡发动」
    # 检测: 双方回合语境 + 从手卡发动许可
    _meta_activation_m = re.search(
        r'自己·对方回合.{0,30}(?:可以|能)把.{0,80}从手卡发动', text
    )
    if _meta_activation_m:
        # 提取受影响的字段/卡名作为scope
        _arch_m = re.search(r'「([^」]+)」', text)
        _scope_list = []
        if _arch_m:
            _arch_name = _arch_m.group(1)
            _scope_list.append(ScopeCondition(scope_type="ARCHETYPE", value=_arch_name))
        _scope_list.append(ScopeCondition(scope_type="LOCATION", value="HAND"))
        atoms.append(AtomEffect(
            type='META_ACTIVATION_TIMING_EXPAND',
            base_value=2.5,
            quantity=1,
            meta_effect_type=MetaEffectType.META_ACTIVATION_TIMING_EXPAND,
            meta_effect_scope=_scope_list,
            data_source_layer='L1_D_COMPUTABLE',
        ))

    # ===== FIELD_SPELL_GRANT: field becomes specific field spell =====
    # Match patterns like u201c场地变成「王家长眠之谷」” (field becomes Necrovalley)
    if re.search(r'场地变[成位]「[^」]+」', text):
        atoms.append(AtomEffect(type='FIELD_SPELL_GRANT', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== ZONE_RELOCATE: 怪兽在主要怪兽区域之间移动位置 =====
    # Pattern: u300c选自己场上1只「机块」怪兽，那个位置向其他的自己的主要怪兽区域移动u300d
    # Select a monster on field, move it to another Main Monster Zone.
    if re.search(r'位置向.{0,30}(?:主要)?怪兽(?:卡)?区域(?:移动|转移)', text):
        atoms.append(AtomEffect(type='ZONE_RELOCATE', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== META_EFFECT_GRANT: force another card's effects to apply to opponent =====
    # Pattern: 「XX」的效果不论[condition]而全部对对方适用
    # Example: 「清透世界」的效果不论属性而全部对对方适用 (card 6089145 effect 3)
    # This is a meta-effect that modifies how another card's effects apply, forcing
    # them to bypass normal conditions/restrictions and apply to the opponent.
    _force_apply_m = re.search(
        r'「([^」]+)」的?效果不论[^。，\n]*?而[^。，\n]*?对(?:对方|对手)适用',
        text
    )
    if _force_apply_m:
        _arch_name = _force_apply_m.group(1)
        _scope_list = [ScopeCondition(scope_type="EXACT_NAME", value=_arch_name)]
        atoms.append(AtomEffect(
            type='META_EFFECT_GRANT',
            base_value=2.5,
            meta_effect_type=MetaEffectType.META_ACTIVATION_TIMING_EXPAND,
            meta_effect_scope=_scope_list,
            meta_effect_target_type="FORCE_EFFECT_TO_OPPONENT",
            data_source_layer='L0_TEXT_EXTRACTABLE',
        ))

    # ===== FORCE_ATTACK_TO_SELF: 必须向这张卡作出攻击（嘲讽/强制攻击） =====
    # Pattern: 「可以攻击的对方怪兽必须向这张卡作出攻击」
    # Continuous taunt effect that forces opponent monsters to attack this card.
    # P??-FIX: Also match equip-card taunt — 「对方只能攻击装备了这张卡的怪兽」
    # (opponent can only attack the monster equipped with this card)
    if not any(a.type == 'FORCE_ATTACK_TO_SELF' for a in atoms):
        if re.search(r'必须向(?:这张卡|此卡)(?:作出)?攻击', text):
            atoms.append(AtomEffect(type='FORCE_ATTACK_TO_SELF', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
        elif re.search(r'只能攻击.{0,30}装备了这张卡', text):
            atoms.append(AtomEffect(type='FORCE_ATTACK_TO_SELF', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    return atoms


def _get_scopes_for_extraction(text: str, card):
    """轻量级scope提取，避免循环导入"""
    import re
    from model.card import ScopeCondition
    scopes = []
    primary = []
    if re.search(r'(?:这张卡|此卡)', text) and '对方' not in text[:20]:
        primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        if name != card.name and name not in card.archetypes:
            primary.append(ScopeCondition(scope_type="EXACT_NAME", value=name))
    if primary:
        scopes.append(primary)
    return scopes


# ===== P53-FIX-2: PASSIVE隐式出场条件 =====
def _detect_passive_implicit_summon_condition(effect_text: str):
    """「这个方法特殊召唤的这张卡的攻击力·守备力变成10000」
    自动检测为PASSIVE + SPECIAL_SUMMONED_BY_OWN_RULE
    """
    import re
    m = re.search(r'这个方法特殊召唤的这张卡的(攻击力|守备力|攻击力·守备力)变[成位](\d+)', effect_text)
    if m and not re.search(r'(?:发动|才能|场合|时)', effect_text):
        return True
    return False
