"""
parser/scope_extractor.py — 作用域条件提取
从卡片效果文本中提取 ScopeCondition 列表。
"""

import re
from model.card import Card, ScopeCondition


def extract_scope(text: str, card: Card) -> list[list[ScopeCondition]]:
    """从文本中提取作用域条件（§3.1）"""
    scopes = []
    primary = []

    # SELF_ONLY — 触发条件主语不应污染效果scope
    is_passive_aura = bool(re.search(r'(?:只要|若)(?:这张卡|此卡).{0,30}(?:存在|限).{0,10}(?:自己|对方|场上)', text))
    if not is_passive_aura:
        # 检测"这张卡"是否为触发条件的主语（被/送去/除外/解放/作为素材/回到）
        is_trigger_subject = bool(re.search(
            r'(?:这张卡|此卡).{0,15}(?:被|送去|除外|解放|作为|回到|成为|召唤|特殊召唤|反转)', text))
        if re.search(r'(?:这张卡|此卡)(?:自身|本身)', text):
            primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))
        elif re.search(r'(?:这张卡|此卡)', text) and '对方' not in text[:20] and '场上的' not in text[:20]:
            # 仅当"这张卡"不是触发主语时才添加SELF_ONLY
            if not is_trigger_subject:
                primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))

    # EXACT_NAME — 字段引用(名字带有「XX」)不应同时加EXACT_NAME
    archetype_ref_names: set[str] = set()
    archetype_keywords = ['字段', '卡名带有', '名字带有']
    for kw in archetype_keywords:
        if kw in text:
            for m in re.finditer(r'「([^」]+)」', text):
                archetype_ref_names.add(m.group(1))
                primary.append(ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))

    # EXACT_NAME — 仅当「名称」不是字段引用时才添加
    # P56-FIX-4修复：「XX」怪兽/「XX」卡=字段引用，不是精确卡名
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        if name != card.name and name not in archetype_ref_names:
            # 检查后面是否紧跟"怪兽"/"卡" → 字段引用
            after = text[m.end():m.end()+5]
            if re.match(r'(?:怪兽|卡|魔法|陷阱)', after):
                # 「XX」怪兽 / 「XX」卡 = 字段引用，非精确卡名
                if name not in archetype_ref_names:
                    archetype_ref_names.add(name)
                    # 区分ARCHETYPE_CARD（"字段卡"含魔陷） vs ARCHETYPE_MONSTER（"字段怪兽"仅怪兽）
                    if re.match(r'卡(?!组|片)', after):
                        # 「XX」卡 → ARCHETYPE_CARD（含怪兽+魔法+陷阱，范围更广）
                        primary.append(ScopeCondition(scope_type="ARCHETYPE_CARD", value=name))
                    elif re.match(r'怪兽', after):
                        # 「XX」怪兽 → ARCHETYPE_MONSTER（仅字段怪兽，范围较窄）
                        primary.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=name))
                    else:
                        # 「XX」魔法 / 「XX」陷阱 等 → 保持ARCHETYPE通用
                        primary.append(ScopeCondition(scope_type="ARCHETYPE", value=name))
            else:
                primary.append(ScopeCondition(scope_type="EXACT_NAME", value=name))

    # RACE
    race_patterns = [
        r'(龙族|战士族|魔法师族|天使族|恶魔族|不死族|机械族|水族|炎族|'
        r'岩石族|鸟兽族|植物族|昆虫族|雷族|兽族|兽战士族|恐龙族|鱼族|'
        r'海龙族|爬虫类族|念动力族|幻龙族|电子界族|幻神兽族|创造神族|幻想魔族)'
    ]
    for pat in race_patterns:
        m = re.search(pat, text)
        if m:
            primary.append(ScopeCondition(scope_type="RACE", value=m.group(1)))
            break

    # ATTRIBUTE
    attr_m = re.search(r'([光暗地水炎风神])属性', text)
    if attr_m:
        primary.append(ScopeCondition(scope_type="ATTRIBUTE", value=attr_m.group(1)))

    # LEVEL
    level_m = re.search(r'(?:等级|星级)(\d+)', text)
    if level_m:
        primary.append(ScopeCondition(scope_type="LEVEL_EXACT", value=level_m.group(1)))
    elif '星' in text:
        star_m = re.search(r'(\d+)星(以上|以下|的)?', text)
        if star_m:
            lv = int(star_m.group(1))
            suffix = star_m.group(2) or ''
            if '以上' in suffix:
                primary.append(ScopeCondition(scope_type="LEVEL_RANGE", value={"min": lv, "max": None}))
            elif '以下' in suffix:
                primary.append(ScopeCondition(scope_type="LEVEL_RANGE", value={"min": None, "max": lv}))
            else:
                primary.append(ScopeCondition(scope_type="LEVEL_EXACT", value=str(lv)))

    # MONSTER_CARD_TYPE
    card_type_m = re.search(r'(仪式|融合|同调|超量|链接|灵摆|通常)(?:怪兽|召唤)', text)
    if card_type_m:
        type_map = {'仪式': 'RITUAL', '融合': 'FUSION', '同调': 'SYNCHRO', '超量': 'XYZ',
                    '链接': 'LINK', '灵摆': 'PENDULUM', '通常': 'NORMAL'}
        primary.append(ScopeCondition(scope_type="MONSTER_CARD_TYPE_SINGLE",
                                      value=type_map.get(card_type_m.group(1), card_type_m.group(1))))

    # ABILITY
    # §3.1/P41-2: 正则匹配(调整|二重|灵魂|反转|卡通|同盟)，消歧后提取为ABILITY ScopeCondition
    # 灵魂消歧规则：
    #   1. 若"灵魂"所在的完整词组为已知卡名/字段名（如"灵魂鸟"）→ 不作为ABILITY标签
    #   2. 若后续文字为"怪兽"（如"灵魂怪兽"）→ 提取为ABILITY:SPIRIT
    #   3. 若后续文字为"鸟"（如"灵魂鸟"）→ 不是ABILITY标签
    #   4. 通用规则：若匹配到的词紧接的字符不是已知能力标签上下文 → 重新评估
    ability_keywords = ['调整', '二重', '灵魂', '反转', '卡通', '同盟']
    ability_map = {'调整': 'TUNER', '二重': 'GEMINI', '灵魂': 'SPIRIT',
                   '反转': 'FLIP', '卡通': 'TOON', '同盟': 'UNION'}
    for kw in ability_keywords:
        for m in re.finditer(re.escape(kw), text):
            pos = m.start()
            # 检查是否在种族名中（如"调整"不是种族名后缀）
            race_names = ['龙族', '战士族', '魔法师族', '天使族', '恶魔族', '不死族',
                          '机械族', '水族', '炎族', '岩石族', '鸟兽族', '植物族',
                          '昆虫族', '雷族', '兽族', '兽战士族', '恐龙族', '鱼族',
                          '海龙族', '爬虫类族', '念动力族', '幻龙族', '电子界族',
                          '幻神兽族', '创造神族', '幻想魔族']
            in_race = any(rn.endswith(kw) for rn in race_names)
            if in_race:
                continue

            # 灵魂专用消歧（P41-2）
            if kw == '灵魂':
                # 检查上下文
                before = text[max(0, pos-6):pos]
                after = text[pos+2:pos+6]  # '灵魂'占2字
                # 规则1: 若"灵魂鸟"等已知字段 → 不作为ABILITY
                if re.match(r'[的降神]', after) or before.endswith('灵魂鸟'):
                    continue
                # 规则3: 若后续为"鸟" → 字段名
                if after.startswith('鸟'):
                    continue
                # 规则2: 若后续为"怪兽" → 提取
                if after.startswith('怪兽'):
                    primary.append(ScopeCondition(scope_type="ABILITY", value="SPIRIT"))
                    continue
                # 规则4: 检查后续是否紧跟已知能力标签上下文
                if after and after[0] not in ('怪', '调', '反'):
                    # 不在已知能力标签上下文中 → 重新评估
                    # 检查是否为字段名（通过文本中的「」引用）
                    found_in_ref = False
                    for ref_m in re.finditer(r'「([^」]*)', text):
                        if kw in ref_m.group(1):
                            found_in_ref = True
                            break
                    if found_in_ref:
                        continue
            # 通用匹配：提取为ABILITY
            primary.append(ScopeCondition(scope_type="ABILITY",
                                          value=ability_map.get(kw, kw)))
            break  # 每类只匹配一次

    # ATK_RANGE
    atk_m = re.search(r'攻击力(\d+)以上', text)
    if atk_m:
        primary.append(ScopeCondition(scope_type="ATK_RANGE", value=atk_m.group(1)))

    # CARD_TYPE
    if re.search(r'魔法卡', text):
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="SPELL"))
    if re.search(r'陷阱卡', text):
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="TRAP"))
    if re.search(r'怪兽卡|怪兽', text) and not any(s.scope_type == "CARD_TYPE" for s in primary):
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="MONSTER"))

    # self_excluded检测
    if re.search(r'(?:这张卡|此卡)以外', text):
        for s in primary:
            s.self_excluded = True

    # P55-ARCH-1: LINK_STATE scope条件——"连接状态"/"互相连接状态"/"额外连接状态"
    if re.search(r'连接状态', text):
        if re.search(r'互相连接', text):
            primary.append(ScopeCondition(scope_type="LINK_STATE", value="MUTUAL_LINKED"))
        elif re.search(r'额外连接', text):
            primary.append(ScopeCondition(scope_type="LINK_STATE", value="EXTRA_LINKED"))
        else:
            primary.append(ScopeCondition(scope_type="LINK_STATE", value="LINKED"))

    # P28-ISSUE-2: SPATIAL scope条件——空间位置约束
    if re.search(r'(?:作为)?这张卡所连接区(?:的(?:自己|对方)场上)?', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="LINKED_ZONE"))
    elif re.search(r'这张卡的连接端', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="LINK_ARROW_POINTS_TO"))
    if re.search(r'(?:和|与)这张卡相同纵列', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="SAME_COLUMN"))
    if re.search(r'相邻(?:的)?区域', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="ADJACENT_ZONE"))

    # P28-ISSUE-2: ZONE scope条件——区域类型约束
    if re.search(r'(?:主要|主)怪兽(?:卡)?区域', text):
        primary.append(ScopeCondition(scope_type="ZONE", value="MAIN_MONSTER_ZONE"))
    if re.search(r'额外怪兽(?:卡)?区域', text):
        primary.append(ScopeCondition(scope_type="ZONE", value="EXTRA_MONSTER_ZONE"))
    if re.search(r'灵摆(?:卡)?区域', text):
        primary.append(ScopeCondition(scope_type="ZONE", value="PENDULUM_ZONE"))

    # P56-ARCH-1: SUMMON_ORIGIN scope条件
    if re.search(r'从额外卡组特殊召唤的怪兽', text):
        primary.append(ScopeCondition(scope_type="SUMMON_ORIGIN", value="FROM_EXTRA_DECK"))
    if re.search(r'从手卡特殊召唤的怪兽', text):
        primary.append(ScopeCondition(scope_type="SUMMON_ORIGIN", value="FROM_HAND"))
    if re.search(r'仪式召唤的怪兽', text):
        primary.append(ScopeCondition(scope_type="SUMMON_ORIGIN", value="RITUAL_SUMMONED"))

    # P30-GAP-4: BATTLE_REFERENCE 战斗上下文指代 ScopeCondition 类型
    # 战斗触发（ON_DAMAGE_STEP / ON_BATTLE_DESTROYED 等）的效果文本中检测战斗参战指代
    # 文本模式：「那只自己怪兽」「那只怪兽」「进行战斗的那只怪兽」「那只此怪兽」
    if re.search(r'(?:进行战斗的)?那只(?:自己|此)?怪兽', text):
        primary.append(ScopeCondition(scope_type="BATTLE_REFERENCE", value="BATTLE_PARTICIPANT"))
    # P49-FIX-9扩展：「那1只破坏的怪兽」「那1只被破坏的怪兽」
    if re.search(r'那1只(?:被)?破坏的怪兽', text):
        primary.append(ScopeCondition(scope_type="BATTLE_REFERENCE", value="BATTLE_DESTROYED_TARGET"))

    # P52/G0: CHAIN_REFERENCE 连锁上下文指代 ScopeCondition 类型
    # 文本模式：「那个效果」→ TRIGGERING_EFFECT；「那个效果连锁的卡的效果」→ PREVIOUS_CHAIN_LINK
    # 「那张(魔法卡|陷阱卡|怪兽|卡)」→ 根据上下文消歧
    if re.search(r'那个效果连锁的(?:卡的效果|那张卡)', text):
        primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="PREVIOUS_CHAIN_LINK"))
    elif re.search(r'那个效果', text):
        primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="TRIGGERING_EFFECT"))
    if re.search(r'那张(?:魔法卡|陷阱卡|怪兽|卡)', text):
        # 默认 TRIGGERING_EFFECT，若前文含「连锁」则消歧为 PREVIOUS_CHAIN_LINK
        if re.search(r'连锁.{0,20}那张', text):
            primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="PREVIOUS_CHAIN_LINK"))
        else:
            primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="TRIGGERING_EFFECT"))

    if primary:
        scopes.append(primary)

    return scopes if scopes else []
