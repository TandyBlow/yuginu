"""_extract — 由 cost_extractor.py 拆出"""


import re
from model.card import CostAtom, ThresholdConvergeInfo
from ._estimates import _estimate_tributes_for_threshold, _TYPE_TO_STAT_FUNC

def _extract_threshold_costs(text):
    costs = []
    # P53-ARCH-6: COST_TRIBUTE_THRESHOLD——阈值型解放成本
    # 使用简化但鲁棒的匹配：在解放语境中寻找大数值(4+位)后面跟"以上"/"为止"
    # 对于等级阈值，使用更宽松的匹配(等级通常为个位数)
    # 模式1: "解放怪兽直到攻击力·守备力合计变成10000以上为止"
    # 模式2: "攻击力·守备力合计直到10000以上为止把自己场上怪兽解放"
    #
    # 语境修正（P2-CVT-FIX）: 仅"解放"动作是阈值成本，排除"丢弃/送去墓地"等非解放动作。
    # 旧条件 ('解放' in text or '把' in text) 把"把等级合计直到8以上的手卡机械族怪兽丢弃"误判为解放成本。
    _is_tribute_ctx = ('解放' in text) and not ('丢弃' in text or '送去墓地' in text or '送入墓地' in text)
    thresh_match = re.search(
        r'(?:攻击力|守备力|ATK|DEF).{0,30}?(?:合计|之和)?.{0,20}?(\d{4,})(?:以上|为止)', text)
    if not thresh_match:
        # 等级阈值：等级数值通常较小，用不同的匹配策略
        thresh_match = re.search(
            r'等级.{0,20}?(?:合计|之和)?.{0,15}?(\d+)(?:以上|为止)', text)
    if thresh_match:
        threshold_val = int(thresh_match.group(1))
        if threshold_val > 0 and _is_tribute_ctx:  # 有效阈值且在解放语境中
            # 推断threshold_type
            if '攻击力' in text and '守备力' in text:
                th_type = "ATK_DEF_SUM"
            elif '等级' in text:
                th_type = "LEVEL_SUM"
            elif '守备力' in text:
                th_type = "DEF_SUM"
            else:
                th_type = "ATK_SUM"
            n_exp = _estimate_tributes_for_threshold(threshold_val, th_type)
            sf_name = _TYPE_TO_STAT_FUNC.get(th_type, th_type)  # spec 风格 stat_func 名
            tc_info = ThresholdConvergeInfo(
                threshold_type=th_type,
                threshold_value=threshold_val,
                stat_function=sf_name,
                stat_pool_source="FIELD",
                stat_pool_scope="OWN_FIELD_MONSTER",
                N_expected=n_exp,
            )
            # P53-ARCH-6-SPEC: 按公式计算 availability_factor 和 condition_rarity_penalty
            # availability_factor = 0.85 × min(1.0, N/avg_field_monsters)  默认avg_field_monsters=5
            # condition_rarity_penalty = 0.15 + 0.05 × floor(N/2)
            av = 0.85 * min(1.0, n_exp / 5.0)
            rp = 0.15 + 0.05 * (n_exp // 2)
            costs.append(CostAtom(type="COST_TRIBUTE_THRESHOLD", quantity=1,
                                 availability_factor=av, condition_rarity_penalty=rp,
                                 threshold_converge=tc_info))
            has_threshold_cost = True
    else:
        # P45-GAP-4: COST_TRIBUTE_VARIABLE——等级解放但无具体数字阈值
        # 如"等级合计直到变成仪式召唤的怪兽的等级以上为止，把自己的手卡·场上的怪兽解放"
        # N_expected = ceil(target_ritual_level / expected_field_monster_level)，默认中位数4
        # 若文本含"解放" + "等级合计/等级以上"且未匹配数字阈值 → 变解放成本
        var_match = re.search(
            r'等级合计.{0,30}以上为止.{0,20}解放', text)
        if var_match and _is_tribute_ctx:
            # 目标等级：尝试从"仪式召唤的怪兽的等级"提取目标等级（如 Lv8→8）
            target_lv = 8  # 默认仪式目标等级（框架 §3.2.2 例）
            tl_match = re.search(r'等级(?:为|是)?(\d+)', text)
            if tl_match:
                target_lv = int(tl_match.group(1))
            n_exp = max(1, (target_lv + 3) // 4)  # ceil(target/4)，默认场上等级中位数4
            costs.append(CostAtom(type="COST_TRIBUTE_VARIABLE", quantity=n_exp,
                                 availability_factor=0.85 * min(1.0, n_exp / 5.0),
                                 condition_rarity_penalty=0.15 + 0.05 * (n_exp // 2)))

    # P53-ARCH-6: COUNT_MULTIPLY——数量×系数阈值检测
    # 模式: "墓地的爬虫类族怪兽数量×500" → 数量×系数≥X
    # ⚠️ 仅在cost语境中匹配（有解放/支付等关键词），避免误匹配ATK增益描述或
    # LP伤害计算（如"对方手卡数量×300伤害"）被当作cost。
    # 注意：不能仅用"才能发动"作为语境判定，因为"数量×N伤害"在才能发动之后
    # 的效果文本中也会被误匹配（如卡片7102732效果③）。
    count_multiply_match = re.search(r'(\S+?)数量×?(\d+)', text)
    if count_multiply_match and ('解放' in text or '支付' in text):
        count_desc = count_multiply_match.group(1)
        coefficient = int(count_multiply_match.group(2))
        # 期望 N_expected = ceil(阈值总量 / coefficient)
        # 假设默认阈值总量为5000 LP的价值量
        th_type = "COUNT_MULTIPLY"
        tc_info = ThresholdConvergeInfo(
            threshold_type=th_type,
            threshold_value=coefficient,
            stat_function="count_x_coefficient",
            stat_pool_source="GY",
            stat_pool_scope=count_desc.strip("「」'"),
            N_expected=_estimate_tributes_for_threshold(coefficient, th_type),
        )
        costs.append(CostAtom(
            type="COST_TRIBUTE_THRESHOLD", quantity=1,
            availability_factor=0.70, condition_rarity_penalty=0.25,
            threshold_converge=tc_info,
        ))
        has_threshold_cost = True

    return costs


def _extract_material_costs(text):
    costs = []
    # ===== 素材消耗cost（融合/同调/超量/链接素材） =====
    # 从效果文本中提取融合/同调/超量/链接召唤的素材消耗信息
    # 用于 FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON 等正规召唤的素材成本建模
    # P63-FIX: 仅当召唤关键词在cost语境中出现时才提取素材消耗cost。
    # 当召唤关键词出现在"才能发动"之后（效果描述部分）时，素材消耗是效果输出的一部分，
    # 不应重复计为cost（如"为同调素材作同调召唤"效果本身即为同调召唤）。
    if ('融合召唤' in text or '同调召唤' in text or '超量召唤' in text or '链接召唤' in text or '连接召唤' in text) \
       and '无视召唤条件' not in text:

        # P63-FIX: 当"才能发动"在文本中时，检查召唤关键词是否出现在cost部分
        _skip_material_cost = False
        if '才能发动' in text:
            _cost_before = text.split('才能发动', 1)[0]
            _summon_in_cost = any(kw in _cost_before for kw in ['融合召唤', '同调召唤', '超量召唤', '链接召唤', '连接召唤'])
            if not _summon_in_cost:
                _skip_material_cost = True
        else:
            # 无"才能发动"时，整个文本是效果描述，素材消耗是效果输出的一部分而非cost
            _skip_material_cost = True

        if not _skip_material_cost:
            # 判断素材来源和数量
            # 默认：手卡·场上各1只（总和2只）
            has_hand = '手卡' in text
            has_field = '场上' in text
            has_deck = '卡组' in text

            # 提取素材数量
            qty_match = re.search(r'(?:作为素材|把)(?:自己|对方)?(?:的)?(?:手卡·场上|手卡|场上).{0,5}(?:的)?(?:\d+)只?', text)
            qty = 2  # 默认2只
            if qty_match:
                num_m = re.search(r'(\d+)只', qty_match.group())
                if num_m:
                    qty = int(num_m.group(1))
            elif re.search(r'1只', text):
                qty = 1
            elif re.search(r'2只|两只', text):
                qty = 2
            elif re.search(r'3只|三只', text):
                qty = 3

            # 单独'从手卡'或'从场上'模式
            if has_deck:
                # 从卡组取素材 → 素材消耗扣分减半（对应penalty中量减半）
                if '手卡' in text:
                    # 手卡+卡组素材
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_HAND" if '融合' in text else "COST_SYNCHRO_MATERIAL_HAND",
                                         quantity=max(1, qty // 2),
                                         availability_factor=0.70, condition_rarity_penalty=0.15))
                if '场上' in text:
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_FIELD" if '融合' in text else
                                           ("COST_SYNCHRO_MATERIAL_FIELD" if '同调' in text else
                                            "COST_LINK_MATERIAL_FIELD" if ('链接' in text or '连接' in text) else "COST_FUSION_MATERIAL_FIELD"),
                                         quantity=max(1, qty // 2),
                                         availability_factor=0.65, condition_rarity_penalty=0.20))
                if not has_hand and not has_field:
                    # 仅从卡组取素材
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_DECK",
                                         quantity=qty,
                                         availability_factor=0.50, condition_rarity_penalty=0.30))
            else:
                # 正常素材消耗
                if has_hand:
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_HAND" if '融合' in text else "COST_SYNCHRO_MATERIAL_HAND",
                                         quantity=qty // 2 if has_field else qty,
                                         availability_factor=0.85, condition_rarity_penalty=0.10))
                if has_field:
                    cost_type = "COST_FUSION_MATERIAL_FIELD"
                    if '同调' in text:
                        cost_type = "COST_SYNCHRO_MATERIAL_FIELD"
                    elif '超量' in text:
                        cost_type = "COST_XYZ_MATERIAL_FIELD"
                    elif '链接' in text or '连接' in text:
                        cost_type = "COST_LINK_MATERIAL_FIELD"
                    costs.append(CostAtom(type=cost_type,
                                         quantity=qty // 2 if has_hand else qty,
                                         availability_factor=0.75, condition_rarity_penalty=0.15))
                if not has_hand and not has_field:
                    # 未指定来源，默认场上
                    cost_type = "COST_FUSION_MATERIAL_FIELD"
                    if '同调' in text:
                        cost_type = "COST_SYNCHRO_MATERIAL_FIELD"
                    elif '超量' in text:
                        cost_type = "COST_XYZ_MATERIAL_FIELD"
                    elif '链接' in text or '连接' in text:
                        cost_type = "COST_LINK_MATERIAL_FIELD"
                    costs.append(CostAtom(type=cost_type,
                                         quantity=qty,
                                         availability_factor=0.75, condition_rarity_penalty=0.15))

    return costs
