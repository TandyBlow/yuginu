"""Prompt choices for plan steps and end-turn probes."""
from . import prompt_match as PM

def _start_step(st, step):
    st["started"] = True
    st["pending"] = PM.step_requirements(step)

def _consume_card(st, raw, step):
    """Consume one pending card requirement; return (choice, note) or None."""
    pending = st["pending"]
    for i, req in enumerate(pending):
        if req["kind"] == "materials":
            ch = PM.find_multi(raw, req["cids"])
            if ch is not None:
                pending.pop(i)
                return ch, "materials"
            ch = PM.find_card(raw, req["cids"][0], zone=4)
            if ch is not None:
                if len(req["cids"]) == 1:
                    pending.pop(i)
                else:
                    req["cids"] = req["cids"][1:]
                return ch, "material_one"
            continue
        ch = PM.find_card(raw, req["cid"], req.get("zone"))
        if ch is not None:
            pending.pop(i)
            return ch, req["kind"]
    return None

def _after_consume(st, step):
    if st["started"] and not st["pending"]:
        st["idx"] += 1
        st["started"] = False

def _opp_choice(p, raw, probe_started, probe_code):
    if p["name"] == "SELECT_IDLECMD" and not probe_started and probe_code:
        ch = PM.find_prefix_card(raw, ("activate",), probe_code)
        if ch is not None:
            return ch, "probe_activate"
    if p["name"] in ("SELECT_PLACE", "SELECT_POSITION"):
        return raw[0], "opp_place"
    ch = PM.choose_pass(raw)
    return (ch or raw[0]), "opp_pass"

def _self_probe_choice(p, raw, st, target, accept=True):
    """Handle self prompts that belong to the opponent's negate probe."""
    offer = PM.find_effectyn(raw, target, True)
    note = "probe_offer"
    if offer is None:
        offer = PM.find_chain(raw, target)
        note = "probe_chain"
    if offer is not None:
        st["probe"]["offered"] = True
        if not accept:
            if p["name"] == "SELECT_EFFECTYN":
                return (PM.find_effectyn(raw, target, False) or
                        PM.choose_pass(raw) or raw[0]), "probe_decline"
            return (PM.choose_pass(raw) or raw[0]), "probe_decline"
        st["probe"]["used"] = True
        return offer, note
    if p["name"] == "SELECT_CARD" and st["probe"]["used"]:
        ch = PM.choose_first(raw, ("select",))
        if ch is not None:
            st["probe"]["overlay_selected"] = ch["label"]
            return ch, "probe_overlay"
    if p["name"] == "SELECT_PLACE":
        return raw[0], "probe_place"
    if p["name"] == "SELECT_POSITION":
        ch = PM.choose_first(raw, ("position",))
        return (ch or raw[0]), "probe_position"
    ch = PM.choose_pass(raw)
    return (ch or raw[0]), "probe_pass"


def same_turn_step(d, st, p, raw, target, opp_probe_code=59438930,
                   probe_detach_cid=None):
    """Return (action, choice, note) for a same-turn negate probe prompt."""
    st.setdefault("probe_log", []).append(
        {"prompt": p["name"], "player": p.get("player"),
         "labels": [c["label"] for c in raw][:20]})
    if p.get("player") != d.self_player:
        if p["name"] == "SELECT_CHAIN" and not st["probe"]["used"]:
            ch = PM.find_chain(raw, opp_probe_code)
            if ch is not None:
                st["probe"]["opp_chain"] = True
                return "respond", ch, "probe_opp_chain"
        if p["name"] == "SELECT_IDLECMD":
            return "break", None, None
        return "respond", (PM.choose_pass(raw) or raw[0]), "probe_opp_pass"
    if p["name"] == "SELECT_CHAIN":
        if st["probe"].get("trigger_accepted") and \
                st["probe"].get("opp_chain") and not st["probe"]["used"]:
            offer = PM.find_chain(raw, target)
            if offer is not None:
                st["probe"].update({"offered": True, "used": True,
                                    "neg_ev0": len(d.session.events)})
                return "respond", offer, "probe_chain"
        return "respond", (PM.choose_pass(raw) or raw[0]), "probe_chain_pass"
    if p["name"] == "SELECT_EFFECTYN":
        ch = next((c for c in raw if c["label"].startswith("no")), None)
        return "respond", (ch or raw[0]), "probe_effectyn_decline"
    if p["name"] == "SELECT_CARD":
        if st["probe"].get("trigger_accepted") and \
                not st["probe"].get("detach_done") and \
                not st["probe"].get("opp_chain"):
            ch = None
            if probe_detach_cid is not None:
                ch = PM.find_card(raw, probe_detach_cid)
            if ch is None:
                ch = next((c for c in raw
                           if any(z == 132 for _, z in
                                  PM.label_cards(c["label"]))), None)
            if ch is None:
                ch = PM.choose_first(raw, ("select",))
            if ch is not None:
                st["probe"]["detach_done"] = True
                st["probe"]["detached"] = ch["label"]
                return "respond", ch, "probe_trigger_detach"
        ch = PM.choose_first(raw, ("select",)) or PM.choose_pass(raw)
        if ch is not None:
            if st["probe"]["used"]:
                st["probe"]["overlay_selected"] = ch["label"]
            return "respond", ch, "probe_card"
        return "break", None, None
    if p["name"] == "SELECT_OPTION":
        ch = PM.choose_first(raw, ("option",)) or raw[0]
        return "respond", ch, "probe_option"
    if p["name"] == "SELECT_PLACE":
        return "respond", raw[0], "probe_place"
    if p["name"] == "SELECT_POSITION":
        ch = PM.choose_first(raw, ("position",))
        return "respond", (ch or raw[0]), "probe_position"
    if p["name"] == "SELECT_IDLECMD":
        return "break", None, None
    ch = PM.choose_pass(raw) or raw[0]
    return "respond", ch, "probe_other"
