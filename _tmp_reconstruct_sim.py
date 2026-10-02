# -*- coding: utf-8 -*-
"""【已废弃——正式版在 tools/semantic_coverage/】本文件为迭代草稿，含三个已修复的坑
（静默吞异常/换行锯行/无编号卡丢弃），勿再引用或修改。跑全池用：
    python -m tools.semantic_coverage.runner parse && python -m tools.semantic_coverage.runner score
详见 tools/semantic_coverage/README.md。

还原式语义相似度测量（用户标准）：按 effect_id+seq 顺序把原子渲染成中文拼接，
与原文①②③分段做 embedding 余弦相似度；卡分=最差效果组。

用法: python _tmp_reconstruct_sim.py [lo] [hi]   → _tmp_sim_<lo>.tsv (cid\tscore\t渲染文本\t原文段)
"""
import sys, os, io, re
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
import warnings; warnings.filterwarnings('ignore')

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'scorer'))

# ============ 原子→中文渲染表 ============
R = {
 'DRAW_PURE': '抽{q}张卡', 'DRAW_PER_TURN': '每回合抽{q}张卡', 'PER_TURN_DRAW': '每回合抽{q}张卡',
 'DRAW_UNTIL': '抽卡直到{n}', 'DRAW_AND_REVEAL': '抽卡并展示', 'DRAW_THEN_REVEAL': '抽卡后展示',
 'DRAW_THEN_DISCARD': '抽卡后丢弃', 'DRAW_THEN_RETURN': '抽卡后放回卡组', 'DRAW_THEN_BANISH': '抽卡后除外',
 'TRIGGER_DRAW': '抽1张卡', 'OPPONENT_DRAW': '对方抽{q}张卡', 'BOTH_DRAW': '双方各抽{q}张卡',
 'SEARCH': '从卡组把{sc}卡加入手卡', 'SEARCH_ARCHETYPE': '从卡组把{sc}卡加入手卡', 'SEARCH_NAMED': '从卡组把{sc}加入手卡',
 'RECOVER_TO_HAND': '把{sc}卡加入手卡', 'ADD_TO_HAND': '把卡加入手卡',
 'SS_FROM_HAND': '从手卡把{sc}特殊召唤', 'SS_SELF_FROM_HAND': '把这张卡从手卡特殊召唤',
 'SS_FROM_GY': '从墓地把{sc}特殊召唤', 'SS_SELF_FROM_GY': '把这张卡从墓地特殊召唤',
 'SS_FROM_DECK': '从卡组把{sc}特殊召唤', 'SS_FROM_BANISH': '从除外的卡中把{sc}特殊召唤',
 'SS_TOKEN': '特殊召唤衍生物', 'SS_FROM_EXTRA': '从额外卡组把{sc}特殊召唤', 'SS_OTHER': '特殊召唤{sc}',
 'SS_ANY': '把{sc}特殊召唤',
 'DESTROY': '破坏{sc}{q}张卡', 'DESTROY_MASS': '破坏{sc}全部卡',
 'BANISH': '除外{sc}{q}张卡', 'BANISH_MASS': '除外{sc}全部卡', 'BANISH_SELF': '这张卡除外',
 'BANISH_FACEDOWN': '里侧表示除外',
 'SEND_TO_GY': '把{sc}卡送去墓地', 'MILL': '把卡组上方的卡送去墓地',
 'BOUNCE': '把{sc}卡回到手卡', 'BOUNCE_MASS': '把{sc}卡全部回到手卡',
 'SELF_RETURN_TO_HAND': '这张卡回到手卡', 'SPIN': '把{sc}卡回到卡组', 'RETURN_TO_DECK': '回到卡组',
 'TRIBUTE': '解放{sc}怪兽', 'EQUIP': '把{sc}卡当作装备卡装备', 'EQUIP_FROM_GY': '从墓地选卡装备',
 'SELF_EQUIP': '装备这张卡', 'TAKE_CONTROL': '得到{sc}怪兽的控制权',
 'LP_DAMAGE': '给与对方{v}点伤害', 'EFFECT_DAMAGE': '给与伤害', 'LP_HEAL': '回复{v}基本分',
 'RECOVER_LP': '回复基本分', 'RECOVER_TO_FIELD': '把{sc}卡特殊召唤上场',
 'NEGATE_EFFECT': '把效果无效', 'NEGATE_ACTIVATION': '把发动无效', 'NEGATE_EFFECT_UNTIL_END': '效果直到回合结束时无效',
 'NEGATE_EFFECT_WHILE_FIELD': '效果无效(持续)', 'NEGATE_SUMMON': '把召唤无效', 'NEGATE_ATTACK': '把攻击无效',
 'NEGATE_SPELL': '把魔法发动无效', 'NEGATE_TRAP': '把陷阱发动无效',
 'FLIP_EFFECT': '反转效果', 'POSITION_CHANGE': '变更表示形式', 'FLIP_FACEUP': '变成表侧表示',
 'FLIP_FACEDOWN': '变成里侧表示', 'SET_MONSTER': '盖放怪兽', 'SET_SPELL_TRAP': '盖放魔法陷阱卡',
 'ATK_GAIN': '攻击力上升{v}', 'ATK_GAIN_WHILE_ON_FIELD': '攻击力上升{v}', 'ATK_LOSS': '攻击力下降{v}',
 'ATK_REDUCE': '攻击力下降{v}', 'DEF_GAIN': '守备力上升{v}', 'DEF_LOSS': '守备力下降{v}',
 'LEVEL_CHANGE': '等级变化', 'LEVEL_MODIFY': '等级变化',
 'ATTRIBUTE_GRANT': '变成指定属性', 'RACE_GRANT': '变成指定种族', 'TYPE_CHANGE': '卡种变化',
 'COUNTER_PLACE': '放置{q}个指示物', 'COUNTER_REMOVE': '取除指示物', 'COUNTER_ATK_SCALING': '攻击力按指示物上升',
 'DIRECT_ATTACK': '可以直接攻击', 'DICE_ROLL': '掷骰子', 'COIN_TOSS': '掷硬币',
 'STEAL_CARD': '得到对方的卡', 'DISCARD': '丢弃手卡', 'DISCARD_OPPONENT': '对方丢弃手卡',
 'HAND_DESTRUCTION': '手卡破坏', 'REVEAL': '确认卡', 'LOOK_DECK': '查看卡组', 'DECK_TOP': '操作卡组顶',
 'DECK_REVEAL': '翻开卡组确认', 'DECK_SHUFFLE': '洗卡组',
 'TARGET_IMMUNE': '不会成为对象', 'TARGET_IMMUNE_CANNOT_BE_TARGETED': '不能作为对象',
 'TARGET_IMMUNE_AURA': '全场不会成为对象', 'EFFECT_DESTROY_IMMUNE': '不会被效果破坏',
 'BATTLE_DESTROY_IMMUNE': '不会被战斗破坏', 'BANISH_IMMUNE': '不会被除外', 'TRIBUTE_IMMUNE': '不会被解放',
 'IMMUNE_ACTIVATED_EFFECTS': '不受效果影响', 'CONTROL_IMMUNE': '控制权不能变更',
 'DESTROY_SUBSTITUTE': '代替破坏', 'DESTROY_SUBSTITUTE_BANISH_SELF': '作为代替除外这张卡',
 'LOCK_ACTIVATION': '不能发动', 'LOCK_SPELL': '魔法卡不能发动', 'LOCK_TRAP': '陷阱卡不能发动',
 'LOCK_ATTACK': '不能攻击', 'CANNOT_ATTACK': '不能攻击', 'LOCK_SUMMON': '不能召唤',
 'CANNOT_SS': '不能特殊召唤', 'CANNOT_ACTIVATE': '不能发动',
 'FUSION_SUMMON': '融合召唤', 'FUSION_MATERIAL': '融合素材', 'RITUAL_SUMMON': '仪式召唤',
 'SYNCHRO_MATERIAL': '同调素材', 'XYZ_MATERIAL': '超量素材', 'TRANSFER_MATERIAL': '转移超量素材',
 'ATTACH_FROM_GY': '从墓地重叠为素材', 'RECOVER_TO_FIELD': '回收上场',
 'SELF_DESTRUCT': '这张卡破坏', 'COST_DESTROY_OWN': '破坏自己的卡',
 'NS_MODIFY': '通常召唤变更', 'ADDITIONAL_NORMAL_SUMMON_GRANT': '可以追加通常召唤',
 'RACE_CHANGE': '变成指定种族', 'MILL_HANDSEARCH_RACE': '从卡组把指定种族的卡送去墓地并检索加入手卡',
 'LOCK_ACTIVATE_EFFECT': '效果不能发动', 'SEARCH_ANY_CARD': '从卡组把1张卡加入手卡',
 'SYNCHRO_SUMMON': '同调召唤', 'SS_FROM_EXTRA_DECK': '从额外卡组特殊召唤', 'PLACE_FROM_DECK': '从卡组放置卡',
 'TUNER': '调整',
 'PLACE_FROM_HAND': '从手卡放置卡', 'PLACE_FROM_HAND_DECK_GY': '从手卡·卡组·墓地放置卡',
 'MILL_DECK_RANGE': '从卡组把符合条件的卡送去墓地', 'SELF_ATTACK_LOCK': '自己不能攻击',
 'LP_RECOVER': '回复基本分', 'FIELD_ARCHETYPE_LIMIT': '指定场上字段限制',
 'ATTACH_MATERIAL': '作为超量素材重叠', 'XYZ_ATTACH': '作为超量素材重叠',
 'ATK_GAIN_TEMPORARY': '攻击力暂时上升{v}', 'BATTLE_POSITION_CHANGE': '变更表示形式',
 'CHANGE_BATTLE_POSITION': '变更表示形式', 'MILL_HAND': '把手卡的卡送去墓地',
 'NEGATE_EFFECT_AND_DESTROY': '把效果无效并破坏', 'MULTI_ATTACK': '可以攻击多次',
 'XYZ_SUMMON': '超量召唤', 'NEGATE_ACTIVATION_AND_DESTROY': '把发动无效并破坏',
 'MATERIAL_ROLE_FLEX': '素材用途灵活', 'LEVEL_CHANGE_SELF': '这张卡的等级变化',
 'ATTACK_LOCK_TARGET': '被指定的怪兽不能攻击', 'ATK_BECOME': '攻击力变成{v}',
 'EQUIP_SELF': '装备这张卡', 'MILL_DECK_TOP': '把卡组顶的卡送去墓地',
 'TAKE_CONTROL_FROM_OPPONENT': '夺取对方怪兽的控制权', 'SEARCH_RACE': '从卡组把指定种族的{sc}加入手卡',
 'SEARCH_EXACT_NAME': '从卡组把指定名字的{sc}加入手卡', 'RECOVER_TO_DECK': '把卡放回卡组',
 'EQUIP_OPPONENT': '给对方的怪兽装备', 'PLACE_FROM_HAND': '从手卡放置卡',
 'MILL_DECK_EXACT': '从卡组把指定名字的卡送去墓地', 'LP_DAMAGE_NEGATE': '那次伤害变成0',
 'SS_RITUAL_FROM_HAND': '从手卡把怪兽仪式召唤', 'PLACE_IN_PENDULUM_ZONE': '放在灵摆区',
 'SET_FACEDOWN': '盖放', 'SS_SELF_FROM_BANISH': '把这张卡从除外特殊召唤',
 'EQUIP_FROM_FIELD_TO_SELF': '把场上的卡装备给这张卡', 'SELF_LP_DAMAGE': '自己受到{v}点伤害',
 'LOCK_NO_SS_AT_ALL': '双方不能特殊召唤', 'DETACH_XYZ_MATERIAL': '取除超量素材',
 'NORMAL_SUMMON_COST_REDUCTION': '通常召唤的解放数量减少', 'ANTI_CHAIN': '对方不能连锁发动',
 'SPIN_TO_BOTTOM': '把卡放回卡组底部', 'NAME_CHANGE': '卡名当作指定卡使用',
 'RITUAL_SUMMONED': '（仪式召唤的）', 'MONSTER_ABILITY_GRANT': '赋予怪兽效果',
 'PLACE_FROM_DECK_GY': '从卡组·墓地放置卡', 'RETURN_TO_EXTRA_DECK': '放回额外卡组',
 'RIDER_CANNOT_DIRECT_ATTACK': '不能直接攻击', 'EXTRA_NORMAL_SUMMON': '可以追加通常召唤',
 'PLACE_FROM_GY': '从墓地放置卡', 'NEGATIVE_AURA': '对方怪兽弱化光环',
 'LP_DAMAGE_EQUAL_TO_ATK': '给与攻击力数值的伤害',
 'DEF_BECOME': '守备力变成{v}', 'NEGATE_ALL_ON_FIELD': '把场上卡的效果全部无效',
 'LOCK_SS_LINK': '不能连接召唤', 'CANNOT_BE_ATTACK_TARGET': '不能成为攻击对象',
 'TREATED_AS_NAME': '卡名当作指定卡使用',
}

