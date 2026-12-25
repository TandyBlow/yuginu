"""R24 virtual cards: part B (shared HOPT, locks, combos, random)."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches
from experiments.circular_v2.r231.virtual_builders import (
    _eff, _extra_lock, _filter, _link_materials, _reg, _search,
    _self_supply, _term_supply)

from .virtual_base import (ARCH, CIDS, MON, _have_arch_hand, _m, _on_summon,
                           _spell, _summon)


def register_b(c):
    _m(c["CALLER"], "R24 拉手卡特召", [
        _on_summon(c["CALLER"], [_summon(zones=["hand"], not_codes=[c["CALLER"]],
                                         filt=_filter(setcards=[ARCH],
                                                      type_groups=[MON]))],
                   hopt="g:r24_caller_%d" % c["CALLER"])])
    _m(c["SHARED_SS"], "R24 同名自跳", [
        _eff(c["SHARED_SS"], "e1", "ignition", ["hand"], _self_supply(),
             [], hopt="g:r24_shared_ss")], level=6, atk=1800)
    _spell(c["LOCKER"], "R24 自肃检索", [
        _eff(c["LOCKER"], "e1", "activate", ["hand", "szone"],
             [_search(codes=[c["BODY"]])])])
    patches._VIRTUAL_SEMANTICS[c["LOCKER"]]["effects"][0]["locks"] = [
        _extra_lock(c["LOCKER"])]
    _spell(c["SUPPORT_PROTECT"], "R24 保护辅助", [
        _eff(c["SUPPORT_PROTECT"], "e1", "quick", ["hand", "szone"],
             [{"kind": "utility", "type": "protection", "zones": ["mzone"],
               "filter": {}, "count": 1, "alt": None,
               "needs_window": False}])])
    _m(c["D_A"], "R24 卡斯特召A", [
        _on_summon(c["D_A"], [_summon(codes=[c["D_B"]])],
                   hopt="g:r24_da_%d" % c["D_A"])])
    _m(c["D_B"], "R24 卡组目标B", [], level=6, atk=800, defn=600)
    _m(c["D_B_USE"], "R24 卡组目标B可用版", [
        _eff(c["D_B_USE"], "e1", "ignition", ["hand"],
             [_search(codes=[c["TERM_TRAP"]])],
             [{"kind": "consume_self", "to": "grave"}],
             hopt="g:r24_dbuse_%d" % c["D_B_USE"])], level=6, atk=800,
       defn=600)
    _spell(c["D_RET"], "R24 回收B", [
        _eff(c["D_RET"], "e1", "activate", ["hand", "szone"],
             [_search(codes=[c["TERM_TRAP"]])],
             [{"kind": "consume_zone", "zones": ["hand"], "owner": "self",
               "filter": _filter(codes=[c["D_B"]]), "min_count": 1,
               "to": "deck", "consume": True}],
             hopt="g:r24_dret_%d" % c["D_RET"])])
    _m(c["E2_A"], "R24 二卡组合A", [
        _eff(c["E2_A"], "e1", "ignition", ["hand"], _self_supply(),
             [_have_arch_hand(codes=[c["E2_B"]])],
             hopt="g:r24_e2a_%d" % c["E2_A"])], level=6, atk=800)
    _m(c["E2_B"], "R24 二卡组合B", [], level=6, atk=800, defn=600)
    _m(c["E3_A"], "R24 三卡组合A", [
        _eff(c["E3_A"], "e1", "ignition", ["hand"],
             _self_supply() + [_search(codes=[c["TERM_TRAP"]])],
             [{"kind": "have_zone", "zones": ["hand"], "owner": "self",
               "filter": _filter(attr_groups=[{"bits": 5, "names": [
                   "ATTRIBUTE_EARTH", "ATTRIBUTE_FIRE"]}]),
               "min_count": 2, "consume": False, "exclude_self": True}],
             hopt="g:r24_e3a_%d" % c["E3_A"])], level=6, atk=800)
    _m(c["E3_B"], "R24 三卡组合B", [], level=6, atk=800, defn=600, attr=1)
    _m(c["E3_C"], "R24 三卡组合C", [], level=6, atk=800, defn=600, attr=4)
    _spell(c["RAND_DRAW1"], "R24 随机抽1", [
        _eff(c["RAND_DRAW1"], "e1", "activate", ["hand", "szone"],
             [{"kind": "draw", "count": 1, "random": True, "owner": "self",
               "zones": [], "filter": {}, "alt": None}])])
    _spell(c["RAND_DRAW2"], "R24 随机抽2", [
        _eff(c["RAND_DRAW2"], "e1", "activate", ["hand", "szone"],
             [{"kind": "draw", "count": 2, "random": True, "owner": "self",
               "zones": [], "filter": {}, "alt": None}])])
    _spell(c["DET_SEARCH"], "R24 确定检索", [
        _eff(c["DET_SEARCH"], "e1", "activate", ["hand", "szone"],
             [_search(codes=[c["S_SS_EMPTY"]])])])
    _spell(c["RAND_MILL"], "R24 随机堆墓", [
        _eff(c["RAND_MILL"], "e1", "activate", ["hand", "szone"],
             [{"kind": "send_to_grave", "zones": ["deck"], "owner": "self",
               "count": 1, "filter": _filter(type_groups=[MON]),
               "alt": None, "random": True, "to": "grave"}])])
    _spell(c["DET_MILL"], "R24 确定堆墓", [
        _eff(c["DET_MILL"], "e1", "activate", ["hand", "szone"],
             [{"kind": "send_to_grave", "zones": ["deck"], "owner": "self",
               "count": 1, "filter": _filter(codes=[c["G_DISCARD"]]),
               "alt": None, "to": "grave"}])])
    # LINK-1 extra monster (encoded level like r231 virtual LINK1)
    _reg(c["LINK1"], "R24 连接1", ID.TYPE_MONSTER | ID.TYPE_LINK |
         ID.TYPE_EFFECT, "对方场上1张卡破坏。",
         [_eff(c["LINK1"], "e1", "field", ["mzone"], [_term_supply()])],
         level=1, atk=1000, defn=0, setcode=0,
         materials=_link_materials(c["LINK1"]))
    ent = ID._VIRTUAL[c["LINK1"]]
    ent["overlay"]["level_raw"] = 1
    patches._VIRTUAL_SEMANTICS[c["LINK1"]]["identity"] = ID.identity(
        c["LINK1"])
