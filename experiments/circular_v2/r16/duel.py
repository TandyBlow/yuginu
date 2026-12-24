"""Real ocgcore duel runner with full battle protocol and replay."""
import time

from ..native_duel import DuelSession
from ..choice_filter import prompt_choices, p0_legal_choices
from ..replay import prompt_hash, make_entry, entry_to_choice
from .snapshot import parse_plain


def normalize_spec(spec):
    s = dict(spec)
    s.setdefault("allow_battle", True)
    if "symmetry_prune" not in s:
        s["symmetry_prune"] = {"unselect": True, "position": False,
                               "place": False}
    s.setdefault("forbidden", set())
    return s


def _apply_events(state, events):
    for e in events[state["seen_events"]:]:
        k = e["kind"]
        if k == "new_turn":
            state["turn_count"] += 1
            state["turn_player"] = e["player"]
        elif k == "new_phase":
            state["phase"] = int.from_bytes(bytes.fromhex(e["raw"]), "little")
        elif k in ("damage", "pay_lp"):
            state["lp"][e["player"]] = max(0, state["lp"][e["player"]] - e["amount"])
        elif k == "recover":
            state["lp"][e["player"]] += e["amount"]
        elif k == "lpupdate":
            state["lp"][e["player"]] = e["lp"]
    state["seen_events"] = len(events)


class Runner:
    """One live duel session exposed as prompts + responses."""

    def __init__(self, spec, mode="v2", corpus=None, extended=False,
                 script_source=None, strict_scripts=False, prefix=(),
                 store_history=True):
        self.spec = normalize_spec(spec)
        self.mode = mode
        self.self_player = int(self.spec.get("self_player", 0))
        t0 = time.perf_counter()
        self.session = self._make_session(
            mode=mode, corpus=corpus, extended=extended,
            script_source=script_source, strict_scripts=strict_scripts,
            store_history=store_history)
        self.ev = self.session.advance()
        lp = [int(self.spec.get("lp", 8000)), int(self.spec.get("opp_lp", 8000))]
        if self.self_player == 1:
            lp.reverse()
        self.state = {"turn_count": 0, "turn_player": 0, "phase": 0,
                      "lp": lp, "seen_events": 0}
        _apply_events(self.state, self.session.events)
        self.actions = []
        self.decision_count = 0
        self.last_retry = False
        self.init_sec = time.perf_counter() - t0
        self.replay_sec = 0.0
        if prefix:
            self.replay(prefix)

    def _make_session(self, **kw):
        return DuelSession(self.spec, **kw)

    def replay(self, prefix):
        t0 = time.perf_counter()
        for idx, ent in enumerate(prefix):
            if self.ev["kind"] != "prompt":
                raise RuntimeError(f"duel ended before prefix {idx}")
            p = self.ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(
                    f"prefix divergence at {idx}: {ent.get('pt')}:{ent.get('ph')} "
                    f"vs {p['name']}:{prompt_hash(p)}")
            self._respond_raw(entry_to_choice(ent))
            self.actions.append(dict(ent, player=p.get("player")))
        self.replay_sec = time.perf_counter() - t0

    def at_prompt(self):
        return self.ev["kind"] == "prompt"

    def prompt(self):
        return self.ev.get("prompt") if self.ev["kind"] == "prompt" else None

    def legal(self, prompt=None):
        p = prompt or self.prompt()
        if p is None:
            return [], {"blocked": {"reason": "no_prompt"}}
        if p.get("player") == self.self_player:
            legal, meta = p0_legal_choices(p, self.spec)
            return legal or [], meta
        legal, err = prompt_choices(p)
        meta = {"blocked": err, "raw_choices": len(legal or []),
                "legal_choices": len(legal or [])}
        return legal or [], meta

    def _respond_raw(self, choice):
        p = self.prompt()
        self.session.respond(choice)
        self.ev = self.session.advance()
        _apply_events(self.state, self.session.events)
        msgs = self.ev.get("messages", [])
        self.last_retry = any(m["type"] == 1 for m in msgs)
        return p

    def respond(self, choice, record=True):
        p = self.prompt()
        if record and p is not None:
            entry = make_entry(choice, p)
            entry["player"] = p.get("player")
            self.actions.append(entry)
            if p.get("player") == self.self_player:
                self.decision_count += 1
        self._respond_raw(choice)
        return self.ev

    def win_info(self):
        wins = [e for e in self.session.events if e["kind"] == "win"]
        if not wins:
            return None
        w = wins[-1]
        if w["player"] == self.self_player:
            status = "WIN_SELF"
        elif w["player"] == (self.self_player ^ 1):
            status = "WIN_OPP"
        else:
            status = "DRAW"
        return {"status": status, "winner": w["player"], "reason": w["reason"]}

    def snapshot(self):
        try:
            return parse_plain(self.session.snapshot())
        except Exception:
            return None

    def snapshot2(self):
        try:
            return self.session.snapshot2()
        except Exception:
            return None

    def close(self):
        try:
            self.session.close()
        except Exception:
            pass


def make_runner(spec, mode="v2", corpus=None, extended=False, prefix=(),
                script_source=None, strict_scripts=False):
    return Runner(spec, mode=mode, corpus=corpus, extended=extended,
                  script_source=script_source, strict_scripts=strict_scripts,
                  prefix=prefix)