# COSTS payload 渲染
COST = {
 'COST_DISCARD': '丢弃手卡', 'COST_DISCARD_SPECIFIC': '丢弃指定手卡', 'COST_DISCARD_WITH_ATTRIBUTE': '丢弃指定属性手卡',
 'COST_DISCARD_WITH_RACE': '丢弃指定种族手卡', 'COST_DISCARD_WITH_ARCHETYPE': '丢弃指定字段手卡', 'COST_DISCARD_WITH_TYPE': '丢弃指定种类手卡',
 'COST_SEND_SELF_TO_GY_FROM_HAND': '把这张卡从手卡送去墓地', 'COST_SEND_SELF_TO_GY': '把这张卡送去墓地',
 'COST_SEND_TO_GY': '把卡送去墓地', 'COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY': '把场上的永续卡送去墓地',
 'COST_TRIBUTE': '解放怪兽', 'COST_TRIBUTE_SELF': '解放这张卡', 'COST_TRIBUTE_THRESHOLD': '解放指定攻击力怪兽',
 'COST_TRIBUTE_VARIABLE': '解放任意数量怪兽',
 'COST_LP': '支付基本分', 'COST_SELF_LP_HALF': '支付一半基本分',
 'COST_BANISH_SELF': '除外这张卡', 'COST_BANISH_SELF_FROM_FIELD': '除外场上这张卡', 'COST_BANISH_SELF_FROM_GY': '除外的这张卡',
 'COST_BANISH': '除外卡', 'COST_BANISH_FROM_HAND': '从手卡除外', 'COST_BANISH_FROM_DECK_NAMED': '从卡组除外指定卡',
 'COST_RETURN_TO_HAND': '把卡回到手卡', 'COST_RETURN': '把卡回去', 'COST_DESTROY_OWN': '破坏自己的卡',
 'COST_REMOVE_COUNTERS': '取除指示物', 'COST_DETACH_XYZ_MATERIAL': '取除超量素材', 'COST_DETACH_XYZ_MATERIAL_MULTI': '取除多个超量素材',
 'COST_FUSION_MATERIAL_HAND': '把手卡怪兽作为融合素材', 'COST_FUSION_MATERIAL_FIELD': '把场上怪兽作为融合素材', 'COST_FUSION_MATERIAL_DECK': '把卡组怪兽作为融合素材',
 'COST_SYNCHRO_MATERIAL_HAND': '把手卡怪兽作为同调素材', 'COST_SYNCHRO_MATERIAL_FIELD': '把场上怪兽作为同调素材',
 'COST_XYZ_MATERIAL_FIELD': '把场上怪兽作为超量素材', 'COST_LINK_MATERIAL_FIELD': '把场上怪兽作为连接素材',
 'COST_REVEAL_WITH_ATTRIBUTE': '把指定属性手卡给对方观看',
 'COST_BANISH_DECK_TOP': '把卡组上面的卡里侧除外',
}
_VALUE = {'MONSTER':'怪兽','SPELL':'魔法卡','TRAP':'陷阱卡','BATTLE_PARTICIPANT':'进行战斗的怪兽',
          'TRIGGERING_EFFECT':'发动的效果','TUNER':'调整','NORMAL_SUMMON':'通常召唤',
          'SPECIAL_SUMMON':'特殊召唤','FLIP_SUMMON':'反转召唤','ANY_MONSTER':'怪兽','ANY_CARD':'卡',
          'ANY_DEFENSE':'任意守备力','FUSION':'融合','NORMAL':'通常','RITUAL':'仪式','PENDULUM':'灵摆',
          'SYNCHRO':'同调','LINK':'连接','FIELD':'场上','OPPONENT':'对方','FACEUP':'表侧表示',
          'FACEUP_ATTACK':'表侧攻击表示','FACEDOWN_DEFENSE':'里侧守备表示','PENDULUM_ZONE':'灵摆区',
          'EXTRA_DECK':'额外卡组','BOTTOM':'卡组底部','DECK':'卡组','GY':'墓地','HAND':'手卡','BANISH':'除外'}
