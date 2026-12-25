"""Follow a backward plan through real ocgcore prompts, one plan step at a time."""
from experiments.circular_v2.r6.card_overlay import make_overlay_corpus
from experiments.circular_v2.r6.continuation import Driver
from experiments.circular_v2.r6.continuation_util import make_controlled_spec
from experiments.circular_v2.r6.core import root_path

from . import prompt_match as PM
from .engine_prompts import (_after_consume, _consume_card, _opp_choice,
                             _self_probe_choice, _start_step, same_turn_step)
from .engine_summary import (_check_probe, _plan_hand, _result, _run_inspect,
                             _summary)


def replay_plan(deck, plan, hand=None, field=(), grave=(), szone=(),
                opp_hand=None, seed=7, max_prompts=240, probe_code=None,
                end_turn=None, probe_accept=True, inspect_lua=None,
                same_turn=False, opp_probe_code=59438930,
                probe_detach_cid=None):
    """Replay plan steps on real ocgcore; optionally probe granted negate."""
    hand = list(hand) if hand is not None else _plan_hand(plan)
    opp_hand = list(opp_hand if opp_hand is not None else [89631139] * 5)
    sp = make_controlled_spec(deck, hand, mzone=field, szone=szone,
                               grave=grave, opp_hand=opp_hand, seed=seed)
    root = root_path()
    corpus = make_overlay_corpus(root=root)
    d = Driver(sp, root, corpus)
    steps = list(plan.get("steps") or ())
    st = {"idx": 0, "started": False, "pending": [], "trace": [],
          "warnings": [], "mismatch": None,
          "probe": {"started": False, "offered": False, "used": False,
                    "negated": False, "overlay_selected": None}}
    target = int(plan.get("target") or
                 next((s["target"] for s in steps if s.get("op") == "xyz_summon"),
                      0))
    end_turn = (probe_code is not None) if end_turn is None else bool(end_turn)
    try:
        out = _loop(d, steps, st, target, probe_code, end_turn, max_prompts,
                     probe_accept, inspect_lua, same_turn, opp_probe_code,
                     probe_detach_cid)
        if inspect_lua:
            out["inspect_logs"] = st.get("inspect_logs", [])
        return out
    finally:
        d.close()
        corpus.close()


