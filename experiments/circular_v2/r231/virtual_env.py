"""In-memory virtual cards and minimal decks for R23.1 counterfactuals."""
import copy

from experiments.circular_v2.r23 import identity as ID

from . import patches
from .virtual_builders import (_eff, _extra_lock, _filter, _ident,
                               _link_materials, _reg, _search,
                               _self_supply, _term_supply,
                               _xyz_materials)


ARCH = 0x7777
VIDS = {
    "F": 910001001, "G": 910001002, "H": 910001003, "I": 910001004,
    "J": 910001005, "K": 910001006, "L": 910001007,
    "BODY": 910001010, "STARTER": 910001011, "TRAP": 910001012,
    "NORMAL": 910001013, "XYZ4": 910001014, "XYZ5": 910001015,
    "LINK1": 910001016, "FILLER": 910001099,
}


def register_all():
    patches.install()
    P = patches
    v = VIDS
    free = [{"kind": "free_mzone", "owner": "self"}]
    _reg(v["F"], "虚拟F", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "可以从手卡特殊召唤。",
         [_eff(v["F"], "e1", "ignition", ["hand"], _self_supply(), free)])
    _reg(v["G"], "虚拟G", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "可以从手卡特殊召唤。特殊召唤成功时抽1张卡。",
         [_eff(v["G"], "e1", "ignition", ["hand"],
               _self_supply() + [{"kind": "draw", "count": 1,
                                  "random": True, "owner": "self",
                                  "zones": [], "filter": {}, "alt": None}],
               free)])
    _reg(v["H"], "虚拟H", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "可以从手卡特殊召唤。特殊召唤成功时从卡组把1张陷阱卡加入手卡。",
         [_eff(v["H"], "e1", "ignition", ["hand"],
               _self_supply() + [_search(typemask=ID.TYPE_TRAP)], free)])
    arch_f = _filter(setcards=[ARCH])
    _reg(v["I"], "虚拟I", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "自己场上有『虚境』怪兽存在的场合可以从手卡特殊召唤，"
         "特殊召唤成功时从卡组把1张『虚拟新星』加入手卡。",
         [_eff(v["I"], "e1", "ignition", ["hand"],
               _self_supply() + [_search(codes=[v["STARTER"]])],
               free + [{"kind": "have_zone", "zones": ["mzone"],
                        "owner": "self", "filter": arch_f, "min_count": 1,
                        "consume": False, "exclude_self": True}])],
         setcode=ARCH)
    _reg(v["J"], "虚拟J", ID.TYPE_SPELL,
         "此回合有一次可以多通常召唤1只怪兽。",
         [_eff(v["J"], "e1", "activate", ["hand", "szone"],
               [{"kind": "extra_normal_summon", "filter": {},
                 "zones": ["hand"], "owner": "self", "count": 1,
                 "alt": None}])])
    lock = _extra_lock(v["K"])
    summon_deck = {"kind": "summon", "filter": arch_f, "zones": ["deck"],
                   "owner": "self", "count": 1, "alt": None, "to": "mzone",
                   "text_fallback": True}
    _reg(v["K"], "虚拟K", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "此卡召唤成功时可以从卡组把1只『虚境』怪兽特殊召唤，"
         "此回合自己不能从额外卡组特殊召唤。",
         [_eff(v["K"], "e1", "trigger_optional", ["mzone"], [summon_deck],
               trigger=True, events=["SUMMON_SUCCESS"], hopt="g:virtualK")],
         setcode=ARCH)
    # 将额外卡组封锁挂到触发效果上
    P._VIRTUAL_SEMANTICS[v["K"]]["effects"][0]["locks"] = [lock]
    _eff(v["L"], "e1", "ignition", ["hand"],
         [_search(codes=[v["STARTER"]])],
         [{"kind": "consume_self", "to": "grave"}], hopt="g:virtualL")
    _reg(v["L"], "虚拟L", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "把此卡从手卡送去墓地才能发动，从卡组把1张『虚拟新星』加入手卡。",
         [_eff(v["L"], "e1", "ignition", ["hand"],
               [_search(codes=[v["STARTER"]])],
               [{"kind": "consume_self", "to": "grave"}], hopt="g:virtualL")])
    _reg(v["BODY"], "虚境守卫", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "『虚境』怪兽。", [], setcode=ARCH)
    _reg(v["STARTER"], "虚拟新星", ID.TYPE_MONSTER | ID.TYPE_EFFECT,
         "自己场上没有怪兽的场合可以从手卡特殊召唤。",
         [_eff(v["STARTER"], "e1", "ignition", ["hand"], _self_supply(),
               [{"kind": "field_empty", "owner": "self"}])], setcode=ARCH)
    _reg(v["TRAP"], "虚拟陷阱", ID.TYPE_TRAP,
         "对方场上1张卡破坏。",
         [_eff(v["TRAP"], "e1", "activate", ["szone"], [_term_supply()])])
    _reg(v["NORMAL"], "虚拟通常怪兽", ID.TYPE_MONSTER | ID.TYPE_NORMAL,
         "通常怪兽。", [])
    _reg(v["FILLER"], "虚拟空白", ID.TYPE_SPELL, "无效果。", [])
    _reg(v["XYZ4"], "虚拟四阶", ID.TYPE_MONSTER | ID.TYPE_XYZ |
         ID.TYPE_EFFECT, "对方场上1张卡破坏。",
         [_eff(v["XYZ4"], "e1", "field", ["mzone"], [_term_supply()])],
         level=4, atk=2400, defn=1800, setcode=0,
         materials=_xyz_materials(v["XYZ4"], 4))
    _reg(v["XYZ5"], "虚拟五阶", ID.TYPE_MONSTER | ID.TYPE_XYZ |
         ID.TYPE_EFFECT, "对方场上1张卡破坏。",
         [_eff(v["XYZ5"], "e1", "field", ["mzone"], [_term_supply()])],
         level=5, atk=2600, defn=2000, setcode=0,
         materials=_xyz_materials(v["XYZ5"], 5))
    _reg(v["LINK1"], "虚拟连接1", ID.TYPE_MONSTER | ID.TYPE_LINK |
         ID.TYPE_EFFECT, "对方场上1张卡破坏。",
         [_eff(v["LINK1"], "e1", "field", ["mzone"], [_term_supply()])],
         level=1, atk=1000, defn=0, setcode=0,
         materials=_link_materials(v["LINK1"]))
    # XYZ/LINK 等级字段按 _decode_level 规则编码
    for key, lv in (("XYZ4", 4), ("XYZ5", 5), ("LINK1", 1)):
        vid = v[key]
        ent = ID._VIRTUAL[vid]
        ent["overlay"]["level_raw"] = lv
        patches._VIRTUAL_SEMANTICS[vid]["identity"] = ID.identity(vid)


def cleanup():
    for vid in VIDS.values():
        ID._VIRTUAL.pop(vid, None)
        patches._VIRTUAL_SEMANTICS.pop(vid, None)


def deck(main, extra=None, name="virtual"):
    return {"name": name, "main": list(main), "extra": list(extra or ()),
            "side": [], "path": "virtual"}


def deck_for(key, extra=None):
    v = VIDS
    filler = [v["FILLER"]] * 20
    if key == "F":
        main = [v["F"]] * 3 + filler
    elif key == "G":
        main = [v["G"]] * 3 + filler
    elif key == "H":
        main = [v["H"]] * 3 + [v["TRAP"]] * 2 + filler
    elif key == "I":
        main = [v["I"]] * 3 + [v["BODY"]] * 3 + [v["STARTER"]] * 2 + filler
    elif key == "J":
        main = [v["J"]] * 3 + filler
    elif key == "K":
        main = [v["K"]] * 3 + [v["BODY"]] * 3 + filler
    elif key == "L":
        main = [v["L"]] * 3 + [v["STARTER"]] * 3 + filler
    else:
        raise KeyError(key)
    return deck(main, extra, "virtual_" + key)


def clone(obj):
    return copy.deepcopy(obj)
