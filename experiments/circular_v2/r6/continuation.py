"""Drive real duels past turn end, opponent actions, and quick-effect chains."""
from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..replay import make_entry
from .continuation_replay import ReplayMixin
from .continuation_util import (PASS_PREF, _end_choice, _find_code_choice,
                                _pref_choice, make_controlled_spec)
from .core import r6_cfg


class Driver(ReplayMixin):
    def __init__(self, spec, root, corpus, cfg=None):
        self.cfg = cfg or r6_cfg(node_budget=10, time_budget=5.0)
        ws = resolve_spec(spec, self.cfg.pruning_mode,
                          self.cfg.symmetry_prune())
        self.self_player = int(spec.get("self_player", 0))
        self.opponent = 1 - self.self_player
        self.session = DuelSession(
            ws, mode=self.cfg.pruning_mode, corpus=corpus, root=root,
            extended=True, script_source=self.cfg.script_source,
            strict_scripts=self.cfg.strict_scripts,
            allow_missing_scripts=self.cfg.allow_missing_scripts)
        self.ev = self.session.advance()
        self.trace = []
        self.entries = []
        self.turn_player = self.self_player
        self._ev_ptr = 0
        self._sync()

    def _sync(self):
        for e in self.session.events[self._ev_ptr:]:
            if e["kind"] == "new_turn":
                self.turn_player = e["player"]
        self._ev_ptr = len(self.session.events)

    def raw(self):
        if self.ev["kind"] != "prompt":
            return None, None
        return prompt_choices(self.ev["prompt"])

    def respond(self, ch, note=""):
        p = self.ev["prompt"]
        self.entries.append(make_entry(ch, p))
        self.trace.append({"prompt": p["name"], "player": p.get("player"),
                           "label": ch["label"], "note": note})
        self.session.respond(ch)
        self.ev = self.session.advance()
        self._sync()

    def opponent_activate(self, code, picker=None, our_codes=(),
                          our_prefixes=("chain", "activate", "yes"),
                          max_steps=120):
        raw, err = self.raw()
        if err:
            return {"ok": False, "reason": "unsupported", "error": err}
        ch = _find_code_choice(raw, (code,), ("activate", "chain", "sset",
                                              "spsummon"))
        if ch is None:
            return {"ok": False, "reason": "opponent_action_not_legal",
                    "code": code,
                    "available": [c["label"] for c in raw]}
        ev0 = len(self.session.events)
        offers = []
        self.respond(ch, f"opponent_activate:{code}")
        used = [False]

        def choose(p, raw2):
            if picker:
                got = picker(self, p, raw2)
                if got is not None:
                    return got
            if p.get("player") == self.self_player:
                if p["name"] in ("SELECT_CHAIN", "SELECT_EFFECTYN",
                                 "SELECT_YESNO") and not used[0]:
                    hit = _find_code_choice(raw2, our_codes, our_prefixes)
                    if hit is not None:
                        used[0] = True
                        return hit
                if p["name"] in ("SELECT_CHAIN", "SELECT_EFFECTYN",
                                 "SELECT_YESNO"):
                    return _pref_choice(raw2) or raw2[0]
                hit = _find_code_choice(raw2, our_codes) if our_codes else None
                if hit is not None:
                    return hit
                return raw2[0]
            if p["name"] in ("SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO"):
                return _pref_choice(raw2) or raw2[0]
            return raw2[0]

        for _ in range(max_steps):
            if self.ev["kind"] != "prompt":
                break
            p = self.ev["prompt"]
            raw2, err2 = self.raw()
            if err2:
                break
            if p.get("player") == self.self_player and p["name"] in (
                    "SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO"):
                offers.append({"step": len(self.trace), "prompt": p["name"],
                               "labels": [c["label"] for c in raw2]})
            if (p["name"] == "SELECT_IDLECMD" and
                    self.turn_player == self.opponent and
                    self.session.chain_active == [] and
                    any(e["kind"] == "chain_activate"
                        for e in self.session.events[ev0:])):
                break
            if (p["name"] == "SELECT_IDLECMD" and
                    p.get("player") == self.self_player and
                    self.session.chain_active == [] and
                    any(e["kind"] == "chain_activate"
                        for e in self.session.events[ev0:])):
                break
            self.respond(choose(p, raw2), "chain")
        evs = self.session.events[ev0:]
        act = [e for e in evs if e["kind"] == "chain_activate"]
        return {
            "ok": True, "code": code, "choice": ch["label"],
            "activations": [{"code": e["code"], "controller": e["controller"],
                             "desc_code": e["desc_code"]}
                            for e in act],
            "chain_negated": sum(1 for e in evs if e["kind"] == "chain_negated"),
            "chain_disabled": sum(1 for e in evs if e["kind"] == "chain_disabled"),
            "chain_solved": sum(1 for e in evs if e["kind"] == "chain_solved"),
            "chain_offers": offers,
            "prompt": (self.ev.get("prompt") or {}).get("name")
            if self.ev["kind"] == "prompt" else None,
            "snapshot": self.session.snapshot2(),
            "trace": [dict(x) for x in self.trace],
            "core_errors": list(self.session.core.errors),
        }

    def inject_add(self, code, player, location, sequence=0, position=0x0A):
        lua = (f"local ok,err=pcall(function() Debug.AddCard({code},{player},"
               f"{player},{location},{sequence},{position}) end) "
               "Debug.Message('R6INJECT '..tostring(ok)..':'..tostring(err))")
        self.session.extras["r6_inject.lua"] = lua.encode()
        self.session.core.load("r6_inject.lua")
        msgs = [e["message"] if isinstance(e, dict) else e
                for e in self.session.core.logs]
        return next((m for m in reversed(msgs) if m.startswith("R6INJECT ")),
                    None)

    def query_counters(self, counter=0x52):
        lua = ("local g=Duel.GetFieldGroup(0,LOCATION_MZONE,0) "
               "local tc=g:GetFirst() while tc do Debug.Message('R6COUNT '.."
               "tc:GetOriginalCode()..':'..tc:GetCounter(%d)) "
               "tc=g:GetNext() end" % counter)
        self.session.extras["r6_query.lua"] = lua.encode()
        self.session.core.load("r6_query.lua")
        out = {}
        for entry in self.session.core.logs:
            text = entry["message"] if isinstance(entry, dict) else entry
            if text.startswith("R6COUNT "):
                a, b = text[8:].split(":")
                out[int(a)] = int(b)
        return [{"code": k, "counter": v} for k, v in sorted(out.items())]

    def close(self):
        self.session.close()
