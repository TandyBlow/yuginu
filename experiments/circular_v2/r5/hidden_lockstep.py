"""Drive two real duels in lockstep to an identical public window."""
import hashlib
import json

from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..r4.interference_api import visible_state
from ..replay import make_entry
from .windows import _is_pass, strip_snap

STARTER_ACTIONS = ("activate", "spsummon", "summon", "mset", "sset", "chain")
ACTION_PRIORITY = ("activate", "spsummon", "summon", "chain", "mset", "sset",
                   "select", "select_sum", "tribute", "place", "position",
                   "yes", "no", "announce", "option", "number_option")


def _open_session(spec, cfg, root, corpus):
    ws = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    s = DuelSession(ws, mode=cfg.pruning_mode, corpus=corpus, root=root,
                    extended=True, script_source=cfg.script_source,
                    strict_scripts=cfg.strict_scripts,
                    allow_missing_scripts=cfg.allow_missing_scripts)
    return s, s.advance()


def _pick_our_choice(prompt, raw, starter):
    starter_hits = [c for c in raw if str(starter) in c["label"] and
                    c["label"].split(":", 1)[0] in STARTER_ACTIONS]
    if starter_hits:
        return starter_hits[0]
    if prompt["name"] in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
        decline = next((c for c in raw if _is_pass(c["label"])), None)
        if decline is not None:
            return decline
    for pref in ACTION_PRIORITY:
        hit = next((c for c in raw if c["label"].split(":", 1)[0] == pref
                    and not _is_pass(c["label"])), None)
        if hit is not None:
            return hit
    return raw[0]


def drive_a(spec, cfg, root, corpus, starter, max_steps=80):
    session, ev = _open_session(spec, cfg, root, corpus)
    self_player = int(spec.get("self_player", 0))
    entries, chosen = [], []
    try:
        for step in range(max_steps):
            if ev["kind"] != "prompt":
                return {"ok": False, "reason": "non_prompt", "step": step,
                        "kind": ev["kind"]}
            p = ev["prompt"]
            raw, err = prompt_choices(p)
            if err:
                return {"ok": False, "reason": "unsupported_prompt",
                        "step": step, "error": err}
            if p.get("player") != self_player:
                active = [c for c in raw if not _is_pass(c["label"])]
                if active:
                    snap = strip_snap(session.snapshot2())
                    return {"ok": True, "reason": "window", "step": step,
                            "prefix": entries, "labels": chosen, "snap": snap,
                            "prompt": p["name"],
                            "active": [c["label"] for c in active],
                            "all": [c["label"] for c in raw]}
                ch = next((c for c in raw if _is_pass(c["label"])), raw[0])
            else:
                ch = _pick_our_choice(p, raw, starter)
            entries.append(make_entry(ch, p))
            chosen.append((ch["label"], p["name"]))
            session.respond(ch)
            ev = session.advance()
        return {"ok": False, "reason": "max_steps", "step": max_steps}
    finally:
        session.close()


def drive_b_follow(spec, chosen, cfg, root, corpus):
    session, ev = _open_session(spec, cfg, root, corpus)
    entries = []
    try:
        for idx, (label, pname) in enumerate(chosen):
            if ev["kind"] != "prompt":
                return {"ok": False, "reason": "b_non_prompt", "step": idx,
                        "kind": ev["kind"]}
            p = ev["prompt"]
            if p.get("name") != pname:
                return {"ok": False, "reason": "b_prompt_mismatch", "step": idx,
                        "expected": pname, "got": p.get("name")}
            raw, err = prompt_choices(p)
            if err:
                return {"ok": False, "reason": "b_unsupported_prompt",
                        "step": idx, "error": err}
            ch = next((c for c in raw if c["label"] == label), None)
            if ch is None:
                return {"ok": False, "reason": "b_label_unavailable",
                        "step": idx, "label": label,
                        "available": [c["label"] for c in raw][:30]}
            entries.append(make_entry(ch, p))
            session.respond(ch)
            ev = session.advance()
        if ev["kind"] != "prompt":
            return {"ok": False, "reason": "b_non_prompt_after",
                    "kind": ev["kind"]}
        p = ev["prompt"]
        raw, err = prompt_choices(p)
        if err or p.get("player") == int(spec.get("self_player", 0)):
            return {"ok": False, "reason": "b_not_at_window",
                    "prompt": p.get("name"), "error": err}
        active = [c for c in raw if not _is_pass(c["label"])]
        if not active:
            return {"ok": False, "reason": "b_no_active_choice",
                    "prompt": p.get("name")}
        return {"ok": True, "prefix": entries, "snap": strip_snap(
            session.snapshot2()), "prompt": p["name"],
            "active": [c["label"] for c in active],
            "all": [c["label"] for c in raw], "step": len(chosen)}
    finally:
        session.close()


def _strip_chain_ids(vis):
    if isinstance(vis, dict):
        return {k: _strip_chain_ids(v) for k, v in vis.items() if k != "chain_id"}
    if isinstance(vis, list):
        return [_strip_chain_ids(v) for v in vis]
    return vis


def lockstep_to_window(spec_a, spec_b, cfg, root, corpus, starter, max_steps=80):
    a = drive_a(spec_a, cfg, root, corpus, starter, max_steps)
    if not a.get("ok"):
        return {"ok": False, "stage": "a", **{k: v for k, v in a.items()
                                              if k not in ("prefix", "snap")}}
    b = drive_b_follow(spec_b, a["labels"], cfg, root, corpus)
    if not b.get("ok"):
        return {"ok": False, "stage": "b", "reason": b.get("reason"),
                "step": b.get("step"), "a_prompt": a.get("prompt")}
    vis_a = _strip_chain_ids(visible_state(a["snap"], viewer=1))
    vis_b = _strip_chain_ids(visible_state(b["snap"], viewer=1))
    ha = hashlib.sha256(json.dumps(vis_a, sort_keys=True).encode()).hexdigest()
    hb = hashlib.sha256(json.dumps(vis_b, sort_keys=True).encode()).hexdigest()
    return {
        "ok": True, "reason": "window", "step": a["step"],
        "prefix_a": a["prefix"], "prefix_b": b["prefix"], "snap_a": a["snap"],
        "snap_b": b["snap"], "public_hash_a": ha, "public_hash_b": hb,
        "public_equal": ha == hb and vis_a == vis_b,
        "public_visible_a": vis_a, "public_visible_b": vis_b,
        "prompt_a": a["prompt"], "prompt_b": b["prompt"],
        "active_a": a["active"], "active_b": b["active"],
        "all_equal": a["all"] == b["all"],
    }
