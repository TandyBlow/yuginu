"""_removal — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _extract_removal(atoms: list[AtomEffect], text: str, is_negate: bool, card: Card, condition_text: str = ""):
    """提取去除型原子效果"""
    if is_negate:
        return
    _protect_match = re.search(r'(?:不会|不能|免疫|免受|防止)[^。，；\n]{0,10}(?:破坏|除外|回到|解放)', text)
    if _protect_match:
        # P??-FIX: "不能把XX除外/破坏" 是封锁限制效果（LOCK），非去除动作。
        # 例如「青眼究极灵龙」①: "对方不能把自己墓地的卡除外"
        # — 此效果限制对方墓地除外行为，而非执行除外动作。
        # 由 _extract_lock 创建对应 LOCK_* 原子。
        return
    scopes = extract_scope(text, card)
    if re.search(r'里侧表示.{0,8}除外', text):
        atoms.append(AtomEffect(type="BANISH_FACEDOWN", base_value=3.2, scopes_groups=scopes))
    elif re.search(r'除外(?!.*无效)', text):
        # PXX-FIX: 排除自身惩罚性除外（如"这个效果适用召唤的怪兽在下个回合的结束阶段除外"）
        # 特征：被动语态（无"把/将"前置）+ 时间延迟 + 对象为自身怪兽 → 非正面去除
        # P??-FIX: 排除主动取对象·除外——「以...为对象才能发动。那只怪兽...除外」为主动取对象效果，
        # 非被动惩罚性除外。condition_text中的"以...为对象"从句标记了主动取对象行为。
        if (not re.search(r'(?:把|将).{0,20}除外', text) and
            re.search(r'(?:回合|自己|这张卡|自己的).{0,40}除外', text) and
            not re.search(r'对方.{0,10}(?:场上|手卡|墓地|卡组|除外)', text) and
            # P??-FIX: 排除相互除外——"和场上的这张卡...除外"等句式
            # 表示自身与对方怪兽同时被除外，属于主动效果，非惩罚性除外
            not re.search(r'[和与].{0,10}?这张卡.{0,30}除外', text) and
            # P??-FIX: 排除主动选择·除外——「选择...除外」为主动取对象去除，非惩罚性
            not re.search(r'(?:选择|选).{0,15}除外', text) and
            # P??-FIX: 排除主动取对象·除外——「以...为对象」从句标记主动取对象行为，
            # 非被动惩罚性除外。此模式在condition_text中，effect_text不包含该从句。
            not (condition_text and re.search(r'以.{0,60}为对象', condition_text))):
            # P66-FIX-2: BANISH_SELF — 自身除外作为效果结果（非cost）
            # 当效果使卡自身除外时（如"发动后这张卡除外"、"这张卡从场上离开的场合除外"），
            # 创建BANISH_SELF原子用于ICP频率封顶（×1.0）。
            # 排除相互除外（和对方卡一起除外），此时BANISH_SELF是代价而非纯负面。
            # 2026-09-30 全池审计: 除外紧跟"的/数量"是回指修饰语（"除外的那只怪兽"
            # "除外数量的数值"——回指cost剥除后的除外动作），非动作本身，跳过。
            _m_selfbanish = re.search(r'(?:这张卡|此卡|(?:选择|选)的?|那只|那些|那张|自己(?:的)?(?:墓地|场上|手卡|卡组)).{0,40}除外', text)
            if (_m_selfbanish
                    and '才能发动' not in text.split('除外', 1)[0]
                    and not re.match(r'(?:的|数量)', text[_m_selfbanish.end():_m_selfbanish.end() + 2])):
                _is_mutual_banish = bool(
                    re.search(r'(?:对方|对手)', text)
                    and re.search(r'[和与].{0,15}(?:这张卡|此卡).{0,30}除外', text)
                )
                if not _is_mutual_banish:
                    atoms.append(AtomEffect(type="BANISH_SELF", base_value=-2.0, target_owner=TargetOwner.OWN))
        else:
            qty_all = 3 if '全部' in text else 1
            atoms.append(AtomEffect(type="BANISH", base_value=2.5, quantity=qty_all, scopes_groups=scopes))
    elif re.search(r'破坏(?!.*无效)', text):
        if re.search(r'双方.{0,10}(?:全部|所有|破坏)', text):
            destroy_target_owner = TargetOwner.BOTH
        elif re.search(r'自己场上.{0,10}破坏', text):
            destroy_target_owner = TargetOwner.OWN
        else:
            destroy_target_owner = TargetOwner.OPPONENT
        if re.search(r'被.{0,10}破坏', text):
            active_destroy = re.search(r'(?<!被)(?:选|选择|把|将|那些|那张|对方场上|自己场上).{0,10}破坏', text)
            if active_destroy:
                atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, target_owner=destroy_target_owner))
            elif re.search(r'[。！？]\s*破坏', text):
                if '全部' in text:
                    atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
                else:
                    is_resp = bool(re.search(
                        r'(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                    atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp, target_owner=destroy_target_owner))
            elif re.search(r'(?:场合|时)[。，]?\s*这张卡破坏(?!\s*(?:对方|那只|那些|场上))', text):
                pass
            else:
                # P??-FIX: 纯被动"被...破坏"条件句不计入DESTROY原子
                # 仅当存在主动破坏表述时才添加DESTROY
                if re.search(r'(?:把|将|选|选择|那只|那些|这张|对方|场上).{0,20}破坏', text):
                    if '全部' in text:
                        atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
                    else:
                        is_resp = bool(re.search(
                            r'(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                        atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp, target_owner=destroy_target_owner))
                # P??-FIX: 被动"被破坏"旧卡语境——当"被破坏"指代他者怪兽（非"这张卡"），
                # 且无主动破坏关键词时，匹配为旧卡被动语态的他者去除效果
                # 框架§3.2.1 F·P48-FIX-6仅禁止从"这张卡被破坏"等自毁触发语境提取DESTROY原子
                elif '这张卡' not in text:
                    if '全部' in text:
                        atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
                    else:
                        atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, target_owner=destroy_target_owner))
        else:
            if '全部' in text:
                atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
            else:
                is_resp = bool(re.search(
                    r'(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp, target_owner=destroy_target_owner))
    if re.search(r'(?:(?:把|将|选).{0,30}作为.{0,30}超量素材|(?:在.{0,10}下面重叠|重叠在.{0,10}下面|下面重叠)|叠放|叠光|attach\s+.*(?:as|to)\s+.*Xyz\s+Material|エクシーズ素材とする|(?<!可以)作为.{0,30}超量素材)', text, re.IGNORECASE):
        # 从手卡/墓地叠放作为超量素材（ATTACH_FROM_HAND/GY）
        if re.search(r'手卡|手牌', text):
            atoms.append(AtomEffect(type="RECOVER_TO_FIELD", base_value=0.8, source_locations={"HAND"}))
        elif re.search(r'墓地', text):
            atoms.append(AtomEffect(type="RECOVER_TO_FIELD", base_value=0.8, source_locations={"GY"}))
        else:
            atoms.append(AtomEffect(type="RECOVER_TO_FIELD", base_value=0.8))
    # TRANSFER_MATERIAL: 超量素材转移（怪兽之间移动超量素材，无把/将前缀）
    # e.g. "那之内的1只的1个超量素材作为另1只的超量素材"
    # 与上方ATTACH模式不同：主语（超量素材）在"作为"之前，无把/将
    elif re.search(r'(?:超量素材|素材).{0,30}作为.{0,30}超量素材', text):
        atoms.append(AtomEffect(type="TRANSFER_MATERIAL", base_value=1.5))
    elif re.search(r'(?:回到(?:持有者|对方)?卡组|返回(?:持有者|对方)?卡组)', text):
        atoms.append(AtomEffect(type="SPIN", base_value=1.8))
    elif '回到持有者手卡' in text and '对方' in text:
        if '全部' in text:
            # P51-FIX-1/P56: S/T-only→2.5, Monster-only→3.0, S/T+Monster→5.0, Pendulum→+2 additive
            if re.search(r'魔法.{0,3}陷阱', text) and not re.search(r'怪兽', text):
                qty = 2.5  # S/T常里侧不可见
            elif re.search(r'场上的卡', text) or (re.search(r'魔法.{0,3}陷阱', text) and re.search(r'怪兽', text)):
                qty = 5.0  # S/T+Monster混合（"场上的卡"含两者）
            else:
                qty = 3.0  # Monster-only
            # Pendulum +2 additive（双刻度永远在场）
            if re.search(r'灵摆', text):
                qty += 2
            # 里侧S/T弹回折扣：scope含SPELL/TRAP且无"表侧表示"限定→S/T部分×0.7
            _has_st = re.search(r'魔法.{0,3}陷阱', text) or re.search(r'场上的卡', text)
            _has_face_up_only = re.search(r'表侧表示', text)
            if _has_st and not _has_face_up_only:
                # 对方场上的里侧S/T可重新盖放立即使用，战略价值下降30%
                # 怪兽+S/T混合时，S/T约占2/5（qty≈5时S/T≈2）
                st_share = 2.0 if qty >= 5.0 else qty * 0.4
                monster_share = qty - st_share
                qty = monster_share + st_share * 0.7
            atoms.append(AtomEffect(type="BOUNCE_MASS", base_value=3.2, quantity=qty, scopes_groups=scopes, target_owner=TargetOwner.OPPONENT))
        else:
            atoms.append(AtomEffect(type="BOUNCE", base_value=1.5, scopes_groups=scopes, target_owner=TargetOwner.OPPONENT))
    elif '解放' in text and ('对方场' in text or re.search(r'对方[^。，\n]*?场上[^。，\n]*?解放', text)):
        atoms.append(AtomEffect(type="TRIBUTE", base_value=2.5))
    # 自方解放是cost动作（献祭素材），不作负原子处理；由cost_extractor的COST_TRIBUTE路径处理
    # 例外：若文本不含代价边界词（才能发动/的场合）且包含正向产出原子，跳过负面TRIBUTE
    # 防止自解放负原子抵消正原子导致ICP=0（如通灵外质体97342942）
    elif '送去墓地' in text and ('对方' in text or '双方' in text) and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    # P??-FIX: 照应指代 SEND_TO_GY——「那只怪兽送去墓地」「那些怪兽送去墓地」「那张卡送去墓地」等句式
    # 效果文本无「对方」但照应指代明确目标为对手怪兽（如「以那之内的1只为对象」后接「那只怪兽送去墓地」）
    # 「那张」使用卡片量词「张」而非生物量词「只」，指代被取对象的场上的卡
    elif '送去墓地' in text and re.search(r'(?:那只|那些|那张)', text) and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    # P??-FIX: 装备怪兽 SEND_TO_GY——「装备怪兽送去墓地」句式
    # 装备怪兽（通过装备效果夺取的对手怪兽）被送入墓地，是对手怪兽的去除效果（SEND_TO_GY）。
    elif '送去墓地' in text and '装备怪兽' in text and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    # P??-FIX: 自灭SEND_TO_GY——「自己场上的怪兽全部送去墓地」等自灭送墓（己方怪兽送墓，负面效果）
    # 例：溟界之虚(96433300) ②: 「爬虫类族怪兽以外的自己场上的表侧表示怪兽全部送去墓地。」
    elif '送去墓地' in text and '全部' in text and '自己场上的' in text and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=-1.0, quantity=3, target_owner=TargetOwner.OWN))
    # P??-FIX: 全场SEND_TO_GY——「场上的卡全部送去墓地」等无显式「对方」关键词的全体送墓
    # 典型：No.7 幸运条纹人(82308875) 效果①选一子项「这张卡以外的场上的卡全部送去墓地」
    # P??-FIX: 扩展匹配「场上的其他卡全部送去墓地」等变体（如卡90448279 天霆号 阿宙斯①）
    elif '送去墓地' in text and '全部' in text and re.search(r'场上的[^。，\n]*?卡|全场', text) and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0, quantity=3))
    # P??-FIX: 场上指定数量卡送去墓地——无「对方」「全部」「那只/那些」等修饰词
    # 如「场上1张卡送去墓地」「场上2张怪兽送去墓地」等
    elif '送去墓地' in text and re.search(r'场上\s*\d+\s*张', text) and '破坏' not in text:
        qty_m = re.search(r'场上\s*(\d+)\s*张', text)
        qty = int(qty_m.group(1)) if qty_m else 1
        # 解析出的具体数量折进 base（占位型"全部→3"上方分支保持扁平，P48 口径）
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0 * qty, quantity=qty))
    # P??-FIX: 自身送去墓地——"这张卡送去墓地"作为效果动作（非cost）
    # 通过"才能发动"分割后，"这张卡送去墓地"是效果执行部分，
    # 卡片从场上主动送入墓地以完成效果流程（如时间跳跃类效果）。
    elif '送去墓地' in text and re.search(r'(?:这张卡|此卡)送去墓地', text) and '不能' not in text[:20]:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=1.0, source_locations={'FIELD'}))
    # P??-FIX: mutual bounce -- when both opponent's card and this card are returned to hand
    # in the same clause (connected by a conjunction), the self-return is part of the removal,
    # not an additional penalty. Skip SELF_RETURN_TO_HAND in this case.
    # 2026-09-30 全池审计: 间隔以"怪兽"结尾=回手主语是那只怪兽而非自身
    # （幻影壁"向这张卡攻击的怪兽回到持有者手卡"曾误发 SELF_RETURN_TO_HAND(-2.5)
    # 抵死 BOUNCE(+1.3) → ICP 归零）。
    _m_selfret = re.search(r'(?:这张卡|此卡)([^。，\n]{0,10}?)(?:回到持有者手卡|返回手卡|回到手卡)', text)
    if (_m_selfret and not _m_selfret.group(1).endswith('怪兽')
            and '才能发动' not in text):
        _is_mutual_bounce = bool(
            re.search(r'(?:对方|对手)', text)
            and re.search(r'(?:[和与]).{0,15}(?:这张卡|此卡).{0,15}(?:回到持有者手卡|返回手卡|回到手卡)', text)
        )
        if not _is_mutual_bounce:
            atoms.append(AtomEffect(type="SELF_RETURN_TO_HAND", base_value=-2.5, target_owner=TargetOwner.OWN))
