"""_group4 — 由 atom_missing.py 拆出"""


def _extract_atoms_group4(atoms, text, card, original_text, existing, scopes):
    import re
    from model.card import AtomEffect, MetaEffectType, ScopeCondition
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
    # P??-FIX: 从手卡发动权限授予（回合限定·非Quick EffectMeta）
    # 如「水泡幻像」80075749: "这个回合，自己可以从手卡发动1张陷阱卡。"
    # 匹配: 回合限定语境 + 从手卡发动 + 陷阱卡/魔法卡
    _hand_activate_m = re.search(
        r'这个回合.{0,30}(?:可以|能)从手卡发动.{0,30}(?:陷阱卡|陷阱|魔法卡|魔法)', text
    ) if not _meta_activation_m else None
    # P??-FIX: 从手卡发动权限授予（在对方/自己回合可以把字段卡从手卡发动）
    # 如「神碑之泉」①: "自己在对方回合可以把「神碑」速攻魔法卡从手卡发动"
    # 与 _meta_activation_m 的区别：指定具体回合(对方/自己)而非双方Quick EffectMeta
    _opponent_turn_activate_m = re.search(
        r'在(?:对方|自己)回合.{0,20}(?:可以|能)把.{0,80}从手卡发动', text
    ) if not (_meta_activation_m or _hand_activate_m) else None
    if _meta_activation_m or _hand_activate_m or _opponent_turn_activate_m:
        # 提取受影响的字段/卡名作为scope
        _arch_m = re.search(r'「([^」]+)」', text)
        _scope_list = []
        if _arch_m:
            _arch_name = _arch_m.group(1)
            _scope_list.append(ScopeCondition(scope_type="ARCHETYPE", value=_arch_name))
        _scope_list.append(ScopeCondition(scope_type="LOCATION", value="HAND"))
        base_val = 2.0 if _hand_activate_m else (2.0 if _opponent_turn_activate_m else 2.5)
        atoms.append(AtomEffect(
            type='META_ACTIVATION_TIMING_EXPAND',
            base_value=base_val,
            quantity=1,
            meta_effect_type=MetaEffectType.META_ACTIVATION_TIMING_EXPAND,
            meta_effect_scope=_scope_list,
            data_source_layer='L1_D_COMPUTABLE',
        ))

    # ===== QUICK_EFFECT_GRANT: 变成对方回合也能发动的效果 =====
    # 「金色魅惑的女王」②: "原本卡名包含「魅惑的女王」的自己怪兽持有的自身把怪兽装备的效果变成对方回合也能发动的效果。"
    # Grants Quick EffectMeta timing to specific effects (continuous modification)
    if re.search(r'变成对方回合也能(?:发动|使用)的效果', text):
        _arch_m = re.search(r'「([^」]+)」', text)
        _scope_list = []
        if _arch_m:
            _arch_name = _arch_m.group(1)
            _scope_list.append(ScopeCondition(scope_type="ARCHETYPE", value=_arch_name))
        atoms.append(AtomEffect(
            type='META_ACTIVATION_TIMING_EXPAND',
            base_value=2.0,
            quantity=1,
            meta_effect_type=MetaEffectType.META_ACTIVATION_TIMING_EXPAND,
            meta_effect_scope=_scope_list,
            data_source_layer='L0_TEXT_EXTRACTABLE',
        ))

    # ===== FIELD_SPELL_GRANT: field becomes specific field spell =====
    # Match patterns like u201c场地变成「王家长眠之谷」u201d (field becomes Necrovalley)
    if re.search(r'场地变[成位]「[^」]+」', text):
        atoms.append(AtomEffect(type='FIELD_SPELL_GRANT', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== ZONE_RELOCATE: 怪兽在主要怪兽区域之间移动位置 =====
    # Pattern: u300c选自己场上1只「机块」怪兽，那个位置向其他的自己的主要怪兽区域移动u300d
    # Also match bare "向...区域移动" (without "位置" prefix), e.g. card 97729135 (互瞪):
    #   "那只对方怪兽向和那自己的额外怪兽区域的怪兽相同纵列的对方的主要怪兽区域移动"
    # Select a monster on field, move it to another Main Monster Zone.
    if re.search(r'(?:位置)?向.{0,60}(?:主要)?(?:怪兽)?(?:卡)?区域(?:移动|转移)', text):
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

    # ===== XYZ_MATERIAL_COUNT_MULTIPLIER: 超量素材数量倍增 =====
    # 「这张卡可以作为2只数量的超量素材」(counts as N Xyz Materials)
    # 纹章兽 狮鹫 ② 等——超量召唤时当作N只超量素材使用
    if re.search(r'作为(\d+)只数量的(?:超量|XYZ|エクシーズ)素材', text):
        atoms.append(AtomEffect(type='TRIBUTE_SUBSTITUTE_DOUBLE', base_value=1.2,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== MONSTER_ABILITY_GRANT: 当作XX怪兽使用（卡通/灵魂/二重/反转/同盟等能力赋予）=====
    # 「这张卡当作卡通怪兽使用」等——卡片被当作特定怪兽能力类型使用
    # Ability keywords 对应 scope_extractor.py 及 trigger_detector.py 的 ability_map
    if not any(a.type == 'MONSTER_ABILITY_GRANT' for a in atoms):
        if re.search(r'当作(?:卡通|灵魂|二重|反转|同盟|调整|再1次召唤的状态)(?:怪兽)?使用', text):
            atoms.append(AtomEffect(type='MONSTER_ABILITY_GRANT', base_value=0.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== BATTLE_DAMAGE_REFLECT: 战斗伤害反射/转移——对自己的战斗伤害由对方代受 =====
    # Pattern: 「自己的XX怪兽的战斗发生的对自己的战斗伤害由对方代受」
    # 卡例：噩梦之苦痛(65261141) ③
    # BATTLE_DAMAGE_REFLECT已在模型和catalog中定义（base=2.0），但从未被提取
    if not any(a.type == 'BATTLE_DAMAGE_REFLECT' for a in atoms):
        if re.search(r'(?:自己受到的?|对自己的)[^。，\\n]{0,40}伤害(?:由|让|使)(?:对方|对手)也?(?:代受|承受|承担)', text):
            atoms.append(AtomEffect(type='BATTLE_DAMAGE_REFLECT', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== FORCE_ATTACK_TO_SELF: 必须向这张卡作出攻击（嘲讽/强制攻击） =====
    # Pattern: 「可以攻击的对方怪兽必须向这张卡作出攻击」
    # Continuous taunt effect that forces opponent monsters to attack this card.
    # P??-FIX: Also match equip-card taunt — 「对方只能攻击装备了这张卡的怪兽」
    # (opponent can only attack the monster equipped with this card)
    # PXX-FIX: 扩展匹配「必须向「XX」怪兽作出攻击」——强制攻击指定字段怪兽
    # 卡例：噩梦之苦痛(65261141) ②：可以攻击的对方怪兽必须向「于贝尔」怪兽作出攻击
    if not any(a.type == 'FORCE_ATTACK_TO_SELF' for a in atoms):
        if re.search(r'必须向(?:这张卡|此卡)(?:作出)?攻击', text):
            atoms.append(AtomEffect(type='FORCE_ATTACK_TO_SELF', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
        elif re.search(r'必须向「[^」]+」怪兽(?:作出)?攻击', text):
            atoms.append(AtomEffect(type='FORCE_ATTACK_TO_SELF', base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
        elif re.search(r'只能攻击.{0,30}装备了这张卡', text):
            atoms.append(AtomEffect(type='FORCE_ATTACK_TO_SELF', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== SELF_BANISH_ON_LEAVE_FIELD: 表侧表示的这张卡从场上离开的场合除外 =====
    # Common OCG trigger clause: when this face-up card leaves the field, banish it.
    # This is a game-mechanics trigger effect, NOT a penalty. It bypasses the
    # "自身惩罚性除外" suppression in _extract_removal which incorrectly treats
    # all self-banish as penalty.
    if 'BANISH' not in existing:
        _leave_banish = re.search(
            r'(?:表侧表示)?的?这张卡(?:从场上离开|离场)的场合[^。]*?除外', text
        )
        if _leave_banish:
            atoms.append(AtomEffect(
                type='BANISH',
                base_value=0.2,
                is_self=True,
                source_locations={'FIELD'},
                quantity=1,
                data_source_layer='L0_TEXT_EXTRACTABLE',
            ))

    # ===== ALT_WIN_CONDITION: 特殊胜利条件（决斗胜利等） =====
    if re.search(r'决斗胜利', text) and 'ALT_WIN_CONDITION' not in existing:
        atoms.append(AtomEffect(type='ALT_WIN_CONDITION', base_value=5.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
