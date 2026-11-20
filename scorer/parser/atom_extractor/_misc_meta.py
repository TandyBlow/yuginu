"""_misc_meta — 由 _misc_atoms.py 拆出: 元效果/回合控制/阶段跳过"""

import re
from model.card import AtomEffect

def _extract_misc_meta(atoms: list[AtomEffect], text: str, card):
    """提取效果复制/适用、回合计算、跳过/封锁类元效果原子"""
    # EFFECT_COPY: 效果复制
    if not any(a.type == 'EFFECT_COPY' for a in atoms):
        _copy_pat = re.search(
            r'(?:得到[^。]*?相同的卡名[·・]效果|'
            r'效果[^。]*?变成[^。]*?相同的[^。]*?效果|'
            r'卡名[^。]*?效果[^。]*?变成[^。]*?相同|'
            r'效果[^。]*?变成[^。]*?效果相同|'
            r'得到相同效果)',
            text
        )
        if _copy_pat:
            atoms.append(AtomEffect(type='EFFECT_COPY', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # EFFECT_APPLY: 适用另一张卡的效果
    if not any(a.type in ('EFFECT_COPY', 'EFFECT_APPLY') for a in atoms):
        if re.search(r'发动的效果适用', text):
            atoms.append(AtomEffect(type='EFFECT_APPLY', base_value=1.8,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # TURN_COUNT_ADVANCE: 回合计算前进
    _turn_m = re.search(r'(\d+)张卡的回合计算前进(\d+)回合', text)
    if _turn_m:
        qty = int(_turn_m.group(1))
        turns = int(_turn_m.group(2))
        atoms.append(AtomEffect(type='TURN_COUNT_ADVANCE', base_value=1.0 * qty,
                                quantity=qty, data_source_layer='L0_TEXT_EXTRACTABLE'))

    # TURN_SKIP_OPPONENT: 跳过对方回合
    if not any(a.type == 'TURN_SKIP_OPPONENT' for a in atoms):
        if re.search(r'(?:跳过|跳過).{0,20}(?:对方|對手|对手).{0,10}(?:回合|ターン)', text) or \
           re.search(r'(?:对方|對手|对手).{0,10}(?:回合|ターン).{0,5}(?:跳过|跳過)', text) or \
           re.search(r'(?:把|将)回合(?:跳过|跳過|跳到|跳转).{0,60}(?:战斗阶段|バトルフェイズ)', text):
            atoms.append(AtomEffect(type='TURN_SKIP_OPPONENT', base_value=5.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_SKIP_SELF: 跳过自己回合的战斗阶段（自肃/弱点）
    # 全池审计#7: 加"对方"排除——"跳过对方的下一个战斗阶段"会误配到 自己(可选) 分支
    if not any(a.type == 'BATTLE_PHASE_SKIP_SELF' for a in atoms):
        if '对方' not in text and (re.search(r'(?:跳过|跳過).{0,20}(?:自己(?:回合)?)?.{0,5}(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:自己(?:回合)?).{0,10}(?:战斗阶段|バトルフェイズ).{0,5}(?:跳过|跳過)', text)):
            atoms.append(AtomEffect(type='BATTLE_PHASE_SKIP_SELF', base_value=-1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_LOCK_OPPONENT: 封锁对方本回合的战斗阶段
    # 全池审计#7: 补"双方...不能...战斗阶段"（异次元的境界线）+ "略过/跳过对方...战斗阶段"（魂之冰结）
    if not any(a.type == 'BATTLE_PHASE_LOCK_OPPONENT' for a in atoms):
        if re.search(r'(?:对方|對手|对手).{0,30}不能.{0,20}(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:对方|對手|对手).{0,30}(?:战斗阶段|バトルフェイズ).{0,20}不能', text) or \
           re.search(r'(?:双方|雙方).{0,20}(?:玩家)?.{0,5}(?:不能|无法).{0,15}(?:进入)?(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:略过|略過|跳过|跳過).{0,15}(?:对方|對手|对手).{0,15}(?:的)?(?:下一)?(?:个)?(?:战斗阶段|バトルフェイズ)', text):
            atoms.append(AtomEffect(type='BATTLE_PHASE_LOCK_OPPONENT', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_END: 结束战斗阶段（强制终了/灯泡萤火虫"那之后战斗阶段结束"）
    if not any(a.type == 'BATTLE_PHASE_END' for a in atoms):
        if re.search(r'(?:战斗阶段|バトルフェイズ)结束(?!时|的场合|以|后)', text):
            atoms.append(AtomEffect(type='BATTLE_PHASE_END', base_value=2.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # LOCK_SKIP_MAIN_PHASE_1/_2: 跳过对方主要阶段
    if not any(a.type in ('LOCK_SKIP_MAIN_PHASE_1', 'LOCK_SKIP_MAIN_PHASE_2') for a in atoms):
        _main_phase_skip = re.search(
            r'(?:对方|對手|对手).{0,30}(?:主要阶段)(\d?).{0,30}(?:跳过|跳過)', text
        )
        if not _main_phase_skip:
            _main_phase_skip = re.search(
                r'(?:跳过|跳過).{0,30}(?:对方|對手|对手).{0,30}(?:主要阶段)(\d?)', text
            )
        if _main_phase_skip:
            _phase_num = _main_phase_skip.group(1)
            if _phase_num == '2':
                atoms.append(AtomEffect(type='LOCK_SKIP_MAIN_PHASE_2', base_value=2.5,
                                        data_source_layer='L0_TEXT_EXTRACTABLE'))
            else:
                atoms.append(AtomEffect(type='LOCK_SKIP_MAIN_PHASE_1', base_value=2.5,
                                        data_source_layer='L0_TEXT_EXTRACTABLE'))

    # SKIP_TO_END_PHASE: 变成这个回合的结束阶段
    if not any(a.type == 'SKIP_TO_END_PHASE' for a in atoms):
        if re.search(r'变成[^。，\n]{0,20}(?:这个回合)?的?结束阶段', text):
            atoms.append(AtomEffect(type='SKIP_TO_END_PHASE', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # MATERIAL_ROLE_FLEX: 从额外卡组选怪兽作为解放
    if not any(a.type in ('MATERIAL_ROLE_FLEX', 'SS_FROM_EXTRA_DECK') for a in atoms):
        if re.search(r'从额外卡组选[^。，\n]*?为[^。，\n]*?发动[^。，\n]*?解放', text):
            atoms.append(AtomEffect(type='MATERIAL_ROLE_FLEX', base_value=1.3,
                                     source_locations={'EXTRA_DECK'},
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))
