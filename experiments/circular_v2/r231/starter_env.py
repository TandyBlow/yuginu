"""Virtual starter A-D pool and environment variants for quality experiments."""
from experiments.circular_v2.r23 import identity as ID

from . import patches
from . import virtual_env as VE
from .starter_build import (ARCH, _eff, _filt, _lock, _nonarch_monster,
                            _not_setcard, _ret, _search_arch, _self,
                            _summon_deck)


SVIDS = {
    "A": 910003001, "B": 910003002, "C": 910003003, "D": 910003004,
    "BODY": 910003010, "STARTER": 910003011, "HANDCOST": 910003012,
    "ARCH_FILLER": 910003013, "NONARC": 910003014,
    "NONARC_SS": 910003015, "EXTRA_ARCH": 910003016,
    "EXTRA_NONARC": 910003017,
}


def register_all():
    patches.install()
    V = SVIDS
    empty = [{"kind": "field_empty", "owner": "self"}]
    free = [{"kind": "free_mzone", "owner": "self"}]
    V["_dummy"] = 0
    del V["_dummy"]
    # A: empty-field self-summon + search + only-archetype special summon lock
    sem = VE._reg(V["A"], "虚拟动点A", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
                  "自己场上没有怪兽的场合可以从手卡特殊召唤，"
                  "从卡组把1只『虚境』怪兽加入手卡，发动后只能特殊召唤本家。",
                  [], setcode=ARCH)
    e = _eff(V["A"], "e1", "ignition", ["hand"], _self() + [_search_arch()],
             free + empty, hopt=None)
    e["locks"] = [_lock(V["A"], "cannot_special_summon",
                        "virtual.only_arch", _not_setcard())]
    sem["effects"] = [e]
    # B: same but no lock, same-name hopt, no extra duplicate use
    sem = VE._reg(V["B"], "虚拟动点B", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
                  "自己场上没有怪兽的场合可以从手卡特殊召唤，"
                  "从卡组把1只『虚境』怪兽加入手卡。同名卡1回合1次。",
                  [], setcode=ARCH)
    sem["effects"] = [_eff(V["B"], "e1", "ignition", ["hand"],
                           _self() + [_search_arch()], free + empty,
                           hopt="g:virtualB")]
    # C: normal summon -> summon archetype from deck, no lock
    sem = VE._reg(V["C"], "虚拟动点C", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
                  "此卡召唤成功时，从卡组把1只『虚境』怪兽特殊召唤。",
                  [], setcode=ARCH)
    sem["effects"] = [_eff(V["C"], "e1", "trigger_optional", ["mzone"],
                           [_summon_deck()], trigger=True,
                           events=["SUMMON_SUCCESS"])]
    # D: empty-field self-summon + deck summon + non-archetype monster effect lock
    sem = VE._reg(V["D"], "虚拟动点D", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
                  "自己场上没有怪兽的场合可以从手卡特殊召唤，"
                  "从卡组把1只『虚境』怪兽特殊召唤，发动后不能发动"
                  "非本家怪兽的效果。此外可以把墓地此卡除外回收本家卡。",
                  [], setcode=ARCH)
    e1 = _eff(V["D"], "e1", "ignition", ["hand"],
              _self() + [_summon_deck()], free + empty)
    e1["locks"] = [_lock(V["D"], "cannot_activate",
                         "virtual.nonarch_monster", _nonarch_monster())]
    e2 = _eff(V["D"], "e2", "ignition", ["grave"], [_search_arch()],
              [{"kind": "consume_self", "to": "removed"}], hopt="g:virtualD")
    sem["effects"] = [e1, e2]
    VE._reg(V["BODY"], "虚境守卫", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
            "『虚境』怪兽。", [], setcode=ARCH)
    VE._reg(V["STARTER"], "虚境新星", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
            "自己场上没有怪兽的场合可以从手卡特殊召唤。",
            [_eff(V["STARTER"], "e1", "ignition", ["hand"], _self(),
                  empty)], setcode=ARCH)
    VE._reg(V["HANDCOST"], "虚境仪式", ID.TYPE_SPELL,
            "丢弃1只本家怪兽才能发动，抽1张卡。",
            [_eff(V["HANDCOST"], "e1", "activate", ["hand"],
                  [{"kind": "draw", "count": 1, "random": False,
                    "owner": "self", "zones": [], "filter": {}, "alt": None}],
                  [{"kind": "consume_zone", "zones": ["hand"], "owner": "self",
                    "filter": _filt(setcards=[ARCH]), "min_count": 1,
                    "consume": True}])], setcode=ARCH)
    VE._reg(V["ARCH_FILLER"], "虚境空白", ID.TYPE_SPELL, "无效果。", [],
            setcode=ARCH)
    VE._reg(V["NONARC"], "异类通常", ID.TYPE_MONSTER | ID.TYPE_NORMAL,
            "通常怪兽。", [], setcode=0)
    VE._reg(V["NONARC_SS"], "异类自跳", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
            "可以从手卡特殊召唤。",
            [_eff(V["NONARC_SS"], "e1", "ignition", ["hand"], _self(),
                  free)], setcode=0)
    VE._reg(V["EXTRA_ARCH"], "虚境连接1",
            ID.TYPE_MONSTER | ID.TYPE_LINK | ID.TYPE_EFFECT,
            "对方场上1张卡破坏。",
            [_eff(V["EXTRA_ARCH"], "e1", "field", ["mzone"],
                  [{"kind": "interaction", "type": "destroy",
                    "owner": "self", "filter": {}, "count": 1, "alt": None}])],
            level=1, atk=1000, defn=0, setcode=ARCH,
            materials=VE._link_materials(V["EXTRA_ARCH"]))
    VE._reg(V["EXTRA_NONARC"], "异类连接1",
            ID.TYPE_MONSTER | ID.TYPE_LINK | ID.TYPE_EFFECT,
            "对方场上1张卡破坏。",
            [_eff(V["EXTRA_NONARC"], "e1", "field", ["mzone"],
                  [{"kind": "interaction", "type": "destroy",
                    "owner": "self", "filter": {}, "count": 1, "alt": None}])],
            level=1, atk=1000, defn=0, setcode=0,
            materials=VE._link_materials(V["EXTRA_NONARC"]))
    for k in ("EXTRA_ARCH", "EXTRA_NONARC"):
        ID._VIRTUAL[V[k]]["overlay"]["level_raw"] = 1
        patches._VIRTUAL_SEMANTICS[V[k]]["identity"] = ID.identity(V[k])


