"""_effect_seq — "再" disambiguation, PASSIVE implicit, ConditionalEnhancement,
ConditionalEffectAmplification, "那之后", implicit sequential dependency"""
import re
from typing import Optional
from model.card import (
    Card, EffectMeta, TriggerCondition, ConditionalEffectAmplification,
    AmplificationCondition, AmplificationConditionType, SummonOrigin,
)
T = TriggerCondition
from parser.atom_extractor import extract_atoms
from probability_tables import estimate_P_material
from ._post_amplification import extract_conditional_amplification

def _disambiguate_sequential(eff: EffectMeta, card: Card, text: str, eid: int) -> None:
    """Handle sequential/conditional text patterns: 再 disambiguation,
    PASSIVE implicit, ConditionalEnhancement, ConditionalEffectAmplification,
    那之后 splitting, implicit sequential dependency."""

    # P21-P22: "再"语义消歧——"用X为素材的场合，再"=素材条件附加（非时序依赖）
    if '再' in text:
        prefix = text.split('再')[0]
        if re.search(r'用.{0,30}为素材', prefix):
            eff.no_sequential_discount = True  # 素材条件附加→"再"不触发时序依赖折扣
        elif re.search(r'这个效果的发动时.{0,30}的场合', prefix):
            eff.no_sequential_discount = True  # 发动时状态条件附加→"再"不触发时序依赖折扣

        # P22: "再"后接"可以"→后段原子选发（is_mandatory=False）
        post_text = text.split('再', 1)[1] if '再' in text else ''
        if '可以' in post_text:
            # P??-FIX(91434208): 排除多段攻击模式——"再N次可以[继续]攻击"中的
            # "再"表示"再次/追加"（语意单原子），而非独立效果分隔。
            # 若"再"后接数字+次+可以+攻击，说明是 MULTI_ATTACK 原子的一部分，
            # 不应触发 P22 分离逻辑（否则 post_text 无"再"前缀无法匹配 MULTI_ATTACK）。
            if re.search(r'再.{0,5}(?:\d+|[一二两三四五六七八九十百])(?:次|回|度).{0,20}(?:可以|能).{0,15}(?:继续攻击|攻击)', text):
                pass
            else:
                # extract_atoms 已在模块顶部导入，此处使用模块级绑定
                pre_text = text.split('再')[0]
                pre_atoms = extract_atoms(pre_text, card)
                post_atoms = extract_atoms(post_text, card)
                for a in post_atoms:
                    a.is_mandatory = False
                eff.atoms = pre_atoms + post_atoms

    # P53-FIX-2: PASSIVE隐式出场条件——"这个方法特殊召唤的这张卡的XX变成N"
    from parser.atom_missing import _detect_passive_implicit_summon_condition
    if _detect_passive_implicit_summon_condition(text):
        eff._trigger_condition = T.PASSIVE
        eff.spell_speed = 0
        eff.is_mandatory = True
        eff.summon_origin_requirement = SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE

    # §2.6 规则6: ConditionalEnhancement——"用X为素材的场合，再Y"
    # 将"再"之后的效果标记为素材条件增强
    m = re.search(r'用(.+?)为素材(?:作(?:融合|同调|链接|超量|仪式)召唤)?的场合[,，]再(.+)', text)
    if m:
        # extract_atoms 已在模块顶部导入
        # 从"再Y"部分提取增强原子
        zaipart = m.group(2).strip()
        amplified_atoms = extract_atoms(zaipart, card)
        if eff.conditional_enhancement is None:
            mat_cond_text = m.group(1)
            ca = ConditionalEffectAmplification(
                base_atoms=eff.atoms.copy(),
                amplification_condition=AmplificationCondition(
                    condition_text=mat_cond_text,
                    condition_type=AmplificationConditionType.MATERIAL_CONDITION,
                    P_condition_met=estimate_P_material(mat_cond_text, None),
                    is_per_activation=False,  # 召唤时一次性判定
                ),
                amplification_condition_text=mat_cond_text,
                amplified_atoms=amplified_atoms,
                P_amplification_condition_met=estimate_P_material(mat_cond_text, None),
            )
            eff.conditional_enhancement = ca
            eff.conditional_amplification = ca

    # P55-ARCH-4 规则11: ConditionalEffectAmplification提取
    # 优先级4（最低）：检测"对方场上/自己墓地有X存在的场合，那些Y"模式
    # 仅当未匹配更高优先级的条件结构时触发
    extract_conditional_amplification(eff, card)

    # §2.6 规则5a/规则10: "那之后，可以"——后段可选（必发/选发混合语义）
    # 拆分前段（必发）和后段（选发）原子，各自赋予对应的is_mandatory
    m = re.search(r'那之后[,，]可以(.+?)(?:。|$)', text)
    if m:
        post_text = m.group(1).strip()
        pre_text = text[:m.start()].strip()
        # extract_atoms 已在模块顶部导入
        pre_atoms = extract_atoms(pre_text, card)
        post_atoms = extract_atoms(post_text, card)

        for a in post_atoms:
            a.is_mandatory = False
            # §2.6 规则5a/规则10: 可选后续——后段原子 ×0.5（可选性折扣，玩家50%场景选择执行）
            a.base_value *= 0.5
            # §2.6 规则5c: 时序依赖——"那之后"后段原子 ×0.85
            a.sequential_dependency_discount = 0.85

        eff.atoms = pre_atoms + post_atoms

    # §2.6 规则5b: "那之后，"（无"可以"）——全必发语义（新增·P19修复）
    # 前后两段均必发，但后段仍受 §2.6 规则5c 的时序依赖折扣 ×0.85
    m = re.search(r'那之后[,，]([^。]*)', text)
    if m and '可以' not in m.group(1):
        post_text = m.group(1).strip()
        pre_text = text[:m.start()].strip()
        # extract_atoms 已在模块顶部导入
        pre_atoms = extract_atoms(pre_text, card)
        post_atoms = extract_atoms(post_text, card)

        for a in post_atoms:
            a.is_mandatory = True  # 规则5b: 后段必发（无"可以"）
            # §2.6 规则5c: 时序依赖——后段仍 ×0.85（前段被无效则后段完全不发）
            a.sequential_dependency_discount = 0.85

        eff.atoms = pre_atoms + post_atoms

    # §2.6 规则5c-2: 隐式时序依赖检测（P21修复）
    # 检测模式：atom[i].type ∈ REMOVAL 且 atom[i+1].type ∈ {LP_DAMAGE, LP_DAMAGE_EQUAL_TO_ATK}
    # 且后段文本含指代（"那只怪兽"/"那些卡"/"那张卡"）
    # 不排除含"那之后"的文本：显式5a/5b分支已对后段原子赋0.85，
    # 此处靠 sequential_dependency_discount == 1.0 守卫避免双重折扣；
    # 未匹配显式分支的"那之后"文本仍可获隐式检测，不会被错误排除
    _REMOVAL_TYPES = {"DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY", "SPIN", "TRIBUTE", "DESTROY_MASS", "BOUNCE_MASS", "BANISH_FACEDOWN", "SPIN_TO_BOTTOM"}
    _LP_TYPES = {"LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK"}
    _PRONOUN_RE = re.compile(r'(?:那只怪兽|那些卡|那张卡|那只|那些|那张)')

    for i in range(len(eff.atoms) - 1):
        if eff.atoms[i].type in _REMOVAL_TYPES and eff.atoms[i+1].type in _LP_TYPES:
            if eff.atoms[i+1].sequential_dependency_discount == 1.0:
                if _PRONOUN_RE.search(text):
                    eff.atoms[i+1].sequential_dependency_discount = 0.85
