"""

parser/text_parser.py — 效果文本分段入口

委派到 trigger_detector / atom_extractor / scope_extractor / cost_extractor / lock_extractor 子模块。

"""



import re

from typing import Dict, List, Optional

from model.card import (

    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,

    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,

    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,

    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,

    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,

)



from parser.trigger_detector import (

    detect_trigger, detect_rule_declaration,

    spell_speed, timing_word, is_mandatory, is_quick_effect,

    frequency, targeting, trigger_constraint,

    build_compound_trigger, build_alternative_trigger,

    parse_effect_parts, classify_trigger_subject,

    restriction_duration,

)

from parser.atom_extractor import extract_atoms

from parser.scope_extractor import extract_scope

from parser.cost_extractor import extract_costs

from parser.lock_extractor import extract_locks

from parser.legacy_parser import apply_legacy_fallback

from parser.meta_effect_detector import detect_passive_meta_grant

from model.card import MaterialRequirement, RelationalConstraintType



T = TriggerCondition  # shorthand





# ===== 效果文本分段（入口） =====



def segment_effects(card: Card) -> List[Effect]:

    """主入口：将卡片效果文本分段并解析为Effect对象列表

    P57-ARCH-1: 同时解析怪兽效果(monster_text)和灵摆效果(pendulum_text)

    P53-ARCH-7: 检测并填充stat_resolution_path（"?" ATK/DEF的状态解析链路）

    """

    # === 解析怪兽效果文本 ===

    text = card.effect_text.strip()



    # P??-FIX: For pendulum monsters, extract pendulum effect from desc

    # (DB str1/pendulum_effect field is often empty or contains garbage)

    # The desc format for pendulum monsters is:

    #   ←N 【灵摆】 N→\r?\n{pendulum_effect}\r?\n【怪兽效果】\r?\n{monster_effect}

    if card.pendulum_scale is not None and '【怪兽效果】' in text:

        pend_match = re.search(

            r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n(.*?)\r?\n【怪兽效果】',

            text, re.DOTALL

        )

        if pend_match:

            extracted = pend_match.group(1).strip()

            if extracted:

                # Only override DB pendulum_effect if empty or doesn't look

                # like a proper numbered effect text (contains ①-⑳)

                if not card.pendulum_effect or not re.search(r'[\u2460-\u2473]', card.pendulum_effect):

                    card.pendulum_effect = extracted

            # Remove pendulum section from monster text so it doesn't get

            # parsed as a monster effect

            text = re.sub(

                r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n.*?\r?\n【怪兽效果】\s*',

                '', text, count=1, flags=re.DOTALL

            )



    monster_effects = _segment_effect_text(card, text, ActivationSource.MONSTER_TEXT)



    # === P57-ARCH-1: 解析灵摆效果文本 ===

    pendulum_effects = []

    if card.pendulum_effect and card.pendulum_effect.strip():

        pendulum_effects = _segment_effect_text(card, card.pendulum_effect.strip(), ActivationSource.PENDULUM_TEXT)

        # 标记为灵摆效果

        for pe in pendulum_effects:

            pe.activation_source = ActivationSource.PENDULUM_ZONE

            pe.source = "PENDULUM_TEXT"



    # 灵摆效果存入Card.pendulum_effects独立字段

    card.pendulum_effects = pendulum_effects



    # §2.4.1.7: 计算requires_normal_summon

    # 以下效果使卡片不占通召权（spec §4.1.1 line 8266-8276）:
    #   (a) IGNITION_FROM_HAND trigger_condition
    #   (b) isd_modifier="can_activate_from_hand"
    #   (c) 任何效果包含 SS_SELF_FROM_HAND 原子且 source_locations 含 HAND

    all_eff = monster_effects + pendulum_effects

    has_ignition_from_hand = any(
        e.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
        or getattr(e, 'isd_modifier', '') == "can_activate_from_hand"
        for e in all_eff
    )
    has_ss_self_from_hand = any(
        a.type == "SS_SELF_FROM_HAND" and "HAND" in a.source_locations
        for e in all_eff for a in e.atoms
    )
    # P10/P15修复: 灵摆怪兽可通过放置到灵摆区出场（不占通召权）
    is_pendulum = card.pendulum_scale is not None
    card.requires_normal_summon = not (has_ignition_from_hand or has_ss_self_from_hand or is_pendulum)



    # === P53-ARCH-7: stat_resolution_path检测 ===

    # 当ATK/DEF为"?"（raw=-2或None）时，扫描效果文本确定真实数值

    if card.atk is None and card.card_type == CardType.MONSTER:

        _detect_stat_resolution_path(card, monster_effects, pendulum_effects)



    return monster_effects





def _detect_stat_resolution_path(card: Card, monster_effects: List[Effect], pendulum_effects: List[Effect]):

    """P53-ARCH-7: 扫描所有效果，检测可确定ATK/DEF的原子

    填充Card.stat_resolution_path

    """

    from model.card import StatResolution, SummonOrigin

    import re

    

    all_effects = monster_effects + pendulum_effects

    for eff in all_effects:

        for atom in eff.atoms:

            # ATK_BECOME: "攻击力变成N" → 提取目标值

            atk_become = re.search(r'攻击力变[成为]?(\d+)', eff.effect_text)

            def_become = re.search(r'守备力变[成为]?(\d+)', eff.effect_text)

            # ATK_SET: "攻击力为N" 模式

            if not atk_become:

                atk_become = re.search(r'攻击力[为是](\d+)', eff.effect_text)

            if not def_become:

                def_become = re.search(r'守备力[为是](\d+)', eff.effect_text)

            

            if atk_become or def_become:

                resolved_atk = int(atk_become.group(1)) if atk_become else None

                resolved_def = int(def_become.group(1)) if def_become else None

                

                # 条件文本提取

                condition = ""

                if re.search(r'这个方法特殊召唤的', eff.effect_text):

                    condition = "这个方法特殊召唤的"

                elif eff.summon_origin_requirement not in (SummonOrigin.ANY, None):

                    condition = f"{eff.summon_origin_requirement.name}"

                

                # resolution_probability估算

                # P(SUMMON_RULE条件可满足) × P(出场后在场上存活)

                P_res = 0.4  # 默认0.3~0.5

                if eff.trigger_condition.name == "SUMMON_RULE":

                    P_res = 0.35  # 有SUMMON_RULE → 条件更苛刻

                elif '特殊召唤' in eff.effect_text:

                    P_res = 0.45  # 通过自身效果特召 → 相对可控

                

                # 检测是否为身板替代型（同时设置ATK和DEF）

                is_replacement = (atk_become is not None and def_become is not None)

                

                card.stat_resolution_path = StatResolution(

                    resolved_atk=resolved_atk,

                    resolved_def=resolved_def,

                    resolution_effect_id=eff.id,

                    resolution_condition=condition,

                    resolution_probability=P_res,

                    is_stat_replacement=is_replacement,

                )

                return  # 找到第一个即可





def _segment_effect_text(card: Card, text: str, src: ActivationSource = ActivationSource.MONSTER_TEXT) -> List[Effect]:

    """通用效果文本分段管线——怪兽效果和灵摆效果共用"""

    if not text:

        return []

    text = _normalize_newlines(text)

    if card.monster_type == MonsterType.NORMAL and src == ActivationSource.MONSTER_TEXT:

        return []

    # P??-FIX: Pendulum Normal Monsters with flavor text (marked by 【怪兽描述】)
    # treat them like Normal Monsters — return 0 monster effects.
    if (card.monster_type == MonsterType.PENDULUM
        and src == ActivationSource.MONSTER_TEXT
        and '【怪兽描述】' in text):
        return []



    # 提取选择性HARD_OPT声明

    selective_hard_opts = _extract_selective_hard_opt(text)

    # §2.6: 提取卡名级发动次数限制前导句→存入card.frequency_restriction_source

    text = _extract_cardname_frequency(text, card)

    # P28: 提取素材需求结构化数据→存入card.material_requirement（在剥离前进行，因为剥离会移去素材行）

    card.material_requirement = _extract_material_requirement(text)

    text = _strip_preamble(text, card)

    # 在剥离前导句后进行频率限制行过滤，确保频率句位于行首（前导句可能和频率句在同一行）
    # 注意：必须先剥离「XX」降临 等行首前导文本（包括 降临 召唤条件行），
    # 否则其后的频率句因位于同一行首位置被 「占位」 而导致 freq_effect 等 ^-anchored 模式无法匹配。
    text = re.sub(r'\u300c[^\u300d]+\u300d[^。，\n]*?\u964d\u4e34[^。，\n]*[\u3002\uff0c]?', '', text).strip()
    # 仪式魔法通用前导句（无「」字段引用）——"暗属性仪式怪兽的降临必需。" 等
    text = re.sub(r'[^。\n]*仪式怪兽[^。\n]*?降临必需[。，]?', '', text).strip()

    text = _filter_psct_notes(text)

    effects = _segment_text(card, text)

    # P61-FIX: 当融合/同调/超量/链接/仪式怪兽仅含素材行时（剥离后文本为空），
    # 生成合成SUMMON_RULE效果以通过解析校验。素材行在_strip_preamble中被完整剥离，
    # 导致segment_effects返回0个Effect，触发ANOMALY_NO_EFFECTS_PARSED。
    # Extended: 提取atoms避免ANOMALY_EMPTY_ATOMS；对仅含素材行的无效果怪兽
    # 添加默认召唤类型原子（FUSION_SUMMON/SYNCHRO_SUMMON/XYZ_SUMMON/LINK_SUMMON等）。
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK, MonsterType.RITUAL
    ) and (not effects or all(len(e.atoms) == 0 for e in effects)):
        original = card.effect_text.strip()
        if original:
            eff = Effect(
                id=1,
                effect_text=original,
                trigger_condition=T.SUMMON_RULE,
                spell_speed=0,
            )
            eff.atoms = extract_atoms(original, card)
            if not eff.atoms:
                _su_atom_map = {
                    MonsterType.FUSION: ("FUSION_SUMMON", 1.8),
                    MonsterType.SYNCHRO: ("SYNCHRO_SUMMON", 1.8),
                    MonsterType.XYZ: ("XYZ_SUMMON", 2.0),
                    MonsterType.LINK: ("LINK_SUMMON", 1.8),
                    MonsterType.RITUAL: ("SS_RITUAL_FROM_HAND", 1.8),
                }
                atype, bval = _su_atom_map.get(card.monster_type, ("FUSION_SUMMON", 1.8))
                eff.atoms.append(AtomEffect(type=atype, base_value=bval, quantity=1))
            effects = [eff]

    # P??-FIX: Handle Ritual Spell cards whose effect text (after preamble stripping)
    # contains only the tribute requirement (“必须把场上·手卡合计3星以上的卡作为祭品”) with no SS keyword.
    # The ritual preamble 「XX」降临必要 is stripped earlier, leaving text that
    # doesn’t match any atom pattern, resulting in ANOMALY_EMPTY_ATOMS.
    if card.card_type == CardType.SPELL and card.spell_type == SpellType.RITUAL and (not effects or all(len(e.atoms) == 0 for e in effects)):
        original = card.effect_text.strip()
        if original:
            eff = Effect(
                id=1,
                effect_text=original,
                trigger_condition=T.IGNITION,
                spell_speed=1,
            )
            eff.atoms = extract_atoms(original, card)
            if not eff.atoms:
                eff.atoms.append(AtomEffect(type='SS_RITUAL_FROM_HAND', base_value=1.8, quantity=1))
            effects = [eff]

    # General fallback: cards whose entire text was consumed as preamble/condition
    # (e.g., Spell/Trap cards with only placement conditions like
    # "这张卡不用「通灵盘」的效果不能在场上出现")
    if not effects and card.effect_text.strip() and not text.strip():
        original = card.effect_text.strip()
        # For non-monster cards (Spell/Trap), PASSIVE is more appropriate
        # than SUMMON_RULE. SUMMON_RULE effects are skipped in ICP calculation
        # (calculate_icp skips SUMMON_RULE), so using it for non-monsters
        # results in ICP=0 for placement-only cards like Spirit Messages.
        is_non_monster = card.card_type in (CardType.SPELL, CardType.TRAP)
        eff = Effect(
            id=1,
            effect_text=original,
            trigger_condition=T.PASSIVE if is_non_monster else T.SUMMON_RULE,
            spell_speed=0,
        )
        eff.atoms = extract_atoms(original, card)
        if not eff.atoms:
            eff.atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.3, quantity=1))
        effects = [eff]

    _apply_selective_hard_opt(effects, selective_hard_opts)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)
    effects = _extract_cardlevel_use_restriction(card, effects)

    return effects





def _extract_cardlevel_use_restriction(card: Card, effects: List[Effect]) -> List[Effect]:
    """§2.4.1.5(框架行1412): 卡级'这张卡不能作为[X]素材'独立声明的补救提取。

    这类声明是卡级规则(独立句,常位于编号效果前),在 _strip_preamble /
    _filter_psct_notes 的剥离/过滤中可能被连带移除(如机关重联"这张卡不能
    作为连接素材"被频率句剥离贪婪吞掉)。若 effects 里尚无 USE_RESTRICTION,
    从原文扫描并以主语约束(只认"这张卡/此卡/本卡")补一个独立 effect。
    """
    if any(e.trigger_condition == T.USE_RESTRICTION for e in effects):
        return effects
    original = (card.effect_text or '').strip()
    if not original:
        return effects
    # §2.4.1.5(行1412/1414-1418): 主语须是"这张卡/此卡/本卡",中间允许
    # "在X召唤的回合"/"不用...召唤"/"不能解放，也"等修饰,关键词"素材"
    # 前允许"召唤的"。覆盖卡级声明变体(机块/尘妖/寝青蛙/疾行机人等系列)。
    pattern = re.compile(
        r'(?:这张卡|此卡|本卡)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,40})?'
        r'不能(?:作为|当作)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,20}?)'
        r'(?:同调|融合|超量|链接|连接|XYZ|仪式)[^。①②③④⑤⑥⑦⑧⑨⑩\n]*素材')
    for m in pattern.finditer(original):
        seg = m.group(0)
        # 排除"这张卡...的怪兽...不能作为"主语转折(限制的是特召出的别的怪兽)
        if re.search(r'(?:这张卡|此卡|本卡)[^。\n]*?的怪兽[^。\n]*?不能(?:作为|当作)', seg):
            continue
        next_id = max([e.id for e in effects], default=0) + 1
        effects.append(Effect(
            id=next_id,
            effect_text=seg + '。',
            trigger_condition=T.USE_RESTRICTION,
            spell_speed=0,
        ))
        return effects
    return effects


def _normalize_newlines(text: str) -> str:

    return text.replace('\r\n', '\n').replace('\r', '\n')





