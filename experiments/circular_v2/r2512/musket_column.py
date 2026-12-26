"""P5 Musket same-column trigger probe."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import necroquip_probe as NP
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

HOST = 32841045  # Magical Musket - Caspar: same-column S/T -> search Musket
TRAP = 20745268
EXTRA = 20745268


def probe_column(same_column=True):
    deck = RT.build_legal_deck(
        {HOST: 3, TRAP: 3, 5230799: 2, K.COMPONENTS[0]: 1},
        list(K.EXTRA_FS_NEC))
    hand = RT.hand_with([TRAP], "A")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               mzone=[HOST],
                               opp_mzone=[{"code": EL.CHAI,
                                           "position": 0x01,
                                           "sequence": 0}])
    ctx = {"did": [], "trigger_offered": False, "trigger_labels": []}
    try:
        def chooser(p, raw, is_self):
            name = p["name"]
            labs = EL.labels(raw)
            if not is_self:
                return NP._pass(raw), "opp_pass", False
            if name == "SELECT_IDLECMD":
                if "trap" not in ctx["did"]:
                    ch = NP._pick(raw, "activate:c%d" % TRAP,
                                  prefixes=("activate",))
                    if ch is not None:
                        ctx["did"].append("trap")
                        return ch, "activate_trap", False
                    return NP._pass(raw), "idle_stop", True
                return NP._pass(raw), "idle_after", True
            if name == "SELECT_PLACE":
                want = "/8/0" if same_column else "/8/1"
                ch = next((c for c in raw
                           if want in str(c.get("label"))), raw[0])
                return ch, "place_" + ("same" if same_column else "off"), False
            if name == "SELECT_CARD":
                ch = next((c for c in raw if
                           str(c.get("label", "")).startswith("select:") and
                           ("c%d" % EL.CHAI) in str(c.get("label"))), None)
                if ch is not None:
                    return ch, "pick_opp_target", False
                return raw[0], "select_first", False
            if name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
                if any(("c%d" % HOST) in l for l in labs):
                    ctx["trigger_offered"] = True
                    ctx["trigger_labels"].append({"prompt": name,
                                                  "labels": labs})
                    ch = next((c for c in raw
                               if ("c%d" % HOST) in str(c.get("label")) and
                               str(c.get("label")).startswith(
                                   ("chain", "yes", "activate"))), None)
                    if ch is not None:
                        return ch, "host_trigger", False
                return NP._pass(raw), "pass_chain", False
            if name in ("SELECT_OPTION", "SELECT_POSITION", "SELECT_UNSELECT_CARD"):
                return raw[0], name.lower(), False
            return raw[0], name.lower(), False

        trace = NP._loop(d, chooser, max_steps=120)
        return {"ok": True, "same_column": same_column, "trace": trace,
                "trigger_offered": ctx["trigger_offered"],
                "trigger_labels": ctx["trigger_labels"],
                "final": NP._snap(d), "did": ctx["did"],
                "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    finally:
        EL.close(d, corpus)


def run():
    P.utf8_stdio()
    P.ensure()
    doc = {"same_column": probe_column(True),
           "off_column": probe_column(False)}
    P.write_json("musket_column.json", doc)
    return doc


if __name__ == "__main__":
    run()
