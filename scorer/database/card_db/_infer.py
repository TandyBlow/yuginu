"""_infer — 由 card_db.py 拆出"""


import re
from model.card import ConditionalSelfDestruct, FrequencyRestriction, AtomEffect, ScopeCondition

def _impl_extract_text_inferred(self, desc, name, archetypes) -> list:
    """从卡面文本提取卡级规则声明，直接返回 Card 级声明原子（declaration_atoms）。

    2026-08-10：原"返回 10 个散值 + 单独转换函数"的双步合并为单函数直接产出原子。
    原子 base_value=0、category=declaration，不进入 effect.atoms（故不进 ICP 通用聚合），
    各维度经 model/card/_declaration_access.py 显式消费。
    """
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

    # ── 组装声明原子（原 _impl_build_declaration_atoms 合并至此）──
    atoms = []
    for nm in sorted(named_refs):
        atoms.append(AtomEffect(type="NAME_REFERENCE",
                                scopes_groups=[[ScopeCondition(scope_type="EXACT_NAME", value=nm)]]))
    for nm in sorted(field_refs):
        atoms.append(AtomEffect(type="FIELD_REFERENCE",
                                scopes_groups=[[ScopeCondition(scope_type="EXACT_NAME", value=nm)]]))
    if ritual_spell_required:
        atoms.append(AtomEffect(type="RITUAL_SPELL_REQUIRED",
                                scopes_groups=[[ScopeCondition(scope_type="EXACT_NAME", value=ritual_spell_required)]]))
    if treated_as_name:
        atoms.append(AtomEffect(type="TREATED_AS_NAME",
                                scopes_groups=[[ScopeCondition(scope_type="EXACT_NAME", value=treated_as_name)]]))
    if cannot_be_ss:
        atoms.append(AtomEffect(type="CANNOT_SPECIAL_SUMMON"))
    if cannot_be_ns:
        atoms.append(AtomEffect(type="CANNOT_NORMAL_SUMMON"))
    for nm, limit in sorted(field_slot_limits.items()):
        atoms.append(AtomEffect(type="FIELD_SLOT_LIMIT", quantity=float(limit),
                                scopes_groups=[[ScopeCondition(scope_type="EXACT_NAME", value=nm)]]))
    if cond_self_destruct is not None:
        atoms.append(AtomEffect(type="CONDITIONAL_SELF_DESTRUCT", declaration_payload=cond_self_destruct))
    if summon_freq is not None and summon_freq != FrequencyRestriction.SUMMON_FREQ_NONE:
        atoms.append(AtomEffect(type="SUMMON_FREQUENCY_RESTRICTION", declaration_payload=summon_freq))
    for nm, cap in sorted(equipment_cap.items()):
        atoms.append(AtomEffect(type="EQUIPMENT_CAP", quantity=float(cap),
                                scopes_groups=[[ScopeCondition(scope_type="EXACT_NAME", value=nm)]]))

    return atoms