# 触发词渲染
TRIG = {
 'TRIGGER_IGNITION': '（主动发动）', 'TRIGGER_PASSIVE': '（永续效果）', 'TRIGGER_ON_SPECIAL_SUMMON': '特殊召唤时',
 'TRIGGER_ON_SUMMON': '召唤时', 'TRIGGER_ON_NORMAL_SUMMON': '召唤时', 'TRIGGER_ON_SENT_TO_GY': '送去墓地时',
 'TRIGGER_ON_OTHER_CARD_ACTIVATE': '其他卡发动时', 'TRIGGER_ON_ATTACK_DECLARED': '攻击宣言时',
 'TRIGGER_ON_FLIP': '反转时', 'TRIGGER_ON_BANISHED': '被除外时', 'TRIGGER_ON_DESTROYED': '被破坏时',
 'TRIGGER_ON_BATTLE_DESTROYED': '被战斗破坏时', 'TRIGGER_CONDITIONAL_IGNITION_FROM_GY': '墓地可发动',
 'TRIGGER_ON_DRAW': '抽卡时', 'TRIGGER_ON_DISCARD': '被丢弃时', 'TRIGGER_ON_LEAVE_FIELD': '离开场地时',
}
# 纯噪声元数据（渲染时跳过）；其余元数据经 _render_meta 渲染
SKIP = {'TIMING_WORD','MANDATORY','CHAIN','SPELL_SPEED','TARGETS_HOW','SELF_REFERENCE',
        'ACTIVATION_SOURCE','COSTS','SUMMON_RULE','ONE_TIME_USE','CONDITION_CLASS',
        'NAME_REFERENCE','FIELD_REFERENCE','HAND_DISCARD_EFFECT'}

