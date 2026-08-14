"""_cardlevel_restriction — Extract card-level USE_RESTRICTION declarations."""
import re
from typing import List
from model.card import Card, EffectMeta, TriggerCondition

T = TriggerCondition


def _extract_cardlevel_use_restriction(card: Card, effects: List[EffectMeta]) -> List[EffectMeta]:
    """§2.4.1.5(框架行1412): 卡级'这张卡不能作为[X]素材'独立声明的补救提取。

    这类声明是卡级规则(独立句,常位于编号效果前),在 _strip_preamble /
    _filter_psct_notes 的剥离/过滤中可能被连带移除(如机关重联"这张卡不能
    作为连接素材"被频率句剥离贪婪吞掉)。若 effects 里尚无 USE_RESTRICTION,
    从原文扫描并以主语约束(只认"这张卡/此卡/本卡")补一个独立 effect。
    """
    if any(e._trigger_condition == T.USE_RESTRICTION for e in effects):
        return effects
    original = (card.cdesc or '').strip()
    if not original:
        return effects
    # §2.4.1.5(行1412/1414-1418): 主语须是"这张卡/此卡/本卡",中间允许
    # "在X召唤的回合"/"不用...召唤"/"不能解放，也"等修饰,关键词"素材"
    # 前允许"召唤的"。覆盖卡级声明变体(机块/尘妖/寝青蛙/疾行机人等系列)。
    pattern = re.compile(
        r'(?:这张卡|此卡|本卡)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,40})?'
        r'不能(?:作为|当作)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,20}?)'
        r'(?:同调|融合|超量|链接|连接|XYZ|仪式)[^。①②③④⑤⑥⑦⑧⑨⑩\n]*素材')
    for m in pattern.finditer(original):
        seg = m.group(0)
        # 排除"这张卡...的怪兽...不能作为"主语转折(限制的是特召出的别的怪兽)
        if re.search(r'(?:这张卡|此卡|本卡)[^。\n]*?的怪兽[^。\n]*?不能(?:作为|当作)', seg):
            continue
        next_id = max([e.id for e in effects], default=0) + 1
        _eff = EffectMeta(
            id=next_id,
            effect_text=seg + '。',
            spell_speed=0,
        )
        _eff._trigger_condition = T.USE_RESTRICTION
        return effects + [_eff]  # 返回新列表，不改传入 effects
    return effects
