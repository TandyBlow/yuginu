"""vul — 由 mat.py 拆出(surgery 后切片)"""

from math import comb
import re
from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, TrapType
from utils import clamp

from ._common import _profile_opponent
from .vul_prologue import _vul_prologue
from .vul_phaseA import _vul_phaseA
from .vul_phaseB import _vul_phaseB
from .vul_phaseC import _vul_phaseC1
from .vul_phaseC2 import _vul_phaseC2
from .vul_phaseD import _vul_phaseD

def _calc_vul(card: Card, opp: list[Card]) -> float:
    """C在对手面前的脆弱性（得分越高越安全）
    P48-FIX-4: 加入 designed_floater 检测——以"被破坏"为设计意图的浮游卡，
    其脆弱性不应被完全惩罚（脆弱=获取价值的前提）"""
    profile = _profile_opponent(opp)
    score = 5.0
    ctx = {}
    score = _vul_prologue(card, opp, profile, ctx, score)
    score = _vul_phaseA(card, opp, profile, ctx, score)
    score = _vul_phaseB(card, opp, profile, ctx, score)
    score = _vul_phaseC1(card, opp, profile, ctx, score)
    score = _vul_phaseC2(card, opp, profile, ctx, score)
    score = _vul_phaseD(card, opp, profile, ctx, score)
    return clamp(score, 1, 10)


# ===== P41-6: 自发离场时间脆弱性评估 =====
