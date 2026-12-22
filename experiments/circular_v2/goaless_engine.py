"""Prefix replay and settlement for goal-less exploration."""
from .native_duel import DuelSession
from .native_protocol import UnsupportedMessage
from .opponent import select as opp_select
from .choice_filter import prompt_choices, p0_legal_choices, order_choices
from .replay import ReplayDivergence, prompt_hash, make_entry, entry_to_choice

PASS_LABELS = ("to_ep", "no_chain")


def _blocked(work, p, snap, reason, events, stops):
    return {"status": "blocked", "prefix": work, "prompt": p, "snapshot": snap,
            "reason": reason, "events": events, "stops": stops}


def _settle2(spec, mode, session, ev, work, keep_live, order_fn, stop_hook,
             state_hook=None):
    stops = []
    while True:
        if ev["kind"] == "end":
            return {"status": "end", "prefix": work, "prompt": None,
                    "snapshot": session.snapshot2(), "events": list(session.events),
                    "core_errors": list(session.core.errors), "stops": stops}
        p = ev["prompt"]
        if state_hook is not None:
            state_hook(session, p, ev, work)
        if session.turn_count() > spec.get("turn_limit", 2):
            return {"status": "turn_limit", "prefix": work, "prompt": p,
                    "snapshot": session.snapshot2(), "reason": "turn_limit",
                    "events": list(session.events), "stops": stops}
        if p.get("player") == 1:
            raw, err = prompt_choices(p)
            if err:
                return _blocked(work, p, session.snapshot2(), err, list(session.events), stops)
            choice = opp_select(p, raw, session, spec)
            if choice is None:
                return {"status": "dead", "prefix": work, "prompt": p,
                        "snapshot": session.snapshot2(), "reason": "opponent_policy_no_choice",
                        "events": list(session.events), "stops": stops}
            work.append(make_entry(choice, p))
            session.respond(choice)
            ev = session.advance()
            continue
        legal, meta = p0_legal_choices(p, spec)
        if meta["blocked"]:
            return _blocked(work, p, session.snapshot2(), meta["blocked"],
                            list(session.events), stops)
        if not legal:
            reason = "symmetry_pruned_no_choice" if meta.get("symmetry_pruned") else "no_legal_choice"
            return {"status": "dead", "prefix": work, "prompt": p,
                    "snapshot": session.snapshot2(), "reason": reason,
                    "events": list(session.events), "stops": stops}
        if len(legal) == 1:
            choice = legal[0]
            if not session.chain_active and choice["label"] in PASS_LABELS:
                stop = {"prefix": list(work), "snapshot": session.snapshot2(),
                        "prompt": p, "choice": choice["label"], "auto": True,
                        "events": list(session.events),
                        "chain_active": tuple(session.chain_active)}
                stops.append(stop)
                if stop_hook is not None:
                    stop_hook(stop)
            work.append(make_entry(choice, p))
            session.respond(choice)
            ev = session.advance()
            continue
        legal = order_fn(legal) if order_fn is not None else order_choices(legal)
        res = {"status": "decision", "prefix": work, "prompt": p, "choices": legal,
               "snapshot": session.snapshot2(), "events": list(session.events),
               "chain_active": tuple(session.chain_active), "meta": meta,
               "core_errors": list(session.core.errors), "stops": stops}
        if keep_live:
            res["_live"] = (session, ev)
        return res


def drive_prefix2(spec, mode, prefix, corpus=None, root=None, live=None,
                  pending_choice=None, keep_live=False, order_fn=None,
                  stop_hook=None, state_hook=None):
    session = None
    try:
        if live is not None:
            session, ev = live
            work = list(prefix)
            if pending_choice is not None:
                if ev["kind"] != "prompt":
                    raise ReplayDivergence("live state is not a prompt")
                last = work[-1]
                p = ev["prompt"]
                if last.get("pt") != p["name"] or last.get("ph") != prompt_hash(p):
                    raise ReplayDivergence("live prompt mismatch")
                session.respond(pending_choice)
                ev = session.advance()
        else:
            session = DuelSession(spec, mode=mode, corpus=corpus, root=root, extended=True)
            ev = session.advance()
            for idx, ent in enumerate(prefix):
                if ev["kind"] != "prompt":
                    raise ReplayDivergence(f"duel ended before prefix step {idx}")
                p = ev["prompt"]
                if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                    raise ReplayDivergence(
                        f"prompt mismatch at step {idx}: expected {ent.get('pt')}:{ent.get('ph')} "
                        f"got {p['name']}:{prompt_hash(p)}")
                session.respond(entry_to_choice(ent))
                ev = session.advance()
            work = list(prefix)
        res = _settle2(spec, mode, session, ev, work, keep_live, order_fn,
                       stop_hook, state_hook=state_hook)
        if keep_live and "_live" in res:
            return res
        session.close()
        res.pop("_live", None)
        return res
    except ReplayDivergence:
        if session is not None:
            session.close()
        raise
    except UnsupportedMessage as exc:
        if session is not None:
            session.close()
        return {"status": "blocked", "prefix": list(prefix), "prompt": None,
                "snapshot": None, "reason": {"reason": "unsupported_message",
                "msg_id": exc.msg_id, "raw": exc.raw.hex()}, "events": [], "stops": []}
    except Exception as exc:
        if session is not None:
            session.close()
        return {"status": "error", "prefix": list(prefix), "prompt": None,
                "snapshot": None, "reason": f"{type(exc).__name__}: {exc}",
                "events": [], "stops": []}