def _loop(d, steps, st, target, probe_code, end_turn, max_prompts,
          probe_accept=True, inspect_lua=None, same_turn=False,
          opp_probe_code=59438930, probe_detach_cid=None):
    ev0 = len(d.session.events)
    while len(st["trace"]) < max_prompts:
        if d.ev.get("kind") != "prompt":
            st["mismatch"] = {"reason": "duel_ended",
                              "ev": d.ev.get("kind")}
            break
        p = d.ev["prompt"]
        raw, err = d.raw()
        if err:
            st["mismatch"] = {"reason": "unsupported_prompt",
                              "prompt": p["name"], "error": err}
            break
        if st["probe"]["started"] and st["probe"].get("same_turn"):
            action, ch, note = same_turn_step(
                d, st, p, raw, target, opp_probe_code, probe_detach_cid)
            if action == "break":
                break
            _respond(d, st, p, ch, note)
            continue
        if st["probe"]["started"]:
            st.setdefault("probe_log", []).append(
                {"prompt": p["name"], "player": p.get("player"),
                 "labels": [c["label"] for c in raw][:20]})
            if p.get("player") != d.self_player:
                if p["name"] == "SELECT_IDLECMD":
                    if st["probe"].get("card_activated"):
                        break
                    ch = PM.find_prefix_card(raw, ("activate",), probe_code)
                    if ch is not None:
                        st["probe"]["card_activated"] = True
                        st["probe"]["ev0"] = len(d.session.events)
                        _respond(d, st, p, ch, "probe_activate")
                        continue
                ch, note = _opp_choice(p, raw, True, probe_code)
            else:
                if p["name"] == "SELECT_IDLECMD" and st["probe"]["used"]:
                    break
                ch, note = _self_probe_choice(p, raw, st, target, probe_accept)
            _respond(d, st, p, ch, note)
            _check_probe(d, st, probe_code)
            continue
        if p.get("player") != d.self_player:
            ch, note = _opp_choice(p, raw, False, None)
            _respond(d, st, p, ch, note)
            continue
        step = steps[st["idx"]] if st["idx"] < len(steps) else None
        ch = None
        note = None
        if p["name"] == "SELECT_IDLECMD":
            if step is None:
                _run_inspect(d, st, inspect_lua)
                if st.get("pre_probe") is None:
                    st["pre_probe"] = _summary(d.session.snapshot2())
                if end_turn and probe_code:
                    pas = PM.choose_first(raw, ("to_ep",))
                    if pas is not None:
                        st["probe"]["started"] = True
                        st["probe"]["active"] = False
                        _respond(d, st, p, pas, "probe_turn_end")
                        continue
                ch = PM.choose_pass(raw)
                if ch is not None:
                    _respond(d, st, p, ch, "plan_done")
                    break
            elif not st["started"]:
                ch = PM.main_label(step, raw)
                if ch is not None:
                    _start_step(st, step)
                    _after_consume(st, step)
                    note = "main"
        elif p["name"] == "SELECT_CHAIN":
            if step is not None and not st["started"] and step.get("op") == "trigger":
                ch = PM.find_chain(raw, step["card"])
                if ch is not None:
                    _start_step(st, step)
                    _after_consume(st, step)
                    note = "trigger_chain"
            if ch is None:
                ch = PM.choose_pass(raw)
                note = "chain_pass"
        elif p["name"] == "SELECT_EFFECTYN":
            if step is None and same_turn and not st["probe"]["started"]:
                ch = PM.find_effectyn(raw, target, True)
                if ch is not None:
                    st["pre_probe"] = _summary(d.session.snapshot2())
                    st["probe"].update({"started": True, "active": True,
                                        "same_turn": True,
                                        "trigger_accepted": True,
                                        "ev0": len(d.session.events)})
                    _respond(d, st, p, ch, "probe_trigger")
                    continue
            if step is not None and not st["started"] and \
                    step.get("op") in ("trigger", "activate"):
                ch = PM.find_effectyn(raw, step["card"], True)
                if ch is not None:
                    _start_step(st, step)
                    _after_consume(st, step)
                    note = "effectyn"
            if ch is None:
                ch = PM.find_effectyn(raw, 0, False)
                if ch is None:
                    ch = next((c for c in raw if c["label"].startswith("no")), None)
                if ch is None:
                    ch = raw[0]
                note = "effectyn_decline"
        elif p["name"] == "SELECT_CARD":
            if st["started"] and st["pending"]:
                got = _consume_card(st, raw, step)
                if got is not None:
                    ch, note = got
                    _after_consume(st, step)
            if ch is None:
                ch = PM.choose_pass(raw)
                if ch is None:
                    ch = PM.choose_first(raw, ("select",))
                note = "card_decline"
                st["warnings"].append(
                    {"prompt": p["name"], "choice": ch["label"] if ch else None,
                     "step": st["idx"]})
        elif p["name"] == "SELECT_PLACE":
            ch, note = (raw[0], "place")
        elif p["name"] == "SELECT_POSITION":
            ch = PM.choose_first(raw, ("position",))
            if ch is not None and "position:1" in [c["label"] for c in raw]:
                ch = next(c for c in raw if c["label"] == "position:1")
            ch, note = (ch or raw[0]), "position"
        elif p["name"] == "SELECT_OPTION":
            ch, note = (PM.choose_first(raw, ("option",)) or raw[0]), "option"
        else:
            ch = PM.choose_pass(raw) or raw[0]
            note = "other_pass"
        if ch is None:
            st["mismatch"] = {"reason": "plan_step_not_offered",
                              "step": step, "prompt": p["name"],
                              "available": [c["label"] for c in raw][:40]}
            break
        _respond(d, st, p, ch, note)
    return _result(d, st, ev0)


def _respond(d, st, p, ch, note):
    idx = st["idx"]
    st["trace"].append({"i": len(st["trace"]), "prompt": p["name"],
                        "player": p.get("player"), "label": ch["label"],
                        "step": idx, "note": note})
    d.respond(ch, note)
