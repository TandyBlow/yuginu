"""Semantic route templates and cross-opening replay validation."""
import hashlib
import json
import re

from ..choice_filter import p0_legal_choices, prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession, find_root
from ..opponent import select as opp_select
from ..replay import make_entry
from .openings import hand_multiset

CARD_RE = re.compile(r"c(\d+)(?:@p(\d+):(\d+):(\d+))?")


def semantic_signature(label):
    prefix = label.split(":", 1)[0]
    if prefix in ("place", "position", "option", "rps", "number_option",
                  "to_ep", "to_bp", "no_chain", "finish", "cancel"):
        return (prefix, label) if prefix not in ("to_ep", "to_bp", "no_chain",
                                                 "finish", "cancel") else (prefix,)
    cards = CARD_RE.findall(label)
    norm = []
    for code, p, loc, seq in cards:
        if p and loc in ("4", "8"):
            norm.append((code, p, loc, seq))
        elif p:
            norm.append((code, p, loc))
        else:
            norm.append((code,))
    parts = label.split(":")
    if prefix == "chain" and len(parts) >= 6:
        loc, seq = parts[4], parts[5]
        return (prefix, parts[2], parts[3], loc, seq if loc in ("4", "8") else "")
    if prefix == "activate" and len(parts) >= 5:
        loc, seq = parts[2], parts[3]
        return (prefix, tuple(norm), parts[4], seq if loc in ("4", "8") else "")
    if prefix in ("summon", "spsummon", "mset", "sset", "reposition"):
        return (prefix, tuple(norm))
    if prefix in ("select", "unselect_pick", "tribute", "yes", "no"):
        return (prefix, tuple(sorted(norm)))
    return (prefix, tuple(sorted(norm)))


def template_from_prefix(prefix):
    return {
        "steps": [{"pt": e.get("pt"), "label": e.get("label"),
                   "sig": semantic_signature(e.get("label", ""))}
                  for e in prefix],
        "length": len(prefix),
        "prefix_sha256": hashlib.sha256(
            json.dumps(prefix, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
    }


def _candidate_sigs(prompt, legal):
    return [(c, semantic_signature(c["label"])) for c in legal]


def replay_template(spec, template, cfg, root=None, corpus=None):
    root = root or find_root()
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus, root=root,
                          extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts)
    self_player = int(spec.get("self_player", 0))
    new_prefix = []
    try:
        ev = session.advance()
        for idx, step in enumerate(template["steps"]):
            if ev["kind"] != "prompt":
                return {"ok": False, "step": idx, "reason": "duel_ended", "prefix": new_prefix}
            p = ev["prompt"]
            if step["pt"] != p["name"]:
                return {"ok": False, "step": idx, "reason": "prompt_type_mismatch",
                        "expected": step["pt"], "got": p["name"], "prefix": new_prefix}
            raw, err = prompt_choices(p)
            if err:
                return {"ok": False, "step": idx, "reason": "unsupported_prompt",
                        "error": err, "prefix": new_prefix}
            if p.get("player") == self_player:
                legal, meta = p0_legal_choices(p, work_spec)
                if meta.get("blocked"):
                    return {"ok": False, "step": idx, "reason": "blocked",
                            "error": meta["blocked"], "prefix": new_prefix}
                cands = _candidate_sigs(p, legal)
                hits = [c for c, sig in cands if sig == step["sig"]]
            else:
                choice = opp_select(p, raw, session, work_spec)
                hits = [choice] if choice and semantic_signature(choice["label"]) == step["sig"] else []
            if not hits:
                available = [c["label"] for c in raw]
                return {"ok": False, "step": idx, "reason": "no_semantic_match",
                        "template_label": step["label"], "available": available[:30],
                        "prefix": new_prefix}
            choice = hits[0]
            new_prefix.append(make_entry(choice, p))
            session.respond(choice)
            ev = session.advance()
        snap = session.snapshot2()
        return {"ok": True, "prefix": new_prefix, "steps": len(new_prefix),
                "final_prompt": ev.get("prompt", {}).get("name") if ev["kind"] == "prompt" else None,
                "snapshot": snap, "script_source": session.script_source,
                "script_records": list(session.script_records),
                "fallback_scripts": sorted(session.fallback_scripts)}
    finally:
        session.close()


class OpeningCache:
    def __init__(self):
        self.entries = {}
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key(spec, cfg):
        payload = {
            "hand": list(spec.get("hand", ())),
            "hand_multiset": hand_multiset(spec.get("hand", ())),
            "deck": list(spec.get("deck", ())),
            "extra": list(spec.get("extra", ())),
            "opp": [list(spec.get("opp_hand", ())), list(spec.get("opp_mzone", ())),
                    list(spec.get("opp_szone", ())), list(spec.get("opp_deck", ()))],
            "seed": spec.get("seed"), "self_player": spec.get("self_player", 0),
            "script_source": cfg.script_source, "pruning_mode": cfg.pruning_mode,
            "algorithm": cfg.search_algorithm, "action_order": cfg.action_order,
            "node_budget": cfg.node_budget, "time_budget": cfg.time_budget,
            "turn_limit": cfg.turn_limit, "max_depth": cfg.max_depth,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def get(self, key):
        if key in self.entries:
            self.hits += 1
            return self.entries[key]
        self.misses += 1
        return None

    def put(self, key, value):
        self.entries[key] = value