from model.card._enums_scope import ScopeConditionType
_SC = {}
try:
    for st in ScopeConditionType:
        _SC[st.name] = {'DECK':'卡组','GY':'墓地','HAND':'手卡','FIELD':'场上','BANISH':'除外','GRAVE':'墓地'}.get(st.name, st.name)
except Exception:
    pass

_SCOPE_SUFFIX = {'ARCHETYPE_MONSTER': '怪兽', 'RACE': '族怪兽', 'ARCHETYPE_CARD': '卡',
                 'ARCHETYPE': '卡', 'CARD_TYPE': '', 'EXACT_NAME': '', 'ANY_MONSTER': '',
                 'ANY_CARD': '', 'SUMMON_TYPE': ''}

def _scopes(atom):
    try:
        sgs = atom.scopes_groups or []
        vals = []
        for sg in sgs:
            parts = []
            for s in sg:
                v = _VALUE.get(str(s.value), str(s.value))
                st = getattr(s.scope_type, 'name', str(s.scope_type))
                if not v or v in ('NONE', 'NONE_TYPE'):
                    continue
                parts.append(v + _SCOPE_SUFFIX.get(st, ''))
            if parts:
                vals.append('、'.join(parts))
        return '、'.join(vals[:3])
    except Exception:
        return ''