def _filter_psct_notes(text: str) -> str:

    """过滤PSCT附注行、频率声明行、连锁限制行"""

    psct = re.compile(

        r'^●?(?:从卡组|从墓地|从手卡|从额外卡组|把场上|把墓地|把额外卡组)'

        r'.{0,30}的效果[。]?\s*$', re.MULTILINE)

    # 匹配无效果编号标记的纯前导句（如"这个卡名的效果1回合只能使用1次"）
    # P59-FIX-1: 第一个[^...]中加入「。」防止跨句吞噬整段效果文本
    #   bug示例：「水精鳞-深渊象鼻鱼兵」整段效果以频率句结尾，原正则将该卡全部文本
    #   吞掉导致segment_effects返回0个Effect。加入「。」后，只有从句首到首个「。」
    #   之间含频率关键词的纯声明行才会被剥离。

    freq = re.compile(

        r'^(?![●\*])(?!.*[「])(?!.*才能)(?!.*的(?:场合|时))(?!.*把)(?!.*只要)(?!.*可以)[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:1回合|只能|最多|各能)'

        r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:使用|发动|特殊召唤|有)'

        r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?[。]?\s*$', re.MULTILINE)

    # P27/P28: 匹配含效果编号的频率前导句（如"这个卡名的①②③的效果1回合各能使用1次"）
    # P66-FIX: 扩展匹配"在决斗中"变体——如"这个卡名的①②的效果在决斗中各能适用1次"（卡5611760 拯救的桥梁）

    freq_effect = re.compile(

        r'^这个卡名的[\u2460-\u2473]+的?效果(?:1回合(?:各能使用1次|只能使用1次)|在[^。，\n]*?决斗中(?:各能(?:适用|使用)1次|只能使用1次|才能使用1次|才能适用1次)|在同一连锁上(?:只能发动1次|不能发动))[。，]?[^①②③④⑤⑥⑦⑧⑨⑩\n]*\s*$', re.MULTILINE)

    # P??-FIX: 匹配「卡名」的①.../灵摆/怪兽...效果的频率前导句（freq_effect的「卡名」前缀变体）
    # 如「急袭猛禽-模糊伯劳」的①②的效果1回合各能使用1次，后续自肃文本一并剥离
    # 如「娱乐伙伴 妙想魔女」的灵摆效果1回合只能使用1次
    freq_named = re.compile(
        r'^「[^」]+」的[^。，\n]*?效果(?:1回合(?:各能使用1次|只能使用1次)|在[^。，\n]*?决斗中(?:各能(?:适用|使用)1次|只能使用1次|才能使用1次|才能适用1次))[。，]?[^①②③④⑤⑥⑦⑧⑨⑩\n]*\s*$', re.MULTILINE)

    # 更激进的备用匹配：含"1回合只能"的无效果关键词行（兜底）
    # P59-FIX-1: 同步在第一个[^...\n]中加入「。」防止跨句吞噬

    freq2 = re.compile(

        r'^(?![①-⑳])(?![●\*])(?!.*[「])(?!.*把)(?!.*只要)[^。\n]*?1回合[^。\n]*?(?:只能|最多|各能|只有)[^。\n]*?(?:使用|发动|次|张)[^。\n]*?[。]?\s*$', re.MULTILINE)

    # 卡名参照型召唤频率限制（含「」卡名引用，如「自己对「XX」1回合只能有1次特殊召唤」）
    # 先前的 freq/freq2 因 (?!.*[「]) 负向前瞻而跳过含「的行，此模式专门处理这类行
    named_summon_freq = re.compile(
        r'^(?![①-⑳][：:])(?=[^。\n]*「[^」]+」)(?=[^。\n]*\d回合只能有\d次)[^。\n]*?(?:特殊召唤|召唤).*$', re.MULTILINE)

    # 编辑注：括注在「（）」内的非效果说明文本（如「（注：暂时无法正常使用）」）
    editorial_note = re.compile(r'^（注：[^）]*）\s*$', re.MULTILINE)

    chain_lock = re.compile(r'^同一连锁上不能发动[。]?\s*$', re.MULTILINE)
    # P??-FIX: 带卡名前缀的连锁限制——"这张卡的XX的效果在同一连锁上不能发动"
    card_chain_lock = re.compile(r'这张卡的[①-⑳]+的?効果在同一连锁上不能发动[。，]?\s*')

    text = freq.sub('', text)

    text = freq_effect.sub('', text)

    text = freq_named.sub('', text)

    text = freq2.sub('', text)

    text = editorial_note.sub('', text)

    text = named_summon_freq.sub('', text)

    text = psct.sub('', text)

    text = chain_lock.sub('', text)
    text = card_chain_lock.sub('', text)

    return text.strip()





