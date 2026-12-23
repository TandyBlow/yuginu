"""Installer for R11 pendulum abstract operators."""
from ..r8 import actions as A8
from ..r8 import actions_effects as AE8
from ..r8 import planner as PL8
from . import pendulum_ops_eff as EFF
from . import pendulum_ops_gen as GEN
from .pendulum_ops_gen import _pendulum_summon_ops, generate_ops_r11

NEW_OPS = ("place_pzone", "pendulum_summon", "pzone_destroy_draw",
           "pzone_destroy", "proc_summon")


def install():
    if EFF.BASE_EFFECT_OPS is None:
        EFF.BASE_EFFECT_OPS = AE8.effect_ops
    if GEN.BASE_GENERATE_OPS is None:
        GEN.BASE_GENERATE_OPS = A8.generate_ops
    AE8.effect_ops = EFF.effect_ops_r11
    A8.effect_ops = EFF.effect_ops_r11
    A8.generate_ops = generate_ops_r11
    PL8.generate_ops = generate_ops_r11
