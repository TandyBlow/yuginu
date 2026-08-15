"""_declaration — 卡级声明原子提取（自 card_db/_infer.py 迁移，原子处理移出 card_db）。"""

import re
from model.card import (
    ConditionalSelfDestruct, FrequencyRestriction, AtomEffect, ScopeCondition,
    TriggerCondition, UseRestriction,
)
from database.card_db import TYPE_SPELL, TYPE_RITUAL
from parser.trigger_detector import detect_trigger
from parser.trigger_detector.compound_trigger import restriction_duration

# 2026-08-13：宽模式 USE_RESTRICTION 补充判定——覆盖"不能作为融合·同调·超量·连接召唤的
# 素材"枚举列表（detect_trigger 的 .{0,10} 窗口装不下 >10 字符的枚举前缀）。对齐旧
# _cardlevel_restriction.py 的主语约束（只认 这张卡/此卡/本卡 + 方法关键词 + 素材）。
_BROAD_UR_PATTERN = re.compile(
    r'(?:这张卡|此卡|本卡)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,40})?'
    r'不能(?:作为|当作)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,20}?)'
    r'(?:同调|融合|超量|链接|连接|XYZ|仪式)[^。①②③④⑤⑥⑦⑧⑨⑩\n]*素材')

# Step A-5g: 隐式区域条件（acc/_isd_small_b._detect_implicit_zone_condition 同款）
_IZ_ZONE_PATTERNS = [
    (r'灵摆区域', 'PENDULUM_ZONE'),
    (r'魔法与陷阱区域', 'SPELL_TRAP_ZONE'),
    (r'魔法陷阱区域', 'SPELL_TRAP_ZONE'),
    (r'主要怪兽区域', 'FIELD_MONSTER'),
    (r'怪兽区域', 'FIELD_MONSTER'),
    (r'双方场上', 'BOTH_FIELD_MONSTER'),
    (r'场上(?!的这张卡)', 'FIELD'),
]
_IZ_OP_PATTERNS = [r'破坏', r'除外', r'弹回', r'回到手卡', r'回到卡组', r'送去墓地']


def _ritual_banish_scope(ritual_text: str) -> str:
    """4b-21: 仪式魔法墓地除外替代的约束提取（isd/tribute_helpers 3 回退正则逐字复刻）。"""
    m = re.search(r'作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地)的?(.{1,20})除外', ritual_text)
    if m:
        return m.group(1)
    m = re.search(r'「([^」]+)」', ritual_text)
    if m:
        return m.group(1)
    m = re.search(r'把自己墓地的(.{1,20}怪兽)除外', ritual_text)
    if m:
        return m.group(1)
    return ''


def _implicit_zone_payload(cdesc: str):
    """复刻 _detect_implicit_zone_condition 的 cdesc 扫描（不含 ON_ACTIVATION_CONDITIONAL
    门控——声明提取先于效果分段，门控留消费端）。返回 {"zone","has_all"} 或 None。"""
    for _zre, _zname in _IZ_ZONE_PATTERNS:
        if not re.search(_zre, cdesc):
            continue
        for _op in _IZ_OP_PATTERNS:
            if re.search(_op, cdesc):
                if re.search(r'的场合才能发动|才能发动', cdesc):
                    return None
                return {"zone": _zname, "has_all": bool(re.search(r'全部', cdesc))}
    return None