_CONSTRAINT_CN = {'TRIGGER_SOURCE_SCOPE': '指定来源', 'FIELD_CONDITION': '场上状态',
                  'FIELD_HAS_SPECIFIC_CARD': '场上有指定卡', 'SELF_IN_GY': '自身在墓地',
                  'SELF_IN_MONSTER_ZONE': '自身在场上', 'OPPONENT_TURN': '对方回合',
                  'OWN_TURN': '自己回合', 'SELF_LP_LOWER': '自己基本分较少',
                  'SUMMON_TYPE_FILTER': '召唤方式筛选', 'GY_HAS_ARCHETYPE_CARDTYPE': '墓地有字段卡',
                  'BATTLE_OPPONENT_ATK_RANGE': '对方怪兽攻击力范围', 'OPPONENT_MONSTER_EFFECT_ACTIVATION': '对方怪兽效果发动时',
                  'OPPONENT_SPELL_ACTIVATION': '对方魔法发动时', 'OPPONENT_TRAP_ACTIVATION': '对方陷阱发动时',
                  'OPPONENT_MONSTER_IS_SPECIAL_SUMMONED': '对方怪兽特殊召唤时', 'OPPONENT_SS_EXACTLY_ONE': '对方特殊召唤',
                  'FIELD_STAT_COMPARISON': '攻守比较', 'HAND_EMPTY': '自己手卡为空',
                  'BANISH_COUNT': '除外卡数量', 'AFTER_CHAIN_LINK': '连锁后',
                  'NOT_SELF_ACTIVATED': '非自己发动', 'SELF_MONSTER_IN_BATTLE': '自己怪兽在战斗',
                  'DESTROYED_BY_ARCHETYPE_EFFECT': '被字段效果破坏', 'FIELD_CONDITION_CARDTYPE_COUNT': '场上卡种数量',
                  'SELF_IN_BANISH': '自身在除外', 'SELF_IN_PENDULUM_ZONE': '自身在灵摆区',
                  'EXCLUDES_SELF_AS_PARTICIPANT': '不含自身', 'SELF_MONSTER_AND_EXCLUDES_SELF': '自己怪兽(不含自身)'}

def _trig_note(a):
    pl = a.declaration_payload
    tc = getattr(pl, 'trigger_constraint', None) if pl is not None else None
    if tc is not None:
        n = getattr(tc, 'constraint_type', '') or getattr(tc, 'name', '')
        if n: return f'（发动条件：{_CONSTRAINT_CN.get(n, n)}）'
    return ''

