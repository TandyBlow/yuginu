"""P5 Musket keep-host joint engine probe (split module)."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import necroquip_probe as NP
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

HOST = 5230799
TRAP_DESPERADO = 20745268
LURRIE = 97651498


def _deck():
    return RT.build_legal_deck(
        {HOST: 3, TRAP_DESPERADO: 3, K.COMPONENTS[0]: 1}, list(K.EXTRA_FS_NEC))


def _opp_target():
    return [{"code": EL.CHAI, "position": 0x01, "sequence": 0}]


def probe_keep_host_joint():
    """Keep Musket host; use another LIGHT Fiend for Requiem; Necroquip+Caesar."""
    deck = _deck()
    hand = RT.hand_with([TRAP_DESPERADO], "A")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               mzone=[HOST, LURRIE], opp_mzone=_opp_target())
    state = {"did": [], "picked": set(), "trap_offered": None,
             "trap_used": False}
    steps = ["link", "e1", "e2", "necro", "e3", "xyz", "trap"]
    try:
        def chooser(p, raw, is_self):
            name = p["name"]
            labs = EL.labels(raw)
            if not is_self:
                return NP._pass(raw), "opp_pass", False
            if name == "SELECT_IDLECMD":
                if "trap" not in state["did"]:
                    state["trap_offered"] = next(
                        (l for l in labs if l.startswith(
                            "activate:c%d" % TRAP_DESPERADO)), None)
                for key in steps:
                    if key in state["did"]:
                        continue
                    prev = steps[steps.index(key) - 1] if key != "link" else None
                    if prev and prev not in state["did"]:
                        break
                    if key == "trap":
                        ch = next((c for c in raw if str(c.get("label")) ==
                                   state.get("trap_offered")), None)
                        if ch is not None:
                            state["did"].append("trap")
                            state["trap_used"] = True
                            return ch, "do_trap", False
                        break
                    needle = {
                        "link": "spsummon:c%d" % K.REQUIEM,
                        "e1": "activate:c%d" % K.REQUIEM,
                        "e2": "activate:c%d" % K.REQUIEM,
                        "necro": "spsummon:c%d" % K.NECROQUIP,
                        "e3": "activate:c%d" % K.COMPONENTS[0],
                        "xyz": "spsummon:c%d" % K.CAESAR}[key]
                    ch = NP._pick(raw, needle)
                    if ch is not None:
                        state["did"].append(key)
                        return ch, "do_" + key, False
                    break
                return NP._pass(raw), "idle_stop", True
            if name == "SELECT_UNSELECT_CARD":
                need = []
                if "link" in state["did"] and "link_mat" not in state["did"]:
                    need = [LURRIE]
                if "necro" in state["did"] and "necro_mat" not in state["did"]:
                    need = [K.COMPONENTS[0], K.REQUIEM]
                for cid in need:
                    lab = "c%d" % cid
                    if lab in state["picked"]:
                        continue
                    ch = NP._pick(raw, lab, prefixes=("unselect_pick",))
                    if ch is not None:
                        state["picked"].add(lab)
                        if cid == LURRIE:
                            state["did"].append("link_mat")
                        if cid == K.REQUIEM:
                            state["did"].append("necro_mat")
                        return ch, "pick_" + lab, False
                return NP._pick(raw, "finish") or raw[0], "unselect_done", False
            if name == "SELECT_CARD":
                if "e1" in state["did"] and "e1_pick" not in state["did"]:
                    ch = NP._pick(raw, "c%d" % K.COMPONENTS[0])
                    if ch is not None:
                        state["did"].append("e1_pick")
                        return ch, "pick_engraver_deck", False
                if "e2" in state["did"] and "e2_pick" not in state["did"]:
                    ch = NP._pick(raw, "c%d" % K.COMPONENTS[0])
                    if ch is not None:
                        state["did"].append("e2_pick")
                        return ch, "pick_engraver_equip", False
                if "e3" in state["did"] and "e3_pick" not in state["did"]:
                    ch = NP._pick(raw, "c%d" % LURRIE)
                    if ch is not None:
                        state["did"].append("e3_pick")
                        return ch, "pick_revive_cost", False
                if "xyz" in state["did"] and "xyz_pick" not in state["did"]:
                    ch = next((c for c in raw if
                               ("c%d" % K.NECROQUIP) in str(c.get("label")) and
                               ("c%d" % K.COMPONENTS[0]) in
                               str(c.get("label"))), None)
                    if ch is not None:
                        state["did"].append("xyz_pick")
                        return ch, "pick_xyz_mats", False
                if "trap" in state["did"] and "trap_pick" not in state["did"]:
                    ch = next((c for c in raw if
                               str(c.get("label", "")).startswith("select:") and
                               ("c%d" % EL.CHAI) in
                               str(c.get("label", ""))), None)
                    if ch is not None:
                        state["did"].append("trap_pick")
                        return ch, "pick_trap_target", False
                return raw[0], "select_first", False
            if name == "SELECT_PLACE":
                if "place_any" not in state["did"] and any(
                        "/8/" in str(c.get("label")) for c in raw):
                    state["did"].append("place_any")
                    return raw[0], "place", False
                return raw[0], "place", False
            if name == "SELECT_CHAIN":
                return NP._pass(raw), "pass_chain", False
            if name == "SELECT_EFFECTYN":
                return (NP._pick(raw, "yes", prefixes=("yes",)) or raw[0],
                        "effectyn", False)
            if name in ("SELECT_OPTION", "SELECT_POSITION"):
                return raw[0], name.lower(), False
            return raw[0], "other", False

        trace = NP._loop(d, chooser)
        return {"ok": True, "trace": trace, "final": NP._snap(d),
                "did": state["did"], "trap_offered": state["trap_offered"],
                "trap_used": state["trap_used"],
                "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    finally:
        EL.close(d, corpus)


