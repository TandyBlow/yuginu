"""Prefix replay, prompt filtering, and decision frontier detection."""
import hashlib

from .native_duel import DuelSession
from .native_protocol import UnsupportedMessage
from .opponent import select as opp_select
from .goals import check as check_goal
from .choice_filter import prompt_choices, p0_legal_choices, order_choices


class ReplayDivergence(RuntimeError):
    pass


def prompt_hash(prompt):
    raw = prompt.get("raw_payload_hex")
    if raw is None:
        raw = prompt["raw"]
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def make_entry(choice, prompt):
    val = choice["value"] if choice["kind"] == "i" else choice["value"].hex()
    return {"kind": choice["kind"], "value": val, "label": choice["label"],
            "pt": prompt["name"], "ph": prompt_hash(prompt)}


def entry_to_choice(entry):
    val = entry["value"] if entry["kind"] == "i" else bytes.fromhex(entry["value"])
    return {"kind": entry["kind"], "value": val, "label": entry.get("label", "")}


def _settle(spec, mode, session, ev, work, goal, collect_snapshot, keep_live):
    while True:
        if ev["kind"] == "end":
            return {"status": "end", "prefix": work, "prompt": None,
                    "snapshot": session.snapshot() if collect_snapshot else None,
                    "events": list(session.events), "core_errors": list(session.core.errors)}
        p = ev["prompt"]
        snap = session.snapshot() if collect_snapshot else None
        if snap is not None and snap[1] > spec.get("turn_limit", 2):
            return {"status": "dead", "prefix": work, "prompt": p,
                    "snapshot": snap, "reason": "turn_limit",
                    "events": list(session.events)}
        if goal and snap is not None:
            hit = check_goal(goal, snap, session, spec)
            if hit:
                return {"status": "goal", "prefix": work, "prompt": p,
                        "snapshot": snap, "goal": hit, "events": list(session.events),
                        "chain_active": tuple(session.chain_active),
                        "core_errors": list(session.core.errors)}
        if p.get("player") == 1:
            raw, err = prompt_choices(p)
            if err:
                return {"status": "blocked", "prefix": work, "prompt": p,
                        "snapshot": snap, "reason": err, "events": list(session.events)}
            choice = opp_select(p, raw, session, spec)
            if choice is None:
                return {"status": "dead", "prefix": work, "prompt": p,
                        "snapshot": snap, "reason": "opponent_policy_no_choice",
                        "events": list(session.events)}
            work.append(make_entry(choice, p))
            session.respond(choice)
            ev = session.advance()
            continue
        legal, meta = p0_legal_choices(p, spec)
        if meta["blocked"]:
            return {"status": "blocked", "prefix": work, "prompt": p,
                    "snapshot": snap, "reason": meta["blocked"],
                    "events": list(session.events)}
        if not legal:
            return {"status": "dead", "prefix": work, "prompt": p,
                    "snapshot": snap, "reason": "no_legal_choice",
                    "events": list(session.events)}
        if len(legal) == 1:
            choice = legal[0]
            work.append(make_entry(choice, p))
            session.respond(choice)
            ev = session.advance()
            continue
        legal = order_choices(legal)
        res = {"status": "decision", "prefix": work, "prompt": p,
               "choices": legal, "snapshot": snap, "events": list(session.events),
               "chain_active": tuple(session.chain_active),
               "meta": meta, "core_errors": list(session.core.errors)}
        if keep_live:
            res["_live"] = (session, ev)
        return res


def drive_prefix(spec, mode, prefix, goal=None, corpus=None, root=None,
                 collect_snapshot=True, live=None, pending_choice=None,
                 keep_live=False):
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
            session = DuelSession(spec, mode=mode, corpus=corpus, root=root)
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
        res = _settle(spec, mode, session, ev, work, goal, collect_snapshot, keep_live)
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
                "msg_id": exc.msg_id, "raw": exc.raw.hex()}, "events": []}
    except Exception as exc:
        if session is not None:
            session.close()
        return {"status": "error", "prefix": list(prefix), "prompt": None,
                "snapshot": None, "reason": f"{type(exc).__name__}: {exc}", "events": []}