def _render_meta(a):
    """元数据原子 → 括号注记（只渲染 payload 真实承载的语义）。"""
    t = a.type
    pl = a.declaration_payload
    if t == 'FREQUENCY_RESTRICTION' and pl is not None:
        n = getattr(pl, 'name', str(pl))
        if 'ONE_TIME' in n or 'ONCE' in n: return '（1回合1次）'
        if 'CHOOSE_ONE' in n: return '（1回合选1次）'
        if 'TWICE' in n: return '（1回合2次）'
        return ''
    if t == 'FROM_HAND_ACTIVATION': return '（可从手卡发动）'
    if t == 'TARGETS_OPPONENT': return '（对象：对方的卡）'
    if t == 'GY_INVOLVED': return '（涉及墓地）'
    if t == 'GY_CONTENT_MENTION': return '（墓地有卡才可发动）'
    if t == 'MENTIONS_CARD_NAME' and isinstance(pl, dict):
        names = (pl.get('cond_or_effect') or [])[:4]
        if names: return '（涉及：' + '、'.join(f'「{n}」' for n in names) + '）'
        return ''
    if t == 'USE_RESTRICTION':
        txt = getattr(pl, 'text', '') if pl is not None else ''
        return f'（限制：{txt[:40]}）' if txt else '（有使用限制）'
    if t.startswith('TRIGGER_'):
        return TRIG.get(t, '') + _trig_note(a)
    return ''

def render_atom(a):
    t = a.type
    if a.is_meta or t in SKIP: return ''
    if t in TRIG:
        txt = TRIG[t]
    else:
        tpl = R.get(t)
        if tpl is None:
            return t  # 未知类型：直接输出类型名（相似度自然下降=暴露缺口）
        sc = _scopes(a)
        try:
            q = a.quantity if a.quantity and a.quantity != 1.0 else 1
            v = abs(a.base_value) if a.base_value else 0
            txt = tpl.format(q=('' if q == 1 else f'{q:g}'), v=(f'{v:g}' if v else ''), n=f'{q:g}', sc=(sc or '指定的'))
        except Exception:
            txt = tpl.replace('{q}','').replace('{v}','').replace('{sc}', sc or '')
    if t.startswith('TRIGGER_'):
        txt += _trig_note(a)
    return txt

def render_group(full):
    atoms = sorted(full, key=lambda a: (a.seq if a.seq >= 0 else 0))
    parts = []
    for a in atoms:
        if a.type == 'COSTS' and a.declaration_payload:
            cost_txt = '、'.join(COST.get(getattr(ct, 'type', ''), getattr(ct, 'type', '')) for ct in a.declaration_payload)
            if cost_txt:
                parts.append('（代价：' + cost_txt + '）')
            continue
        if a.is_meta:
            m = _render_meta(a)
            if m: parts.append(m)
            continue
        if a.type == 'FREQUENCY_RESTRICTION':
            m = _render_meta(a)
            if m: parts.append(m)
            continue
        if a.type in SKIP:
            continue
        parts.append(render_atom(a))
    return '，'.join(p for p in parts if p)

def segment_text(cdesc):
    """→ (preamble, [①②③段])。preamble=①之前的前导句（频率声明/素材行）。
    无①编号（老格式卡）：全文作为单一'段'，前导留空——老卡占全池大半，不可丢弃。"""
    t = cdesc or ''
    m = re.search(r'[①②③④⑤⑥⑦⑧][：:]', t)
    if not m:
        return '', ([s.strip() for s in [t] if s.strip()])
    pre = t[:m.start()].strip()
    segs = [s.strip() for s in re.split(r'[①②③④⑤⑥⑦⑧][：:]', t[m.start():]) if s.strip()]
    return pre, segs

def check_card(card, model, _encode):
    from parser.text_parser import segment_card
    from model.card import ROW_MAIN, ROW_PENDULUM, iter_effect_groups_full
    c = segment_card(card)
    text = c.cdesc or ''
    groups = [render_group(full) for row in (ROW_MAIN, ROW_PENDULUM) for _, full, _ in iter_effect_groups_full(c, row)]
    groups = [g for g in groups if g]
    if not groups:
        return None
    pre, segs = segment_text(text)
    if not segs:
        return None
    misalign = False
    if len(groups) == len(segs):
        pairs = list(zip(groups, segs))
        full_orig = (pre + '。' if pre else '') + '。'.join(segs)
    else:  # 段数不齐：整体对比 + 记录不对齐
        misalign = True
        pairs = [(' '.join(groups), (pre + '。' if pre else '') + '。'.join(segs) or text)]
        full_orig = pairs[0][1]
    texts = [f'这是一张游戏王卡牌效果：{g}' for g, _ in pairs] + [f'这是一张游戏王卡牌效果：{s}' for _, s in pairs]
    emb = _encode(texts)
    import numpy as np
    n = len(pairs)
    e1, e2 = emb[:n], emb[n:]
    sims = (e1 * e2).sum(axis=1) / ((e1**2).sum(axis=1) * (e2**2).sum(axis=1))**0.5
    i = int(sims.argmin())
    return float(sims[i]), groups[i], segs[i] if not misalign else full_orig, misalign

