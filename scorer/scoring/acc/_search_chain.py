"""_search_chain — 由 acc.py 拆出"""


from typing import List, Optional, Tuple

from model.card import get_trigger_condition
from model.card import Card, TriggerCondition, SummonOrigin, StapleCard, ROW_MAIN, iter_effect_groups, iter_effect_groups_full
from database.card_db import TYPE_SYNCHRO
from utils import clamp
import re

def check_search_chain_feasibility(C: Card, D: List[Card]) -> Tuple[bool, List[str]]:
    """
    检索链路可行性检查（P17修复·spec lines 9168-9196）。
    
    SEARCH_ACC 仅检查"D 中是否有能检索 C 的卡"，但不检查检索卡本身的出场条件
    是否与 C 冲突。当检索链中存在循环依赖时（如检索卡也需要同调召唤成功才能发动
    检索效果 → C 需要同调召唤成功才能出场 → 两者互相等待），实际检索可达性为 0。
    
    Returns:
        (valid, reasons): valid=True表示链路可行，reasons为诊断信息列表
    """
    from model.card import TriggerCondition
    from scoring.isd_extensions import find_synchro_combinations
    
    valid = True
    reasons: List[str] = []
    
    for searcher in D:
        if searcher.cname == C.cname:
            continue
        # 检查 searcher 是否能检索 C
        can_search_C = False
        for m, atoms in iter_effect_groups(searcher, ROW_MAIN):
            for atom in atoms:
                if atom.type and atom.type.startswith("SEARCH"):
                    if atom.scopes_groups:
                        for sg in atom.scopes_groups:
                            for s in sg:
                                st = getattr(s, 'scope_type', '')
                                sv = getattr(s, 'value', '')
                                if st == 'EXACT_NAME' and sv == C.cname:
                                    can_search_C = True
                                    break
                                elif st == 'ARCHETYPE' and C.carchetypes and sv in C.carchetypes:
                                    can_search_C = True
                                    break
        if not can_search_C:
            continue
        
        # searcher 可以检索 C — 检查循环依赖
        # 检查 searcher 的触发条件是否与 C 的出场条件冲突
        searcher_needs_synchro = any(
            get_trigger_condition(full) in (
                TriggerCondition.ON_SYNCHRO_SUMMON,
            )
            and any(getattr(a, 'type', '') in ('SS_FROM_DECK', 'SS_SELF_FROM_DECK', 'SEARCH') for a in atoms)
            for _, full, atoms in iter_effect_groups_full(searcher, ROW_MAIN)
        )
        C_needs_synchro = bool(C.ctype & TYPE_SYNCHRO)
        
        if searcher_needs_synchro and C_needs_synchro:
            # 循环依赖：两者都需要同调召唤成功
            # 检查 D 中是否有独立启动件
            standalone_starters = [
                x for x in D if x.cname != searcher.cname and x.cname != C.cname
                and any(
                    get_trigger_condition(full) in (
                        TriggerCondition.IGNITION,
                        TriggerCondition.ON_SUMMON,
                        TriggerCondition.ON_NORMAL_SUMMON,
                        TriggerCondition.ON_SPECIAL_SUMMON,
                    )
                    for _, full, _ in iter_effect_groups_full(x, ROW_MAIN)
                )
                and not (x.ctype & TYPE_SYNCHRO)  # 不需要同调召唤
            ]
            if not standalone_starters:
                valid = False
                reasons.append(
                    f"检索链死锁: {searcher.cname}检索{C.cname}，"
                    f"两者都需要同调召唤出场，但D中无独立启动件"
                )
        
        # 更通用的检查：searcher的ISD是否依赖于C的出场
        # 如果 searcher 出场困难，检索价值打折
        try:
            from scoring.acc import _calculate_isd
            searcher_isd = _calculate_isd(searcher, D)
            if searcher_isd < 5.0:
                reasons.append(
                    f"检索器{searcher.cname}自身ISD={searcher_isd:.1f}<5.0，检索价值打折"
                )
        except (ImportError, AttributeError):
            pass  # 避免循环导入
    
    return valid, reasons
