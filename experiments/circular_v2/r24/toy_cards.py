"""Toy rule definitions for the independent exhaustive oracle (mirrors R24 virtuals)."""
ARCH = 0x7801
C = {
    "BODY": 910002001, "TERM_TRAP": 910002002, "HANDTRAP": 910002003,
    "HANDTRAP_HOPT": 910002004, "HANDTRAP_2": 910002005,
    "HANDTRAP_3": 910002006, "S_NS_SEARCH": 910002010,
    "S_NS_SUMMON": 910002011, "S_SS_EMPTY": 910002012,
    "S_SS_FREE": 910002013, "EXT_FIELD": 910002014,
    "EXT_DISCARD": 910002015, "G_DISCARD": 910002016,
    "D_DISCARD": 910002017, "EXTRA_NORMAL": 910002018,
    "CALLER": 910002019, "SHARED_SS": 910002020,
    "S_NS_SEARCH2": 910002021, "EXT_FIELD_TERM": 910002023,
    "LOCKER": 910002030, "SUPPORT_PROTECT": 910002031,
    "LINK1": 910002040, "D_A": 910002050, "D_B": 910002051,
    "D_B_USE": 910002052, "D_RET": 910002053,
    "E2_A": 910002060, "E2_B": 910002061, "E3_A": 910002062,
    "E3_B": 910002063, "E3_C": 910002064,
    "RAND_DRAW1": 910002070, "RAND_DRAW2": 910002071,
    "DET_SEARCH": 910002072, "RAND_MILL": 910002073,
    "DET_MILL": 910002074,
}


def _m(level=4, atk=1500, arch=ARCH, attr=1, effects=None, triggers=None):
    return {"kind": "monster", "level": level, "atk": atk, "arch": arch,
            "attr": attr, "effects": effects or {}, "triggers": triggers or ()}


def _e(where, ops, cond=None, hopt=None, quick=False):
    return {"where": tuple(where), "cond": cond or {}, "ops": list(ops),
            "hopt": hopt, "quick": quick}


def _t(eid, on, ops, where=("field",), hopt=None):
    return {"eid": eid, "on": on, "where": tuple(where), "ops": list(ops),
            "hopt": hopt}


