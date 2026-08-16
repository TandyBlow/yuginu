"""_lock — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope


def _lock_clause_is_self(text: str, m) -> bool:
    """判断 LOCK 匹配所在分句是否"自己"主语的自肃（§4.3.0.3）。

    框架 acc.md §4.3.0.3 detect_lock_subject：对方/双方主语→正面 LOCK 原子；
    自己主语→自肃（走 self_lock 负扣分）。本函数只对"明确自己主语"返回 True——
    无主语/有对方/有双方的保守保留现状（避免误伤 zone lock 等主语无关封锁）。
    分句边界取 match 前最近 。/；，避免跨分句误判。
    """
    seg = text[max(0, m.start() - 40):m.start()]
    cut = max(seg.rfind('。'), seg.rfind('；'), seg.rfind(';'))
    if cut >= 0:
        seg = seg[cut:]
    clause = seg + m.group(0)
    if '对方' in clause or '双方' in clause:
        return False
    return '自己' in clause

def _extract_lock(atoms: list[AtomEffect], text: str, card: Card):
    """提取封锁型原子效果"""
    locks = [
        # 复杂LOCK_SEARCH_DECK模式（P53 spec补充）
        (r'(?:不能|无法)(?:用|以)(?:抽卡|抽牌)以外.{0,10}(?:从卡组|从自己卡组).{0,10}(?:加入手卡|加手)', "LOCK_SEARCH_DECK", 3.5),
        (r'双方不能用.{0,10}(?:从卡组|卡组).{0,10}(?:加入手卡|加手|检索)', "LOCK_SEARCH_DECK", 3.5),
        (r'不能从卡组把卡加入手卡', "LOCK_SEARCH_DECK", 3.5),
        (r'不能从卡组特殊召唤', "LOCK_SS_FROM_DECK", 3.0),
        (r'不能从额外卡组特殊召唤', "LOCK_SS_FROM_EXTRA", 2.5),
        (r'不能从墓地特殊召唤', "LOCK_SS_FROM_GY", 2.5),
        (r'不能从卡组把卡送去墓地', "LOCK_DECK_TO_GY", 3.0),
        (r'不能把.{0,5}魔法卡发动', "LOCK_ACTIVATE_SPELL", 2.0),
        (r'不能作.{0,20}发动', "LOCK_ACTIVATE_SPELL", 2.0),  # PXX-FIX: 作-variant (e.g. "不能作场地魔法卡的发动")
        # 全池审计#7: 无把主语前置变体——"魔法卡不能发动"/"陷阱卡不能发动"/"魔法·陷阱卡不能发动"
        # （灯泡萤火虫"对方直到伤害步骤结束时魔法·陷阱卡不能发动"等；全池 3+44+36 张）
        (r'魔法卡不能发动(?!的场合|时)', "LOCK_ACTIVATE_SPELL", 2.0),
        (r'(?<!魔法[·・])陷阱卡不能发动(?!的场合|时)', "LOCK_ACTIVATE_TRAP", 1.5),
        (r'魔法[·・]陷阱卡不能发动(?!的场合|时)', "LOCK_ACTIVATE_SPELL_TRAP", 2.5),
        (r'不能把.{0,5}陷阱卡发动', "LOCK_ACTIVATE_TRAP", 1.5),
        (r'不能把魔法.{0,3}陷阱卡发动', "LOCK_ACTIVATE_SPELL_TRAP", 2.5),
        # Lock activation count: "只能有N张/次魔法·陷阱卡发动" — soft lock, not complete block
        (r'只能有.{0,10}\d+[张次].{0,20}魔法.{0,3}陷阱卡发动', "LOCK_ACTIVATE_SPELL_TRAP_LIMITED", 1.8),
        # General effect activation lock: "不能把效果发动" (covers monster/spell/trap effects)
        (r'不能把.{0,60}效果发动', "LOCK_ACTIVATE_EFFECT", 3.5),
        (r'不能把怪兽特殊召唤', "LOCK_NO_SS_AT_ALL", 4.0),
        # P86-FIX: "不能...把怪兽召唤·特殊召唤"（召唤+特召双重自肃，非紧邻语序）
        # 如「真红眼融合」: "自己不能用这张卡的效果以外把怪兽召唤·特殊召唤"
        (r'不能.{1,60}把怪兽召唤[·.．]特殊召唤', "LOCK_NO_NS_SS_THIS_TURN", 4.0),
        (r'不能.{0,80}(?:连接召唤|链接召唤)', "LOCK_SS_LINK", 2.5),
        (r'不能.{0,15}反转召唤', "LOCK_NO_FLIP_SUMMON", 1.8),
        (r'不能发动「[^」]*?丢弃手卡[^」]*?」', "LOCK_ACTIVATE_DISCARD", 2.0),
        # Zone lock: monster zone pointed to by this card cannot be used
        (r'所连接区的.{0,30}不能使用', "LOCK_OPPONENT_ZONE", 1.5),
        # Zone lock: designated monster zones cannot be used (e.g. 地盘沉下 90502999)
        # "指定的区域不能使用" — the zones specified at activation become unusable
        (r'指定的[^。，\n]{0,30}不能使用', "LOCK_OPPONENT_ZONE", 1.5),
        # Draw lock: opponent cannot draw cards (e.g. 惩罚游戏！bullet1)
        (r'不能把[^。，\n]{0,30}破坏', "LOCK_DESTROY_CARD", 2.0),  # PXX-FIX: destruction lock (e.g. "不能把场地魔法卡破坏")
        # GY banishment lock: "不能把...除外" (opponent cannot banish cards from GY)
        # e.g. 青眼究极灵龙①: "对方不能把自己墓地的卡除外"
        (r'不能把[^。，\n]{0,30}除外', "LOCK_GY_BANISH", 2.0),
        (r'不能抽卡', "LOCK_DRAW", 2.5),
        # Tribute Summon lock: cannot Tribute Summon non-X monsters
        (r'不能上级召唤', "LOCK_TRIBUTE_SUMMON", 2.0),
        # Tribute cost lock: cannot tribute cards to activate card effects
        # e.g. "双方不能为让卡的效果发动而把卡解放" (card 96113307 圣灵兽骑 风族)
        # Requires purpose marker "为" + "效果" + "发动" to distinguish from
        # TRIBUTE_IMMUNE patterns ("不能被解放", "不能解放"+ "这张卡").
        (r'不能[^。，\n]*?(?:为)[^。，\n]*?(?:效果)[^。，\n]*?(?:发动)[^。，\n]*?解放', "LOCK_TRIBUTE_COST", 2.5),
        # Battle position change lock: cannot change battle position
        # e.g. 沙漠的裁决 (4869446): "表侧表示的怪兽不能变更其表示形式。"
        (r'不能.{0,20}(?:变更|改变).{0,10}(?:表示形式|表示)', "LOCK_BATTLE_POSITION", 1.8),
        # §4.3: LP免伤原子由下方_exclusive_lp_negate_patterns独占匹配（不在此处添加，避免重复）

        # Hand reveal / hand public: "双方玩家把手卡全部持续公开" / "对方必须把手卡持续公开"
        (r'(?:玩家|对方).{0,30}手卡[^。，\n]{0,20}公开', "LOCK_HAND_REVEAL", 1.5),
        # Pendulum summon restrictions (mirrors lock_extractor.py patterns)
        (r'不是(.{1,4})族怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_RACE", 2.0),
        (r'不是(.+?)怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE", 2.0),
        (r'不是(.+?)卡不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE", 2.0),
        (r'(?:^|[。，])\s*不能灵摆召唤(?!.*才能发动)', "LOCK_NO_PENDULUM_SS_AT_ALL", 3.0),
        # §4.3: 手卡限制解除——双方没有手卡数量限制
        (r'(?:没有|无).{0,10}(?:手卡|手札).{0,10}(?:数量|枚数|张数)(?:限制|制限)', "LOCK_REMOVE_HAND_LIMIT", 1.5),
        # §4.3: 场上卡片数量限制——"双方/各自不能超过N张"（如宇宙收缩 20644748）
        (r'(?:双方|各自).{0,30}(?:不能超过|不能多于|不能超出)(\d+)张', "LOCK_FIELD_SIZE", 2.0),
        # §G1 缺失子类型（P2-LOCK7）：
        # LOCK_SUMMON_TYPE：不能进行特定类型召唤（融合/同调/超量/链接）
        (r'不能[^。，\n]{0,8}(?:进行)?(?:融合|同调|超量|链接|连接|灵摆)召唤', "LOCK_SUMMON_TYPE", 2.0),
        # LOCK_SS_FROM_BANISH：不能从除外区特殊召唤
        (r'不能从(?:除外区|除外).{0,10}特殊召唤', "LOCK_SS_FROM_BANISH", 1.5),
        # LOCK_SPECIFIC_ZONE：不能使用特定区域（灵摆区等）
        (r'(?:不能|无法)使用.{0,6}(?:灵摆|魔法|陷阱|怪兽)[卡区]?', "LOCK_SPECIFIC_ZONE", 2.0),
        # LOCK_GRAVEYARD_ACTIVATION：不能发动墓地卡的效果
        (r'(?:不能|无法)(?:发动|使用).{0,10}(?:墓地).{0,8}(?:效果|卡)', "LOCK_GRAVEYARD_ACTIVATION", 2.0),
        # LOCK_BANISH_ACTIVATION：不能发动除外区卡的效果
        (r'(?:不能|无法)(?:发动|使用).{0,10}(?:除外区|除外).{0,8}(?:效果|卡)', "LOCK_BANISH_ACTIVATION", 1.5),
    ]
    scopes = extract_scope(text, card)
    # 范围判定——symmetry_multiplier
    # 双方(不能|无法) → BOTH_PLAYERS → ×0.80；对方(不能|无法) → OPPONENT_ONLY → ×1.0（默认）
    if re.search(r'双方.{0,30}(?:不能|无法)', text):
        symmetry_mult = 0.80
    else:
        symmetry_mult = 1.0

    # §G1 P34 DECLARATION_CHOICE：宣言选择（"宣言卡的种类（怪兽·魔法·陷阱）"等）
    # lock_score = max(各选项 base) × flexibility_bonus(1.0 + 0.05×(n-1))，禁止求和
    # 若宣言封锁成立，跳过下方通用 LOCK 匹配，避免"宣言的种类的卡不能发动"
    # 被 LOCK_ACTIVATE_EFFECT（不能把...效果发动）等模式重复计值。
    decl_atom = _declaration_choice_atom(text, symmetry_mult)
    if decl_atom is not None:
        atoms.append(decl_atom)
        return

    _lock_start = len(atoms)
    # 2026-08-16 阶段C C4: "这个回合"限时的 LOCK 带 THIS_TURN duration
    # （小丑与锁鸟"这个回合，双方不能从卡组把卡加入手卡"——全局效果仅本回合）
    _dur = "THIS_TURN" if re.search(r'这个回合', text) else ""
    for pat, lt, bv in locks:
        m = re.search(pat, text)
        if m:
            if _lock_clause_is_self(text, m):
                # §4.3.0.3：自己主语 = 自肃，由 self_lock 路径计负分，不发正面原子
                continue
            base_val = bv * symmetry_mult
            atoms.append(AtomEffect(type=lt, base_value=base_val, scopes_groups=scopes, duration=_dur))
    # 去重：同一 (type, base_value, scopes) 只保留一个（如雷王 LOCK_SEARCH_DECK 双 pattern 命中）
    _seen = set()
    _dedup = []
    for _a in atoms[_lock_start:]:
        _key = (_a.type, round(_a.base_value, 3), str(_a.scopes_groups))
        if _key not in _seen:
            _seen.add(_key)
            _dedup.append(_a)
    atoms[_lock_start:] = _dedup
    # ── LP免伤原子（独占匹配，优先ALL再通用，避免重复）
    _lp_damage_negate_matched = False
    if re.search(r'自己受到的全部伤害变成0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=3.0 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'自己受到的全部战斗伤害变成0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=2.25 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'这个回合[，,]自己受到的全部伤害变成0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=3.0 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'all damage.*becomes 0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=2.25 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'对方[^。，\n]{0,30}伤害全部[为是]0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=3.0 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    # P??-FIX: 效果伤害变成0 → LP_DAMAGE_NEGATE（效果伤害免伤，区别于战斗伤害）
    # 例：恐啡肽狂龙残虐 ②：对方的效果发生的对自己的效果伤害变成0
    elif re.search(r'效果伤害变成0|效果伤害变为0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    # 通用单次战斗伤害免伤（仅在ALL未匹配时）
    if not _lp_damage_negate_matched:
        if re.search(r'对方怪兽的战斗发生的对自己的战斗伤害变成0', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'(?:那次)?战斗(?:发生的)?(?:对自己的)?(?:战斗)?伤害变[成为](?:0|零)(?!.*回合)', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'那次伤害(?:变[成为])?(?:0|零)(?!.*回合)', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'进行战斗.{0,30}战斗伤害[为是][0零]', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'造成的战斗伤害[为是][0零]', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'伤害[为是](?:0|零)(?!以外)(?!.*回合)', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'battle damage.*becomes 0', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'戦闘ダメージが０になる', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
    # ── 骑誓效果：效果特殊召唤的怪兽不能攻击 / 不能直接攻击 ──
    # §2.0 RIDER_DIRECT_001 / RIDER_ATTACK_001 模板
    rider_cannot_attack_pat = r'(?:这个|此)效果特殊召唤的怪兽不能攻击'
    if re.search(r'不能(?:直接攻击|(?:向|对).{0,5}(?:直接|玩家)攻击)', text):
        atoms.append(AtomEffect(type="RIDER_CANNOT_DIRECT_ATTACK", base_value=-0.8))
    elif re.search(rider_cannot_attack_pat, text):
        atoms.append(AtomEffect(type="RIDER_CANNOT_ATTACK", base_value=-1.2))
    elif re.search(r'(?:\d+(?:星|等级|阶级|レベル|ランク)|(?:等级|阶级|LEVEL|RANK|レベル|ランク)\d+)以上.{0,30}不能.{0,30}(?:攻击(?:宣言)?)', text):
        # 条件型攻击封锁：星/等级/阶级N以上的怪兽不能攻击/进行攻击宣言
        # 例：「超重力网」(85742772): "场上的4星以上的怪兽不能攻击"
        # 「速攻稻草人」: "对方怪兽的4星以上的怪兽不能攻击" 等
        # 与下方ATK/DEF条件型同理，但基于等级/阶级
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'(?:攻击力|守备力|ATK|DEF)\d+以上的.{0,15}不能.{0,30}(?:攻击(?:宣言)?)', text):
        # 条件型攻击封锁：攻击力/守备力N以上的怪兽不能攻击/进行攻击宣言
        # 例：「筮龟」(80233946): "攻击力1900以上的怪兽不能进行攻击宣言"
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'(?:全场|场上.{0,20}怪兽).{0,60}不能.{0,40}攻击', text) and '直接攻击' not in text:
        # 全场/场上怪兽攻击封锁——影响场上所有怪兽（含对方），非自肃
        # 例：「怨灵的湿地带」(95220856): "全场怪兽召唤·反转召唤·特殊召唤的那个回合不能攻击"
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'不能.{0,40}攻击', text) and '直接攻击' not in text and '对方' not in text and '双方' not in text:
        # PXX-FIX: 自身攻击限制——"这张卡在召唤的回合不能攻击"等自肃/弱点
        atoms.append(AtomEffect(type="SELF_ATTACK_LOCK", base_value=-0.5))
    elif re.search(r'不能.{0,40}攻击', text) and '直接攻击' not in text and ('对方' in text or '双方' in text):
        # 对方/双方攻击封锁（区别于骑誓自肃）
        # 使用正则而非子串'不能攻击'——实际文本中'不能'和'攻击'可能被'向其他怪兽'等分隔
        # 例：'对方不能向其他怪兽攻击'（卡20934852 海晶少女 水波葵叶船蛸）
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'只能.{0,40}\d+只.{0,40}攻击', text) and ('对方' in text or '双方' in text):
        # 数量型攻击限制——"只能用N只怪兽攻击"等限制攻击怪兽数量的效果
        # 与完全禁止攻击的ATTACK_LOCK_TARGET同类，但限于数量限制而非完全禁止
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))

    # Generic SS lock fallback: catch "不能特殊召唤" not matched by source-specific patterns
    # e.g. "自己不是和这张卡相同属性的怪兽不能特殊召唤" (card 8522996)
    if not any(a.type in (
        "LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA", "LOCK_SS_FROM_GY",
        "LOCK_SS_FROM_BANISH",
        "LOCK_NO_SS_AT_ALL", "LOCK_NO_NS_SS_THIS_TURN",
        "LOCK_SS_LINK", "LOCK_NO_PENDULUM_SS_AT_ALL",
        "LOCK_PENDULUM_SUMMON_ONLY_RACE",
        "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE",
        "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE",
    ) for a in atoms):
        m_ss = re.search(r'不能.{0,30}特殊召唤', text)
        # §4.3.0.3：自己主语的自肃不发正面原子（走 self_lock 负扣分）
        if m_ss and not _lock_clause_is_self(text, m_ss):
            atoms.append(AtomEffect(type="LOCK_NO_SS_AT_ALL", base_value=4.0 * symmetry_mult, scopes_groups=scopes))


def _declaration_choice_atom(text: str, symmetry_mult: float):
    """§G1 P34 DECLARATION_CHOICE：宣言选择封锁。

    文本形如"宣言卡的种类（怪兽·魔法·陷阱），宣言的种类的卡不能发动"
    或"宣言属性（暗·光·地·水·炎·风），宣言的属性的怪兽不能攻击"。

    框架：lock_score = max(各选项 base) × flexibility_bonus(1.0+0.05×(n-1))。
    选项映射（框架 §G1 表）：
      怪兽 → LOCK_ACTIVATE_MONSTER_EFFECT 3.0
      魔法 → LOCK_ACTIVATE_SPELL 2.0
      陷阱 → LOCK_ACTIVATE_TRAP 1.5
      属性 → LOCK_SPECIFIC_ACTION（无对应枚举，取 max(1.8, ...) 保守）
      卡名 → LOCK_SEARCH_DECK 3.5（宣言卡名后该名不能用，语义近精确名封锁）

    返回合成 AtomEffect，类型固定 LOCK_DECLARATION_CHOICE；
    值 = max(各选项) × flexibility_bonus，供 ICP 正收益计分。
    """
    # 宣言卡的种类（怪兽·魔法·陷阱）
    m = re.search(r'宣言(?:卡|牌)?的?(?:种类|类型)\s*[（(]([^）)]+)[）)]', text)
    if not m:
        # 宣言属性（暗·光·...）
        m = re.search(r'宣言属性\s*[（(]([^）)]+)[）)]', text)
    if not m:
        # 宣言1个卡名
        m = re.search(r'宣言\s*1个?(?:卡名|卡片名称)', text)
    if not m:
        return None

    # 是否真的构成封锁（后续描述含"不能/无法...发动/攻击/使用"）
    if not re.search(r'(?:不能|无法).{0,25}(?:发动|攻击|使用|召唤)', text):
        return None

    inner = m.group(1) if m.lastindex else ""
    options = []

    if m.group(0).startswith('宣言属性'):
        # 属性宣言：6 属性选项，价值近似 LOCK_SPECIFIC_ACTION
        options.append(("LOCK_ATTRIBUTE_DECLARATION", 1.8))
    elif '卡名' in m.group(0):
        # 卡名宣言：精确名封锁，价值近 LOCK_SEARCH_DECK
        options.append(("LOCK_NAME_DECLARATION", 3.5))
    else:
        # 种类宣言：解析括号内选项
        parts = [p.strip() for p in re.split(r'[·．、,，/／]', inner) if p.strip()]
        for part in parts:
            if '怪兽' in part:
                options.append(("LOCK_ACTIVATE_MONSTER_EFFECT", 3.0))
            elif '魔法' in part:
                options.append(("LOCK_ACTIVATE_SPELL", 2.0))
            elif '陷阱' in part:
                options.append(("LOCK_ACTIVATE_TRAP", 1.5))

    if not options:
        return None

    best = max(v for _, v in options)
    n = len(options)
    flexibility_bonus = 1.0 + 0.05 * (n - 1)  # 3选项→1.10
    value = round(best * flexibility_bonus * symmetry_mult, 3)
    return AtomEffect(type="LOCK_DECLARATION_CHOICE", base_value=value)
