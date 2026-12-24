"""Identity counterfactuals on virtual F/H/J/K and lock reachability."""
import copy
import json
import time

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID

from . import capability as CAP
from . import contexts_v2 as CTX
from . import decks as DK
from . import explore_v2 as EX
from . import patches
from . import paths
from . import role_v2 as R
from . import virtual_env as VE

CREATED = []


def _variant(base, vid, **over):
    ent = copy.deepcopy(ID._VIRTUAL[base])
    ent["overlay"].update(over)
    ID._VIRTUAL[vid] = ent
    sem = copy.deepcopy(patches._VIRTUAL_SEMANTICS[base])
    sem["identity"] = ID.identity(vid)
    for e in sem["effects"]:
        e["card"] = vid
    patches._VIRTUAL_SEMANTICS[vid] = sem
    CREATED.append(vid)
    return vid


def _roles(cid, deck):
    a = R.analyze_card(cid, deck, depth=3, budget=120)
    return {"roles": a.get("roles"),
            "static_material": (a.get("static") or {}).get(
                "material_for_extra"),
            "static_requires_tribute": (a.get("static") or {}).get(
                "requires_tribute")}


def _field_state(deck, field_cids, hand=None):
    st = CTX._base(deck, list(hand or ()))
    for cid in field_cids:
        st.mzone.append(st.new_inst(cid, prov="setup", faceup=True))
    return st


def _extra_actions(state):
    return [a for a in AC.enumerate_actions(state)
            if a.get("type") == "extra_summon"]


def _k_lock_rows():
    k, body, link = VE.VIDS["K"], VE.VIDS["BODY"], VE.VIDS["LINK1"]
    lock = patches._VIRTUAL_SEMANTICS[k]["effects"][0]["locks"][0]
    deck = VE.deck_for("K", extra=[link])
    st0 = _field_state(deck, [k, body])
    n0 = len(_extra_actions(st0))
    st1 = _field_state(deck, [k, body])
    st1.locks.append(dict(lock))
    n1 = len(_extra_actions(st1))
    deck_used = VE.deck_for("K")
    st_used = _field_state(deck_used, [k, body])
    n_used = len(_extra_actions(st_used))
    st_pre = _field_state(deck, [body], hand=[k])
    pre_before = sorted(a.get("type") for a in AC.enumerate_actions(st_pre))
    st_pre2 = _field_state(deck, [body], hand=[k])
    st_pre2.locks.append(dict(lock))
    pre_after = sorted(a.get("type") for a in AC.enumerate_actions(st_pre2))
    return {
        "extra_deck_present": {"extra_actions_before_lock": n0,
                               "extra_actions_after_lock": n1,
                               "lock_changed_actions": n0 != n1},
        "extra_combo_already_done": {
            "extra_actions": n_used, "lock_effect": "none"},
        "pre_activation_extra_actions_before": pre_before.count(
            "extra_summon"),
        "pre_activation_extra_actions_after": pre_after.count(
            "extra_summon"),
        "pre_lock_blocks_extra": pre_before.count("extra_summon") !=
        pre_after.count("extra_summon"),
    }


def _j_state_rows():
    j, normal = VE.VIDS["J"], VE.VIDS["NORMAL"]
    deck = VE.deck_for("J")
    rows = {}
    for label, normal_used in (("normal_unused", 0), ("normal_used", 1)):
        st = CTX._base(deck, [j, normal])
        st.normal_used = normal_used
        res = EX.explore(st, depth=2, budget=80)
        used = any(any(s.get("cid") == j for s in r.get("trace") or ())
                   for r in res.get("records") or ())
        extra = any((r.get("capability") or {}).get("extra_normal")
                    for r in res.get("records") or ()
                    if any(s.get("cid") == j for s in r.get("trace") or ()))
        rows[label] = {"j_activation_reachable": used,
                       "extra_normal_capability": extra,
                       "nodes": res.get("nodes")}
    st0 = CTX._base(deck, [j])
    res0 = EX.explore(st0, depth=2, budget=60)
    rows["no_target"] = {
        "j_activation_reachable": any(
            any(s.get("cid") == j for s in r.get("trace") or ())
            for r in res0.get("records") or ()),
        "extra_normal_capability": any(
            (r.get("capability") or {}).get("extra_normal")
            for r in res0.get("records") or ())}
    return rows


def _h_rows():
    h, trap = VE.VIDS["H"], VE.VIDS["TRAP"]
    base = VE.deck_for("H")
    no_trap = VE.deck([h] * 3 + [VE.VIDS["FILLER"]] * 20, name="virtual_H_no_trap")
    lab = DK.load_deck("labrynth")
    lab_deck = VE.deck(list(lab["main"]) + [h] * 3, list(lab["extra"]),
                       "virtual_H_labrynth")
    return {"no_suitable_trap": _roles(h, no_trap),
            "normal_terminal_trap": _roles(h, base),
            "labrynth_env": _roles(h, lab_deck)}


def _f_rows():
    f, normal, xyz4, xyz5 = VE.VIDS["F"], VE.VIDS["NORMAL"], \
        VE.VIDS["XYZ4"], VE.VIDS["XYZ5"]
    f5 = _variant(f, 910002001, level_raw=5)
    fnorm = _variant(f, 910002002,
                     type=ID.TYPE_MONSTER | ID.TYPE_NORMAL)
    flfiend = _variant(f, 910002003, attr_id=16, race_id=8)
    norm5 = _variant(normal, 910002004, level_raw=5)
    d4 = VE.deck_for("F", extra=[xyz4])
    d5 = VE.deck_for("F", extra=[xyz5])
    s4 = _field_state(d4, [f, normal])
    s5 = _field_state(d5, [f5, norm5])
    return {
        "F_level4": _roles(f, VE.deck_for("F")),
        "F_level5": _roles(f5, VE.deck_for("F")),
        "F_normal_identity": _roles(fnorm, VE.deck_for("F")),
        "F_light_fiend_identity": _roles(flfiend, VE.deck_for("F")),
        "rank4_material_actions": len(_extra_actions(s4)),
        "rank5_material_actions_with_lvl5": len(_extra_actions(s5)),
        "F_level4_vs_rank4_material": _roles(f, d4).get(
            "static_material"),
        "F_level5_vs_rank4_material": _roles(f5, d4).get(
            "static_material"),
        "F_level5_vs_rank5_material": _roles(f5, d5).get(
            "static_material"),
    }


def run():
    t0 = time.perf_counter()
    VE.register_all()
    try:
        out = {
            "schema": "r231_virtual_identity_v1",
            "F_identity": _f_rows(),
            "H_identity": _h_rows(),
            "J_identity": _j_state_rows(),
            "K_identity": _k_lock_rows(),
            "elapsed_s": round(time.perf_counter() - t0, 3),
            "note": "所有虚拟变体仅在内存注册；锁效果按可达动作集合差异计算。",
        }
    finally:
        for vid in CREATED:
            ID._VIRTUAL.pop(vid, None)
            patches._VIRTUAL_SEMANTICS.pop(vid, None)
        VE.cleanup()
    paths.write_json(paths.OUT / "virtual_identity_r231.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print(json.dumps({"sections": len(d) - 2,
                      "elapsed_s": d["elapsed_s"]}, ensure_ascii=False))
