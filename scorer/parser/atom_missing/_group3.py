"""_group3 — 由 atom_missing.py 拆出"""


def _extract_atoms_group3(atoms, text, card, original_text, existing, scopes):
    import re
    from ._group1 import _waiver_degree
    from model.card import AtomEffect, TargetOwner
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
    # 同名卡变体——「作为...的同名卡来成为融合素材」
    # 例：「融合识别」59432181 ①：可以作为那只给人观看的怪兽的同名卡来成为融合素材
    if 'MATERIAL_ARCHETYPE_GRANT' not in existing:
        if re.search(r'作为[^。]*?同名卡[^。]*?(?:融合|同调|超量|链接|连接|仪式)素材', text):
            atoms.append(AtomEffect(type='MATERIAL_ARCHETYPE_GRANT', base_value=1.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== MATERIAL_FROM_HAND: 素材位置灵活化——手卡的这张卡也能作为素材 =====
    # 例：「微码编码员」①：…手卡的这张卡也能作为连接素材。
    # 例：「弹丸编码员」③：…手卡的暗属性怪兽也能有最多1只作为连接素材。
    # 匹配「手卡(的)这张卡/XX怪兽也能作为...素材」句式
    if re.search(r'手卡的?(?:这张卡|.{0,20}怪兽)也?能.{0,30}作为.{0,20}(?:连接|链接|融合|同调|超量|仪式)素材', text):
        atoms.append(AtomEffect(type='MATERIAL_FROM_HAND', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== FUSION_SUBSTITUTE: 素材替代——除外作为融合/同调/超量/链接/连接/仪式素材 =====
    # 例：「魔道骑龙 诅咒之龙」②：也能把自己墓地的怪兽除外作为融合素材。
    # 匹配「除外...作为融合素材」等素材替代句式
    if re.search(r'除外[^。，\n]{0,40}作为(?:融合|同调|超量|链接|连接|仪式)素材', text):
        if 'FUSION_SUBSTITUTE' not in existing:
            atoms.append(AtomEffect(type='FUSION_SUBSTITUTE', base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== FUSION_SUBSTITUTE (substitute variant) — 「可以作为...代用」 =====
    # Classic fusion material substitute effect: this card can be used as a substitute
    # for a specifically named fusion material monster, without banishing.
    # e.g. "手卡·场上·墓地的这张卡可以作为那只融合怪兽有卡名记述的1只融合素材怪兽代用"
    if 'FUSION_SUBSTITUTE' not in existing:
        if re.search(r'可以作为[^。，\n]{0,80}代用', text):
            atoms.append(AtomEffect(type='FUSION_SUBSTITUTE', base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== FUSION_SUBSTITUTE (代替 variant) — 「可以代替...来融合」 =====
    # Classic fusion material substitute: this card can be used as a substitute for
    # a fusion material monster to perform a Fusion Summon.
    # e.g. "这张卡可以代替融合怪兽素材的其中1只来融合"
    # e.g. "这张卡可以代替1只融合素材怪兽"
    # e.g. "这张卡可以代替1只融合素材怪兽成为融合素材"
    if 'FUSION_SUBSTITUTE' not in existing:
        if re.search(r'可以代替[^。，\n]{0,60}(?:来)?(?:融合|成为融合|作为融合|当作融合)', text):
            atoms.append(AtomEffect(type='FUSION_SUBSTITUTE', base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # ===== 本轮补充：16条缺失正则 =====
    # FIELD_ARCHETYPE_LIMIT——字段级场上数量锁
    # 匹配「XX」怪兽在场上只能有N只表侧表示存在
    # 约束由card_db.py通过field_slot_limits捕获，icp.py通过FIELD_STATE_CONSTRAINT单独扣分
    # 此处生成标记原子（base_value=0）以通过ANOMALY_PARTIAL_ATOMS检查
    if re.search(r'「([^」]+)」怪兽在(?:自己)?场上只能有(\d+)只表侧表示存在', text):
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
    m = re.search(r'(?:这张卡|这只怪兽|这\d+只怪兽)可以作为(\d+)只(?:份)?(?:的(?:数量)?的)?(?:解放|祭品)', text)
    if m:
        atoms.append(AtomEffect(type='TRIBUTE_SUBSTITUTE_DOUBLE', base_value=1.2,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # MATERIAL_ROLE_FLEX: 素材角色翻转——§2.4.1.5b 子类型B
    # 模式1: 「可以当作调整以外的怪兽使用」「把这张卡当作调整以外的怪兽使用」
    # 模式2: 「可以当作调整怪兽使用/当作非调整怪兽使用/作为素材」
    # 模式3: 「当作调整使用」（无「怪兽」或「的怪兽」中缀，如「白森林的魔女」③）
    # 模式4: 「当作取除的超量素材中的1个使用」——作为取除的超量素材使用（如「希望剑一斩」③）
    if (re.search(r'(?:可以)?(?:把这张卡)?当作调整(?:以外)?的怪兽使用', text)
            or re.search(r'(?:可以)?当作(?:调整|非调整)怪兽(?:使用|作为素材)', text)
            or re.search(r'当作调整使用', text)
            or re.search(r'当作[^。，\n]{0,40}(?:超量|XYZ|エクシーズ)素材[^。，\n]{0,20}使用', text)):
        atoms.append(AtomEffect(type='MATERIAL_ROLE_FLEX', base_value=1.3,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # MATERIAL_ROLE_FLEX (通用素材使用): 「把/将...作为...融合/同调/超量/链接/连接/仪式素材」
    # 例: 「重炼装勇士·万溶炼金师」③：「可以把那装备卡作为那只融合怪兽的融合素材使用」
    # 与FUSION_SUBSTITUTE互斥：当文本含「除外」时由FUSION_SUBSTITUTE处理，此处跳过
    if 'MATERIAL_ROLE_FLEX' not in existing:
        if '除外' not in text and re.search(r'(?:把|将)[^。，\n]{0,40}作为[^。，\n]{0,40}(?:融合|同调|超量|链接|连接|仪式)素材', text):
            atoms.append(AtomEffect(type='MATERIAL_ROLE_FLEX', base_value=1.3,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 这张卡也能通过...来发动
    if re.search(r'(?:这张卡|此卡)也能.{0,30}(?:解放|送去墓地|除外)来发动', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 也能通过...来发动
    if re.search(r'也能通过.{0,20}来发动', text) and 'NORMAL_SUMMON_COST_REDUCTION' not in str([a.type for a in atoms]):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=1.5,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 上级召唤替代条件——「这张卡也能把N只怪兽解放作召唤」（如神兽王 巴巴罗斯③）
    # 匹配与 trigger_detector._rule_summon_rule 相同的模式，避免 ANOMALY_EMPTY_ATOMS
    # 与 trigger_detector._rule_summon_rule 同步
    if 'NORMAL_SUMMON_COST_REDUCTION' not in existing and re.search(r'也能把[^，。]*解放[^，。]*作召唤', text):
        atoms.append(AtomEffect(type='NORMAL_SUMMON_COST_REDUCTION', base_value=2.0,
                                declaration_payload={'waiver_degree': _waiver_degree(text)},
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 装备转移：把这张卡装备的N张给M只装备
    m = re.search(r'装备的(\d+)张「([^」]+)」给.{0,10}(\d+)只', text)
    if m:
        atoms.append(AtomEffect(type='EQUIP_TRANSFER', base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 给这张卡装备（自身装备接收——从场上装备装备卡到这张卡）
    # 例: 火石战机(83812099) ①: 场上有表侧表示的「打火石」存在的场合，可以给这张卡装备。
    # 与EQUIP_OPPONENT_TO_SELF互斥（后者需要"对方"前缀）
    # 与EQUIP_TRANSFER互斥（后者匹配「装备的N张「XX」给M只」的转移句式）
    if re.search(r'给(?:这张卡|此卡)装备', text) and '对方' not in text:
        if not any(a.type in ('EQUIP_OPPONENT', 'EQUIP_FROM_FIELD_TO_SELF', 'EQUIP_SELF', 'EQUIP_TRANSFER') for a in atoms):
            atoms.append(AtomEffect(type='EQUIP_FROM_FIELD_TO_SELF', base_value=1.0,
                                    target_owner=TargetOwner.OWN,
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
    # 攻击力上升指示物数量×N（全池审计#8: base 原为 N*0.3（×1000→300 等异常巨大，非归一化），
    # 改固定权重 0.35（与 _atoms_j 一致）；_atoms_j 已覆盖的卡跳过防双提取——25 卡中 24 张已由
    # _atoms_j 提取归一化原子，本分支仅补 G石人·水晶心 等 _atoms_j 未覆盖者）
    m = re.search(r'(?:攻击力|守备力)上升(?:这张卡的)?(.+?)指示物数量×?(\d+)', text)
    if m and not any(a.type in ('ATK_GAIN', 'ATK_GAIN_WHILE_ON_FIELD', 'ATK_GAIN_TEMPORARY', 'ATK_BECOME',
                                'DEF_GAIN', 'DEF_BECOME') for a in atoms):
        atoms.append(AtomEffect(type='ATK_GAIN', base_value=0.35,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 原本卡名是「XX」的
    if re.search(r'原本卡名是「([^」]+)」的', text):
        atoms.append(AtomEffect(type='NAME_CHANGE', base_value=1.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # 合计直到N以上 —— 移交给 cost_extractor 的 COST_TRIBUTE_THRESHOLD 处理
    # 框架 §3.2.2 定义这是负成本（-2.0×N_expected×converge_factor），
    # 旧实现在此处误加正收益原子 COST_TRIBUTE_VARIABLE_EXPECTED(+1.5)，
    # 与 cost_extractor 的负成本并存叠加，同一效果既加分又扣分——已删除。
    # 注意：cost_extractor._extract_threshold_costs 需在 cost 语境（含"解放"）中才匹配，
    # 若此处文本确为成本语境则必被 cost_extractor 覆盖，无需本原子。
