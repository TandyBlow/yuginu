"""_infer — 由 card_db.py 拆出"""


import re
from model.card import ConditionalSelfDestruct, FrequencyRestriction, MonsterType

def _impl_extract_text_inferred(self, desc, name, archetypes, monster_type, is_spirit):
    # 仪式魔法卡名
    ritual_spell_required = ""
    rm = re.search(r'「([^」]+)」降临', desc)
    if rm:
        ritual_spell_required = rm.group(1)
    
    # 卡名替代
    treated_as_name = ""
    tm = re.search(r'(?:这张卡的)?卡名(?:只要在[^存]*存在)?当作「([^」]+)」使用', desc)
    if tm:
        treated_as_name = tm.group(1)
    
    # P44-GAP-4: named_references from cost_text too
    # extract cost_text by finding effects with cost patterns
    cost_text = ''
    for line in desc.split(chr(10)):
        if re.search(r'(?:解放|丢弃|送去墓地|除外|回到手卡).{0,10}才能发动', line):
            cost_text += line
    
    # named_references（出现在「」中的卡名引用，扫描完整文本含cost_text）
    named_refs = set()
    field_refs = set()
    full_text = desc + cost_text
    for ref_match in re.finditer(r'「([^」]+)」', full_text):
        ref_name = ref_match.group(1)
        if ref_name == name or ref_name == ritual_spell_required:
            continue
        # 检查是否是字段名
        is_archetype = any(ref_name in an for an in archetypes) or \
                       any(ref_name in sn for sn in self.string_table.setnames.values())
        if is_archetype:
            field_refs.add(ref_name)
        else:
            named_refs.add(ref_name)
    
    # cannot_be_special_summoned / cannot_be_normal_summoned
    cannot_be_ss = "不能特殊召唤" in desc
    cannot_be_ns = "不能通常召唤" in desc
    
    # 效果文本推断Spirit（P41-2）
    # 使用正则模式匹配Spirit特征：结束阶段自动回手
    inferred_spirit = False
    if not is_spirit and monster_type in (MonsterType.EFFECT, MonsterType.NORMAL):
        spirit_patterns = [
            # 模式1：结束阶段回手 + 自身（经典Spirit模式）
            r'(?:这张卡|此卡).{0,20}(?:召唤|反转|特殊召唤)的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
            # 模式2：特殊召唤的回合结束阶段回手（仪式Spirit）
            r'(?:这张卡|此卡)特殊召唤的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
            # 模式3：召唤·反转的回合结束阶段回手（下级灵魂）
            r'(?:这张卡|此卡)召唤·反转的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
            # 模式4：不能特殊召唤 + 结束阶段回手（早期Spirit）
            r'这张卡不能特殊召唤.*?(?:这张卡|此卡).{0,10}(?:召唤|反转)的回合的结束阶段发动.*回到持有者手卡',
            # 模式5："自己结束阶段发动"简短句式——早期Spirit效果文本中省去召唤条件提及
            r'自己结束阶段发动[。．.].*(?:这张卡|此卡)回到持有者手卡',
        ]
        inferred_spirit = any(re.search(pat, desc) for pat in spirit_patterns)

    # P50-ARCH-1: field_slot_limits——字段级场上数量锁
    # "「XX」怪兽在场上只能有N只表侧表示存在"
    field_slot_limits: dict[str, int] = {}
    for fl_match in re.finditer(r'「([^」]+)」(?:怪兽)?在(?:自己)?场上只能有(\d+)[张只]表侧表示存在', desc):
        field_slot_limits[fl_match.group(1)] = int(fl_match.group(2))

    # P50-ARCH-1: conditional_self_destruct——状态条件自毁
    # "没有场地魔法卡表侧表示存在的场合这张卡破坏"
    cond_self_destruct = None
    csd_match = re.search(r'没有(.{0,30})(?:的场合|时).{0,5}这张卡破坏', desc)
    if csd_match and '才能发动' not in desc:
        cond_desc = csd_match.group(1).strip()
        required_state = "FIELD_SPELL_ABSENT"
        if '场地魔法' in cond_desc:
            required_state = "FIELD_SPELL_ABSENT"
        elif re.search(r'怪兽|魔法|陷阱', cond_desc):
            required_state = "FIELD_SPECIFIC_CARD_ABSENT"
        is_rule = '不进入连锁' not in desc
        cond_self_destruct = ConditionalSelfDestruct(
            condition_desc=cond_desc,
            required_state_type=required_state,
            is_rule_destroy=is_rule,
            is_self_triggered=True,
            can_be_prevented_by_player=('场地魔法' in cond_desc),
        )

    # P49-FIX-4: summon_frequency_restriction——召唤频率限制
    # "自己对「XX」1回合只能有1次特殊召唤" / "「XX」1回合只能有1次特殊召唤"
    summon_freq = FrequencyRestriction.SUMMON_FREQ_NONE
    if re.search(r'(?:自己对)?「[^」]+」1回合只能有1次特殊召唤', desc):
        summon_freq = FrequencyRestriction.SUMMON_FREQ_HARD_OPT_PER_TURN
    elif re.search(r'「[^」]+」在决斗中只能有1次特殊召唤', desc):
        summon_freq = FrequencyRestriction.SUMMON_FREQ_HARD_OPT_DUEL

    # P29: equipment_cap——装备上限限制
    # "「XX」在场上只能有1张表侧表示存在"或"只能装备1张「XX」"
    equipment_cap: dict[str, int] = {}
    for ec_match in re.finditer(r'只能装备(\d+)张?「([^」]+)」', desc):
        equipment_cap[ec_match.group(2)] = int(ec_match.group(1))
    for ec_match in re.finditer(r'「([^」]+)」在(?:自己|场上).{0,10}只能有(\d+)张', desc):
        equipment_cap[ec_match.group(1)] = int(ec_match.group(2))

    return ritual_spell_required, treated_as_name, named_refs, field_refs, cannot_be_ss, cannot_be_ns, inferred_spirit, field_slot_limits, cond_self_destruct, summon_freq, equipment_cap