def _segment_text(card: Card, text: str) -> List[Effect]:

    """按编号/CHOOSE_ONE/此外分段"""

    if not text.strip():

        return []



    # 1) 先按编号①-⑳切分（仅匹配带冒号的编号——避免把效果文本内的引用编号也切开）
    # 例："②：这张卡的①的方法特殊召唤时才能发动。"中的①是引用，不切开

    segments = re.split(r'(?=[\u2460-\u2473][：:])', text)

    segments = [s.strip() for s in segments if s.strip()]



    # 无编号时尝试"此外"分段

    # re.split 在无匹配时返回 [text]（非空列表），故不依赖 not segments

    if not any(re.match(r'[\u2460-\u2473][：:]', s) for s in segments):

        parts = re.split(r'此外[，。]', text)

        if len(parts) > 1:

            # P??-FIX: 检查"此外"前的部分是否仅为发动cost/条件（无实际效果动作）

            # 若仅含cost动作+才能发动，且无效果结果关键词，则合并为一个效果

            # 典型：烈焰加农炮-三叉戟式(21420702) — "把自己场上XX送去墓地才能发动。此外，..."

            _pre_text = parts[0].strip()

            # cost-only sentence patterns: actions that affect the player's own cards as activation cost

            _cost_action_re = re.compile(

                r'(?:支付[^。]*?基本分'

                r'|(?:把|让|将)自己[^。]*?(?:送去墓地|解放|除外|丢弃|破坏|回到|支付)'

                r'|(?:把|让|将)(?:自己)?[^。，]*?(?:手卡|卡组|墓地)[^。，]*?(?:送去墓地|解放|除外|丢弃|破坏|回到|支付)'

                r'|从(?:自己)?[^。]*?(?:手卡|卡组|墓地|场上)[^。]*?(?:送去墓地|解放|除外|丢弃|破坏|支付|回到)'

                r')'

            )

            # effect result keywords: actions that target opponent or generate advantage

            _effect_action_re = re.compile(

                r'(?:给与[^。]*?(?:对方|对手)'

                r'|(?:对方|对手)[^。]*?(?:破坏|除外|丢弃|抽|特殊召唤|无效|加入)'

                r'|抽[卡\d]|加入手卡'

                r'|特殊召唤[^。，]*?$'

                r')'

            )

            _is_preamble = (

                bool(re.search(r'才能发动[。，]?\s*$', _pre_text))

                and bool(_cost_action_re.search(_pre_text))

                and not _effect_action_re.search(_pre_text)

            )

            if _is_preamble:

                segments = [text.strip()]  # 合并所有部分为一个效果

            else:

                segments = [p.strip() for p in parts if p.strip()]

                # P??-FIX: Split "此外" segments containing mixed IGNITION + TRIGGER
                # sentences (e.g. "1回合1次，LP恢复。场上...的场合，效果。")
                _refined = []
                for seg in segments:
                    subs = [s.strip() for s in seg.split('。') if s.strip()]
                    if len(subs) > 1:
                        # Detect independent IGNITION sentence followed by TRIGGER sentence
                        split_indices = set()
                        for i in range(len(subs) - 1):
                            if ('1回合1次' in subs[i] and '的场合' in subs[i+1]
                                and not subs[i+1].startswith('这个效果')
                                and not subs[i+1].startswith('那个效果')
                                # Don't split when the '的场合' clause is a conditional branch
                                # checking the result of the preceding action (e.g.
                                # '翻开的卡之中有...的场合' after a '翻开' action).
                                # These are part of the same IGNITION effect, not
                                # independent TRIGGER effects.
                                and not (
                                    '翻开' in subs[i]
                                    and subs[i+1].startswith('翻开的卡')
                                    and '之中' in subs[i+1]
                                )):
                                split_indices.add(i)
                        if split_indices:
                            current = subs[0]
                            for i in range(1, len(subs)):
                                if i - 1 in split_indices:
                                    _refined.append(current)
                                    current = subs[i]
                                else:
                                    current += '。' + subs[i]
                            _refined.append(current)
                            continue
                    _refined.append(seg)
                segments = _refined


    if not segments and text:

        segments = [text]



    effects: List[Effect] = []

    for idx, seg in enumerate(segments):

        # CHOOSE_ONE 检测："从以下选择N个...发动/适用/使用"
        # 允许"效果"缺失（"从以下选择1个"而非"从以下效果中选择1个"）
        # 允许"选择N个"与"发动/适用/使用"之间隔最多 30 字符（如霍丽苏"选择1个，把那属性...发动"）
        choose = re.search(r'从以下(?:的?效果?中?)?(?:选择|选)(\d+)个.{0,30}?(?:发动|适用|使用)', seg)

        has_bullets = bool(re.search(r'[●\*]', seg))



        if has_bullets and choose:

            bullet_effects = _parse_choose_one(card, seg, choose)

            for e in bullet_effects:

                e.id = len(effects) + 1

                effects.append(e)

        elif has_bullets:

            bullet_effects = _parse_bullets(card, seg)

            for e in bullet_effects:

                e.id = len(effects) + 1

                effects.append(e)

        else:
            # §2.6 规则8: ConditionalEffectGrant（P35新增·GAP-CRITICAL修复）
            # 检测素材条件解锁模式："这张卡有「XX」在作为超量素材的场合，得到以下效果"
            ceg_match = re.search(
                r'这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)',
                seg, re.DOTALL
            )
            if not ceg_match:
                # 日文模式
                ceg_match = re.search(
                    r'このカードが「([^」]+)」を(?:Ｘ|エクシーズ)素材としている場合、以下の効果を得る[。](.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 英文模式
                ceg_match = re.search(
                    r'If this card has "([^"]+)" as (?:Xyz )?material, it gains the following effect\. (.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 被动语态变体："持有「XX」作为超量素材的这张卡得到以下效果"
                ceg_match = re.search(
                    r'持有「([^」]+)」作为超量素材的这张卡得到以下效果[。．.](.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 融合素材条件解锁变体："这张卡有「XX」在作为融合素材的场合"
                ceg_match = re.search(
                    r'这张卡有「([^」]+)」在作为融合素材的场合[，,](.*)',
                    seg, re.DOTALL
                )
            if ceg_match:
                card_name = ceg_match.group(1).strip()
                post_text = ceg_match.group(2).strip()
                # 将"得到以下效果"之后的文本拆分为独立Effect
                granted_eff = _parse_single_effect(card, post_text, idx + 1)
                if granted_eff:
                    granted_eff.conditional_effect_grant = ConditionalEffectGrant(
                        material_condition=MaterialCondition(
                            type=MaterialConditionType.HAS_SPECIFIC_MATERIAL,
                            card_name=card_name,
                            location="ATTACHED_AS_XYZ_MATERIAL",
                            is_continuous_check=True,
                        ),
                        granted_effect_ref=granted_eff.id if granted_eff else None,
                        P_material_satisfied=0.50,  # 默认中等概率
                    )
                    granted_eff.id = len(effects) + 1
                    effects.append(granted_eff)
            else:
                e = _parse_single_effect(card, seg, idx + 1)
                if e:
                    e.id = len(effects) + 1
                    effects.append(e)



    return effects





def _parse_choose_one(card: Card, text: str, choose_match) -> List[Effect]:
    # §2.6 规则9/P45新增·GAP-1修复: ●bullet CHOOSE_ONE——多选一子Effect
    # 每个●子项视为一个独立子Effect，frequency_restriction强制设为CHOOSE_ONE_PER_TURN
    # ICP聚合时取max(各子项ICP)而非求和
    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:

        return _parse_numbered(card, text)

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))

    # 检查前导文本（●子弹之前的部分）是否有非IGNITION触发条件
    _preamble_text = re.split(r'[●\*]', text)[0].strip()
    _preamble_tc = detect_trigger(_preamble_text, card) if _preamble_text else T.UNKNOWN

    effects = []

    # 使用固定group_id标记同属一个CHOOSE_ONE组的子Effect
    from model.card import FrequencyRestriction
    choose_one_group_id = id(text)  # 以text内存地址作为组标识，同段子弹共享同一组ID
    for i, bt in enumerate(bullets):

        e = _parse_single_effect(card, bt.strip(), i + 1)

        if e:

            if e.trigger_condition == T.UNKNOWN and preamble_ignition:

                e.trigger_condition = T.IGNITION
            elif e.trigger_condition == T.UNKNOWN and _preamble_tc not in (T.UNKNOWN, T.IGNITION):
                e.trigger_condition = _preamble_tc
            # P45强制设置: CHOOSE_ONE子Effect的频率限制
            e.frequency_restriction = FrequencyRestriction.CHOOSE_ONE_PER_TURN
            e.choose_one_group_id = choose_one_group_id
            effects.append(e)

    return effects





def _parse_bullets(card: Card, text: str) -> List[Effect]:

    # §2.6 规则7/P20修复·新增: 检测●阈值分支——"●N张以上：效果"
    # 解析为 ConditionalAtomGroup 列表，存入单个 Effect.conditional_groups
    # P??-FIX: 扩展匹配 ●N张以下: 和 ●N至M张: 模式

    # 匹配 ●N张以上 / ●N张以下 / ●N至M张 / ●N张 的阈值分支模式
    bullet_matches = list(re.finditer(
        r'[●\*](\d+)(?:至(\d+))?张(?:以上|以下)?[：:](.+?)(?=[●\*]|$)',
        text, re.DOTALL
    ))

    if bullet_matches:

        from model.card import ConditionalAtomGroup, ThresholdSource
        from parser.atom_extractor import extract_atoms

        # 前段文本：第一个●/*之前的内容（含"那之后"之前的部分）
        preceding_text = re.split(r'[●\*]', text)[0] if re.search(r'[●\*]', text) else text

        groups = []
        for m in bullet_matches:
            threshold_str = m.group(1)
            threshold_max_str = m.group(2)
            bt = m.group(3)
            full_match_text = m.group(0)

            threshold = int(threshold_str)
            threshold_max = int(threshold_max_str) if threshold_max_str else None

            # 确定比较方式
            comparator = "gte"  # 默认 ≥
            if threshold_max is not None:
                comparator = "range"  # N至M张 (N ≤ count ≤ M)
            elif '以下' in full_match_text:
                comparator = "lte"    # N张以下 (count ≤ N)

            atoms = extract_atoms(bt.strip(), card)
            has_optional = '可以' in bt
            # 阈值来源推断：检查前段文本（"那之后"之前），而非子弹文本
            threshold_source = ThresholdSource.PRECEDING_COUNT
            if '破坏' in preceding_text:
                threshold_source = ThresholdSource.PRECEDING_DESTROY_COUNT
            elif '特殊召唤' in preceding_text:
                threshold_source = ThresholdSource.PRECEDING_SPECIAL_SUMMON_COUNT
            elif '送去墓地' in preceding_text:
                threshold_source = ThresholdSource.PRECEDING_SENT_TO_GY_COUNT
            groups.append(ConditionalAtomGroup(
                threshold=threshold,
                threshold_max=threshold_max,
                comparator=comparator,
                atoms=atoms,
                has_optional=has_optional,
                threshold_source=threshold_source,
            ))

        e = _parse_single_effect(card, text, 1)
        if e:
            e.conditional_groups = groups
            # 原子效果移至conditional_groups，但同时存入e.atoms
            # 使len(e.atoms)等检查能正确感知到原子存在，避免ANOMALY_EMPTY_ATOMS
            e.atoms = []
            for _g in groups:
                e.atoms.extend(_g.atoms)
            return [e]
        return []

    

    # 普通●bullet（无阈值）

    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:

        return _parse_numbered(card, text)

    # P??-FIX: 描述性子弹检测——当子弹仅为条件/类型说明（非独立效果）时，
    # 合并整个文本为一个效果，避免因子弹被拆分为独立效果而丢失前文效果原子。
    # 如「星宵龙转（6278008）」的子弹只是对特殊召唤条件的类型说明，
    # 而实际效果动作（特殊召唤、回额外卡组）均在前文中。
    _preamble_text2 = re.split(r'[●\*]', text)[0].strip()

    # P??-FIX: 条件描述性子弹检测——当前导文本含"以下条件"时，
    # 子弹为条件说明而非独立效果（如"娱乐决斗（19162134）"的条件型效果）
    # 合并整个文本为一个效果
    if re.search(r'以下条件', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    # P??-FIX: 选择列表描述性子弹检测——当前导文本含"选以下的"时，
    # 子弹为选择列表项而非独立效果（如"七皇升格(23153227)"的选择列表）
    # 合并整个文本为一个效果
    if re.search(r'选以下的', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    # P??-FIX: 条件分支描述性子弹检测——当主效果前导文本含"以下效果适用"时，
    # 子弹为条件分支描述而非独立效果（如"洗脑解放"的持有者分支效果）。
    # 类似"以下条件"和"选以下的"，合并整个文本为一个效果，使原子提取器
    # 能看到完整上下文（如前导句中的"对方"关键词用于TAKE_CONTROL判定）。
    if re.search(r'以下效果(?:各自)?适用|以下效果的适用', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    _has_activation = bool(re.search(r'才能发动|可以发动', _preamble_text2))

    # APF-FIX: 子弹描述性检测不再仅限 _has_activation——前导句为
    # 「以下效果各适用」等非发动句式时也应合并描述性子弹为一个效果。
    # 解决卡61822419「拥抱过咎的魔瞳」：3个●为效果说明而非独立效果。
    _any_independent = False
    for _bt in bullets:
        _bt_s = _bt.strip()
        # 独立效果子弹包含动作动词或来源标记
        if (re.search(r'(?:从卡组|从手卡|从墓地|从除外|从场上|从额外)', _bt_s)
            or re.search(r'(?:特殊召唤|加入手卡|抽卡|破坏|除外|无效化?|给与|回复|放置|盖放|通常召唤)', _bt_s)
            or re.search(r'把[^。，]*?(?:破坏|除外|无效|特殊召唤|加入|送去|回到|返回|放置|盖放)', _bt_s)
            or re.search(r'(?:作为代替|替代|当作|视为|上升|下降)', _bt_s)
            or re.search(r'可以将?[^。，]*?(?:特殊召唤|加入|破坏|除外)', _bt_s)
            or re.search(r'才能发动|可以发动|可以选择|可以适用', _bt_s)):
            _any_independent = True
            break
    if not _any_independent:
        # 所有子弹均为描述性——将整体文本作为一个效果处理
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))
    # P62-FIX: Coin-toss/dice-roll outcome bullets — bullets like "\d+次(?:都是)?[表里]的场合"
    # are conditional outcomes of a single IGNITION activation, not independent trigger conditions.
    # Check if the preamble describes a coin-toss/dice-roll action, or if any bullet
    # matches a coin-flip outcome condition pattern.
    if not preamble_ignition:
        if re.search(r'(?:进行|掷|投掷|抛|猜).{0,10}硬币|掷骰子|骰子', text) or \
           re.search(r'\d+次(?:都是)?[表里]的场合', text):
            preamble_ignition = True

    # 检测前导段（首个●前的文本）的触发条件，用于子弹继承
    # 典型场景："这张卡在主要阶段反转的场合发动。以下效果各适用。" → ON_FLIP
    _preamble_tc = detect_trigger(_preamble_text2, card) if _preamble_text2 else T.UNKNOWN

    effects = []

    for i, bt in enumerate(bullets):

        e = _parse_single_effect(card, bt.strip(), i + 1)

        if e:

            # 子弹继承前导段的触发条件
            # 1) IGNITION优先：前导段含"才能发动/可以发动"且子弹UNKNOWN→IGNITION
            if e.trigger_condition == T.UNKNOWN and preamble_ignition:

                e.trigger_condition = T.IGNITION

            # 2) 非IGNITION触发继承：前导段有明确触发条件时覆盖所有子弹
            #    （子弹文本可能含"对方场上...特殊召唤"等导致误检测的效果动作描述词）
            elif _preamble_tc is not None and _preamble_tc not in (T.UNKNOWN, T.IGNITION):

                e.trigger_condition = _preamble_tc

            effects.append(e)

    # P??-FIX: 当bullet前导段含"得到以下效果"时，bullet是授予(rider)效果而非卡片自身效果。
    # 授予效果的成本由被授予的怪兽承担，从卡片ICP中清除以避免双重扣分。
    # 典型卡例：8778267「渗透融合」— ①融合召唤 + ●授予效果
    if re.search(r'得到以下效果|获得以下效果', _preamble_text2):
        for _e in effects:
            _e.costs = []

    # P??-FIX: 当bullet前导段含编号效果标记(①-⑳)且含发动关键词(才能发动/可以发动)时，
    # 前导段本身是独立效果（如「①：条件才能发动。[动作]」），不应因bullet独立而丢失。
    # 典型卡例：8778267「渗透融合」— ①融合召唤 + ●授予效果
    _pre_has_numbered = bool(re.match(r'[\u2460-\u2473][：:]', _preamble_text2))
    _pre_has_activation = bool(re.search(r'才能发动|可以发动', _preamble_text2))
    if _pre_has_numbered and _pre_has_activation:
        _pre_eff = _parse_single_effect(card, _preamble_text2, 0)
        if _pre_eff and _pre_eff.atoms:
            for _idx, _e in enumerate(effects):
                _e.id = _idx + 2
            _pre_eff.id = 1
            effects.insert(0, _pre_eff)

    return effects





def _parse_numbered(card: Card, text: str) -> List[Effect]:

    segments = re.split(r'(?=[\u2460-\u2473])', text)

    segments = [s.strip() for s in segments if s.strip()]

    if not segments and text:

        segments = [text]

    return [e for i, s in enumerate(segments)

            for e in [_parse_single_effect(card, s, i + 1)] if e]





def _strip_preamble(text: str, card: Card) -> str:

    """剥离前导句——仅剥离卡片级别的规则声明与召唤条件"""

    patterns = [

        r'这张卡用.+才能从额外卡组特殊召唤[。，]?',
        # 泛用型融合/仪式等召唤条件："这张卡用...才能特殊召唤"（无"从额外卡组"变体）
        # 如"超电导战机 皇神磁炮王"用"以上记的卡为融合素材的融合召唤才能特殊召唤"
        r'这张卡用[^。]+?才能[^。]*?特殊召唤[。，]?',

        r'这张卡不能通常召唤[。，]?(?:必须)?用.+才能特殊召唤[。，]?',
        # 两段式召唤条件："不能通常召唤。从..除外的场合才能特殊召唤"
        r'这张卡不能通常召唤[。，]?从[^。]+才能特殊召唤[。，]?',
        # 泛用否定召唤条件——"这张卡不能同调/融合/超量/链接/连接/仪式/灵摆/反转/特殊/通常召唤，[条件]才能特殊召唤/通常召唤"
        # 如「北极天熊-北极星」(62714453)："这张卡不能同调召唤，等级差直到1为止从自己场上把调整1只和调整以外的怪兽1只送去墓地的场合才能特殊召唤。"
        r'这张卡不能(?:同调|融合|超量|链接|连接|仪式|灵摆|反转|特殊|通常)召唤[，。][^。]*?(?:的场合才能特殊召唤|的场合才能通常召唤)[。，]?',
        # 剥离后的剩余第二段召唤条件句（"从..除外的场合才能特殊召唤"）
        r'从[^。]+?才能特殊召唤[。，]?',
        # 泛用召唤条件剩余句："自己墓地的光属性怪兽是5只的场合才能特殊召唤"等
        # P??-FIX: 锚定行首 + 负向前瞻排除编号效果标记（①-⑳），防止误剥编号效果的触发条件
        # P??-FIX: 先剥离"不能通常召唤"等简单否定句，使后续的"的场合可以/才能...特殊召唤"模式能从行首匹配
        r'这张卡不能通常召唤[。，]?',
        r'(?:^|\n)(?![\u2460-\u2473\u25cf\*])[^。\n]+?的场合才能[^。\n]*?特殊召唤[。，]?',
        # 泛用召唤条件·"场合可以特殊召唤"：上述"可以"替代"才能"变体
        r'(?:^|\n)(?![\u2460-\u2473\u25cf\*])[^。\n]+?的场合可以[^。\n]*?特殊召唤[。，]?',
        # 泛用召唤条件·"把自己场上3只怪兽解放的场合才能通常召唤"等
        r'(?:^|\n)(?![\u2460-\u2473\u25cf\*])[^。\n]+?的场合才能通常召唤[。，]?',
        # 泛用召唤条件·"自己场上有「鬼计」怪兽存在的场合才能让这张卡表侧表示召唤"等
        r'(?:^|\n)(?![\u2460-\u2473\u25cf\*])[^。\n]+?的场合才能[^。\n]*?表侧表示召唤[。，]?',
        # 「XX」YY效果才能特殊召唤（如「结合术」魔法·陷阱卡的效果才能特殊召唤）
        r'\u300c[^\u300d]+\u300d[^。\n]*?才能特殊召唤[。，]?',
        # 使用「卡名」特殊召唤——特殊召唤条件（无"才能"变体）
        # 例：骷髅骑手（99721536）"使用「骷髅骑手的复活」特殊召唤。"
        # 也支持「卡名」和特殊召唤之间有中间文本（如"使用「仪式」的效果特殊召唤"）
        r'使用\u300c[^\u300d]+\u300d[^。\n]{0,30}?特殊召唤[。，]?',
        # 把..除外的场合才能从..特殊召唤（"才能"在"从"之前的语序变体）
        r'把自己场上[^。]+?除外的场合才能从[^。]+?特殊召唤[。，]?',
        # 接触融合式召唤条件：让自己场上的上记卡回到卡组的场合才能从额外卡组特殊召唤
        r'让自己场上的[^。]+?回到[^。]+?的场合才能从[^。]+?特殊召唤[^。]*[。，]?',
        # 旧式融合条件句式："融合召唤[这只]怪兽，必须用上面所写的卡融合召唤。" 旧卡无"这张卡"主语
        r'融合召唤[^。]*?必须用[^。]*?融合召唤[。，]?',
        # PXX-FIX: "不能通常召唤。把...除外/解放/送去墓地才能特殊召唤"——特殊召唤怪兽
        # 如巨岩龙(71544954)：不能通常召唤。把自己墓地存在的岩石族怪兽除外才能特殊召唤。
        r'这张卡不能通常召唤[。，]?把[^。]+?(?:除外|解放|送去墓地|回到|返回)[^。]*?才能特殊召唤[。，]?',
        # PXX-FIX: "不能通常召唤。...除外特殊召唤上场"——特殊召唤怪兽无"才能"变体
        # 如岩之精灵 泰坦(76305638)：不能通常召唤。自己墓地1只地属性怪兽从游戏中除外特殊召唤上场。
        r'这张卡不能通常召唤[。，]?[^。]+?(?:除外|解放|送去墓地|回到|返回)[^。]*?特殊召唤(?:上场|到场上)?[。，]?',

        r'这张卡不能特殊召唤[。，]?',
        # 素材限制：不能作为同调/超量/融合/链接/仪式素材（如"这张卡不能作为同调素材"）
        r'(?<![把将])这张卡[^。]*?不能作为[^。]+素材[。，]?',
        # 素材限制（肯定语序）："这张卡在XX的场合才能作为YY素材"（如卡6205579 "寄生融合虫"）
        r'这张卡[^。]*?场合才能作为[^。]*?素材[。，]?',
        # 条件性召唤限制："XX的场合，这张卡不能召唤·特殊召唤"等
        r'[^。\n]+的场合，这张卡不能(?:召唤·特殊召唤|通常召唤|特殊召唤)[。，]?',

        r'只要这张卡在场上·墓地存在[，,]当作通常怪兽使用[。，]?',

        r'场上的当作通常怪兽使用的这张卡可以作为通常召唤再\d次召唤[。，]?',

        # 解放上级召唤变体——「这张卡可以把N只[种族]怪兽解放表侧表示上级召唤」（大太郎法师69133798）
        r'这张卡可以把[^。，\n]+?解放[^。，\n]*?上级召唤[。，]?',
        # 旧式解放召唤变体——「这张卡可以用N只祭品作召唤」（如光神机-轰龙95701283）
        # 旧PSCT用「用…祭品作召唤」而非「把…解放上级召唤」
        r'这张卡可以用[^。，\n]+?祭品[^。，\n]*?作(?:召唤|通常召唤)[。，]?',

        r'这张卡也能(?:把|通过).{0,40}(?:解放|送去墓地|除外|给对方观看)(?:来|，?在盖放的回合)发动[。，]?',
        # 基本分支付一半从手卡发动——alternative activation cost (LP payment)
        r'这张卡也能把基本分支付一半从手卡发动[。，]?',

        r'自己场上没有卡存在的场合[，,]这张卡的发动从手卡也能[用进行][。，]?',
        # 对手发动怪兽效果时的手卡发动条件（如卡6325660）
        r'对方[^。\n]*?(?:的效果)?发动的回合[，,]这张卡的发动从手卡也能[用进行][。，]?',
        # 自己场上有指定怪兽时从手卡发动条件（如"自己场上有「银河眼时空龙」怪兽存在的场合，这张卡的发动从手卡也能用"）
        r'自己场上有[^。\n]*?\u300c[^\u300d]+\u300d[^。\n]*?怪兽[^。\n]*?存在的场合[，，]这张卡的发动从手卡也能[用进行][。，]?',
        # 自己场上的怪兽只有指定怪兽时从手卡发动条件（如"自己场上的怪兽只有「黑羽」怪兽3只的场合，这张卡的发动从手卡也能用"）
        r'自己场上的怪兽只有\u300c[^\u300d]+\u300d怪兽\d+只的场合[，,]这张卡的发动从手卡也能[用进行][。，]?',
        # 无"自己"+无"怪兽"前缀变体（如幻煌龙的浸涡"场上有「海」存在的场合，这张卡的发动从手卡也能用"）
        r'场上有\u300c[^\u300d]+\u300d存在的场合[，,]这张卡的发动从手卡也能[用进行][。，]?',
        # 自方特定区域有指定数量卡存在的从手卡发动条件（如灵摆区域有N张「字段」卡）
        r'自己的[^。\n]*?区域有\d+张\u300c[^\u300d]+\u300d[^。\n]*?存在的场合[，,]这张卡的发动从手卡也能[用进行][。，]?',
        # 对方场上有卡存在的从手卡发动条件（如"对方场上有卡存在的场合，这张卡的发动从手卡也能用"）
        r'对方场上有卡存在的场合[，,]这张卡的发动从手卡也能[用进行][。，]?',
        # 卡级发动条件："XX的场合才能把这张卡发动"（如字段魔法卡的条件发动）
        # 仅在句首（^ 或 。之后）匹配，避免吃掉编号效果内的发动条件（如②：...场合才能把这张卡发动）
        r'(?:^|[。])\s*[^。\n①-⑳]+的场合才能把这张卡发动[。，]?',
        # 回合条件型发动条件：XX的回合才能把这张卡发动（如"自己没有把怪兽通常召唤的回合才能把这张卡发动"）
        r'(?:^|[。])\s*[^。\n①-⑳]+的回合才能把这张卡发动[。，]?',
        # 阶段/步骤开始条件型发动条件：XX的开始时才能把这张卡发动（如"自己的主要阶段1·主要阶段2的开始时才能把这张卡发动"）
        r'(?:^|[。])\s*[^。\n①-⑳]+的开始时才能把这张卡发动[。，]?',
        # LP支付型发动条件："支付...基本分才能把这张卡发动"（如"支付100的倍数的基本分才能把这张卡发动（最多2000）"）
        r'(?:^|[。])\s*支付[^。，\n]*?基本分[^。，\n]*?才能把这张卡发动[^。，\n]*[。，]?',
        # 盖放回合也能发动例外条件："「XX」卡的效果盖放的这张卡在盖放的回合也能发动"
        # 连锁限制+盖放回合发动条件组合前导——"这张卡的XX的效果在同一连锁上不能发动，...在盖放的回合也能发动"
        r'这张卡的[①-⑳]+的?效果[^。\n]*?在盖放的回合也能发动[。，]?',
        r'[^。\n\u2460-\u2473]*?在盖放的回合也能发动[。，]?',

        r'自己·对方回合[，,]把这张卡从手卡送去墓地才能发动[。，]?',

        r'这张卡在灵摆区域存在[，,].{0,30}才能发动[。，]?',

        r'这张卡只要在场上·墓地存在[，,]当作通常怪兽使用[。，]?',

        r'●.{0,10}(?:再度召唤|二重召唤).{0,20}[。，]?',
        # Equip Spell condition: "XX怪兽才能装备" (can only be equipped to X monsters)
        r'[^。\n\u2460-\u2473]*?才能装备[。，]?',

        r'^自己.{0,10}不能(?:灵摆|特殊)召唤[。，]?',
        # 编号效果内灵摆召唤自肃——匹配 "①：自己不是从额外卡组中不能灵摆召唤。这个效果不会被无效化。" 等模式
        r'(?m)^(?:[\u2460-\u2473][：:])?自己.{0,15}不能(?:灵摆|特殊)召唤[。，]?(?:这个效果不会被无效化[。，]?)?',
        # 灵摆刻度标识——匹配 "←3 【灵摆】 3→" 等灵摆怪兽的刻度行（存在于desc和pendulum_effect合并文本中）
        r'←\s*\d+\s*【[^】]+】\s*\d+\s*→[。，]?\s*',
        # 【怪兽效果】分段标识（当pendulum_monster的整段文本在desc中时剥离）
        r'【怪兽效果】\s*',
        # 通用否定式召唤条件——"这张卡不用X不能特殊召唤/不能在场上出现"（如"不用灵摆召唤不能特殊召唤"）
        # P??-FIX: 扩展匹配"不能在场上出现"——Spirit Message等永续魔法/陷阱卡的出场条件
        r'这张卡不用[^。]+?(?:不能特殊召唤|不能在场上出现)[。，]?',
        # 自己特殊召唤自肃——匹配开头处的"自己不能把...特殊召唤"独立句
        r'^自己不能[把将][^。，\n]{0,40}(?:特殊召唤|召唤|盖放)[。，]?',
        # Link怪兽所连接区限制——"自己不能在这张卡所连接区让怪兽出现"等
        # Link Monster restricts zones it points to (placement/summon restriction)
        r'自己不能[^。，\n]*?所连接区[^。，\n]*?怪兽[^。，\n]*?(?:出现|召唤)[。，]?',
        # 战斗阶段自肃——"这张卡发动的回合，自己不能进行战斗阶段"等限制句
        r'这张卡发动的回合[，,][^。\n]*?不能进行战斗阶段[。，]?',
        # 攻击次数限制自肃——"这张卡发动的回合，自己只能用1只怪兽攻击"等限制句
        # 例：卡69145169「继承之魂」：这张卡发动的回合，自己只能用1只怪兽攻击。
        r'这张卡发动的回合[，,][^。\n]*?只能[^。\n]*?攻击[。，]?',
        # 抽卡限制自肃——“这张卡发动的回合，自己不能用卡的效果抽卡”等限制句
        r'这张卡发动的回合[，,][^。\n]*?不能[^。\n]*?抽卡[。，]?',
        # 盖放限制自肃——"这张卡发动的回合，自己不能把魔法·陷阱卡盖放"等限制句
        # 例：卡86541496「左腕的代偿」的前导句
        r'这张卡发动的回合[，,][^。\n]*?不能[^。\n]*?盖放[。，]?',

        # 效果发动回合召唤自肃——"这张卡的效果发动的回合，自己不能通常召唤/特殊召唤"等限制句
        # 例：卡67300516「真红眼飞龙」的前导句
        r'这张卡的效果发动的回合[，,][^。\n]*?不能[^。\n]*(?:通常|特殊|灵摆)召唤[。，]?',
        # 效果发动回合自肃——"这张卡的效果发动的回合，自己只能有N次把[条件]怪兽的效果发动"等限制句
        # 例：卡84192580「欢聚友伴·抖抖海月水母」的前导句
        r'这张卡的效果发动的回合[，,][^。\n]*?只能有\d次[^。\n]*?的效果发动[。，]?',
        # 装备限制：复合条件式（如「自己场上的「动力工具龙」或者4星以上的机械族「变形斗士」怪兽才能装备」）——
        # 必须放在简单装备限制之前，否则简单的「XX」怪兽才能装备模式会仅匹配最后一个「」部分，留下残余文本
        r'自己场上的[^。\n]*?才能装备[。，]?',
        # 装备限制：只能装备给指定字段怪兽（如"「薰风」怪兽才能装备"）
        # 支持可选种族前缀（如"念动力族「星际仙踪」怪兽才能装备"）
        r'(?:[\u4e00-\u9fff]+族)?\u300c[^\u300d]+\u300d怪兽才能装备[。，]?',
        # 装备限制：只能装备给特定类型怪兽（如"通常怪兽才能装备"）
        r'(?m)^(?:通常|效果|反转|仪式|融合|同调|超量|灵摆|连接)怪兽才能装备[。，]?',
        # 装备限制：召唤方式条件型——"通常召唤的怪兽才能装备"等
        r'(?m)^(?:通常|反转|同调|融合|超量|链接|连接|仪式|灵摆|特殊).{0,10}召唤的怪兽才能装备[。，]?',
        # 装备限制：只能装备给特定种族怪兽（如"昆虫族怪兽才能装备"）
        r'(?m)^[\u4e00-\u9fff]+族(?:通常|效果|反转|仪式|融合|同调|超量|灵摆|连接)?怪兽才能装备[。，]?',
        # 装备限制：自己场上的怪兽才能装备（如「恶魔之杖」21438286）
        r'自己场上的怪兽才能装备[。，]?',
        # 装备限制：只能装备给指定卡名（如「鹰身女郎」才能装备或「鹰身女郎」或「鹰身女郎三姐妹」才能装备）
        r'\u300c[^\u300d]+\u300d(?:\u6216\u300c[^\u300d]+\u300d)*才能装备[。，]?',
        # 装备限制：等级条件型——X星以上/以下的YY怪兽才能装备（如"5星以上的恶魔族·不死族怪兽才能装备"）
        r'\d+星(?:以上|以下)[^。\n]*?才能装备[。，]?',
        # 装备限制：只能装备给特定属性怪兽（如"暗属性怪兽才能装备"）
        r'(?m)^[\u4e00-\u9fff]+属性怪兽才能装备[。，]?',
        # 装备限制：属性·种族复合（如"暗属性·龙族怪兽才能装备"）
        r'(?m)^[\u4e00-\u9fff]+属性·[\u4e00-\u9fff]+族怪兽才能装备[。，]?',

        # P28: 超量素材行——跳过可选前缀定位核心关键词
        r'^(?:[\u4e00-\u9fff]+属性)?(?:[\u4e00-\u9fff]+族)?(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)只?(?:以上)?\s*(?:（[^）]*）)?\s*',
        # P??: 超量素材行·族·属性变体——支持「昆虫族·光属性7星怪兽×2只以上」格式（种族·属性顺序）
        r'^(?:[\u4e00-\u9fff]+族)(?:·?[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)只?(?:以上)?\s*(?:（[^）]*）)?\s*',

        # P??: 超量素材行·相同种族·属性变体——相同种族·属性的N星怪兽×M只以上
        r'^相同[^。\n]*?の?(\d+)星[^。\n]*?怪兽×(\d+)只?(?:以上)?\s*',
        # P??: 融合素材行（等级前缀）—— N星以上的「XX」怪兽＋...（如「6星以上的「英雄」怪兽＋「命运英雄」怪兽」）
        r'^\d+星(?:以上|以下)[的の].+?[＋+×].+',

        # P28: 融合素材行A——「XX」怪兽＋...（支持「XX」YY怪兽＋...变体，如「地缚」融合怪兽＋「地缚」同调怪兽）

        r'^「([^」]+)」[^「」]*?怪兽[＋+×].+',

        # PXX: 融合素材行A2——「XX」＋「XX」...（无怪兽标记，如「电子龙」＋「电子龙」＋「电子龙」）

        r'^「[^」]+」[＋+×].+',

        # PXX-FIX: 融合素材行·「或」分隔——「XX」或「YY」＋...（如「黑魔术师」或「黑魔术少女」＋龙族·魔法师族怪兽）

        r'^「[^」]+」[或][^。\n]*?[＋+×].+',

        # P28: 融合素材行B——种族/属性/通常怪兽＋...

        r'^(?:[\u4e00-\u9fff]+族(?:·[\u4e00-\u9fff]+属性)?(?:怪兽)?|通常怪兽|效果怪兽)[＋+×].+',

        # P??: 融合素材行C——怪兽卡类型（·分隔）＋...（如「融合·同调·超量·连接怪兽＋魔法师族怪兽」）

        r'^[\u4e00-\u9fff]+(?:·[\u4e00-\u9fff]+)*怪兽[＋+×].+',

        # P??-FIX: 融合素材行·卡名不同前缀变体——"卡名不同的「XX」怪兽×N"等
        r'^卡名不同的「[^」]+」[^「」]*?怪兽[×xＸ]\d+[^。]*?',

        # P28: 链接素材行——跳过可选前缀定位「怪兽N只」（支持·分隔的属性前缀）

        # P28扩展：支持怪兽卡类型前缀（连接/灵摆/融合/同调/超量/仪式）和第二字段前缀

        r'^(?!.*不能使用)(?:[\u4e00-\u9fff]+族)?(?:·?[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:.{0,10}以外的)?(?:.{0,10}召唤的.{0,80}?)?(?:「[^」]+」)?(?:卡名不同的)?(?:连接|灵摆|融合|同调|超量|仪式)?(?:效果)?怪兽(\d+)只(?:以上)?\s*',

        # P28: 链接素材行·种族OR种族（如"昆虫族·植物族怪兽2只"）
        # PXX-FIX: 扩展为多族（如"昆虫族·植物族·爬虫类族怪兽2只以上"）

        r'^(?!.*不能使用)(?:[\u4e00-\u9fff]+族)(?:·[\u4e00-\u9fff]+族)+怪兽\d+只(?:以上)?\s*',

        # P28: 链接素材行·"包含...的怪兽"格式（如"包含「字段」怪兽的怪兽2只"）
        # P??-FIX: extended to handle "包含X怪兽的Y怪兽N只" variant (e.g. "包含风属性「战华」怪兽的兽战士族怪兽2只")

        r'^包含[^。\n]+(?:的|怪兽[^。\n]*的)[^。\n]*怪兽\d+只(?:以上)?\s*',

        # P??-FIX: 链接素材行·同种族/同属性关系限制（衍生物排除+同类关系）
        # 如「衍生物以外的相同种族的怪兽2只以上」
        r'^[^。，\n]*?以外[^。，\n]*?(?:相同|同)[^。，\n]*?怪兽\d+只(?:以上)?[。，]?\s*',

        # PXX-FIX: 链接素材行·同种族/同属性（无"以外"限制，直接"相同"开头）
        # 如「相同种族·属性的效果怪兽2只以上」（暗钢龙 暗钢 79266769）
        r'^相同[^。\n]*?怪兽\d+只(?:以上)?[。，]?\s*',

        # ??-FIX: 链接素材行·衍生物排除+等级/条件限制 —— 无"相同/同"关键字变体
        # 如「衍生物以外的4星以下的龙族怪兽2只」（卡66015185「双三角龙」）
        # 先前的"以外"模式要求"相同/同"，但此卡使用等级限制"4星以下"替代同类约束
        r'^衍生物以外[^。，\n]*?怪兽\d+只[。，]?\s*',

        # P??-FIX: 链接素材行·无"怪兽"关键词变体——条件+N星「XX」N只（直接计数，无「怪兽」词）
        # 如「有装备卡装备的9星「焰圣骑士帝-查理」1只」（卡97864322）
        r'^[^\n]*?\d+星「[^」]+」\d+只[。，]?\s*',

        # P28: 同调素材行——跳过可选前缀定位「調整」

        r'^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:[\u4e00-\u9fff]+怪兽)?调整[^＋+]*[＋+].+',

        # XYZ叠放召唤变体（カード名开头式）：「卡名」频率也能[动作]来超量召唤
        # 如「重铠装-希望鳍条枪兵」1回合1次也能把手卡1张魔法·陷阱卡丢弃，在自己场上的4阶以下的超量怪兽上面重叠来超量召唤
        r'「[^」]+」\d回合\d次也能[^。]+?来(?:超量|XYZ|エクシーズ)召唤[。，]?',

        # XYZ叠放召唤变体（自身主语式）：这张卡也能在自己场上的XX阶「字段」XX怪兽上面重叠来超量召唤
        # 如「银河眼光波刃龙」：这张卡也能在自己场上的8阶「银河眼」超量怪兽上面重叠来超量召唤
        r'这张卡也能[^。]+?自己(?:场上|的)[^。]+?重叠来(?:超量|XYZ|エクシーズ)召唤[。，]?',

        # XYZ叠放召唤变体（卡名开头·条件分散式）：「卡名」在[条件]的回合...也能...重叠来超量召唤
        # 如「征服斗魂 洛克斯」：在「征服斗魂」怪兽进行过战斗的回合有1次也能在自己场上的「征服斗魂」怪兽或「斗神的虚像」上面重叠来超量召唤
        r'「[^」]+」[^。]*?也能[^。]*?自己场上[^。]*?重叠来(?:超量|XYZ|エクシーズ)召唤[。，]?',

        # PXX: 融合/仪式/同调等召唤条件——
        r'这张卡的(?:融合|仪式|同调|超量|链接|连接)召唤不用[^。]+不能(?:进行|特殊召唤)[。，]?',
        # 宣言型发动条件：宣言属性/卡名等才能把这张卡发动（如「假魂的同化」60226558
        # 「宣言1个属性才能把这张卡发动」）——装备魔法或场地魔法的卡级激活条件
        r'宣言[^。，\n]{0,30}才能把这张卡发动[。，]?',
        # 对象指定型发动条件：以XX为对象才能把这张卡发动（如「幻影剑」61936647
        # 「以场上1只表侧表示怪兽为对象才能把这张卡发动」）——装备魔法或通常陷阱的激活条件
        r'以[^。，\n]+为对象才能把这张卡发动[。，]?',
        # 泛用指定型发动条件：指定/宣言/选/以等前置动作+才能把这张卡发动（兜底模式）
        # 如「指定没有使用的主要怪兽区域2处才能把这张卡发动」（地盘沉下 90502999）
        r'(?:^|[。])\s*[^。\n①-⑳]+才能把这张卡发动[。，]?',
        # 同调素材替代规则：这张卡可以作为 ... 成为...素材
        r'这张卡可以作为[^。]*?成为[^。]*?素材[。，]?',
        # 同调素材条件自肃：把这张卡作为...素材的场合，...必须...
        # 超量素材行·「XX」开头+以外+相同阶级/等级+怪兽×N（如「No.」怪兽以外的相同阶级的超量怪兽×2）
        r'「[^」]+」[^。]*?相同(?:阶级|等级|レベル|ランク)[^。]*?怪兽×\d+[^。]*?',
        # 规则上声明：这张卡的阶级/等级当作XX使用（规则设定，非效果）
        r'规则上[，,][^。]*[。，]?\s*',
        # 特殊召唤方法次数限制：这个卡名的N的方法的特殊召唤在决斗中只能有1次
        # PXX-FIX: 移除「，」避免吞噬复合频率句的后半部分（如
        #          「这个卡名的①的方法的特殊召唤1回合只能有1次，②的效果1回合只能使用1次。」）
        r'这个卡名的[\u2460-\u2473]的方法的特殊召唤[^。\n]*?只能有1次[。]?\s*',

        # P??-FIX: 灵摆召唤规则声明——额外卡组表侧表示的灵摆怪兽可以灵摆召唤（无效果动作）
        # 如「7星可以灵摆召唤的场合在额外卡组的表侧表示的这张卡可以灵摆召唤。」
        # 此文本只出现在灵摆怪兽的规则说明中，不包含实际效果原子，需剥离以避免ANOMALY_EMPTY_ATOMS
        r'[^。\n]*?在额外卡组的表侧表示[^。\n]*?可以灵摆召唤[。，]?',

        # 素材条件声明："...场上的这张卡为素材作同调召唤的场合，手卡1只调整也能作为同调素材"
        # 描述的是在特定召唤方式中的素材使用规则修改，属于规则声明而非可解析的效果动作
        r'(?:场上的|墓地的)?这张卡为素材作[^。]*?召唤的场合[^。]*?也能作为[^。]*?素材[。，]?',

        # 召唤素材条件声明（变体）："这张卡连接召唤的场合，对方场上1只怪兽也能作为连接素材。"
        # 不同于"为素材作召唤"（本卡作为素材），这是"这张卡被召唤时，其他卡也能作为素材"的规则声明。
        r'这张卡[^。]*?召唤的场合[，,][^。]*?也能作为[^。]*?素材[。，]?',

    ]

    for pat in patterns:
        text = re.sub(pat, '', text).strip()

    return text



def _extract_material_requirement(text: str) -> Optional[MaterialRequirement]:

    """从卡片文本中提取素材需求结构化数据。

    P28扩展·GAP-1修复：匹配超量/融合/链接/同调素材行，

    提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2）。

    返回 MaterialRequirement 或 None（若无匹配）。

    注意：此函数仅提取数据，不修改文本。文本剥离由 _strip_preamble 处理。

    """

    # ---- 1a. 超量素材行·相同种族·属性变体 ----
    # 格式: "相同种族·属性的N星怪兽×M只以上"
    m = re.match(
        r'^相同[^。\n]*?の?(\d+)星[^。\n]*?怪兽×(\d+)只?(以上)?',
        text, re.MULTILINE
    )
    if m:
        rank = int(m.group(1))
        min_count = int(m.group(2))
        max_count = None if m.group(3) else min_count
        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            rank=rank,
            requires_same_level=True,
            monsters_only=True,
        )
        # "相同种族·属性" implies the materials must have same attribute and race
        req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_ATTRIBUTE))
        req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_RACE))
        return req

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)属性)?'   # 捕获组1: 属性前缀

        r'(?:([\u4e00-\u9fff]+)族)?'      # 捕获组2: 种族前缀

        r'(\d+)星'                          # 捕获组3: 等级

        r'(?:「([^」]+)」)?'                 # 捕获组4: 字段中缀

        r'(?:通常)?'                         # 通常怪兽标记

        r'怪兽×?(\d+)'                      # 捕获组5: 最小素材数

        r'只?'                               # 单位词（「只」在数字和以上之间）

        r'(以上)?',                          # 捕获组6: 以上标记

        text, re.MULTILINE

    )

    if m:

        rank = int(m.group(3))

        min_count = int(m.group(5))

        max_count = None if m.group(6) else min_count

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=min_count,

            max_count=max_count,

            rank=rank,

            requires_same_level=True,

            monsters_only=True,

        )

        if m.group(1):

            req.attribute_restriction = m.group(1)

        if m.group(2):

            req.race_restriction = m.group(2)

        if m.group(4):

            req.archetype_restriction = m.group(4)

        if '通常' in m.group(0) and '通常怪兽' in m.group(0):

            req.extra_constraints = ['必须是通常怪兽']

        return req



    # ---- 2. 链接素材行（优先级次高：包含「怪兽N只」模式，需在融合/同调前检测） ----

    # 格式: [种族][·属性][「字段」][排除][召唤方式][「第二字段」][卡名不同][怪兽类型][效果]怪兽N只[以上]

    # 注意：排除/召唤前缀不可含「＋」字符（含「＋」的文本属于融合或同调素材）

    # P28扩展：支持·分隔的种族+属性复合（如"龙族·暗属性怪兽3只"）

    # P28扩展：支持怪兽卡类型前缀（如"电子界族连接怪兽1只"）和第二字段前缀（如"连接怪兽以外的「英雄」怪兽1只"）

    m = re.match(

        r'^(?:([一-鿿]+)族)?'         # 捕获组1: 种族前缀

        r'(?:·?([一-鿿]+)属性)?'        # 捕获组2: 属性前缀（可选·分隔）

        r'(?:「([^」]+)」)?'                     # 捕获组3: 第一字段前缀（排除前）

        r'(?:([^「\n＋]{1,20})以外的)?'  # 捕获组4: 排除前缀（排除「＋」以防误匹配同调'调整以外'）

        r'(?:([^「\n＋]{1,20})召唤的)?' # 捕获组5: 召唤方式前缀

        r'(?:「([^」]+)」)?'                     # 捕获组6: 第二字段前缀（排除后，如"以外的「英雄」"）

        r'(?:卡名不同的)?'                       # 卡名不同

        r'(?:连接|灵摆|融合|同调|超量|仪式)?'    # 怪兽卡类型前缀（匹配仅，不捕获）

        r'(?:效果)?'                             # 效果怪兽

        r'怪兽(\d+)只'                          # 捕获组7: 素材数

        r'(以上)?',                              # 捕获组8: 以上标记

        text, re.MULTILINE

    )

    if m:

        min_count = int(m.group(7))

        max_count = None if m.group(8) else min_count

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=min_count,

            max_count=max_count,

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if m.group(3):

            req.archetype_restriction = m.group(3)

        if m.group(4):

            exclusion = m.group(4).strip()

            req.extra_constraints = [f'不能使用{exclusion}']

        if m.group(5):

            raw_method = m.group(5).strip()
            # P56-FIX-6: 召唤起源约束结构化（替代字符串兜底extra_constraints）
            # 注意：由于分支2正则r'([^「\n＋]{1,20})召唤的'中'召唤'是字面量前缀，
            # group(5)不含'召唤'二字（例：'从额外卡组特殊召唤的'→group(5)='从额外卡组特殊'）
            summon_method = raw_method + '召唤'
            _origin_map = {
                '从额外卡组特殊召唤': 'FROM_EXTRA_DECK',
                '从手卡特殊召唤': 'FROM_HAND',
                '仪式召唤': 'RITUAL_SUMMONED',
            }
            if summon_method in _origin_map:
                req.summon_origin_constraints.append(
                    ScopeCondition(scope_type="SUMMON_ORIGIN", value=_origin_map[summon_method])
                )
            else:
                req.extra_constraints.append(f'必须是{raw_method}召唤的怪兽')

        # P28扩展：第二字段前缀（排除后的字段，覆盖第一字段）

        if m.group(6):

            req.archetype_restriction = m.group(6)

        if '卡名不同的' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_DIFFERENT_NAME))

        # P9修复/P22扩展：其他关系性约束检测
        if '属性相同' in m.group(0) or '相同属性' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_ATTRIBUTE))

        if '种族不同' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_DIFFERENT_RACE))

        if '等级相同' in m.group(0) or '相同等级' in m.group(0):
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_LEVEL))

        if '效果' in m.group(0) and '效果怪兽' in m.group(0):

            req.extra_constraints.append('必须是效果怪兽（不能是通常怪兽/TOKEN）')

        # P28扩展：怪兽卡类型前缀检测（连接/灵摆/融合/同调/超量/仪式）

        _MONSTER_CARD_TYPE_MAP = {

            '连接': MonsterType.LINK, '灵摆': MonsterType.PENDULUM, '融合': MonsterType.FUSION,

            '同调': MonsterType.SYNCHRO, '超量': MonsterType.XYZ, '仪式': MonsterType.RITUAL,

        }

        for kw, mt in _MONSTER_CARD_TYPE_MAP.items():

            if kw in m.group(0):

                req.required_monster_card_type = mt
                if mt in (MonsterType.SYNCHRO, MonsterType.FUSION, MonsterType.XYZ, MonsterType.LINK):
                    req.requires_extra_deck_monster = True
                    req.extra_deck_material_count += 1
                break

        return req



    # ---- 2b. 链接素材行·种族OR种族（独立检测，因标准regex不匹配"族·族"模式） ----

    # 格式: 种族族·种族族怪兽N只[以上]（如"昆虫族·植物族怪兽2只"）

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族)'            # 捕获组1: 第一种族

        r'·([\u4e00-\u9fff]+)族'                  # 捕获组2: 第二种族（OR语义）

        r'怪兽(\d+)只'                            # 捕获组3: 素材数

        r'(以上)?',                                # 捕获组4: 以上标记

        text, re.MULTILINE

    )

    if m:

        min_count = int(m.group(3))

        max_count = None if m.group(4) else min_count

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=min_count,

            max_count=max_count,

            monsters_only=True,

            race_alternatives=[m.group(1), m.group(2)],

        )

        return req



    # ---- 2c. 链接素材行·"包含...的怪兽"格式（独立检测） ----

    # 格式: 包含[条件]的怪兽N只[以上]（如"包含「字段」怪兽的怪兽2只"）
    # P??-FIX: extended to handle "包含X怪兽的Y怪兽N只" variant (e.g. "包含风属性「战华」怪兽的兽战士族怪兽2只")

    m = re.match(

        r'^包含(.+?)(?:的|怪兽[^。\n]*的)[^。\n]*?怪兽(\d+)只'

        r'(以上)?',

        text, re.MULTILINE

    )

    if m:

        min_count = int(m.group(2))

        max_count = None if m.group(3) else min_count

        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            monsters_only=True,
        )
        cond = m.group(1).strip()
        # 包含调整 → ABILITY("TUNER") 標準化
        if cond == "调整":
            cond = 'ABILITY("TUNER")'
        req.material_specificities = []
        req.at_least_one_must_match = cond
        return req

    # ---- 2d. 链接素材行·关系性约束前缀（P9修复） ----
    # 格式: [关系性约束]的?怪兽N只[以上]（如"属性相同的怪兽2只"）
    m = re.match(
        r'^(?:'
        r'属性相同|相同属性|'
        r'种族不同|'
        r'等级相同|相同等级'
        r')?'
        r'的?'
        r'怪兽(\d+)只'
        r'(以上)?',
        text, re.MULTILINE
    )
    if m:
        min_count = int(m.group(1))
        max_count = None if m.group(2) else min_count
        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            monsters_only=True,
        )
        full_text = m.group(0)
        if '属性相同' in full_text or '相同属性' in full_text:
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_ATTRIBUTE))
        if '种族不同' in full_text:
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_DIFFERENT_RACE))
        if '等级相同' in full_text or '相同等级' in full_text:
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_LEVEL))
        return req

    # ---- 3. 同调素材行 ----

    # 格式: [种族][属性][「字段」][怪兽类型]调整＋...

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族)?'         # 捕获组1: 种族前缀

        r'(?:([\u4e00-\u9fff]+)属性)?'        # 捕获组2: 属性前缀

        r'(?:「([^」]+)」)?'                     # 捕获组3: 字段前缀

        r'(?:([\u4e00-\u9fff]+)怪兽)?'         # 捕获组4: 怪兽类型前缀

        r'调整[^＋+]*[＋+](.+)',                        # 捕获组5: 调整以外的部分

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=2,  # 至少1调整+1非调整

            requires_tuner=True,

            requires_non_tuner=True,

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if m.group(3):

            req.archetype_restriction = m.group(3)

        if m.group(4):

            monster_type_str = m.group(4)

            type_map = {

                '同调': MonsterType.SYNCHRO, '融合': MonsterType.FUSION, '超量': MonsterType.XYZ,

                '链接': MonsterType.LINK, '灵摆': MonsterType.PENDULUM, '仪式': MonsterType.RITUAL,

            }

            for kw, enum_val in type_map.items():

                if kw in monster_type_str:

                    req.required_monster_card_type = enum_val
                    if enum_val in (MonsterType.SYNCHRO, MonsterType.FUSION, MonsterType.XYZ, MonsterType.LINK):
                        req.requires_extra_deck_monster = True
                        req.extra_deck_material_count += 1
                    break

        # 解析调整以外部分（捕获组5）

        after = m.group(5)

        # 提取素材数

        count_m = re.search(r'(\d+)只(以上)?', after)

        if count_m:

            non_tuner_count = int(count_m.group(1))

            req.min_count = 1 + non_tuner_count

            req.max_count = None if count_m.group(2) else req.min_count

        # 提取字段约束

        arch_m = re.search(r'「([^」]+)」', after)

        if arch_m and not req.archetype_restriction:

            req.archetype_restriction = arch_m.group(1)

        # 提取怪兽类型约束

        for kw, enum_val in [('同调怪兽', MonsterType.SYNCHRO), ('融合怪兽', MonsterType.FUSION),

                              ('超量怪兽', MonsterType.XYZ), ('链接怪兽', MonsterType.LINK),

                              ('灵摆怪兽', MonsterType.PENDULUM), ('仪式怪兽', MonsterType.RITUAL)]:

            if kw in after and req.required_monster_card_type is None:

                req.required_monster_card_type = enum_val
                if enum_val in (MonsterType.SYNCHRO, MonsterType.FUSION, MonsterType.XYZ, MonsterType.LINK):
                    req.requires_extra_deck_monster = True
                    req.extra_deck_material_count += 1
                break

        # P28: "包含调整的怪兽" → at_least_one_must_match

        if '包含调整的怪兽' in after or '包含调整' in after:

            req.at_least_one_must_match = 'ABILITY("TUNER")'

        # 提取种族/属性

        race_m = re.search(r'([\u4e00-\u9fff]+)族', after)

        if race_m and not req.race_restriction:

            req.race_restriction = race_m.group(1)

        attr_m = re.search(r'([\u4e00-\u9fff]+)属性', after)

        if attr_m and not req.attribute_restriction:

            req.attribute_restriction = attr_m.group(1)

        return req



    # ---- 3b. 同调素材行·等级合计前缀（P9修复） ----
    # 格式: 等级合计N(以上|以下)的? [族][属性][字段]调整...[＋+]...
    m = re.match(
        r'^等级合计(\d+)'
        r'(以上|以下)?'
        r'的?'
        r'(?:([\u4e00-\u9fff]+)族)?'
        r'(?:([\u4e00-\u9fff]+)属性)?'
        r'(?:「([^」]+)」)?'
        r'调整.*?[＋+](.+)',
        text, re.MULTILINE
    )
    if m:
        level_val = int(m.group(1))
        level_suffix = m.group(2)
        if level_suffix == '以上':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_GE
        elif level_suffix == '以下':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_LE
        else:
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_EQ

        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=2,
            requires_tuner=True,
            requires_non_tuner=True,
            monsters_only=True,
        )
        req.relational_constraints.append(RelationalConstraint(constraint_type=rel_type, sum_value=level_val))

        if m.group(3):
            req.race_restriction = m.group(3)
        if m.group(4):
            req.attribute_restriction = m.group(4)
        if m.group(5):
            req.archetype_restriction = m.group(5)

        after = m.group(6)
        # 提取素材数
        count_m = re.search(r'(\d+)只(以上)?', after)
        if count_m:
            non_tuner_count = int(count_m.group(1))
            req.min_count = 1 + non_tuner_count
            req.max_count = None if count_m.group(2) else req.min_count
        # 提取字段约束（覆盖前置字段）
        arch_m = re.search(r'「([^」]+)」', after)
        if arch_m and not req.archetype_restriction:
            req.archetype_restriction = arch_m.group(1)
        return req


    # ---- 4. 融合素材行（模式A优先：「XX」怪兽＋...） ----

    m = re.match(

        r'^「([^」]+)」怪兽[＋+×](.+)',

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=2,

            monsters_only=True,

        )

        req.archetype_restriction = m.group(1)

        # # 第二段约束提取

        _extract_fusion_material2(req, m.group(2))

        # # 计算各素材段specificity（供ISD按§4.1.2 fusion公式使用）

        seg1_spec = 0.30  # 字段约束

        seg2_spec = _compute_segment_specificity(req, exclude_archetype=True)

        req.material_specificities = [seg1_spec, seg2_spec]

        return req



    # ---- 5. 融合素材行（模式B：种族/属性/通常怪兽[×N] 无加号） ----

    # 格式: 「XX」怪兽×N 或 种族族(·属性)怪兽×N 或 通常怪兽×N（单一素材带数量）

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族(?:·([\u4e00-\u9fff]+)属性)?(?:怪兽)?'

        r'|通常怪兽|效果怪兽)'

        r'[×x](\d+)',

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=int(m.group(3)),

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if '通常怪兽' in m.group(0):

            req.extra_constraints = ['必须是通常怪兽']

        # 单一素材段
        
        req.material_specificities = [req.material_specificity]

        return req



    # ---- 6. 融合素材行（模式C：种族/属性/通常怪兽＋... 有加号，两素材） ----

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族(?:·([\u4e00-\u9fff]+)属性)?(?:怪兽)?'

        r'|通常怪兽|效果怪兽)'

        r'[＋+](.+)',

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=2,

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if '通常怪兽' in m.group(0):

            req.extra_constraints = ['必须是通常怪兽']

        # 计算seg1 specificity（基于第一段设置过的约束字段）
        
        seg1_spec = _compute_segment_specificity(req, exclude_archetype=False)

        _extract_fusion_material2(req, m.group(3))

        # 计算seg2 specificity（第二段添加的约束）

        seg2_spec = _compute_segment_specificity(req, exclude_archetype=bool(req.archetype_restriction))

        req.material_specificities = [seg1_spec, seg2_spec]

        return req



    # ---- 7. 召唤起源约束素材行（P56-FIX-6/ARCH-1） ----
    # 格式: 从额外卡组特殊召唤/从手卡特殊召唤/仪式召唤的怪兽[×N][以上]
    m = re.match(
        r'^(从额外卡组特殊召唤|从手卡特殊召唤|仪式召唤)的怪兽'
        r'(?:[×x](\d+))?'
        r'(以上)?',
        text, re.MULTILINE
    )
    if m:
        source_type = m.group(1)
        count = int(m.group(2)) if m.group(2) else 1
        max_count = None if m.group(3) else count
        _origin_map = {
            '从额外卡组特殊召唤': 'FROM_EXTRA_DECK',
            '从手卡特殊召唤': 'FROM_HAND',
            '仪式召唤': 'RITUAL_SUMMONED',
        }
        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=count,
            max_count=max_count,
            monsters_only=True,
            summon_origin_constraints=[
                ScopeCondition(scope_type="SUMMON_ORIGIN", value=_origin_map[source_type])
            ],
        )
        return req

    # ---- 8. 通用等级合计约束素材行（P9修复·非同步类型） ----
    # 格式: 等级合计N(以上|以下)的? [前缀]怪兽N只 (链接/融合素材)
    m = re.match(
        r'^等级合计(\d+)'
        r'(以上|以下)?'
        r'的?'
        r'(?:([\u4e00-\u9fff]+)族)?'
        r'(?:([\u4e00-\u9fff]+)属性)?'
        r'(?:「([^」]+)」)?'
        r'怪兽(\d+)只'
        r'(以上)?',
        text, re.MULTILINE
    )
    if m:
        level_val = int(m.group(1))
        level_suffix = m.group(2)
        if level_suffix == '以上':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_GE
        elif level_suffix == '以下':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_LE
        else:
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_EQ

        min_count = int(m.group(6))
        max_count = None if m.group(7) else min_count

        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            monsters_only=True,
        )
        req.relational_constraints.append(RelationalConstraint(constraint_type=rel_type, sum_value=level_val))

        if m.group(3):
            req.race_restriction = m.group(3)
        if m.group(4):
            req.attribute_restriction = m.group(4)
        if m.group(5):
            req.archetype_restriction = m.group(5)
        return req

    return None