def extract_declaration_atoms(card) -> list:
    """从卡面文本提取卡级规则声明，返回 Card 级声明原子（declaration_atoms）。

    原子 base_value=0、category=declaration，不进入 effect.atoms（故不进 ICP 通用聚合），
    各维度经 model/card/_declaration_access.py 显式消费。
    setnames 不处理：字段引用分类仅用 card.carchetypes（卡自身字段名），
    不用全库字段名表（setnames）。FIELD_REFERENCE 目前无消费者，影响仅限
    跨字段引用被归入 NAME_REFERENCE 的边界。
    只读 card（detect_trigger 需卡类型/卡名判定），不修改；调用方须传入 cdesc/cpend
    已填充的卡（segment_card 用 replace 构造处理后的副本）。
    """
    # 卡级声明覆盖整卡：主文本 + 灵摆文本都扫（灵摆文本里的声明也提取）。
    desc = (card.cdesc or "") + "\n" + (card.cpend or "")
    name = card.cname
    archetypes = card.carchetypes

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
    # 2026-08-13 扩展：覆盖 "不能召唤·反转召唤·特殊召唤"（奇迹反转士/天照大神）——三段连排
    # 的完全不能召唤声明，语义等同 CANNOT_NORMAL_SUMMON + CANNOT_SPECIAL_SUMMON。
    # 2026-08-14 修复：排除玩家侧自肃——"自己不是「XX」怪兽不能特殊召唤" / "这个效果的发动后
    # …不能特殊召唤" 是自肃（玩家被限制召唤非X怪兽），卡本身仍可特召，应作
    # PASSIVE_CONDITIONAL_SELF_RESTRICTION 效果/self_lock 计分，不得提升为卡级
    # CANNOT_SPECIAL_SUMMON 声明（框架 parser.md:278 cannot_be_special_summoned="这张卡不能特殊召唤"）。
    _self_lock_ss = re.search(r'(?:自己不是|这个效果的发动后)[^。，\n]{0,40}不能(?:灵摆|特殊)召唤', desc)
    cannot_be_ss = (
        ("不能特殊召唤" in desc or "不能反转召唤·特殊召唤" in desc
         or "不能召唤·反转召唤·特殊召唤" in desc)
        and not _self_lock_ss
    )
    cannot_be_ns = ("不能通常召唤" in desc or "不能召唤·反转召唤·特殊召唤" in desc)

    # 2026-08-11 Type1/Type2 拆分：禁止替代出场路径声明——只能按指定方式/指定卡出场
    # （对应 SUMMON_RULE Type 1 纯限制："用X召唤才能从额外卡组特殊召唤" / "不用X召唤
    # 不能特殊召唤" / "只能通过xx的特殊召唤" / "必须用[方式]才能特殊召唤" / "用卡的效果
    # 才能特殊召唤"）。payload 存出场方式/指定卡名，供 ISD"禁止替代出场路径"约束消费。
    # 2026-08-13 扩展对齐 rules_cardtype._rule_summon_rule 全部 Type 1 变体（纯限制无动作）。
    ss_except_own_method = ""
    # "用X召唤才能从额外卡组特殊召唤"（融合/同调/超量/链接的固有方法）
    _m = re.search(r'用([^。，\n]{0,20})召唤才能从额外卡组特殊召唤', desc)
    if _m:
        ss_except_own_method = _m.group(1)
    # "不用X召唤不能特殊召唤"（不能用替代方式出场）
    if not ss_except_own_method:
        _m = re.search(r'不用([^。，\n]{0,20})召唤不能(?:特殊召唤|召唤)', desc)
        if _m:
            ss_except_own_method = _m.group(1)
    # "只能通过「X」的特殊召唤" / "只能通过X来召唤/才能特殊召唤"（指定卡/方式）
    if not ss_except_own_method:
        _m = re.search(r'只能通过「([^」]+)」[^。，\n]{0,10}(?:的)?特殊召唤', desc)
        if _m:
            ss_except_own_method = "NAMED_CARD:" + _m.group(1)
        else:
            _m = re.search(r'只能通过([^。，\n]{0,20})(?:来召唤|才能特殊召唤|来特殊召唤)', desc)
            if _m:
                ss_except_own_method = _m.group(1)
    # "必须用X才能特殊召唤" / "用X才能特殊召唤"
    if not ss_except_own_method:
        _m = re.search(r'(?:必须)?用([^。，\n]{0,20})才能特殊召唤', desc)
        if _m:
            ss_except_own_method = _m.group(1)
    # "这张卡用X才能特殊召唤"（含 40 字符扩展：用以上记的卡为融合素材的融合召唤…）
    # 2026-08-13 排除动作动词：动作句（除外/解放/送去墓地等）归 INHERENT_SUMMON（Type 2），
    # 不是 Type 1 纯限制（防 ABC-神龙歼灭者等被 EXTRA_DECK 兜底误判）。
    if not ss_except_own_method:
        _m = re.search(r'这张卡用((?![^。，\n]*(?:除外|解放|送去墓地|丢弃|祭品|支付))[^。，\n]{0,40})才能(?:从[^。，\n]{0,40})?特殊召唤', desc)
        if _m:
            ss_except_own_method = _m.group(1)
    # "用卡的效果才能特殊召唤"
    if not ss_except_own_method:
        if '用卡的效果才能特殊召唤' in desc:
            ss_except_own_method = "ANY_EFFECT"
    # "不是从X不能特殊召唤"（只能从特定区域出场，如"不是从墓地中不能特殊召唤"）
    if not ss_except_own_method:
        _m = re.search(r'(?:这张卡|此卡)不是从([^，。\n]{0,20})不能(?:特殊召唤|召唤)', desc)
        if _m:
            ss_except_own_method = "NOT_FROM:" + _m.group(1)
    # "不能从X特殊召唤"（源限制：不能从特定区域出场，如时械神"不能从卡组特殊召唤"）——
    # 语义 ≠ "不能特殊召唤"，但仍被 parser 归 SUMMON_RULE，保留 has_declaration 信号。
    if not ss_except_own_method:
        _m = re.search(r'(?:这张卡|此卡)不能从([^，。\n]{0,10})(?:特殊召唤|召唤)', desc)
        if _m:
            ss_except_own_method = "NOT_FROM:" + _m.group(1)
    # "使用「卡名」特殊召唤"（指定卡召唤手续，如 骷髅骑手）
    if not ss_except_own_method:
        _m = re.search(r'使用「([^」]+)」[^。\n]{0,30}?特殊召唤', desc)
        if _m:
            ss_except_own_method = "NAMED_CARD:" + _m.group(1)
    # "召唤不在X不能进行"（召唤时机限制，如"连接召唤不在主要阶段2不能进行"）
    if not ss_except_own_method:
        _m = re.search(r'召唤不在([^，。\n]{0,40})不能进行', desc)
        if _m:
            ss_except_own_method = "TIMING:" + _m.group(1)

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
    # Step A-5: 超量叠放/升阶替代出场路径（scoring/isd_extensions/xyz_change.py:12 同款）
    _xyz_text = (card.cdesc or "") + (card.cpend or "")
    if (re.search(r'(?:叠放|重叠).{0,10}(?:超量召唤|XYZ召唤)', _xyz_text)
            or re.search(r'以.{0,10}作为超量素材(?:来|进行)超量召唤', _xyz_text)
            or re.search(r'也能把.{0,30}叠放来超量召唤', _xyz_text)
            or re.search(r'升阶魔法|RUM|Rank-Up|Rank[ -]?Up', _xyz_text, re.IGNORECASE)):
        atoms.append(AtomEffect(type="XYZ_CHANGE_PATH"))
    # Step A-5: 追加通召供给（scoring/coherence/checks.py:150 同款；text=cdesc+cname）
    _extra_ns_text = (card.cdesc or "") + (card.cname or "")
    if ('通常召唤' in _extra_ns_text
            and ('外加上' in _extra_ns_text or '之外' in _extra_ns_text or '追加' in _extra_ns_text)):
        atoms.append(AtomEffect(type="ADDITIONAL_NORMAL_SUMMON_GRANT"))
    # Step 4b: 攻守光环数值（icp/_meta_value.py:98 同款；META_ATK_DEF_AURA 只读 cdesc 攻击力±N）
    _aura_m = re.search(r'攻击力.{0,5}(?:上升|下降)(\d+)', card.cdesc or '')
    if _aura_m:
        atoms.append(AtomEffect(type="META_ATK_AURA_VALUE", declaration_payload=int(_aura_m.group(1))))

    # 2026-08-13: USE_RESTRICTION 声明原子（从 row1 EffectMeta 迁移）——逐句判定，
    # 复用 detect_trigger 的 rules_cardtype._rule_use_restriction 判定，保证与原
    # row1 USE_RESTRICTION 效果一一对应。payload=UseRestriction(全文+duration)。
    for _ur in _extract_use_restrictions(card):
        atoms.append(AtomEffect(type="USE_RESTRICTION", declaration_payload=_ur))

    # Step A-5g: 隐式区域条件（acc/_isd_small_b.py:109 同款，framework acc.md §4.1.3）
    _iz = _implicit_zone_payload(card.cdesc or '')
    if _iz is not None:
        atoms.append(AtomEffect(type="IMPLICIT_ZONE_OPERATION", declaration_payload=_iz))

    # 4b-17: 融合魔法卡（coherence/checks.py:40 同款；TYPE_SPELL + 融合 in cname/cdesc[:50]。
    # 直切 card.cdesc[:50]——desc=cdesc+'\n'+cpend 的 '\n' 会移动 [:50] 边界，8 卡漂移）
    if card.ctype & TYPE_SPELL and ('融合' in (card.cname or '') or '融合' in (card.cdesc or '')[:50]):
        atoms.append(AtomEffect(type="FUSION_SPELL", declaration_payload=True))

    # 4b-22: 融合提及（acc/_isd_ed has_fusion_spell 同款：全文 cdesc 或 cname，不限卡型、无 [:50] 窗口）
    if '融合' in (card.cdesc or '') or '融合' in (card.cname or ''):
        atoms.append(AtomEffect(type="FUSION_SPELL_PRESENCE", declaration_payload=True))

    # 4b-22: 仪式检索支持（acc/_isd_nm ritual_search_bonus 同款；全文 cdesc 宽松正则，忠实复刻）
    if re.search(r'(?:仪式魔法|仪式怪兽).{0,10}(?:检索|加入手卡)', card.cdesc or ''):
        atoms.append(AtomEffect(type="RITUAL_SEARCH_SUPPORT", declaration_payload=True))

    # 4b-23: isd 批2 卡级声明原子（全部直切 card.cdesc——消费端读 other.cdesc，灵摆段(cpend)不算）
    if re.search(r'丢弃|手札', card.cdesc or ''):
        atoms.append(AtomEffect(type="HAND_DISCARD_EFFECT", declaration_payload=True))
    _evs = []
    if '通常召唤' in (card.cdesc or ''):
        _evs.append('ON_NORMAL_SUMMON')
    if '灵摆召唤' in (card.cdesc or ''):
        _evs.append('ON_PENDULUM_SUMMON')
    if _evs:
        atoms.append(AtomEffect(type="EVENT_KEYWORD_PRODUCER", declaration_payload={'events': _evs}))
    if re.search(r'调整.{0,10}(?:特殊召唤|从卡组|从手卡)', card.cdesc or ''):
        atoms.append(AtomEffect(type="TUNER_RECRUITER", declaration_payload=True))

    # 4b-21: 仪式魔法墓地除外替代（isd/tribute.py channel B 同款；仅仪式魔法卡，正则(1) 命中才取 scope）
    if card.ctype & TYPE_SPELL and card.ctype & TYPE_RITUAL:
        _rt = card.cdesc or ''
        if re.search(r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外', _rt):
            atoms.append(AtomEffect(type="RITUAL_BANISH_ALTERNATIVE",
                                    declaration_payload={'has_banish_alternative': True,
                                                         'banish_scope': _ritual_banish_scope(_rt)}))

    # 分类标签盖章：声明原子统一 category="declaration"
    for a in atoms:
        a.category = "declaration"

    return atoms


def _extract_use_restrictions(card) -> list:
    """扫描 desc 各句，提取 USE_RESTRICTION 使用方式限制声明。

    与 parser 逐段判定共用同一套规则（trigger_detector/rules_cardtype.py 的
    _rule_use_restriction，经 detect_trigger 按优先级调用），逐句判定保证声明
    原子与原 row1 USE_RESTRICTION 效果一一对应。duration 经 restriction_duration
    从原文提取（P28 时效维度）。

    2026-08-13 修复：payload.text 剥离前导条件从句（"把这张卡作为X素材的场合，"），
    与 parser parse_effect_parts 对 effect_text 的剥离对齐——否则条件从句里的
    "同调素材"等关键词会被二次计数（如 彼岸的恶鬼：同调素材+同调召唤=2 而非 1）。
    """
    results = []
    for sent in re.split(r'[。\n]+', card.cdesc or ''):
        sent = sent.strip()
        if not sent:
            continue
        # detect_trigger 标准判定 + 宽模式补充（覆盖"不能作为融合·同调·超量·连接召唤的
        # 素材"枚举列表，detect_trigger 的 .{0,10} 窗口装不下 >10 字符的枚举前缀）。
        _is_ur = detect_trigger(sent + '。', card) == TriggerCondition.USE_RESTRICTION
        if not _is_ur and _BROAD_UR_PATTERN.search(sent):
            _is_ur = True
        if _is_ur:
            # 剥离前导条件从句（"把这张卡作为[同调]素材的场合，" / "X时，"）与
            # 修饰语（"持有超量素材的这张卡" → "这张卡"），保留限制主体。与 parser
            # parse_effect_parts 对 effect_text 的剥离对齐，避免条件从句中的素材关键词
            # 二次计数（如 彼岸的恶鬼：同调素材+同调召唤=2 而非 1；超量铠甲·要塞式：
            # 持有超量素材的+超量召唤=2 而非 1）。
            _clean = sent
            _clean = re.sub(r'^[^。\n]*?(?:的场合|时)[，,]\s*', '', _clean)
            _clean = re.sub(r'^[^。\n]*?的这张卡', '这张卡', _clean)
            results.append(UseRestriction(text=_clean + '。', duration=restriction_duration(sent)))
    return results