from database.card_db import CardDatabase

def _init():
    global _db
    _db = CardDatabase(os.path.join(ROOT, 'cards.cdb'), os.path.join(ROOT, 'strings.conf'))

def _parse_worker(task):
    """阶段A：只解析+渲染，不碰模型。输出 cid / 组列表 / 段列表 / 前导。"""
    idx, cid = task
    try:
        from parser.text_parser import segment_card
        from model.card import ROW_MAIN, ROW_PENDULUM, ROW_DECLARATION, iter_effect_groups_full
        card = _db.get_card(cid)
        if card is None:
            return idx, cid, ''
        c = segment_card(card)
        text = c.cdesc or ''
        groups = [render_group(full) for row in (ROW_MAIN, ROW_PENDULUM, ROW_DECLARATION)
                  for _, full, _ in iter_effect_groups_full(c, row)]
        groups = [g for g in groups if g]
        if not groups:
            return idx, cid, ''
        pre, segs = segment_text(text)
        if not segs:
            return idx, cid, ''
        sep = lambda xs: '\x01'.join(x.replace('\x01', ' ').replace('\x02', ' ').replace('\t', ' ').replace('\r', ' ').replace('\n', ' ') for x in xs)
        return idx, cid, f'{sep(groups)}\t{sep(segs)}\t{pre.replace(chr(1), " ").replace(chr(2), " ").replace(chr(9), " ").replace(chr(10), " ").replace(chr(13), " ")}'
    except Exception:
        return idx, cid, ''