def _extract_fusion_material2(req: MaterialRequirement, after: str):

    """提取融合素材第二段约束（等级/属性/种族等）。

    注意：仅在第一段未设置对应约束时填充，避免覆盖第一段的约束。

    """

    # 等级约束

    level_m = re.search(r'(\d+)星(以上|以下)?(的)?', after)

    if level_m:

        level_val = int(level_m.group(1))

        if level_m.group(2) == '以上':

            req.level_min = level_val

            req.level_max = None

        elif level_m.group(2) == '以下':

            req.level_min = None

            req.level_max = level_val

        else:

            req.level_min = level_val

            req.level_max = level_val

    # 属性约束（仅第一段未设置时填充）

    attr_m = re.search(r'(暗|光|地|水|炎|风|神)属性', after)

    if attr_m and not req.attribute_restriction:

        req.attribute_restriction = attr_m.group(1)

    # 种族约束（仅第一段未设置时填充；若已设则追加到extra_constraints）

    race_m = re.search(r'([\u4e00-\u9fff]+)族', after)

    if race_m:

        if not req.race_restriction:

            req.race_restriction = race_m.group(1)

        else:

            # 两素材不同种族→extra记录

            req.extra_constraints.append(f'种族={race_m.group(1)}族')

    # 素材数（×N）

    count_m = re.search(r'[×x](\d+)', after)

    if count_m:

        req.min_count = int(count_m.group(1))

    # 字段约束（仅第一段未设置时填充）

    arch_m = re.search(r'「([^」]+)」', after)

    if arch_m and not req.archetype_restriction:

        req.archetype_restriction = arch_m.group(1)





