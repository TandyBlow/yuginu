"""_core — 效果文本分段主函数 _segment_text (从 _segment_group.py 拆出)"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, EffectMeta,
    ConditionalEffectGrant,
    MaterialCondition, MaterialConditionType,
    TriggerCondition,
)

from .._effect import _parse_single_effect
from ._resolve_besides import _resolve_besides_segments
from ._choose_one import _parse_choose_one
from ._bullets import _parse_bullets
from parser.trigger_detector import detect_trigger

# 2026-08-11 Type2 拆分：前导固有自召句的廉价预筛（命中才调 detect_trigger 拆分）。
# "把XX送去墓地/除外/解放/祭品的场合才能/可以特殊召唤。" 等固有自召句若后接其他效果
# （如秘仪之力EX"…才能特殊召唤。这张卡特殊召唤成功时…●表：…●里：…"），整段会被判
# INHERENT_SUMMON、后续真效果继承该触发导致 timing 膨胀 → 在分段时把前导召唤句独立拆出。
_INHERENT_LEAD_RE = re.compile(
    r'(?:送去墓地|除外|解放|祭品|丢弃|回到手卡|回到卡组|重叠来(?:超量|XYZ)召唤)'
    r'[^。]{0,50}?(?:特殊召唤|超量召唤|作召唤)'
)


def _split_inherent_summon_lead(card: Card, seg: str) -> List[str]:
    """拆分前导固有自召句：`[召唤句。][后续效果…]` → [召唤句, 后续]。"""
    if '。' not in seg:
        return [seg]
    first, rest = seg.split('。', 1)
    if not rest.strip() or not _INHERENT_LEAD_RE.search(first):
        return [seg]
    if detect_trigger(first + '。', card) == TriggerCondition.INHERENT_SUMMON:
        return [first + '。', rest.strip()]
    return [seg]


# 2026-08-17 全池审计#7：无①编号整段若含声明句（SUMMON_RULE/USE_RESTRICTION/卡名替代），
# 整段被声明处理吞并 → 段内真效果句全丢（玩具骑士/垃圾王/奇迹反转士/武神降临/忘却的海底
# 神殿类）。声明原子已由 extract_declaration_atoms / _effect_init 卡级提取，此处仅剥离
# 声明句、重连其余效果句为单一效果。仅整段触发为声明类时启用（零回归面）。
_DECL_STRIP_TRIGGERS = (TriggerCondition.SUMMON_RULE, TriggerCondition.USE_RESTRICTION)
# 卡名替代句（_effect_init 同款）："卡名当作「海」使用" / "规则上也当作「同调龙」使用"
_NAME_TREATED_RE = re.compile(
    r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作「[^」]+」使用'
    r'|(?:在)?规则上也当作(?:「[^」]+」卡?[、，]?)+使用')


def _split_declaration_sentences(card: Card, seg: str) -> List[str]:
    """剥离整段中的声明句，保留其余效果句（仅整段为声明/卡名替代触发时启用）。"""
    if '。' not in seg:
        return [seg]
    if detect_trigger(seg, card) not in _DECL_STRIP_TRIGGERS and not _NAME_TREATED_RE.search(seg):
        return [seg]
    sentences = [s.strip() + '。' for s in seg.split('。') if s.strip()]
    decls, effects = [], []
    for sent in sentences:
        if detect_trigger(sent, card) in _DECL_STRIP_TRIGGERS or _NAME_TREATED_RE.search(sent):
            decls.append(sent)
        else:
            effects.append(sent)
    if not decls or not effects:
        return [seg]
    return [''.join(effects)]


def _segment_text(card: Card, text: str):
    """按编号/CHOOSE_ONE/此外分段。返回 (effects, numbered_effect_ids)。

    numbered_effect_ids: 编号效果N → 其产生的effect id列表
    （含CHOOSE_ONE bullet展开、前导固有召唤句拆分后的续段；"此外"续句归属前一个编号效果）。
    供 _apply_selective_hard_opt 按编号展开声明（如"①②共享1次"→ ①的bullet+②全部归组）。
    """

    if not text.strip():
        return [], {}

    # 1) 先按编号①-⑳切分（仅匹配带冒号的编号——避免把效果文本内的引用编号也切开）
    # 例："②：这张卡的①的方法特殊召唤时才能发动。"中的①是引用，不切开
    segments = re.split(r'(?=[①-⑳][：:])', text)
    segments = [s.strip() for s in segments if s.strip()]

    # 无编号时尝试"此外"分段
    segments = _resolve_besides_segments(text, segments)

    # 2026-08-11 Type2 拆分：前导固有自召句独立成段（防后续真效果继承 INHERENT_SUMMON 触发）
    segments = [sub for seg in segments for sub in _split_inherent_summon_lead(card, seg)]
    # 2026-08-17 全池审计#7：整段为声明触发时剥离声明句、保真效果句
    segments = [sub for seg in segments for sub in _split_declaration_sentences(card, seg)]

    if not segments and text:
        segments = [text]

    effects: List[EffectMeta] = []
    numbered_effect_ids: Dict[int, List[int]] = {}
    current_num: Optional[int] = None

    for idx, seg in enumerate(segments):
        # 记录当前编号效果（前导①-⑳标记）；无标记的续段/“此外”归属当前编号
        _num_m = re.match(r'[①-⑳][：:]', seg)
        if _num_m:
            current_num = ord(_num_m.group(0)[0]) - ord('①') + 1
        _seg_start = len(effects)

        # CHOOSE_ONE 检测："从以下选择N个...发动/适用/使用"
        # 允许"效果"缺失（"从以下选择1个"而非"从以下效果中选择1个"）
        # 允许"选择N个"与"发动/适用/使用"之间隔最多 30 字符（如霍丽苏"选择1个，把那属性...发动"）
        choose = re.search(r'从以下(?:的?效果?中?)?(?:选择|选)(\d+)个.{0,30}?(?:发动|适用|使用)', seg)

        has_bullets = bool(re.search(r'[●\*]', seg))

        if has_bullets and choose:
            bullet_effects = _parse_choose_one(card, seg, choose)
            for e in bullet_effects:
                e.id = len(effects) + 1
                effects.append(e)

        elif has_bullets:
            bullet_effects = _parse_bullets(card, seg)
            for e in bullet_effects:
                e.id = len(effects) + 1
                effects.append(e)

        else:
            # §2.6 规则8: ConditionalEffectGrant（P35新增·GAP-CRITICAL修复）
            # 检测素材条件解锁模式："这张卡有「XX」在作为超量素材的场合，得到以下效果"
            ceg_match = re.search(
                r'这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)',
                seg, re.DOTALL
            )
            if not ceg_match:
                # 日文模式
                ceg_match = re.search(
                    r'このカードが「([^」]+)」を(?:Ｘ|エクシーズ)素材としている場合、以下の効果を得る[。](.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 英文模式
                ceg_match = re.search(
                    r'If this card has "([^"]+)" as (?:Xyz )?material, it gains the following effect\. (.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 被动语态变体："持有「XX」作为超量素材的这张卡得到以下效果"
                ceg_match = re.search(
                    r'持有「([^」]+)」作为超量素材的这张卡得到以下效果[。．.](.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 融合素材条件解锁变体："这张卡有「XX」在作为融合素材的场合"
                ceg_match = re.search(
                    r'这张卡有「([^」]+)」在作为融合素材的场合[，,](.*)',
                    seg, re.DOTALL
                )
            if ceg_match:
                card_name = ceg_match.group(1).strip()
                post_text = ceg_match.group(2).strip()
                # 将"得到以下效果"之后的文本拆分为独立Effect
                granted_eff = _parse_single_effect(card, post_text, idx + 1)
                if granted_eff:
                    granted_eff.conditional_effect_grant = ConditionalEffectGrant(
                        material_condition=MaterialCondition(
                            type=MaterialConditionType.HAS_SPECIFIC_MATERIAL,
                            card_name=card_name,
                            location="ATTACHED_AS_XYZ_MATERIAL",
                            is_continuous_check=True,
                        ),
                        granted_effect_ref=granted_eff.id if granted_eff else None,
                        P_material_satisfied=0.50,  # 默认中等概率
                    )
                    granted_eff.id = len(effects) + 1
                    effects.append(granted_eff)
            else:
                e = _parse_single_effect(card, seg, idx + 1)
                if e:
                    e.id = len(effects) + 1
                    effects.append(e)

        # 记录本段产生的effect id → 当前编号效果
        if current_num is not None and len(effects) > _seg_start:
            numbered_effect_ids.setdefault(current_num, []).extend(
                range(_seg_start + 1, len(effects) + 1))

    return effects, numbered_effect_ids