def build():
    c = C
    d = {}
    d[c["BODY"]] = _m()
    d[c["TERM_TRAP"]] = {"kind": "trap", "terminal": True, "effects": {},
                         "triggers": ()}
    d[c["HANDTRAP"]] = _m(level=1, atk=0, arch=0, effects={
        "e1": _e(("hand",), [("self_to_grave",)], {"opp_window": True},
                 "g:r24_ht_1", quick=True)})
    d[c["HANDTRAP_HOPT"]] = _m(level=1, atk=0, arch=0, effects={
        "e1": _e(("hand",), [("self_to_grave",)], {"opp_window": True},
                 "g:r24_ht_shared", quick=True)})
    for key in ("HANDTRAP_2", "HANDTRAP_3"):
        d[c[key]] = _m(level=1, atk=0, arch=0, effects={
            "e1": _e(("hand",), [("self_to_grave",)], {"opp_window": True},
                     "g:r24_ht_%d" % c[key], quick=True)})
    d[c["S_NS_SEARCH"]] = _m(triggers=[
        _t("e1", "summon", [("search", c["TERM_TRAP"])], hopt="g:sns")])
    d[c["S_NS_SEARCH2"]] = _m(triggers=[
        _t("e1", "summon", [("search", c["BODY"])], hopt="g:sns2")])
    d[c["S_NS_SUMMON"]] = _m(triggers=[
        _t("e1", "summon", [("summon_deck", c["BODY"])], hopt="g:snsu")])
    d[c["S_SS_EMPTY"]] = _m(effects={
        "e1": _e(("hand",), [("self_ss",)], {"field_empty": True},
                 "g:sse")})
    d[c["S_SS_FREE"]] = _m(effects={
        "e1": _e(("hand",), [("self_ss",)], {}, "g:ssf")})
    d[c["EXT_FIELD"]] = _m(effects={
        "e1": _e(("hand",), [("self_ss",)], {"field_has_arch": ARCH},
                 "g:extf")})
    d[c["EXT_FIELD_TERM"]] = _m(
        effects={"e1": _e(("hand",), [("self_ss",)],
                          {"field_has_arch": ARCH}, "g:extft")},
        triggers=[_t("e2", "sp_summon", [("search", c["TERM_TRAP"])],
                     hopt="g:extft2")])
    d[c["EXT_DISCARD"]] = _m(effects={
        "e1": _e(("hand",), [("discard", {"kind": "monster",
                                          "not_codes": [c["EXT_DISCARD"]]}),
                             ("self_ss",)], {}, "g:extd")})
    d[c["G_DISCARD"]] = _m(level=5, atk=800, triggers=[
        _t("e1", "discard", [("search", c["TERM_TRAP"])], ("grave",),
           "g:gd")])
    d[c["D_DISCARD"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("discard", {"kind": "monster"}),
                             ("search", c["BODY"])], {}, "g:dd")},
        "triggers": ()}
    d[c["EXTRA_NORMAL"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("extra_normal", 1)])}, "triggers": ()}
    d[c["CALLER"]] = _m(triggers=[
        _t("e1", "summon", [("summon_hand", {"arch": ARCH,
                                            "not_codes": [c["CALLER"]]})],
           hopt="g:caller")])
    d[c["SHARED_SS"]] = _m(level=6, atk=1800, effects={
        "e1": _e(("hand",), [("self_ss",)], {}, "g:shared")})
    d[c["LOCKER"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("search", c["BODY"]), ("lock_extra",)])},
        "triggers": ()}
    d[c["SUPPORT_PROTECT"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("utility",)], {"opp_window": True},
                 quick=True)}, "triggers": ()}
    d[c["LINK1"]] = {"kind": "extra", "level": 1, "atk": 1000,
                     "terminal": True, "effects": {}, "triggers": ()}
    d[c["D_A"]] = _m(triggers=[
        _t("e1", "summon", [("summon_deck", c["D_B"])], hopt="g:da")])
    d[c["D_B"]] = _m(level=6, atk=800)
    d[c["D_B_USE"]] = _m(level=6, atk=800, effects={
        "e1": _e(("hand",), [("self_to_grave",),
                             ("search", c["TERM_TRAP"])], {}, "g:dbuse",
                 quick=False)})
    d[c["D_RET"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("return_to_deck", {"codes": [c["D_B"]]}),
                             ("search", c["TERM_TRAP"])])}, "triggers": ()}
    d[c["E2_A"]] = _m(level=6, atk=800, effects={
        "e1": _e(("hand",), [("self_ss",)],
                 {"hand_codes_min": {"codes": [c["E2_B"]], "min_count": 1,
                                     "exclude_self": True}}, "g:e2a")})
    d[c["E2_B"]] = _m(level=6, atk=800)
    d[c["E3_A"]] = _m(level=6, atk=800, effects={
        "e1": _e(("hand",), [("self_ss",), ("search", c["TERM_TRAP"])],
                 {"hand_attrs_min": {"attrs": [1, 4], "min_count": 2,
                                     "exclude_self": True}}, "g:e3a")})
    d[c["E3_B"]] = _m(level=6, atk=800, attr=1)
    d[c["E3_C"]] = _m(level=6, atk=800, attr=4)
    d[c["RAND_DRAW1"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("draw_random", 1)])}, "triggers": ()}
    d[c["RAND_DRAW2"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("draw_random", 2)])}, "triggers": ()}
    d[c["DET_SEARCH"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("search", c["S_SS_EMPTY"])])}, "triggers": ()}
    d[c["RAND_MILL"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("mill_random", 1)])}, "triggers": ()}
    d[c["DET_MILL"]] = {"kind": "spell", "effects": {
        "e1": _e(("hand",), [("mill", c["G_DISCARD"])])}, "triggers": ()}
    return d