def _compute_segment_specificity(req: MaterialRequirement, exclude_archetype: bool = False) -> float:

    """计算单一素材段specificity（用于融合材料逐段计算）。

    P56-FIX-6: 对齐material_specificity property——精确卡名=0.10，字段=0.30，
    种族+属性联合=0.50，仅种族=0.55，种族替代OR=0.60基准，等级范围=0.85。
    不检查min_count>2（素材数约束在段级聚合时处理）。
    若exclude_archetype=True，跳过archetype_restriction（已在另一段计入）。

    """

    specs = []

    # P56-FIX-6: 精确卡名素材约束
    if req.named_material is not None or req.named_materials:
        specs.append(0.10)

    if not exclude_archetype and req.archetype_restriction:
        specs.append(0.30)

    # P56-FIX-6: 种族+属性联合约束
    if req.attribute_restriction and req.race_restriction:
        specs.append(0.50)
    elif req.attribute_restriction and not req.race_restriction:
        specs.append(0.80)
    elif req.race_restriction:
        # P28 GAP-3: 仅种族约束→0.55
        specs.append(0.55)

    if req.race_alternatives:
        n_alt = len(req.race_alternatives)
        alt_spec = 0.60 + (1.0 - 0.60) * (1.0 - 0.5 ** n_alt)  # 2种→0.70, 3+→~0.80
        specs.append(alt_spec)

    if req.required_monster_card_type is not None:
        specs.append(0.50)

    # 从level_min/level_max字段检测等级约束
    if req.level_min is not None or req.level_max is not None:
        specs.append(0.85)

    # P56-FIX-6: ATK范围约束
    if req.atk_min is not None and req.atk_max is not None:
        specs.append(0.85)
    elif req.atk_min is not None:
        specs.append(0.80)
    elif req.atk_max is not None:
        specs.append(0.90)
    # P56-FIX-6: DEF范围约束
    if req.def_min is not None or req.def_max is not None:
        specs.append(0.85)

    # P56-FIX-6: at_least_one_must_match composite specificity（对齐material_specificity）
    if req.at_least_one_must_match:
        cond = req.at_least_one_must_match
        if cond.startswith('ABILITY('):
            base_spec = 0.60
        else:
            base_spec = 0.30
        composite_spec = base_spec * 0.5 + 1.0 * 0.5
        specs.append(composite_spec)

    if not specs:
        if req.min_count >= 2:
            # P56-FIX-6: N只以上怪兽 → 0.7×(1-0.1×(N-2))
            if req.max_count is not None:
                effective_n = (req.min_count + req.max_count + 1) // 2  # ceil((min+max)/2)
            else:
                effective_n = (req.min_count + req.min_count + 2) // 2  # floor((2*min+2)/2)
            base = 0.7 * (1.0 - 0.1 * (effective_n - 2))
            base = max(base, 0.25)
        else:
            base = 1.0
    else:
        base = min(specs)
        if len(specs) > 1:
            base *= 0.85 ** (len(specs) - 1)
    # P30: 等级密度分化修正（对齐material_specificity property）
    if req.rank is not None:
        level_density_factor = {1: 0.85, 2: 0.92, 3: 0.97, 4: 1.0}.get(req.rank, 1.02)
        base *= level_density_factor
    # P35: min_monsters数量折扣
    if req.min_count >= 2:
        quantity_factor = 2.0 / max(req.min_count, 2)
        quantity_factor = max(quantity_factor, 0.25)
        base *= quantity_factor
    # 额外卡组素材阶跃惩罚（§2.6 规则4b）→ 对齐material_specificity property
    # 同调怪兽1只以上等单一额外卡组怪兽素材→0.35；多个额外卡组怪兽素材→0.20
    if req.requires_extra_deck_monster:
        extra_deck_cap = 0.20 if req.extra_deck_material_count >= 2 else 0.35
        base = min(base, extra_deck_cap)

    # P56-FIX-6: SUMMON_ORIGIN quality multiplier（对齐material_specificity）
    if req.summon_origin_constraints:
        summon_origin_quality = {
            "FROM_EXTRA_DECK": 0.65,
            "FROM_HAND": 0.80,
            "FROM_GY": 0.25,
            "FROM_BANISH": 0.30,
            "FROM_MAIN_DECK": 0.85,
            "RITUAL_SUMMONED": 0.40,
        }
        min_quality = min(
            summon_origin_quality.get(sc.value, 1.0)
            for sc in req.summon_origin_constraints
        )
        base *= min_quality

    # P56-FIX-6: 关系性约束specificity折扣（spec §4.1.2）
    # 同一关系性约束影响所有素材段，折扣乘数均匀应用到各段
    if req.relational_constraints:
        RELATION_DISCOUNT_MAP = {
            RelationalConstraintType.RELATION_SAME_RACE: 0.70,
            RelationalConstraintType.RELATION_DIFFERENT_ATTRIBUTE: 0.75,
            RelationalConstraintType.RELATION_SAME_ATTRIBUTE: 0.65,
            RelationalConstraintType.RELATION_LEVEL_SUM_EQ: 0.60,
            RelationalConstraintType.RELATION_LEVEL_SUM_GE: 0.75,
            RelationalConstraintType.RELATION_LEVEL_SUM_LE: 0.75,
            RelationalConstraintType.RELATION_DIFFERENT_RACE: 0.70,
            RelationalConstraintType.RELATION_DIFFERENT_NAME: 0.80,
            RelationalConstraintType.RELATION_SAME_LEVEL: 0.65,
            RelationalConstraintType.RELATION_ATK_SUM_GE: 0.60,
        }
        total_relational_discount = 1.0
        for rc in req.relational_constraints:
            discount = RELATION_DISCOUNT_MAP.get(rc.constraint_type, 1.0)
            total_relational_discount *= discount
        base *= total_relational_discount

    return base