def _score_phase(parse_path, out_path):
    """阶段B：编码全部组/段/前导 → 每卡相似度矩阵 → 单调 DP 最优对齐。
    卡分 = 最优匹配里最差一对；未配上的组和段分别计数输出。"""
    import numpy as np
    import time
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(os.environ.get('SIM_MODEL', 'BAAI/bge-small-zh-v1.5'), device='cpu')
    rows = []
    for line in open(parse_path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 5: continue
        groups = [x for x in p[2].split('\x01') if x]
        segs = [x for x in p[3].split('\x01') if x]
        pre = p[4]
        if groups and segs:
            rows.append((int(p[0]), p[1], groups, segs, pre))
    print(f'待编码卡: {len(rows)}，组: {sum(len(r[2]) for r in rows)}，段: {sum(len(r[3]) for r in rows)}', flush=True)
    t0 = time.time()
    import torch
    torch.set_num_threads(int(os.environ.get('SIM_THREADS', '40')))
    G = ['这是一张游戏王卡牌效果：' + g for r in rows for g in r[2]]
    S = ['这是一张游戏王卡牌效果：' + s for r in rows for s in r[3]]
    P = ['这是一张游戏王卡牌效果：' + r[4] for r in rows if r[4]]
    EG = model.encode(G, batch_size=256, convert_to_numpy=True, show_progress_bar=True)
    ES = model.encode(S, batch_size=256, convert_to_numpy=True, show_progress_bar=True)
    EP = model.encode(P, batch_size=256, convert_to_numpy=True, show_progress_bar=True) if P else None
    EG /= np.linalg.norm(EG, axis=1, keepdims=True)
    ES /= np.linalg.norm(ES, axis=1, keepdims=True)
    if EP is not None: EP /= np.linalg.norm(EP, axis=1, keepdims=True)
    print(f'编码完成 {time.time()-t0:.0f}s', flush=True)
    gi = si = pi = 0
    def dp_align(sims_gxsp, pre_sim):
        """单调 DP：组可与段或前导匹配，最大化 总相似度 − 0.5×未配段 − 0.5×未配组。
        （未配惩罚防止短注记组与频率前导的高相似抢走真段配对）
        返回 matched list, n_un_g, n_un_s"""
        PEN = 0.5
        ng, ns = sims_gxsp.shape
        # dp[i][j]: 前 i 组、前 j 段的最大总分（skip 已含惩罚）
        dp = [[0.0]*(ns+1) for _ in range(ng+1)]
        bk = [[None]*(ns+1) for _ in range(ng+1)]
        for i in range(ng+1):
            for j in range(ns+1):
                if i == 0 and j == 0: continue
                cands = []
                if i > 0: cands.append((dp[i-1][j] - PEN, 'skip_g'))
                if j > 0: cands.append((dp[i][j-1] - PEN, 'skip_s'))
                if i > 0 and j > 0: cands.append((dp[i-1][j-1] + sims_gxsp[i-1][j-1], 'pair'))
                if i > 0 and pre_sim is not None: cands.append((dp[i-1][j] + pre_sim[i-1], 'pair_pre'))
                best = max(cands)
                dp[i][j] = best[0]; bk[i][j] = best[1]
        matched = []
        i, j = ng, ns
        while i > 0 or j > 0:
            a = bk[i][j]
            if a == 'pair':
                matched.append((i-1, j-1, float(sims_gxsp[i-1][j-1]))); i -= 1; j -= 1
            elif a == 'pair_pre':
                matched.append((i-1, -1, float(pre_sim[i-1]))); i -= 1
            elif a == 'skip_g': i -= 1
            else: j -= 1
        matched.reverse()
        n_un_g = ng - len(matched)
        n_un_s = ns - sum(1 for m in matched if m[1] >= 0)
        return matched, n_un_g, n_un_s
    i = 0
    import re as _re
    _thin = _re.compile(r'^(?:（[^）]*）[,，]?){1,3}$')  # 纯括号注记组（无动作内容）
    with open(out_path, 'w', encoding='utf-8') as f:
        for idx, cid, groups, segs, pre in rows:
            ng, ns = len(groups), len(segs)
            g = EG[gi:gi+ng]; gi += ng
            s = ES[si:si+ns]; si += ns
            M = g @ s.T
            if pre and EP is not None:
                pvec = EP[pi]; pi += 1
                pre_sim = g @ pvec
            else:
                pre_sim = None
            matched, n_un_g, n_un_s = dp_align(M, pre_sim)
            n_pre = sum(1 for m in matched if m[1] == -1)          # 配到前导的组（声明层）
            n_thin = sum(1 for m in matched if _thin.match(groups[m[0]]))
            solid = [m for m in matched if m[1] >= 0 and not _thin.match(groups[m[0]])]
            score = min(m[2] for m in solid) if solid else (min(m[2] for m in matched) if matched else 0.0)
            worst_g, worst_s = '', ''
            if solid:
                wm = min(solid, key=lambda m: m[2])
                wg_i, ws_i = wm[0], wm[1]
                worst_g = groups[wg_i]
                worst_s = segs[ws_i]
            used_segs = {m[1] for m in matched if m[1] >= 0}
            un_seg_txt = next((segs[j][:120] for j in range(ns) if j not in used_segs), '')
            used_g = {m[0] for m in matched}
            un_g_txt = next((groups[i][:80] for i in range(ng) if i not in used_g), '')
            f.write(f'{idx}\t{cid}\t{score:.4f}\t{n_un_g}\t{n_un_s}\t{n_thin}\t{n_pre}\t{worst_g}\t{worst_s}\t{un_seg_txt}\t{un_g_txt}\n')
    print(f'done -> {out_path}', flush=True)

if __name__ == '__main__':
    MODE = sys.argv[1] if len(sys.argv) >= 2 and sys.argv[1] in ('parse', 'score') else None
    if MODE == 'score':
        _score_phase(os.path.join(ROOT, '_tmp_sim_parse.tsv'), os.path.join(ROOT, '_tmp_sim_0.tsv'))
        sys.exit(0)
    if MODE == 'parse' or True:
        lo, hi = 0, 14810
        if not MODE and len(sys.argv) >= 3:
            lo, hi = int(sys.argv[1]), int(sys.argv[2])
        from multiprocessing import Pool
        _init()
        cards = _db.get_all_cards()
        if MODE:
            lo, hi = 0, len(cards)
        else:
            cards = cards[lo:hi]
        WORKERS = int(os.environ.get('SIM_WORKERS', '40'))
        OUT = os.path.join(ROOT, '_tmp_sim_parse.tsv' if MODE else f'_tmp_sim_parse_{lo}.tsv')
        t0 = __import__('time').time()
        with open(OUT, 'w', encoding='utf-8') as f:
            tasks = [(i, getattr(c, 'cid', i)) for i, c in enumerate(cards)]
            with Pool(WORKERS, initializer=_init) as pool:
                for idx, cid, row in pool.imap(_parse_worker, tasks, chunksize=20):
                    if row:
                        f.write(f'{lo+idx}\t{cid}\t{row}\n')
                    if (idx+1) % 3000 == 0:
                        f.flush(); print(f'  ...{idx+1} ({__import__("time").time()-t0:.0f}s)', flush=True)
        print(f'parse done {hi-lo} cards in {__import__("time").time()-t0:.0f}s -> {OUT}', flush=True)
