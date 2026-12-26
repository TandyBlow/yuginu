"""P5 real-engine Musket host probes: hand activation, columns, joint line."""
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


def probe_hand_activation(consume_host=False):
    """Musket trap from hand is legal only while a Musket monster is present."""
    deck = _deck()
    hand = RT.hand_with([TRAP_DESPERADO], "A")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               mzone=[HOST], opp_mzone=_opp_target())
    ctx = {"did": [], "offered_before": None, "offered_after": None,
           "activated": False}
    try:
        def chooser(p, raw, is_self):
            name = p["name"]
            labs = EL.labels(raw)
            if not is_self:
                return NP._pass(raw), "opp_pass", False
            if name == "SELECT_IDLECMD":
                trap_lab = next((l for l in labs
                                 if l.startswith("activate:c%d" % TRAP_DESPERADO)),
                                None)
                if consume_host and "link" not in ctx["did"]:
                    ch = NP._pick(raw, "spsummon:c%d" % K.REQUIEM)
                    if ch is not None:
                        ctx["did"].append("link")
                        return ch, "link_requiem", False
                if "link" in ctx["did"] and "post_checked" not in ctx["did"]:
                    ctx["offered_after"] = trap_lab
                    ctx["did"].append("post_checked")
                if not consume_host and ctx["offered_before"] is None:
                    ctx["offered_before"] = trap_lab
                if trap_lab is not None and not ctx["activated"]:
                    ch = next((c for c in raw
                               if str(c.get("label")) == trap_lab), None)
                    if ch is not None:
                        ctx["activated"] = True
                        return ch, "activate_trap", False
                if consume_host and "post_checked" in ctx["did"]:
                    return NP._pass(raw), "stop_after_link", True
                return NP._pass(raw), "idle_stop", True
            if name == "SELECT_UNSELECT_CARD":
                if "link" in ctx["did"] and "link_mat" not in ctx["did"]:
                    ch = NP._pick(raw, "c%d" % HOST, prefixes=("unselect_pick",))
                    if ch is not None:
                        ctx["did"].append("link_mat")
                        return ch, "pick_host_material", False
                return NP._pick(raw, "finish") or raw[0], "unselect_done", False
            if name == "SELECT_CARD":
                if "pick_trap_target" not in ctx["did"]:
                    ch = next((c for c in raw if
                               str(c.get("label", "")).startswith("select:") and
                               ("c%d" % EL.CHAI) in
                               str(c.get("label", ""))), None)
                    if ch is not None:
                        ctx["did"].append("pick_trap_target")
                        return ch, "pick_trap_target", False
                return raw[0], "select_first", False
            if name == "SELECT_PLACE":
                if "trap_place" not in ctx["did"] and \
                        any("place:" in str(c.get("label")) and "/8/" in
                            str(c.get("label")) for c in raw):
                    ch = next((c for c in raw
                               if "/8/0" in str(c.get("label"))), raw[0])
                    ctx["did"].append("trap_place")
                    return ch, "place_same_column", False
                return raw[0], "place", False
            if name == "SELECT_CHAIN":
                return NP._pick(raw, "chain:0:c%d" % HOST,
                                prefixes=("chain",)) or NP._pass(raw), \
                    "chain_or_pass", False
            if name in ("SELECT_EFFECTYN", "SELECT_OPTION",
                        "SELECT_POSITION"):
                return raw[0], name.lower(), False
            return raw[0], name.lower(), False

        trace = NP._loop(d, chooser)
        return {"ok": True, "trace": trace, "final": NP._snap(d),
                "offered_before": ctx["offered_before"],
                "offered_after": ctx["offered_after"],
                "activated": ctx["activated"], "did": ctx["did"],
                "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    finally:
        EL.close(d, corpus)


def run():
    from experiments.circular_v2.r2512.musket_joint import probe_keep_host_joint
    P.utf8_stdio()
    P.ensure()
    doc = {"hand_activation_keep_host": probe_hand_activation(False),
           "hand_activation_after_consuming_host": probe_hand_activation(True),
           "keep_host_joint_line": probe_keep_host_joint()}
    P.write_json("musket_probes.json", doc)
    return doc


if __name__ == "__main__":
    run()