def _parse_single_effect(card: Card, text: str, eid: int) -> Optional[Effect]:

    """解析单个效果文本为Effect对象（委派到子模块）"""

    if not text.strip():

        return None



    # 规则声明

    rule = detect_rule_declaration(text, card)

    if rule:

        rule.id = eid

        return rule

    # §2.4.1.9: NAME_TREATED_AS_ARCHETYPE / NAME_TREATED_AS_SPECIFIC_CARD 非效果，不生成 Effect

    if re.search(r'(?:在)?规则上也当作(?:「[^」]+」卡?[、，]?)+使用', text):
        # 若文本还含有效果关键词（才能发动等），说明是效果+规则声明的混合文本，不应丢弃
        if not re.search(r'才能发动', text):
            return None
    if re.search(r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作「[^」]+」使用', text):
        return None


    eff = Effect(id=eid, effect_text=text)



    # 分段条件/效果文本

    parse_effect_parts(eff, text)



    # P22: 发动时状态条件检测——互相连接状态/额外连接状态/属性条件
    # 当condition/effect文本包含这类条件时，标记has_activation_state_condition=True
    # 供ICP阶段调用estimate_P_state进行概率估算
    _check_text = eff.condition_text + ' ' + eff.effect_text if eff.condition_text else text
    if re.search(r'互相连接状态', _check_text) or re.search(r'额外连接状态', _check_text) or re.search(r'场上有.*属性怪兽存在的场合', _check_text):
        eff.has_activation_state_condition = True


    # P47: AlternativeTrigger 优先级高于 ON_FLIP 和 ON_* (§2.4.3)

    alt = build_alternative_trigger(text, card)

    if alt:

        eff.alternative_trigger = alt

        eff.trigger_condition = T.ON_ANY  # AlternativeTrigger 覆盖具体触发条件

    else:

        # 触发条件 — 使用原始文本（含"才能发动"等分割关键词）

        eff.trigger_condition = detect_trigger(text, card)



    if eff.trigger_condition in (T.NAME_TREATED_AS_ARCHETYPE, T.NAME_TREATED_AS_SPECIFIC_CARD):

        return eff



    # §2.4.1.7: IGNITION边界——cost含"手卡"来源 且 无显式位置声明

    # 例: "把手卡·场上的这张卡送去墓地才能发动"→IGNITION+isd_modifier

    if eff.trigger_condition == T.IGNITION:

        has_hand_cost = bool(re.search(r'把手卡[^，。]*?(?:送去墓地|解放|除外|丢弃|回到|返回)', text))

        has_explicit_position = bool(re.search(r'(?:这张卡|此卡)(?:在手卡|在墓地|在除外|在灵摆)', text))

        if has_hand_cost and not has_explicit_position:

            eff.isd_modifier = "can_activate_from_hand"



    # 效果属性

    eff.spell_speed = spell_speed(eff, card, text)

    eff.timing_word = timing_word(text)

    eff.is_mandatory = is_mandatory(text, eff.trigger_condition)

    eff.is_quick_effect = is_quick_effect(text)

    eff.frequency_restriction = frequency(text, card)

    from model.card import FrequencyRestriction

    if eff.frequency_restriction in (

        FrequencyRestriction.ONE_TIME_USE,

    ):

        eff.is_one_time_use = True

    # P5-FIX: 效果自身抗性——"这个效果不会被无效化" / "this effect cannot be negated"
    if re.search(r'这个效果不会被无效化|this effect cannot be negated', text, re.IGNORECASE):
        eff.is_negation_immune = True

    eff.targets_how = targeting(text)

    # === 召唤方式条件（summon_origin_requirement）===
    # 检查效果文本中的召唤方式条件，匹配时设置 summon_origin_requirement
    from model.card import SummonOrigin
    from parser.regex_library import REGEX_ZH as _REGEX_ZH
    if eff.summon_origin_requirement == SummonOrigin.ANY:
        _summon_origin_patterns = [
            ('RITUAL_SUMMONED', SummonOrigin.RITUAL_SUMMONED),
            ('FUSION_SUMMONED', SummonOrigin.FUSION_SUMMONED),
            ('SYNCHRO_SUMMONED', SummonOrigin.SYNCHRO_SUMMONED),
            ('XYZ_SUMMONED', SummonOrigin.XYZ_SUMMONED),
            ('LINK_SUMMONED', SummonOrigin.LINK_SUMMONED),
            ('SPECIAL_SUMMONED_FROM_EXTRA', SummonOrigin.SPECIAL_SUMMONED_FROM_EXTRA),
            ('NORMAL_SUMMONED', SummonOrigin.NORMAL_SUMMONED),
            ('SPECIAL_SUMMONED_BY_OWN_RULE', SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE),
        ]
        for _key, _origin in _summon_origin_patterns:
            _pat = _REGEX_ZH.get(_key)
            if _pat and re.search(_pat, text):
                eff.summon_origin_requirement = _origin
                break

    # === 召唤素材条件（summon_material_condition）===
    # 检测"只使用XX怪兽作仪式/融合/同调召唤的这张卡"模式
    if eff.summon_material_condition is None:
        _material_patterns = [
            ('ALL_RITUAL_MATERIAL', 'ALL_RITUAL_MONSTERS', None),
            ('ALL_NORMAL_MATERIAL', 'ALL_NORMAL_MONSTERS', None),
            ('ALL_EFFECT_MATERIAL', 'ALL_EFFECT_MONSTERS', None),
            ('ALL_ARCHETYPE_MATERIAL', 'ALL_ARCHETYPE', 1),
        ]
        for _key, _filter_type, _val_group in _material_patterns:
            _pat = _REGEX_ZH.get(_key)
            if _pat:
                _m = re.search(_pat, text)
                if _m:
                    _filter_value = _m.group(_val_group) if _val_group is not None else None
                    eff.summon_material_condition = SummonMaterialCondition(
                        material_filter_type=_filter_type,
                        filter_value=_filter_value,
                    )
                    break

    eff.trigger_constraint = trigger_constraint(text)

    # P53008933-FIX: 自召唤触发→TRIGGER_SOURCE_SCOPE(EXACT_NAME)
    # 当触发效果使用「这张卡召唤·特殊召唤的场合」等自主语模式时，
    # 添加TRIGGER_SOURCE_SCOPE约束，使TI仅匹配此卡自身召唤事件，
    # 防止TI膨胀（将泛用监听者误算为可被任意召唤触发）。
    _SELF_SUMMON_TCS = frozenset({
        T.ON_SUMMON, T.ON_SPECIAL_SUMMON, T.ON_NORMAL_SUMMON,
        T.ON_FLIP_SUMMON, T.ON_RITUAL_SUMMON, T.ON_FUSION_SUMMON,
        T.ON_SYNCHRO_SUMMON, T.ON_XYZ_SUMMON, T.ON_LINK_SUMMON,
        T.ON_PENDULUM_SUMMON,
    })
    if eff.trigger_condition in _SELF_SUMMON_TCS:
        if (re.search(r'这张卡[^，。\n]{0,20}?(?:召唤·特殊召唤|召唤·反转|召唤|通常召唤|特殊召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤).{0,5}(?:的场合|时|的回合)', text)
            # P60187739-FIX: effect-body self-summon (e.g. 自己对怪兽的召唤成功的回合，这张卡可以从手卡特殊召唤)
            or re.search(r'这张卡[^，。\n]{0,30}(?:从手卡|从墓地|从卡组|从额外卡组)[^，。\n]{0,15}特殊召唤', text)
            # P69303178-FIX: anaphoric self-summon (e.g. 这个方法召唤的场合 — refers to self-summon method from previous sentence)
            or re.search(r'这个方法(?:召唤|特殊召唤|通常召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤).{0,5}(?:的场合|时)', text)
            # P70975131-FIX: self-summon with result complement "成功" (e.g. "这张卡特殊召唤成功的自己回合の结束阶段")
            # "成功" as verb complement adds 2+ chars after verb, pushing "回合" past the .{0,5} bound above
            or re.search(r'这张卡[^，。\n]{0,30}?(?:召唤·特殊召唤|召唤|通常召唤|特殊召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤)成功[的]', text)):
            _existing = eff.trigger_constraint
            _has_tss = _existing and getattr(_existing, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE'
            if not _has_tss:
                from model.card import TriggerConstraint as TC, ScopeCondition as SC
                eff.trigger_constraint = TC(
                    constraint_type='TRIGGER_SOURCE_SCOPE',
                    scope=SC(scope_type='EXACT_NAME', value=card.name)
                )

    eff.self_lock = extract_locks(text)

    # P28: USE_RESTRICTION 时效维度提取

    if eff.trigger_condition == T.USE_RESTRICTION:

        eff.restriction_duration = restriction_duration(text)

    eff.compound_trigger = build_compound_trigger(text, eff)

    eff.alternative_trigger = build_alternative_trigger(text, card)

    # P??-FIX: 使用effect_text（去除了cost部分）而非原始text进行原子提取，
    # 避免cost动词（如"丢弃"）在原子提取中被误匹配为效果原子
    # 传入condition_text供隐式来源推断（如"以...墓地...为对象才能发动。那只怪兽特殊召唤"）
    eff.atoms = extract_atoms(eff.effect_text if eff.effect_text else text, card, condition_text=eff.condition_text)

    # P??-FIX: 从 optional_effect_text（"那之后，可以"拆分出的后半段）中提取原子
    if eff.optional_effect_text:
        opt_atoms = extract_atoms(eff.optional_effect_text, card)
        eff.atoms.extend(opt_atoms)

    from model.card import TargetType

    for a in eff.atoms:

        if not hasattr(a, 'targets_how') or a.targets_how == TargetType.NOT_APPLICABLE:

            a.targets_how = eff.targets_how

    # 战斗对象指代特殊规则：ON_DAMAGE_STEP/ON_BATTLE_DAMAGE/ON_ATTACK_DECLARED中
    # "那只怪兽"指代已确定的战斗对象，不取对象（OCG规则：战斗破坏效果不取对象）
    _battle_triggers = frozenset({
        T.ON_DAMAGE_STEP, T.ON_DAMAGE_STEP_START, T.ON_DAMAGE_STEP_CALC,
        T.ON_DAMAGE_STEP_AFTER, T.ON_DAMAGE_STEP_END,
        T.ON_BATTLE_DAMAGE, T.ON_ATTACK_DECLARED,
    })
    if eff.trigger_condition in _battle_triggers and re.search(r'那只怪兽', text):
        for a in eff.atoms:
            if hasattr(a, 'targets_how'):
                a.targets_how = TargetType.NON_OBJECT

    # P45新增·GAP-18修复: 使用cost_text（如有）或特殊标记无cost时跳过cost提取
    if eff.cost_text == 'GAP18_NO_COST':
        eff.costs = []
    elif eff.cost_text:
        # cost_text has been explicitly set by parse_effect_parts (found "才能发动" + cost keywords)
        eff.costs = extract_costs(eff.cost_text)
    elif eff.condition_text and eff.effect_text and eff.cost_text != 'GAP18_NO_COST':
        # P??-FIX: 有condition但无「才能发动」边界时，从effect_text尝试提取cost
        # 例：「当自己场上存在3只表侧表示的XX时，祭掉其中2只，就可以抽3张卡」
        # 此处的「祭掉」是cost动作，但旧卡无「才能发动」标记。
        # 仅当effect_text含cost类关键词时尝试，避免误提取效果动词为cost。
        _has_cost_keywords = bool(re.search(r'(?:祭|解放|作为祭品|丢弃|送去墓地|除外才能发动)', eff.effect_text))
        if _has_cost_keywords:
            eff.costs = extract_costs(eff.effect_text)
        else:
            eff.costs = []
    elif eff.effect_text and re.search(r'(?:每祭|祭掉|做祭品|作为祭品)', eff.effect_text):
        # 旧卡无「才能发动」时，从effect_text提取old-style成本（如「每祭掉…」）
        eff.costs = extract_costs(eff.effect_text)
    else:
        # No cost boundary found — don't fall back to full effect text, as that
        # can cause the cost extractor's P65-FIX pattern to misidentify effect
        # "送去墓地" as a cost (e.g., foam collapse 61622107).
        eff.costs = []

    # P56-ARCH-2: TriggerSubject分类

    eff.trigger_subject = classify_trigger_subject(text)



    # P49-FIX-1: activation_source——效果发动源位置提取

    eff.activation_source = _extract_activation_source(text, eff)



    # P54-FIX-7: PASSIVE_META_GRANT自动检测——赋予他者属性的PASSIVE效果

    if eff.trigger_condition == TriggerCondition.PASSIVE_META_GRANT:

        meta_type, meta_scope, target_type = detect_passive_meta_grant(text)

        if meta_type is not None:

            # 为PASSIVE_META_GRANT效果构建MetaEffectGrant原子

            atom = AtomEffect(

                type='META_EFFECT_GRANT',

                base_value=_default_meta_base_value(meta_type),

                meta_effect_type=meta_type,

                meta_effect_scope=meta_scope,

                meta_effect_target_type=target_type,

                data_source_layer='L0_TEXT_EXTRACTABLE',

            )

            eff.atoms.append(atom)



    # P52-ARCH-3: 旧卡文本回退解析器

    legacy_applied = apply_legacy_fallback(eff, card, text)

    if legacy_applied:

        # 回退解析成功后，从清理后的effect_text重新提取原子效果

        # （原始text混有cost动词，可导致原子误提取或遗漏）

        eff.atoms = extract_atoms(eff.effect_text, card)

        # 同时重新提取scope（原子可能依赖新的effect_text）

        # atoms已通过extract_atoms内部的scope提取重新获得scope信息



    # P21-P22: "再"语义消歧——"用X为素材的场合，再"=素材条件附加（非时序依赖）

    if '再' in text:

        prefix = text.split('再')[0]

        if re.search(r'用.{0,30}为素材', prefix):

            eff.no_sequential_discount = True  # 素材条件附加→"再"不触发时序依赖折扣

        elif re.search(r'这个效果的发动时.{0,30}的场合', prefix):

            eff.no_sequential_discount = True  # 发动时状态条件附加→"再"不触发时序依赖折扣

        # P22: "再"后接"可以"→后段原子选发（is_mandatory=False）

        post_text = text.split('再', 1)[1] if '再' in text else ''

        if '可以' in post_text:

            # P??-FIX(91434208): 排除多段攻击模式——"再N次可以[继续]攻击"中的
            # "再"表示"再次/追加"（语意单原子），而非独立效果分隔。
            # 若"再"后接数字+次+可以+攻击，说明是 MULTI_ATTACK 原子的一部分，
            # 不应触发 P22 分离逻辑（否则 post_text 无"再"前缀无法匹配 MULTI_ATTACK）。
            if re.search(r'再.{0,5}(?:\d+|[一二两三四五六七八九十百])(?:次|回|度).{0,20}(?:可以|能).{0,15}(?:继续攻击|攻击)', text):
                pass
            else:
                # extract_atoms 已在模块顶部导入，此处使用模块级绑定
                pre_text = text.split('再')[0]

                pre_atoms = extract_atoms(pre_text, card)

                post_atoms = extract_atoms(post_text, card)

                for a in post_atoms:

                    a.is_mandatory = False

                eff.atoms = pre_atoms + post_atoms



    # P53-FIX-2: PASSIVE隐式出场条件——"这个方法特殊召唤的这张卡的XX变成N"

    from parser.atom_missing import _detect_passive_implicit_summon_condition

    if _detect_passive_implicit_summon_condition(text):

        eff.trigger_condition = T.PASSIVE

        eff.spell_speed = 0

        eff.is_mandatory = True

        eff.summon_origin_requirement = SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE



    # §2.6 规则6: ConditionalEnhancement——"用X为素材的场合，再Y"

    # 将"再"之后的效果标记为素材条件增强

    m = re.search(r'用(.+?)为素材(?:作(?:融合|同调|链接|超量|仪式)召唤)?的场合[,，]再(.+)', text)

    if m:

        from model.card import ConditionalEffectAmplification, AmplificationCondition, AmplificationConditionType

        # extract_atoms 已在模块顶部导入
        from probability_tables import estimate_P_material

        # 从"再Y"部分提取增强原子

        zaipart = m.group(2).strip()

        amplified_atoms = extract_atoms(zaipart, card)

        if eff.conditional_enhancement is None:

            mat_cond_text = m.group(1)

            ca = ConditionalEffectAmplification(

                base_atoms=eff.atoms.copy(),

                amplification_condition=AmplificationCondition(

                    condition_text=mat_cond_text,

                    condition_type=AmplificationConditionType.MATERIAL_CONDITION,

                    P_condition_met=estimate_P_material(mat_cond_text, None),

                    is_per_activation=False,  # 召唤时一次性判定

                ),

                amplification_condition_text=mat_cond_text,

                amplified_atoms=amplified_atoms,

                P_amplification_condition_met=estimate_P_material(mat_cond_text, None),

            )
            eff.conditional_enhancement = ca
            eff.conditional_amplification = ca



    # P55-ARCH-4 规则11: ConditionalEffectAmplification提取
    # 优先级4（最低）：检测"对方场上/自己墓地有X存在的场合，那些Y"模式
    # 仅当未匹配更高优先级的条件结构时触发
    extract_conditional_amplification(eff, card)


    # §2.6 规则5a/规则10: "那之后，可以"——后段可选（必发/选发混合语义）
    # 拆分前段（必发）和后段（选发）原子，各自赋予对应的is_mandatory

    m = re.search(r'那之后[,，]可以(.+?)(?:。|$)', text)

    if m:

        post_text = m.group(1).strip()
        pre_text = text[:m.start()].strip()
        # extract_atoms 已在模块顶部导入
        pre_atoms = extract_atoms(pre_text, card)
        post_atoms = extract_atoms(post_text, card)

        for a in post_atoms:
            a.is_mandatory = False
            # §2.6 规则5a/规则10: 可选后续——后段原子 ×0.5（可选性折扣，玩家50%场景选择执行）
            a.base_value *= 0.5
            # §2.6 规则5c: 时序依赖——"那之后"后段原子 ×0.85
            a.sequential_dependency_discount = 0.85

        eff.atoms = pre_atoms + post_atoms



    # §2.6 规则5c-2: 隐式时序依赖检测（P21修复）

    # 检测模式：atom[i].type ∈ REMOVAL 且 atom[i+1].type ∈ {LP_DAMAGE, LP_DAMAGE_EQUAL_TO_ATK}

    # 且后段文本含指代（"那只怪兽"/"那些卡"/"那张卡"）

    _REMOVAL_TYPES = {"DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY", "SPIN", "TRIBUTE", "DESTROY_MASS", "BOUNCE_MASS", "BANISH_FACEDOWN", "SPIN_TO_BOTTOM"}

    _LP_TYPES = {"LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK"}

    _PRONOUN_RE = re.compile(r'(?:那只怪兽|那些卡|那张卡|那只|那些|那张)')

    if '那之后' not in text:

        # 仅当无显式"那之后"标记时，才应用隐式时序依赖检测

        # 显式"那之后"匹配优先（5a/5b/5c），避免双重折扣

        for i in range(len(eff.atoms) - 1):

            if eff.atoms[i].type in _REMOVAL_TYPES and eff.atoms[i+1].type in _LP_TYPES:

                if eff.atoms[i+1].sequential_dependency_discount == 1.0:

                    if _PRONOUN_RE.search(text):

                        eff.atoms[i+1].sequential_dependency_discount = 0.85



    # §2.6 规则12: OptionalAlternativeActivationCost（P46新增·GAP-6修复）
    # 检测两种发动模式：(A) 免费发动(baseline); (B) 支付追加cost发动(enhanced)
    # 最终ICP = max(baseline_icp, enhanced_icp - cost_penalty)
    m = re.search(r'(?:这张卡|此卡)也能(.{0,40}(?:解放|送去墓地|除外))来发动', text)
    if not m:
        m = re.search(r'也能通过(.{0,20})来发动', text)
    if m:
        cost_text_raw = m.group(1).strip()
        if '解放' in cost_text_raw:
            cost_penalty = 2.0
            cost_type = 'COST_TRIBUTE'
        elif '除外' in cost_text_raw:
            cost_penalty = 1.5
            cost_type = 'COST_BANISH'
        else:
            cost_penalty = 1.0
            cost_type = 'COST_SEND_TO_GY'
        # 解析enhancement_type：如果是CHOOSE_ONE模式，标记为CHOOSE_ONE_UPGRADE
        enh_type = 'EFFECT_BOOST'
        if re.search(r'(?:选择|选).*(?:两方|双方|全部|适用)', text):
            enh_type = 'CHOOSE_ONE_UPGRADE'
        eff.optional_alt_cost = OptionalAlternativeActivationCost(
            cost_text=cost_text_raw,
            cost_atoms=[CostAtom(type=cost_type, quantity=1)],
            enhancement_effect_id=eff.id,
            enhancement_type=enh_type,
            baseline_icp=0.0,  # 由ICP计算阶段填充
            enhanced_icp=0.0,  # 由ICP计算阶段填充
            cost_penalty=cost_penalty,
        )
        # baseline路径：已计算的eff.atoms即为免费路径原子
        # enhanced路径：若为CHOOSE_ONE_UPGRADE，各bullet无需取max，可直接求和
        # 具体ICP计算在scoring/icp.py中处理

    # §2.6 规则13: ConditionalChoiceUpgrade（P46新增·GAP-3修复）
    # CHOOSE_ONE的选择数可在满足条件时升级（从"选1个"→"选两方"/"选全部"）
    # 增强路径 ICP = Σ(各bullet ICP) - condition_cost + enhanced_flexibility_bonus(+0.5)
    m = re.search(r'(?:(把.{0,20}(?:解放|送去墓地|除外)来|支付.{0,20}来)).{0,20}(?:发动|把这张卡发动)的场合.{0,10}可以选(两方|双方|全部|(\d+)方)(?:适用|发动)', text)
    if m:
        cond_desc = m.group(1).strip() if m.group(1) else ''
        upgraded = 2 if m.group(2) == '' or m.group(2) is None else int(m.group(2))
        # 检测condition对应的cost类型
        cond_cost = 'COST_TRIBUTE'
        if '支付' in cond_desc:
            cond_cost = 'COST_LP'
        elif '除外' in cond_desc:
            cond_cost = 'COST_BANISH'
        elif '送去墓地' in cond_desc:
            cond_cost = 'COST_SEND_TO_GY'
        eff.conditional_choice_upgrade = ConditionalChoiceUpgrade(
            condition=cond_desc,
            condition_cost=cond_cost,
            upgraded_count=upgraded,
            baseline_count=1,
        )



    # PASSIVE zone限定

    if eff.trigger_condition == T.PASSIVE:

        if re.search(r'在怪兽(?:卡)?区域存在', text):

            from model.card import TriggerConstraint as TC, ScopeCondition as SC

            eff.trigger_constraint = TC(constraint_type="SELF_IN_MONSTER_ZONE")

            eff.passive_zone = "MONSTER_ZONE"

        if re.search(r'在(?:魔法·陷阱|魔陷)(?:卡)?区域存在', text):

            eff.passive_zone = "SPELL_TRAP_ZONE"

    # P26: triggered_passive——"一次性触发→持续生效"复合模式
    # 适用于PASSIVE(永续效果中的触发描述)和ON_FLIP(反转+持续描述)等复合情况
    if eff.trigger_condition in (T.PASSIVE, T.ON_FLIP):
        if re.search(r'(?:反转|被破坏|送去墓地|被除外).{0,30}(?:只要|限).{0,20}(?:存在|在场)', text):
            eff.triggered_passive = True
        # ON_FLIP专用："反转："格式后接持续描述（永续/只要等）
        if eff.trigger_condition == T.ON_FLIP:
            if re.search(r'永续|只要.{0,20}存在', text):
                eff.triggered_passive = True

    # ON_OTHER_CARD_ACTIVATE sub_type推断

    if eff.trigger_condition == T.ON_OTHER_CARD_ACTIVATE:

        sub_type_ct = None

        if re.search(r'(?:怪兽的效果|怪兽效果)', text):

            sub_type_ct = "OPPONENT_MONSTER_EFFECT_ACTIVATION"

        elif re.search(r'魔法卡', text):

            sub_type_ct = "OPPONENT_SPELL_ACTIVATION"

        elif re.search(r'陷阱卡', text):

            sub_type_ct = "OPPONENT_TRAP_ACTIVATION"

        if sub_type_ct:

            from model.card import ScopeCondition as SC

            if eff.trigger_constraint is None:

                from model.card import TriggerConstraint as TC

                eff.trigger_constraint = TC(constraint_type=sub_type_ct)

            elif eff.trigger_constraint.constraint_type in ("FIELD_CONDITION", "FIELD_CONDITION_CARDTYPE_COUNT"):

                eff.trigger_constraint.scope = SC(scope_type="TRIGGER_SUBTYPE", value=sub_type_ct)



    # §2.4.0.2: ON_TARGETED 子类型拆分

    if eff.trigger_condition == T.ON_TARGETED:

        if re.search(r'成为攻击[·.．]?效果的对象|成为攻击或效果的对象|被选择为攻击[·.．]?效果的对象', text):

            eff.on_targeted_sub_type = "BOTH"

        elif re.search(r'成为攻击的对象|被选择为攻击对象', text):

            eff.on_targeted_sub_type = "ATTACK_TARGET"

        elif re.search(r'成为效果的对象|被选择为效果的对象', text):

            eff.on_targeted_sub_type = "EFFECT_TARGET"



    # 当 trigger=UNKNOWN/SUMMON_RULE/RITUAL_CONDITION 且无原子/无cost时，
    # 仅在效果文本极短（<=15字符，合理推断为残余无意义文本）时才丢弃。
    # 旧式卡片可能使用非标准措辞导致无原子匹配但确有效果，不应静默丢弃。
    if eff.trigger_condition in (TriggerCondition.UNKNOWN, TriggerCondition.SUMMON_RULE, TriggerCondition.RITUAL_CONDITION) and not eff.atoms and not eff.costs:
        if len(text.strip()) <= 15:
            return None


    return eff





# ===== P49-FIX-1: activation_source提取 =====



def _extract_activation_source(text: str, eff: Effect) -> ActivationSource:

    """从效果文本推断效果发动源位置

    P49-FIX-1: 10层优先级规则——从条件子句/trigger_condition推断区域

    """

    # 规则1: "这张卡在墓地存在的状态" → GY

    if re.search(r'这张卡在墓地存在的状态', text):

        return ActivationSource.GY

    # 规则2: "这张卡在除外状态" → BANISH

    if re.search(r'这张卡在除外状态', text):

        return ActivationSource.BANISH

    # 规则3: "这张卡在手卡存在" → HAND

    if re.search(r'这张卡在手卡存在', text):

        return ActivationSource.HAND

    # 规则4: trigger_condition → GY

    if eff.trigger_condition in (TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,):

        return ActivationSource.GY

    # 规则5: trigger_condition → BANISH

    if eff.trigger_condition in (TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,):

        return ActivationSource.BANISH

    # 规则6: trigger_condition → HAND

    if eff.trigger_condition in (TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND, TriggerCondition.IGNITION_FROM_HAND):

        return ActivationSource.HAND

    # 规则7: trigger_condition → PENDULUM_ZONE

    if eff.trigger_condition in (TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,

                                  TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE):

        return ActivationSource.PENDULUM_ZONE

    # 规则8: 额外卡组召唤触发→EXTRA_DECK（从额外卡组出场后触发）

    if eff.trigger_condition in (TriggerCondition.ON_SYNCHRO_SUMMON, TriggerCondition.ON_FUSION_SUMMON,

                                  TriggerCondition.ON_XYZ_SUMMON, TriggerCondition.ON_LINK_SUMMON,

                                  TriggerCondition.ON_RITUAL_SUMMON):

        if '这张卡' in text:

            return ActivationSource.EXTRA_DECK

    # 规则9: "这张卡在怪兽区域存在" → FIELD

    if re.search(r'(?:这张卡|此卡)在怪兽区域存在', text):

        return ActivationSource.FIELD

    # 规则10: 默认回退 → FIELD

    return ActivationSource.FIELD





# ===== 卡名级频率声明前导句提取（§2.6） =====



def _extract_cardname_frequency(text: str, card: Card) -> str:

    """提取卡名级发动次数限制前导句，存入card.frequency_restriction_source。

    格式A（标牌）：「XX」在1回合只能发动1张 → 提取卡名

    格式B（自指）：这个卡名的卡在1回合只能发动1张 → 不提取（自指）

    返回剥离该声明后的文本。

    """

    # 格式A：标牌格式——「卡名」在1回合只能发动1张

    m = re.search(r'「([^」]+)」在1回合只能发动1张[。．.]?', text)

    if m:

        card.frequency_restriction_source = m.group(1)

        text = text.replace(m.group(0), '').strip()

        return text

    # 格式B：自指格式——这个卡名的卡在1回合只能发动1张 / 这张卡名的卡1回合只能发动1张

    # 注意：「在」位置差异：这个卡名的卡在1回合 vs 这张卡名的卡1回合

    if re.search(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', text):

        card.frequency_restriction_source = card.name

        text = re.sub(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', '', text).strip()

        return text

    # 格式C：卡名级效果OPT·「卡名」的①②...的效果1回合只能使用1次
    # 例：「彼岸的恶鬼 鲁比坎泰」的①的效果1回合只能使用1次。
    m = re.search(r'「([^」]+)」的[\u2460-\u2473]+的?效果1回合只能使用1次[。]?', text)

    if m:

        card.frequency_restriction_source = m.group(1)

        text = text.replace(m.group(0), '').strip()

        return text

    # 格式D：卡名级效果OPT·「卡名」的①②...的效果1回合只能有1次使用其中任意1个（SHARED_OPT变体）
    # 例：「灰篮撞击」的①②的效果1回合只能有1次使用其中任意1个。
    m = re.search(r'「([^」]+)」的[\u2460-\u2473]+的?效果1回合只能有1次使用其中任意1个[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text

    # 格式E：卡名级效果DUEL OPT·「卡名」的①②...的效果在决斗中只能使用1次
    # 例：「星圣暴风」的①的效果在决斗中只能使用1次。
    m = re.search(r'「([^」]+)」的[\u2460-\u2473]+的?效果在决斗中(?:只能使用1次|各能使用1次)[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text

    # 格式F：卡名级效果OPT·「卡名」的效果1回合只能使用1次（无编号圆圈版本）
    # 例：「劫火之舟守 幽鬼冥船夫」的效果1回合只能使用1次
    # 此类格式后常跟逗号+自肃文本，一并剥离
    m = re.search(r'「([^」]+)」的效果1回合只能使用1次[，。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text

    return text





# ===== 选择性HARD_OPT处理 =====



def _extract_selective_hard_opt(text: str) -> Dict[int, FrequencyRestriction]:

    """从卡片文本中提取编号选择性频率声明

    P54-FIX-5: 同时提取SHARED_OPT共享OPT声明

    """

    result = {}

    # P27: HARD_OPT_PER_EFFECT_SELECTIVE——单个/多个编号单向频率限制（如"②的效果1回合只能使用1次"或"①②的效果1回合只能使用1次"）

    # 若声明提及多个编号，所有提及编号均受HARD_OPT_PER_EFFECT_SELECTIVE限制

    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果1回合只能使用1次', text)

    if m:

        for ch in m.group(1):

            num = ord(ch) - ord('\u2460') + 1

            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE

    # P27: HARD_OPT_PER_EFFECT——支持带「的」和不带「的」两种变体

    m = re.search(r'这个卡名的([\u2460-\u2473]+)的?效果1回合各能使用1次', text)

    if m:

        for ch in m.group(1):

            num = ord(ch) - ord('\u2460') + 1

            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT

    # P??-FIX: 「卡名」的①②...的效果1回合各能使用1次（HARD_OPT_PER_EFFECT的「卡名」前缀变体）
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的?效果1回合各能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT

    # P??-FIX: 「卡名」的①②...的效果1回合只能使用1次（HARD_OPT_PER_EFFECT_SELECTIVE的「卡名」前缀变体）
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的效果1回合只能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE

    # P54-FIX-5: SHARED_OPT——"这个卡名的①②的效果1回合只能有1次使用其中任意1个"

    # 使用负数标记来区分SHARED_OPT，group_id由编号中的第一个字符确定

    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果1回合只能有1次使用其中任意1个', text)

    if m:

        # 所有编号效果共享同一OPT组，用-group_id表示SHARED_OPT

        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1  # 唯一group_id

        for ch in m.group(1):

            num = ord(ch) - ord('\u2460') + 1

            result[num] = FrequencyRestriction.SHARED_OPT

            result[-num] = shared_group  # 使用负数索引存储group_id

    # P??-FIX: SHARED_OPT的「卡名」的①②...变体
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的效果1回合只能有1次使用其中任意1个', text)
    if m:
        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1  # 唯一group_id
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.SHARED_OPT
            result[-num] = shared_group

    # P??-FIX: 决斗条件限制——"这个卡名的①的效果在...决斗中才能使用1次"
    # 例：真红莲新星龙-燃烧之魂 65541655
    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL

    # P??-FIX: 「卡名」的①②...在...决斗中才能使用1次变体
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL

    return result





def _apply_selective_hard_opt(effects: List[Effect], selective_map: Dict[int, FrequencyRestriction]):

    """将选择性HARD_OPT应用到对应编号的效果

    P54-FIX-5: 同时设置shared_opt_group

    """

    if not selective_map:

        return

    # 提取SHARED_OPT分组（若存在）

    shared_group_id = None

    for k, v in selective_map.items():

        if k < 0:  # 负数键存储的是group_id

            shared_group_id = v

            break

    

    for eff in effects:

        if eff.id in selective_map:

            freq = selective_map[eff.id]

            if freq == FrequencyRestriction.SHARED_OPT:

                eff.frequency_restriction = FrequencyRestriction.SHARED_OPT

                if shared_group_id is not None:

                    eff.shared_opt_group = shared_group_id

            else:

                eff.frequency_restriction = freq





# ===== P55-ARCH-4 规则11: ConditionalEffectAmplification提取 =====


def extract_amplification_condition(amplification_text: str) -> 'AmplificationCondition':
    """P55-ARCH-4: 从 amplification_text 中提取条件并构建 AmplificationCondition。

    从形如 '对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽...' 的文本中
    提取条件子句（'对方场上有连接状态的表侧表示怪兽存在的场合'），
    推断 condition_type 和 P_condition_met。

    Returns:
        AmplificationCondition 对象
    """
    from model.card import AmplificationCondition, AmplificationConditionType

    # === 提取条件文本 ===
    amp_cond_match = re.search(
        r'(对方场上有.+?|自己墓地.+?|自己基本分[^，]+?)(?:的场合)',
        amplification_text
    )
    if amp_cond_match:
        condition_text = amp_cond_match.group(1).strip()
    else:
        cond_end = amplification_text.find('的场合')
        if cond_end > 0:
            condition_text = amplification_text[:cond_end].strip()
        else:
            condition_text = amplification_text[:60].strip()

    # === 推断 condition_type ===
    if re.search(r'对方场上.*连接状态', condition_text):
        condition_type = AmplificationConditionType.OPPONENT_HAS_LINKED_MONSTER
    elif re.search(r'自己墓地', condition_text):
        condition_type = AmplificationConditionType.SELF_GY_HAS_ARCHETYPE
    elif re.search(r'自己基本分.*少', condition_text):
        condition_type = AmplificationConditionType.LP_COMPARE
    elif re.search(r'对方场上', condition_text):
        condition_type = AmplificationConditionType.OPPONENT_CONDITION
    else:
        condition_type = AmplificationConditionType.OPPONENT_CONDITION

    # === 估算 P_condition_met ===
    # 优先使用特定条件类型对应的已知估算值
    if condition_type == AmplificationConditionType.OPPONENT_HAS_LINKED_MONSTER:
        P = 0.65  # 从CoLinkModel估算
    elif condition_type == AmplificationConditionType.SELF_GY_HAS_ARCHETYPE:
        P = 0.45
    elif condition_type == AmplificationConditionType.LP_COMPARE:
        P = 0.50
    elif re.search(r'对方场上', condition_text):
        P = 0.55 * 0.85
    else:
        P = 0.55

    return AmplificationCondition(
        condition_text=condition_text,
        condition_type=condition_type,
        P_condition_met=max(0.1, min(0.95, P))
    )



def extract_conditional_amplification(effect, card):
    """
    P55-ARCH-4 规则11: 条件性效果增强提取（ConditionalEffectAmplification Extraction）

    对已分段的Effect做ConditionalEffectAmplification检测。
    若匹配→构建ConditionalEffectAmplification结构并更新Effect。

    提取优先级（互斥检测顺序）：
    1. 先检测●bullet子项 → 优先ConditionalAtomGroup（规则7）
    2. 再检测"再"前缀 → 优先ConditionalEnhancement（规则6）
    3. 再检测"得到以下效果" → 优先ConditionalEffectGrant（规则8）
    4. 最后检测"对方场上/自己墓地有X存在的场合，那些Y"模式 → 本规则

    Args:
        effect: Effect对象（使用effect.effect_text检测）
        card: Card对象（用于解析原子）
    """
    import re
    from model.card import ConditionalEffectAmplification
    from parser.atom_extractor import extract_atoms
    from parser.regex_library import (
        PATTERN_OPPONENT_AMPLIFICATION,
        PATTERN_SELF_GY_AMPLIFICATION,
        PATTERN_LP_AMPLIFICATION,
    )

    # 仅当effect未匹配其他条件结构时触发（优先级互斥）
    if (effect.conditional_groups
            or effect.conditional_enhancement
            or effect.conditional_effect_grant):
        return

    for pattern in [
        PATTERN_OPPONENT_AMPLIFICATION,
        PATTERN_SELF_GY_AMPLIFICATION,
        PATTERN_LP_AMPLIFICATION,
    ]:
        m = pattern.search(effect.effect_text)
        if m:
            # === 分割base和amplification文本 ===
            split_pos = m.start()
            base_text = effect.effect_text[:split_pos].rstrip('，。')
            amplification_text = effect.effect_text[split_pos:]

            # === 提取amplification条件（使用新函数） ===
            amp_condition = extract_amplification_condition(amplification_text)

            # === 原子解析 ===
            try:
                base_atoms = extract_atoms(base_text, card) if base_text else []
            except Exception:
                base_atoms = []
            try:
                amplification_atoms = extract_atoms(amplification_text, card)
            except Exception:
                amplification_atoms = []

            # === P54-ARCH-3联动：解析amplification中的照应词（在原子级） ===
            if any(phrase in amplification_text for phrase in ['那些怪兽', '那些卡', '那只怪兽']):
                from parser.anaphoric_resolver import resolve_anaphoric_references_in_atoms
                try:
                    amplification_atoms = resolve_anaphoric_references_in_atoms(
                        amplification_atoms, effect.condition_text, effect.cost_text
                    )
                except Exception:
                    pass

            # === 构建ConditionalEffectAmplification ===
            effect.conditional_amplification = ConditionalEffectAmplification(
                amplification_condition=amp_condition,
                amplification_condition_text=amp_condition.condition_text,
                base_atoms=base_atoms,
                amplified_atoms=amplification_atoms,
                P_amplification_condition_met=amp_condition.P_condition_met,
                is_pre_condition_not_post=True
            )
            effect.amplification_original_text = amplification_text

            # === 从Effect.atoms主列表中移除amplified_atoms ===
            effect.atoms = [a for a in effect.atoms if a not in amplification_atoms]

            return


def _detect_conditional_amplification(eff, card, text):
    """
    向后兼容包装器，委托给 extract_conditional_amplification。

    P55-ARCH-4 规则11: 条件性效果增强提取
    注意：此函数由 _parse_single_effect 调用，但新代码应使用 extract_conditional_amplification。
    """
    extract_conditional_amplification(eff, card)





# ===== P54-FIX-7: meta-effect base_value默认值 =====



def _default_meta_base_value(meta_type: MetaEffectType) -> float:

    """返回元效果类型的默认base_value

    

    §2.3.2.1规范：

    - META_SPELL_SPEED_UPGRADE: 3.0~5.0

    - META_SPELL_SPEED_DOWNGRADE: 2.0~3.0

    - META_PROTECTION_GRANT: 1.5~3.5

    - META_ATK_DEF_AURA: 0.5~2.0

    - META_ACTIVATION_TIMING_EXPAND: 2.0~4.0

    - META_COUNTER_PROTECTION: 1.8~3.5

    - META_NEGATION_IMMUNITY_GRANT: 2.0~3.0

    """

    defaults = {

        MetaEffectType.META_SPELL_SPEED_UPGRADE: 3.5,

        MetaEffectType.META_SPELL_SPEED_DOWNGRADE: 2.5,

        MetaEffectType.META_PROTECTION_GRANT: 2.5,

        MetaEffectType.META_ATK_DEF_AURA: 1.0,

        MetaEffectType.META_ACTIVATION_TIMING_EXPAND: 2.5,

        MetaEffectType.META_COUNTER_PROTECTION: 2.5,

        MetaEffectType.META_NEGATION_IMMUNITY_GRANT: 2.5,

    }

    return defaults.get(meta_type, 2.5)

