"""Replay a real winning route and trace prompts, events and zone changes."""
import time
from collections import Counter

from ..r16.search_core import _do
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r18 import v2_features as VF
from . import paths


def _zone_summary(snap, player=None):
    if not snap:
        return {}
    out = {}
    ps = (0, 1) if player is None else (player,)
    for p in ps:
        z = snap["zones"][str(p)]
        out[str(p)] = {
            "hand": [c.get("code", 0) for c in z.get("hand", [])],
            "mzone": [(c.get("code"), c.get("sequence"), c.get("position"))
                      for c in z.get("mzone", [])],
            "szone": [(c.get("code"), c.get("sequence"), c.get("position"))
                      for c in z.get("szone", [])],
            "grave": [c.get("code", 0) for c in z.get("grave", [])],
            "removed": [c.get("code", 0) for c in z.get("removed", [])],
            "extra": [c.get("code", 0) for c in z.get("extra", [])],
        }
    return out


def trace_route(spec, route, viewer=1, corpus=None, max_steps=600):
    corpus = corpus or shared_corpus_instance()
    t0 = time.perf_counter()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=(), stop_gc=True)
    steps, all_events, snaps = [], [], []
    root_snap, first_own_idx = None, None
    prev_ev = 0
    try:
        for idx, ent in enumerate(route[:max_steps]):
            if r.win_info() or r.ev["kind"] != "prompt":
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                break
            from . import fairness as _F
            ch = _F._match_choice(legal, ent.get("label"))
            if ch is None:
                steps.append({"i": idx, "mismatch": True,
                              "want": ent.get("label"),
                              "legal": [c["label"] for c in legal][:6]})
                break
            snap = r.snapshot2()
            if p.get("player") == viewer and root_snap is None:
                root_snap = snap
                first_own_idx = idx
            prompt_cards = [{"code": c.get("code"),
                             "info": dict(c.get("info") or {})}
                            for c in (p.get("cards") or [])]
            chosen_cards = []
            for c in (ch.get("cards") or []):
                info = dict(c.get("info") or {})
                if not info:
                    match = next((pc for pc in prompt_cards
                                  if pc.get("code") == c.get("code")), None)
                    if match:
                        info = dict(match.get("info") or {})
                chosen_cards.append({"code": c.get("code"), "info": info})
            entry, retry = _do(r, ch, p)
            evs = r.session.events[prev_ev:]
            prev_ev = len(r.session.events)
            st = {"i": idx, "pt": p.get("name"), "player": p.get("player"),
                  "label": ch["label"], "chosen_cards": chosen_cards,
                  "prompt_cards": prompt_cards, "n_legal": len(legal),
                  "retry": bool(retry), "events": evs,
                  "restrictions": snap.get("restrictions"),
                  "normal_activity": snap.get("normal_summon_activity"),
                  "lp": list(snap.get("lp", [])),
                  "chain": len(snap.get("chain") or []),
                  "turn": snap.get("turn_count"),
                  "turn_player": snap.get("turn_player"),
                  "phase": snap.get("phase")}
            steps.append(st)
            all_events.extend((idx, e) for e in evs)
            if r.win_info():
                break
        final_snap = r.snapshot2() if r.ev["kind"] == "prompt" or r.win_info() else None
        win = r.win_info()
        return {"ok": win is not None and win.get("winner") == viewer,
                "win": win, "steps": steps, "events": all_events,
                "root_snap": root_snap, "first_own_idx": first_own_idx,
                "final_snap": final_snap, "final_state": dict(r.state),
                "route_len": len(route),
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}",
                "steps": steps, "events": all_events,
                "root_snap": root_snap, "first_own_idx": first_own_idx,
                "final_snap": None, "final_state": dict(r.state),
                "route_len": len(route),
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    finally:
        r.close()


def compact_events_for_tactic(events):
    """Summarise events into the resource-relevant categories."""
    out = {k: [] for k in (
        "moves", "draws", "chain_activations", "summons", "spsummonings",
        "damages", "attacks", "battles", "sets", "pay_lp", "recover",
        "random", "win")}
    for step, e in events:
        k = e.get("kind")
        if k == "move":
            out["moves"].append({"step": step, "code": e["code"],
                                 "from": e["from"], "to": e["to"],
                                 "reason": e.get("reason")})
        elif k == "draw":
            out["draws"].append({"step": step, "player": e["player"],
                                 "count": e["count"], "codes": e["codes"]})
        elif k == "chain_activate":
            out["chain_activations"].append({
                "step": step, "code": e["code"],
                "controller": e.get("controller"),
                "location": e.get("location"),
                "sequence": e.get("sequence"),
                "desc_code": e.get("desc_code"),
                "desc_index": e.get("desc_index")})
        elif k in ("summoning", "spsummoning"):
            out["summons" if k == "summoning" else "spsummonings"].append(
                {"step": step, "code": e["code"], "info": e["info"]})
        elif k == "damage":
            out["damages"].append({"step": step, "player": e["player"],
                                   "amount": e["amount"]})
        elif k == "attack":
            out["attacks"].append({"step": step, "attacker": e["attacker"],
                                   "target": e.get("target")})
        elif k == "battle":
            out["battles"].append({"step": step, "attacker":
                                   e.get("attacker"),
                                   "attacker_atk": e.get("attacker_atk")})
        elif k == "set":
            out["sets"].append({"step": step, "code": e["code"],
                                "info": e["info"]})
        elif k == "pay_lp":
            out["pay_lp"].append({"step": step, "player": e["player"],
                                  "amount": e["amount"]})
        elif k == "recover":
            out["recover"].append({"step": step, "player": e["player"],
                                   "amount": e["amount"]})
        elif k in ("random_selected", "rng"):
            out["random"].append({"step": step, "kind": k})
        elif k == "win":
            out["win"].append({"step": step, "player": e["player"],
                               "reason": e.get("reason")})
    return out


def link_meta(code):
    m = VF.meta(code)
    return {"link": bool(m.get("link")), "rating": m.get("level", 0),
            "atk": m.get("atk_eff", 0), "name": m.get("name")}
