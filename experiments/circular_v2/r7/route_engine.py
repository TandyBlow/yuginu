"""Recording duel driver for independent semantic route replay."""
import time

from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..replay import make_entry, prompt_hash
from ..r6.continuation_util import _pref_choice
from .core import route_cfg

LEVEL_LUA = r'''
local function emit(p)
  local g = Duel.GetFieldGroup(p, LOCATION_MZONE, 0)
  local c = g:GetFirst()
  while c do
    Debug.Message('R7LEVEL '..p..':'..c:GetSequence()..':'..c:GetOriginalCode()..':'..c:GetLevel())
    c = g:GetNext()
  end
end
emit(0); emit(1)
'''


class RecordDriver:
    def __init__(self, spec, root, corpus, cfg=None, script_source="lua",
                 prompt_hook=None):
        self.cfg = cfg or route_cfg()
        ws = resolve_spec(spec, self.cfg.pruning_mode, self.cfg.symmetry_prune())
        self.self_player = int(spec.get("self_player", 0))
        self.opponent = 1 - self.self_player
        self.spec = ws
        self.session = DuelSession(
            ws, mode=self.cfg.pruning_mode, corpus=corpus, root=root,
            extended=True, script_source=script_source,
            strict_scripts=self.cfg.strict_scripts,
            allow_missing_scripts=self.cfg.allow_missing_scripts)
        self.ev = self.session.advance()
        self.entries = []
        self.records = []
        self.clock = time.perf_counter()
        self.semantic_step = None
        self.semantic_kind = None
        self.prompt_hook = prompt_hook
        self._event_ptr = 0

    def raw(self):
        if self.ev["kind"] != "prompt":
            return None, None
        return prompt_choices(self.ev["prompt"])

    def levels(self):
        self.session.serial += 1
        name = f"r7_lvl_{self.session.serial}.lua"
        self.session.extras[name] = LEVEL_LUA.encode()
        before = len(self.session.core.logs)
        self.session.core.load(name)
        out = {}
        for entry in self.session.core.logs[before:]:
            text = entry["message"] if isinstance(entry, dict) else entry
            if text.startswith("R7LEVEL "):
                p, seq, code, lv = (int(x) for x in text[8:].split(":"))
                out[f"{p}:{seq}:{code}"] = lv
        return out

    def snapshot_summary(self):
        if self.ev["kind"] != "prompt":
            return None
        s = self.session.snapshot2()
        lv = self.levels()
        z = s["zones"]

        def zone(p, name, with_pos=True):
            rows = []
            for e in z[str(p)][name]:
                item = {"code": e["code"], "sequence": e["sequence"]}
                if with_pos:
                    item["position"] = e["position"]
                item["disabled"] = e["disabled"]
                if name == "mzone":
                    item["overlays"] = [o["code"] for o in e["overlays"]]
                    key = f"{p}:{e['sequence']}:{e['code']}"
                    item["level"] = lv.get(key)
                rows.append(item)
            return rows

        return {
            "turn": [s["turn_player"], s["turn_count"], s["phase"]],
            "lp": list(s["lp"]),
            "deck_counts": list(s["deck_counts"]),
            "normal_summon_activity": list(s["normal_summon_activity"]),
            "activity": [list(x) for x in s["activity"]],
            "restrictions": s["restrictions"],
            "flags": {k: v for k, v in s["flags"].items() if v},
            "chain": [c["code"] for c in s["chain"]],
            "self": {n: zone(self.self_player, n) for n in
                     ("hand", "mzone", "szone", "grave", "removed", "extra", "fzone")},
            "opp": {n: zone(self.opponent, n, with_pos=False) for n in
                    ("hand", "mzone", "szone", "grave", "removed")},
        }

    def capture(self, choice, note):
        p = self.ev["prompt"]
        if self.prompt_hook is not None:
            self.prompt_hook(
                self, p, self._current_raw, choice, self.session.snapshot2(),
                list(self.session.events), tuple(self.session.chain_active))
        before = self._last_snap or self.snapshot_summary()
        ev0 = len(self.session.messages)
        event0 = self._event_ptr
        # respond and advance
        self.entries.append(make_entry(choice, p))
        self.session.respond(choice)
        resp = dict(self.session.responses[-1])
        self.ev = self.session.advance()
        after = self.snapshot_summary() if self.ev["kind"] == "prompt" else None
        delta_events = list(self.session.events[event0:])
        self._event_ptr = len(self.session.events)
        self.records.append({
            "step": len(self.records),
            "semantic_step": self.semantic_step,
            "semantic_kind": self.semantic_kind,
            "prompt": p["name"], "prompt_type": p["type"],
            "player": p.get("player"),
            "prompt_hash": prompt_hash(p),
            "raw_payload_hex": p.get("raw_payload_hex"),
            "choices": [{"label": c["label"], "kind": c["kind"],
                         "value": c["value"] if c["kind"] == "i" else c["value"].hex(),
                         "cards": c.get("cards", [])}
                        for c in (self._current_raw or [])],
            "chosen": {"label": choice["label"], "kind": choice["kind"],
                       "value": resp["value"], "cards": choice.get("cards", [])},
            "note": note,
            "prefix_len": len(self.entries),
            "before": before, "after": after,
            "events": delta_events,
            "core_errors": list(self.session.core.errors),
            "messages_before": ev0, "messages_after": len(self.session.messages),
        })
        self._last_snap = after

    def set_current_raw(self, raw):
        self._current_raw = raw

    _last_snap = None

    def send(self, choice, note):
        raw, err = self.raw()
        if err:
            raise RuntimeError(f"unsupported prompt: {err}")
        self.set_current_raw(raw)
        self.capture(choice, note)
        return choice

    def respond_label(self, label, note):
        raw, err = self.raw()
        if err:
            raise RuntimeError(f"unsupported prompt: {err}")
        hit = next((c for c in raw if c["label"] == label), None)
        if hit is None:
            raise RuntimeError(f"choice not found: {label} in {[c['label'] for c in raw]}")
        self.set_current_raw(raw)
        return self.capture(hit, note)

    def respond_pref(self, note):
        raw, err = self.raw()
        if err:
            raise RuntimeError(f"unsupported prompt: {err}")
        ch = _pref_choice(raw) or raw[0]
        self.set_current_raw(raw)
        return self.capture(ch, note)

    def settle_auto(self, max_steps=80, stop_on_decision=True):
        for _ in range(max_steps):
            if self.ev["kind"] != "prompt":
                return False
            p = self.ev["prompt"]
            raw, err = self.raw()
            if err:
                raise RuntimeError(f"unsupported prompt: {err}")
            if p.get("player") != self.self_player:
                self.set_current_raw(raw)
                self.capture(_pref_choice(raw) or raw[0], "opponent_pass")
                continue
            if len(raw) == 1:
                self.set_current_raw(raw)
                self.capture(raw[0], "auto")
                continue
            if p["name"] == "SELECT_CHAIN" and any(c["label"] == "no_chain" for c in raw):
                ch = next(c for c in raw if c["label"] == "no_chain")
                self.set_current_raw(raw)
                self.capture(ch, "pass_chain")
                continue
            if stop_on_decision:
                return True
        raise RuntimeError("settle_auto exceeded max steps")

    def close(self):
        self.session.close()