def cleanup():
    for vid in SVIDS.values():
        ID._VIRTUAL.pop(vid, None)
        patches._VIRTUAL_SEMANTICS.pop(vid, None)


DECKS = ("pure_archetype", "non_archetype_dependent", "no_normal_dependent",
         "many_hand_costs", "gy_limited", "few_search_targets",
         "duplicate_opening", "contest_normal")


def deck_for(env, starter=None):
    V = SVIDS
    st = starter or "C"
    core = [V["A"], V["B"], V["C"], V["D"], V["BODY"], V["STARTER"],
            V["HANDCOST"], V["ARCH_FILLER"]]
    if env == "pure_archetype":
        main = core * 3
        extra = [V["EXTRA_ARCH"]]
    elif env == "non_archetype_dependent":
        main = core * 2 + [V["NONARC"]] * 3 + [V["NONARC_SS"]] * 3
        extra = [V["EXTRA_NONARC"], V["EXTRA_ARCH"]]
    elif env == "no_normal_dependent":
        main = [V["A"], V["B"], V["D"], V["BODY"], V["STARTER"],
                V["HANDCOST"], V["ARCH_FILLER"]] * 3
        extra = [V["EXTRA_ARCH"]]
    elif env == "many_hand_costs":
        main = core * 2 + [V["HANDCOST"]] * 6
        extra = [V["EXTRA_ARCH"]]
    elif env == "gy_limited":
        main = [V["A"], V["B"], V["C"], V["D"], V["BODY"], V["ARCH_FILLER"]] * 3
        extra = []
    elif env == "few_search_targets":
        main = [V["A"], V["B"], V["C"], V["D"], V["ARCH_FILLER"],
                V["ARCH_FILLER"]] * 2
        extra = []
    elif env == "duplicate_opening":
        main = core * 2 + [V[st]] * 2
        extra = [V["EXTRA_ARCH"]]
    elif env == "contest_normal":
        main = core * 2 + [V["C"]] * 3
        extra = [V["EXTRA_ARCH"]]
    else:
        raise KeyError(env)
    main = list(main)
    while len(main) < 40:
        main.append(V["ARCH_FILLER"])
    return VE.deck(main, extra, "starter_" + env)
