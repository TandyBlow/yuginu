"""_declaration — 卡级声明原子提取（自 card_db/_infer.py 迁移，原子处理移出 card_db）。"""

import re
from model.card import ConditionalSelfDestruct, FrequencyRestriction, AtomEffect, ScopeCondition


def extract_declaration_atoms(desc: str, name: str, archetypes) -> list:
    """从卡面文本提取卡级规则声明，返回 Card 级声明原子（declaration_atoms）。

    原子 base_value=0、category=declaration，不进入 effect.atoms（故不进 ICP 通用聚合），
    各维度经 model/card/_declaration_access.py 显式消费。
    setnames 不处理：字段引用分类仅用 card.carchetypes（卡自身字段名），
    不用全库字段名表（setnames）。FIELD_REFERENCE 目前无消费者，影响仅限
    跨字段引用被归入 NAME_REFERENCE 的边界。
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
        # setnames 不处理：仅用卡自身字段名（archetypes）判断是否字段引用
        is_archetype = any(ref_name in an for an in archetypes)
        if is_archetype:
            field_refs.add(ref_name)
        else:
            named_refs.add(ref_name)

    # cannot_be_special_summoned / cannot_be_normal_summoned
    cannot_be_ss = "不能特殊召唤" in desc
    cannot_be_ns = "不能通常召唤" in desc

    # 2026-08-11 Type1/Type2 拆分：禁止替代出场路径声明——只能按指定方式/指定卡出场
    # （对应 SUMMON_RULE Type 1 纯限制："用X召唤才能从额外卡组特殊召唤" / "不用X召唤
    # 不能特殊召唤" / "只能通过xx的特殊召唤" / "必须用[方式]才能特殊召唤" / "用卡的效果
    # 才能特殊召唤"）。payload 存出场方式/指定卡名，供 ISD"禁止替代出场路径"约束消费。
    ss_except_own_method = ""
    _m = re.search(r'用([^。，\n]{0,20})召唤才能从额外卡组特殊召唤', desc)
    if not _m:
        _m = re.search(r'不用([^。，\n]{0,20})召唤不能(?:特殊召唤|召唤)', desc)
    if not _m:
        _m = re.search(r'只能通过「([^」]+)」[^。，\n]{0,10}(?:的)?特殊召唤', desc)
        if _m:
            ss_except_own_method = "NAMED_CARD:" + _m.group(1)
    if not _m:
        _m = re.search(r'(?:必须)?用([^。，\n]{0,20})才能特殊召唤', desc)
    if not _m:
        if '用卡的效果才能特殊召唤' in desc:
            _m = True
            ss_except_own_method = "ANY_EFFECT"
    if _m and not ss_except_own_method:
        ss_except_own_method = _m.group(1)

    # P50-ARCH-1: field_slot_limits——字段级场上数量锁
    # "「XX」怪兽在场上只能有N只表侧表示存在"
    field_slot_limits: dict[str, int] = {}
    for fl_match in re.finditer(r'「([^」]+)」(?:怪兽)?在(?:自己)?场上只能有(\d+)[张只]表侧表示存在', desc):
        field_slot_limits[fl_match.group(1)] = int(fl_match.group(2))

    # P50-ARCH-1: conditional_self_destruct——状态条件自毁
    # "没有场地魔法表侧表示存在的场合这张卡破坏"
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

    # ── 组装声明原子 ──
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
    if ss_except_own_method:
        atoms.append(AtomEffect(type="CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD",
                                scopes_groups=[[ScopeCondition(scope_type="SUMMON_METHOD", value=ss_except_own_method)]]))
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

    # 分类标签盖章：声明原子统一 category="declaration"
    for a in atoms:
        a.category = "declaration"

    return atoms
