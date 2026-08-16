"""_freq_hard_opt — 由 _freq.py 拆出: 选择性HARD_OPT提取与应用"""

import re
from typing import Dict, List, Optional
from model.card import EffectMeta, FrequencyRestriction

def _extract_selective_hard_opt(text: str) -> Dict[int, FrequencyRestriction]:
    """从卡片文本中提取编号选择性频率声明
    P54-FIX-5: 同时提取SHARED_OPT共享OPT声明
    2026-08-14 泛化：[怪兽|灵摆]效果限定词并入编号模式（主行"①的怪兽效果"、灵摆行"①的灵摆效果"），
    并补区域级卡名频率（key 0，主行 plain/怪兽 + 灵摆行灵摆）。
    """
    result = {}
    # P27: HARD_OPT_PER_EFFECT_SELECTIVE——单个/多个编号单向频率限制
    #（含「卡名」前缀 + [怪兽|灵摆]限定；"①②的效果" / "①的怪兽效果" / "②的灵摆效果"）
    m = re.search(r'(?:这个卡名的|「[^」]+」的)([①-⑳]+)的?(?:怪兽|灵摆)?效果1回合只能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P27: HARD_OPT_PER_EFFECT——支持带「的」和不带「的」两种变体（含怪兽/灵摆限定）
    m = re.search(r'(?:这个卡名的|「[^」]+」的)([①-⑳]+)的?(?:怪兽|灵摆)?效果1回合各能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT
    # P54-FIX-5: SHARED_OPT——"这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    m = re.search(r'(?:这个卡名的|「[^」]+」的)([①-⑳]+)的?(?:怪兽|灵摆)?效果1回合只能有1次使用其中任意1个', text)
    if m:
        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.SHARED_OPT
            result[-num] = shared_group
    # 决斗条件限制——"这个卡名的①的效果在...决斗中才能使用1次"
    m = re.search(r'(?:这个卡名的|「[^」]+」的)([①-⑳]+)的?(?:怪兽|灵摆)?效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('①') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL
    # 区域级卡名频率（key 0 = 该区域全部效果）："这个卡名的/「XX」的[怪兽|灵摆]效果1回合只能
    # 使用1次"。主行=plain/怪兽效果，灵摆行=灵摆效果（按调用区域文本自然区分）。框架 §2.4 分区
    # 频率。key 0 由 _apply_selective_hard_opt 应用到未被编号选择性命中的全部效果。
    # 2026-08-14 修复：主行卡名频率此前被 _filter_psct_notes 整句剥离丢失（~519 张），现正确落地。
    m = re.search(r'(?:这个卡名的|「[^」]+」的)(?:怪兽|灵摆)?效果1回合只能使用1次', text)
    if m:
        result[0] = FrequencyRestriction.HARD_OPT_CARDNAME
    # 2026-08-16 全池审计#3: 频率前导句（首个"①："前）里所有编号效果频率变体。
    # 补 逗号分隔（月之守卫者"这个卡名的①的方法的特殊召唤1回合只能有1次，②的效果1回合只能使用1次"）
    # 与 "只能"变体（星圣暴风"「XX」的①的效果在决斗中只能使用1次"——旧模式只认"才能"）。
    _pre = re.split(r'[①-⑳]：', text)[0]
    for _m in re.finditer(r'([①-⑳]+)的?(?:怪兽|灵摆)?效果(?:1回合(?:只能|各能)使用1次|在[^。，\n]*?决斗中(?:才|只)能使用1次)', _pre):
        for _ch in _m.group(1):
            _num = ord(_ch) - ord('①') + 1
            if '各能' in _m.group(0):
                result[_num] = FrequencyRestriction.HARD_OPT_PER_EFFECT
            elif '决斗中' in _m.group(0):
                result[_num] = FrequencyRestriction.HARD_OPT_DUEL
            else:
                result[_num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    return result


def _apply_selective_hard_opt(effects: List[EffectMeta], selective_map: Dict[int, FrequencyRestriction],
                              numbered_effect_ids: Optional[Dict[int, List[int]]] = None
                              ) -> tuple[Dict[int, FrequencyRestriction], Dict[int, int]]:
    """返回 (freq_map, shared_map)：effect_id → 频率声明 / 互斥组id。

    P54-FIX-5: 同时处理SHARED_OPT互斥组（返回 shared_map 供末端同步为 shared_effect_ids）
    2026-08-12 统一：编号声明按 numbered_effect_ids 展开——"①②"覆盖①的全部bullet + ②自身，
    修复 CHOOSE_ONE bullet 拆分后编号错位导致②被排除在共享组外的问题。
    纯函数：不写 effects 的 _freq_decl/_shared_opt_group_id 槽，由调用方在构造原子时合并消费。
    """
    freq_map: Dict[int, FrequencyRestriction] = {}
    shared_map: Dict[int, int] = {}
    if not selective_map:
        return freq_map, shared_map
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
            freq_map[eff.id] = FrequencyRestriction.SHARED_OPT
            if shared_group_id is not None:
                shared_map[eff.id] = shared_group_id
        else:
            freq_map[eff.id] = freq

    # 区域级卡名频率（key 0）：应用于该区域未被编号选择性命中的全部效果。
    # HARD_OPT_CARDNAME(×1.0) 为最严标准频率，min 规则下恒为约束（FREQUENCY 表无低于 1.0 值）。
    # 已命中编号选择性声明的效果保留其编号频率（更具体，不覆盖）。
    zone_freq = selective_map.get(0)
    if zone_freq is not None:
        for eff in effects:
            if eff.id not in target_ids:
                freq_map[eff.id] = zone_freq
    return freq_map, shared_map
