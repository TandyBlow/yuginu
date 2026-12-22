"""Real-engine Elfnote trap fulfillment scenario."""
from .continuation import Driver, make_controlled_spec
from .core import ELF_CAND, load_r6_deck
from .fulfillment_common import state_summary


def _elf(root):
    return load_r6_deck(ELF_CAND, root)


def rhapsodia_trap(root, corpus):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [89631139] * 5,
        mzone=[{"code": 84815190, "position": 1, "sequence": 2}],
        szone=[{"code": 24092792, "position": 0x0A, "sequence": 0}],
        grave=[13597785],
        opp_hand=[55144522, 89631139, 89631139, 89631139, 89631139],
        opp_szone=[{"code": 64491754, "position": 1, "sequence": 0}])
    drv = Driver(sp, root, corpus)
    rec = {"id": "elf.rhapsodia_trap_end_phase",
           "source": "controlled_reconstructed",
           "notes": "opponent passes from Main; trap activates in End Phase"}
    try:
        drv.end_to_opp_main()
        raw, _ = drv.raw()
        to_ep = next((c for c in raw if c["label"] == "to_ep"), raw[0])
        drv.respond(to_ep, "opp_to_end_phase")
        started = False
        for _ in range(50):
            if drv.ev["kind"] != "prompt":
                break
            p = drv.ev["prompt"]
            raw, err = drv.raw()
            if err:
                break
            labs = [c["label"] for c in raw]
            if p.get("player") == drv.self_player and any(
                    "c24092792" in x for x in labs):
                drv.respond(next(c for c in raw
                                 if "c24092792" in c["label"]), "trap")
                started = True
                continue
            if started and p.get("player") == drv.opponent and \
                    p["name"] == "SELECT_IDLECMD" and not drv.session.chain_active:
                break
            if p.get("player") == drv.self_player:
                if p["name"] == "SELECT_CHAIN":
                    decline = next((c for c in raw
                                    if c["label"].startswith("no_chain")), None)
                    drv.respond(decline or raw[0], "decline_chain")
                    continue
                if p["name"] in ("SELECT_EFFECTYN", "SELECT_YESNO"):
                    yes = next((c for c in raw
                                if c["label"].startswith("yes")), None)
                    drv.respond(yes or raw[0], "yes")
                    continue
                drv.respond(raw[0], "select")
                continue
            drv.respond(next((c for c in raw
                              if c["label"].startswith("no_chain")), raw[0]),
                        "opp_pass")
        snap = drv.session.snapshot2()
        st = state_summary(snap)
        acts = []
        for e in drv.session.events:
            if e["kind"] == "chain_activate":
                acts.append({"code": e["code"], "controller": e["controller"]})
        rec["activations"] = acts
        rec["state"] = st
        rec["trace"] = drv.trace[-15:]
        rec["core_errors"] = list(drv.session.core.errors)
        rec["checks"] = {
            "trap_activated": any(a["code"] == 24092792 for a in acts),
            "hand_monster_sent_as_cost": 89631139 in st["our_grave"],
            "grave_elfnote_summoned": any(
                e["code"] == 13597785 for e in st["our_field"]),
            "opponent_faceup_card_disabled": any(
                e["code"] == 64491754 and e["disabled"]
                for e in st["opp_szone"]),
        }
        return rec
    finally:
        drv.close()
