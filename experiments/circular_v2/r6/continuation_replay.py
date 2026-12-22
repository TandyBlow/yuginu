"""Replay and turn-end helpers mixed into the R6 Driver."""
from ..replay import entry_to_choice, prompt_hash
from .continuation_util import PASS_PREF, _end_choice, _pref_choice


class ReplayMixin:
    def replay_prefix(self, prefix, relax_hash=False):
        fallbacks = 0
        for idx, ent in enumerate(prefix):
            matched = False
            responded = False
            for _ in range(12):
                if self.ev["kind"] != "prompt":
                    return {"ok": False, "reason": "ended_before_prefix",
                            "step": idx}
                p = self.ev["prompt"]
                if ent.get("pt") == p["name"] and ent.get("ph") == prompt_hash(p):
                    matched = True
                    break
                raw, err = self.raw()
                if err:
                    return {"ok": False, "reason": "opp_unsupported",
                            "step": idx, "error": err}
                if p.get("player") == self.self_player:
                    if relax_hash and ent.get("pt") == p["name"]:
                        hit = next((c for c in raw
                                    if c["label"] == ent.get("label")), None)
                        if hit is not None:
                            self.respond(hit, "replay_semantic")
                            fallbacks += 1
                            matched = True
                            responded = True
                            break
                    return {"ok": False, "reason": "prompt_mismatch", "step": idx,
                            "expected": ent.get("pt"), "got": p["name"]}
                if (ent.get("pt") == p["name"] and
                        str(ent.get("label", "")) in PASS_PREF):
                    self.respond(_pref_choice(raw) or raw[0], "opp_pass")
                    matched = True
                    responded = True
                    break
                self.respond(_pref_choice(raw) or raw[0], "skip_opp")
            if not matched:
                return {"ok": False, "reason": "prompt_mismatch", "step": idx,
                        "expected": ent.get("pt")}
            if not responded:
                self.respond(entry_to_choice(ent), "replay")
        return {"ok": True, "steps": len(prefix), "hash_fallbacks": fallbacks,
                "prompt": (self.ev.get("prompt") or {}).get("name")
                if self.ev["kind"] == "prompt" else self.ev["kind"]}

    def end_to_opp_main(self, max_steps=400):
        for _ in range(max_steps):
            if self.ev["kind"] != "prompt":
                return {"ok": False, "reason": "duel_end"}
            p, raw, err = self.ev["prompt"], *self.raw()
            if err:
                return {"ok": False, "reason": "unsupported", "error": err}
            if (p.get("player") == self.opponent and
                    p["name"] == "SELECT_IDLECMD" and
                    self.turn_player == self.opponent):
                return {"ok": True, "prompt": p["name"],
                        "snapshot": self.session.snapshot2()}
            ch = _end_choice(p, raw) if p.get("player") == self.self_player \
                else (_pref_choice(raw) or raw[0])
            self.respond(ch, "end_to_opp_main")
        return {"ok": False, "reason": "max_steps"}
