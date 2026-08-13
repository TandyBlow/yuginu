"""_freq_hard_opt — 由 _freq.py 拆出: 选择性HARD_OPT提取与应用"""

import re
from typing import Dict, List, Optional
from model.card import Effect, FrequencyRestriction

def _extract_selective_hard_opt(text: str) -> Dict[int, FrequencyRestriction]:
    """从卡片文本中提取编号选择性频率声明
    P54-FIX-5: 同时提取SHARED_OPT共享OPT声明
    """
    result = {}
    # P27: HARD_OPT_PER_EFFECT_SELECTIVE——单个/多个编号单向频率限制
    m = re.search(r'这个卡名的([①-⑳]+)的效果1回合只能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P27: HARD_OPT_PER_EFFECT——支持带「的」和不带「的」两种变体
    m = re.search(r'这个卡名的([①-⑳]+)的?效果1回合各能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT
    # 「卡名」的①②...的效果1回合各能使用1次（HARD_OPT_PER_EFFECT的「卡名」前缀变体）
    m = re.search(r'「([^」]+)」的([①-⑳]+)的?效果1回合各能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT
    # 「卡名」的①②...的效果1回合只能使用1次（HARD_OPT_PER_EFFECT_SELECTIVE的「卡名」前缀变体）
    m = re.search(r'「([^」]+)」的([①-⑳]+)的效果1回合只能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P54-FIX-5: SHARED_OPT——"这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    m = re.search(r'这个卡名的([①-⑳]+)的效果1回合只能有1次使用其中任意1个', text)
    if m:
        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.SHARED_OPT
            result[-num] = shared_group
    # SHARED_OPT的「卡名」的①②...变体
    m = re.search(r'「([^」]+)」的([①-⑳]+)的效果1回合只能有1次使用其中任意1个', text)
    if m:
        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1
        for ch in m.group(2):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.SHARED_OPT
            result[-num] = shared_group
    # 决斗条件限制——"这个卡名的①的效果在...决斗中才能使用1次"
    m = re.search(r'这个卡名的([①-⑳]+)的效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL
    # 「卡名」的①②...在...决斗中才能使用1次变体
    m = re.search(r'「([^」]+)」的([①-⑳]+)的效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL
    return result


def _apply_selective_hard_opt(effects: List[Effect], selective_map: Dict[int, FrequencyRestriction],
                              numbered_effect_ids: Optional[Dict[int, List[int]]] = None):
    """将选择性HARD_OPT应用到对应编号的效果
    P54-FIX-5: 同时设置_shared_opt_group_id（临时槽，末端同步为原子 shared_effect_ids）
    2026-08-12 统一：编号声明按 numbered_effect_ids 展开——"①②"覆盖①的全部bullet + ②自身，
    修复 CHOOSE_ONE bullet 拆分后编号错位导致②被排除在共享组外的问题。
    """
    if not selective_map:
        return
    numbered_effect_ids = numbered_effect_ids or {}
    # 展开声明编号 → 实际effect id 集合（含bullet；未记录的编号回退为自身id）
    target_ids: Dict[int, FrequencyRestriction] = {}
    for k, v in selective_map.items():
        if k <= 0:
            continue
        for eff_id in (numbered_effect_ids.get(k, [k])):
            target_ids[eff_id] = v
    shared_group_id = None
    for k, v in selective_map.items():
        if k < 0:
            shared_group_id = v
            break
    for eff in effects:
        freq = target_ids.get(eff.id)
        if freq is None:
            continue
        if freq == FrequencyRestriction.SHARED_OPT:
            eff._freq_decl = FrequencyRestriction.SHARED_OPT
            if shared_group_id is not None:
                eff._shared_opt_group_id = shared_group_id
        else:
            eff._freq_decl = freq
