"""Desirae link-1 Requiem equip setup helpers."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112 import runtime as RT

HAND = (1, 0, 0, 0)


def _drain_to_idle(d, pick_card=None, pick_unselect=None,
                   pick_place=True, pick_pos=True):
    for _ in range(24):
        if d.ev.get("kind") != "prompt" or d.ev["prompt"]["name"] == "SELECT_IDLECMD":
            return True
        p = d.ev["prompt"]
        raw, _ = d.raw()
        name = p["name"]
        if name == "SELECT_CARD":
            ch = None
            if pick_card:
                ch = next((c for c in raw if pick_card in c["label"]), None)
            ch = ch or raw[0]
        elif name == "SELECT_UNSELECT_CARD":
            ch = next((c for c in raw if pick_unselect and
                       pick_unselect in c["label"]), None)
            ch = ch or next((c for c in raw if not c["label"].startswith("unselect_pick:c82135803")), raw[0])
        elif name == "SELECT_PLACE":
            ch = raw[0]
        elif name == "SELECT_POSITION":
            ch = next((c for c in raw if c["label"] == "position:1"), raw[0])
        else:
            ch = EL.pass_choice(raw)
        if ch is None:
            return False
        d.respond(ch, "step")
    return d.ev.get("kind") == "prompt" and d.ev["prompt"]["name"] == "SELECT_IDLECMD"


def requiem_equip_setup(d):
    """From 0102 desirae_field terminal: Reborn Lacrima, Link-1 Requiem, equip."""
    raw, _ = d.raw()
    ch = EL.find(raw, "c%d" % EL.REBORN, ("activate",))
    if ch is None:
        return {"step": "reborn", "offered": False,
                "labels": EL.labels(raw)[:12]}
    d.respond(ch, "reborn_lacrima")
    if not _drain_to_idle(d, pick_card="c28803166@p0:16"):
        return {"step": "reborn", "offered": True, "resolved": False}
    raw, _ = d.raw()
    ch = EL.find(raw, "spsummon:c%d" % EL.REQ)
    if ch is None:
        return {"step": "link_requiem", "offered": False,
                "labels": EL.labels(raw)[:12]}
    d.respond(ch, "link_requiem")
    _drain_to_idle(d, pick_unselect="c28803166")
    raw, _ = d.raw()
    labels = [c for c in raw or () if str(c.get("label", "")).startswith(
        "activate:c%d" % EL.REQ)]
    if not labels:
        return {"step": "equip", "offered": False,
                "labels": EL.labels(raw)[:12]}
    d.respond(labels[-1], "requiem_equip")
    _drain_to_idle(d, pick_card="c%d" % EL.DESIRAE)
    return {"step": "done",
            "mzone": [c["code"] for c in EL.card_list(d, "0", "mzone")],
            "szone": [c["code"] for c in EL.card_list(d, "0", "szone")]}


def _basic_route(cap="desirae_equip_seq", hvec=HAND, extra_hand=()):
    route = EL.load_evidence("strict", hvec, cap)
    deck = EL.source_deck(hvec, "loose")
    hand = list(route.get("hand") or [])
    if extra_hand:
        comps = [c for c in hand if int(c) in (60764609, 98567237,
                                               97651498, 28803166)]
        hand = comps + [int(x) for x in extra_hand]
        fill = RT.fillers(RT.get_pool(), "A")
        while len(hand) < 5:
            hand.append(int(fill[len(hand)]))
        hand = hand[:5]
    return route, deck, hand


