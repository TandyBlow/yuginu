"""_resolve_besides — "此外"分段与细化逻辑 (从 _segment_group.py 拆出)"""

import re
from typing import List


def _resolve_besides_segments(text: str, segments: List[str]) -> List[str]:
    """无编号时尝试"此外"分段。

    若初始分段已含编号标记，原样返回。
    否则对原文按"此外"切分，检测前导是否为cost-only preamble，
    并对含混合IGNITION+TRIGGER的句子进行细化拆分。
    """

    # 已有编号分段 → 保持原样
    if any(re.match(r'[①-⑳][：:]', s) for s in segments):
        return segments

    # re.split 在无匹配时返回 [text]（非空列表），故不依赖 not segments
    parts = re.split(r'此外[，。]', text)
    if len(parts) <= 1:
        return segments

    # P??-FIX: 检查"此外"前的部分是否仅为发动cost/条件（无实际效果动作）
    # 若仅含cost动作+才能发动，且无效果结果关键词，则合并为一个效果
    # 典型：烈焰加农炮-三叉戟式(21420702) — "把自己场上XX送去墓地才能发动。此外，..."
    _pre_text = parts[0].strip()

    # cost-only sentence patterns: actions that affect the player's own cards as activation cost
    _cost_action_re = re.compile(
        r'(?:支付[^。]*?基本分'
        r'|(?:把|让|将)自己[^。]*?(?:送去墓地|解放|除外|丢弃|破坏|回到|支付)'
        r'|(?:把|让|将)(?:自己)?[^。，]*?(?:手卡|卡组|墓地)[^。，]*?(?:送去墓地|解放|除外|丢弃|破坏|回到|支付)'
        r'|从(?:自己)?[^。]*?(?:手卡|卡组|墓地|场上)[^。]*?(?:送去墓地|解放|除外|丢弃|破坏|支付|回到)'
        r')'
    )

    # effect result keywords: actions that target opponent or generate advantage
    _effect_action_re = re.compile(
        r'(?:给与[^。]*?(?:对方|对手)'
        r'|(?:对方|对手)[^。]*?(?:破坏|除外|丢弃|抽|特殊召唤|无效|加入)'
        r'|抽[卡\d]|加入手卡'
        r'|特殊召唤[^。，]*?$'
        r')'
    )

    _is_preamble = (
        bool(re.search(r'才能发动[。，]?\s*$', _pre_text))
        and bool(_cost_action_re.search(_pre_text))
        and not _effect_action_re.search(_pre_text)
    )

    if _is_preamble:
        return [text.strip()]  # 合并所有部分为一个效果

    segments = [p.strip() for p in parts if p.strip()]

    # P??-FIX: Split "此外" segments containing mixed IGNITION + TRIGGER
    # sentences (e.g. "1回合1次，LP恢复。场上...的场合，效果。")
    _refined = []
    for seg in segments:
        subs = [s.strip() for s in seg.split('。') if s.strip()]
        if len(subs) > 1:
            # Detect independent IGNITION sentence followed by TRIGGER sentence
            split_indices = set()
            for i in range(len(subs) - 1):
                if ('1回合1次' in subs[i] and '的场合' in subs[i+1]
                    and not subs[i+1].startswith('这个效果')
                    and not subs[i+1].startswith('那个效果')
                    # Don't split when the '的场合' clause is a conditional branch
                    # checking the result of the preceding action (e.g.
                    # '翻开的卡之中有...的场合' after a '翻开' action).
                    # These are part of the same IGNITION effect, not
                    # independent TRIGGER effects.
                    and not (
                        '翻开' in subs[i]
                        and subs[i+1].startswith('翻开的卡')
                        and '之中' in subs[i+1]
                    )):
                    split_indices.add(i)
            if split_indices:
                current = subs[0]
                for i in range(1, len(subs)):
                    if i - 1 in split_indices:
                        _refined.append(current)
                        current = subs[i]
                    else:
                        current += '。' + subs[i]
                _refined.append(current)
                continue
        _refined.append(seg)
    return _refined
