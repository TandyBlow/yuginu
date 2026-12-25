"""R24 virtual cards: part A (starters, extenders, costs)."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches
from experiments.circular_v2.r231.virtual_builders import (
    _eff, _reg, _search, _self_supply, _term_supply)

from .virtual_base import (ARCH_F, _have_arch_hand, _m, _on_summon, _send_grave,
                           _spell, _summon)


def register_a(c):
    _m(c["BODY"], "R24 身板", [])
    _reg(c["TERM_TRAP"], "R24 终端陷阱", ID.TYPE_TRAP,
         "对方场上1张卡破坏。",
         [_eff(c["TERM_TRAP"], "e1", "activate", ["szone"],
               [_term_supply()])])
    _reg(c["HANDTRAP"], "R24 手坑", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "对方发动效果时，把这张卡从手卡送去墓地才能发动。那个效果无效。",
         [_eff(c["HANDTRAP"], "e1", "quick", ["hand"], [_term_supply()],
               [{"kind": "consume_self", "to": "grave"}],
               hopt="g:r24_ht_%d" % c["HANDTRAP"])], level=1, atk=0,
         defn=0, setcode=0)
    _reg(c["HANDTRAP_HOPT"], "R24 同名手坑", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "对方发动效果时，把这张卡从手卡送去墓地才能发动。那个效果无效。",
         [_eff(c["HANDTRAP_HOPT"], "e1", "quick", ["hand"],
               [_term_supply()], [{"kind": "consume_self", "to": "grave"}],
               hopt="g:r24_ht_shared")], level=1, atk=0, defn=0, setcode=0)
    for key in ("HANDTRAP_2", "HANDTRAP_3"):
        _reg(c[key], "R24 手坑" + key[-1], ID.TYPE_MONSTER | ID.TYPE_EFFECT,
             "对方发动效果时，把这张卡从手卡送去墓地才能发动。那个效果无效。",
             [_eff(c[key], "e1", "quick", ["hand"], [_term_supply()],
                   [{"kind": "consume_self", "to": "grave"}],
                   hopt="g:r24_ht_%d" % c[key])], level=1, atk=0, defn=0,
             setcode=0)
    _m(c["S_NS_SEARCH"], "R24 通召检索", [
        _on_summon(c["S_NS_SEARCH"], [_search(codes=[c["TERM_TRAP"]])],
                   hopt="g:r24_sns_%d" % c["S_NS_SEARCH"])])
    _m(c["S_NS_SEARCH2"], "R24 通召检索身板", [
        _on_summon(c["S_NS_SEARCH2"], [_search(codes=[c["BODY"]])],
                   hopt="g:r24_sns2_%d" % c["S_NS_SEARCH2"])])
    _m(c["S_NS_SUMMON"], "R24 通召特召", [
        _on_summon(c["S_NS_SUMMON"], [_summon(codes=[c["BODY"]])],
                   hopt="g:r24_snsu_%d" % c["S_NS_SUMMON"])])
    _m(c["S_SS_EMPTY"], "R24 空场自跳", [
        _eff(c["S_SS_EMPTY"], "e1", "ignition", ["hand"], _self_supply(),
             [{"kind": "field_empty", "owner": "self"}],
             hopt="g:r24_sse_%d" % c["S_SS_EMPTY"])])
    _m(c["S_SS_FREE"], "R24 自由自跳", [
        _eff(c["S_SS_FREE"], "e1", "ignition", ["hand"], _self_supply(),
             [], hopt="g:r24_ssf_%d" % c["S_SS_FREE"])])
    _m(c["EXT_FIELD"], "R24 场上自跳补点", [
        _eff(c["EXT_FIELD"], "e1", "ignition", ["hand"], _self_supply(),
             [{"kind": "have_zone", "zones": ["mzone"], "owner": "self",
               "filter": ARCH_F, "min_count": 1, "consume": False,
               "exclude_self": True}],
             hopt="g:r24_extf_%d" % c["EXT_FIELD"])])
    _m(c["EXT_FIELD_TERM"], "R24 自跳补点附带干扰", [
        _eff(c["EXT_FIELD_TERM"], "e1", "ignition", ["hand"],
             _self_supply(),
             [{"kind": "have_zone", "zones": ["mzone"], "owner": "self",
               "filter": ARCH_F, "min_count": 1, "consume": False,
               "exclude_self": True}],
             hopt="g:r24_extft_%d" % c["EXT_FIELD_TERM"]),
        _on_summon(c["EXT_FIELD_TERM"], [_search(codes=[c["TERM_TRAP"]])],
                   events=["SPSUMMON_SUCCESS"],
                   hopt="g:r24_extft2_%d" % c["EXT_FIELD_TERM"], eid="e2")])
    _m(c["EXT_DISCARD"], "R24 弃手自跳补点", [
        _eff(c["EXT_DISCARD"], "e1", "ignition", ["hand"],
             [_send_grave(not_codes=[c["EXT_DISCARD"]], typemask=ID.TYPE_MONSTER)]
             + _self_supply(),
             hopt="g:r24_extd_%d" % c["EXT_DISCARD"])])
    _m(c["G_DISCARD"], "R24 墓地检索", [], level=5, atk=800, defn=600)
    g = patches._VIRTUAL_SEMANTICS[c["G_DISCARD"]]
    g["effects"].append(_on_summon(
        c["G_DISCARD"], [_search(codes=[c["TERM_TRAP"]])],
        events=["TO_GRAVE"], hopt="g:r24_gd_%d" % c["G_DISCARD"],
        zones=["hand", "grave"]))
    g["effects"][0]["trigger_subject_self"] = True
    g["effects"][0]["discard_trigger"] = True
    _spell(c["D_DISCARD"], "R24 弃手检索", [
        _eff(c["D_DISCARD"], "e1", "activate", ["hand", "szone"],
             [_send_grave(typemask=ID.TYPE_MONSTER),
              _search(codes=[c["BODY"]])],
             hopt="g:r24_dd_%d" % c["D_DISCARD"])])
    _spell(c["EXTRA_NORMAL"], "R24 追加通召", [
        _eff(c["EXTRA_NORMAL"], "e1", "activate", ["hand", "szone"],
             [{"kind": "extra_normal_summon", "filter": {},
               "zones": ["hand"], "owner": "self", "count": 1,
               "alt": None}])])
