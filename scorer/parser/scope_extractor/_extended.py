"""_extended — 由 scope_extractor.py 拆出"""


import re
from model.card import ScopeCondition

def _extract_extended_scopes(text):
    primary = []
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
    elif re.search(r'(?:这张卡|此卡)的连接端的?', text):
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

    return primary
