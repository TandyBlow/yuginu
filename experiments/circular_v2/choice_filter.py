"""Filter and order engine-reported legal choices."""
from .native_choices import choices, UnsupportedPrompt


def prompt_choices(prompt):
    try:
        return choices(prompt), None
    except UnsupportedPrompt as exc:
        return None, {"reason": exc.reason, "prompt": prompt["name"],
                      "raw": prompt.get("raw_payload_hex", prompt["raw"])}


def _label_code_desc(label):
    code = desc = None
    for part in label.split(":"):
        if part.startswith("c") and part[1:].isdigit():
            code = int(part[1:])
        elif part.startswith("d") and part[1:].isdigit():
            desc = int(part[1:])
    return code, desc


def _action_blocked(label, blocks):
    prefix = label.split(":", 1)[0]
    code, desc = _label_code_desc(label)
    for b in blocks:
        kind = b.get("kind")
        if kind in ("activate", "activate_desc") and prefix in ("activate", "chain"):
            if kind == "activate" and b.get("code") == code:
                return True
            if kind == "activate_desc" and b.get("desc") == desc:
                return True
        elif kind == "action":
            if prefix in set(b.get("prefixes", ())):
                return True
        elif kind == "normal_summon" and prefix == "summon":
            return True
        elif kind == "set_spell" and prefix == "sset":
            return True
        elif kind == "special_summon" and prefix == "spsummon":
            return True
    return False


def p0_legal_choices(prompt, spec):
    raw, err = prompt_choices(prompt)
    if err:
        return None, {"blocked": err, "filler_filtered": 0, "shuffle_pruned": 0,
                      "raw_choices": 0}
    self_player = int(spec.get("self_player", 0))
    forbidden = spec.get("forbidden", set())
    forbidden_action_only = bool(spec.get("forbidden_action_only", False))
    action_prefixes = ("activate", "summon", "spsummon", "mset", "sset",
                       "reposition", "chain")
    action_blocks = spec.get("blocked_actions", ())
    allow_battle = bool(spec.get("allow_battle", False))
    legal, filler_pruned, shuffle_pruned, battle_pruned = [], 0, 0, 0
    action_pruned = 0
    symmetry_pruned = 0
    for c in raw:
        label = c["label"]
        if label == "shuffle_hand":
            shuffle_pruned += 1
            continue
        if label in ("to_bp", "to_m2") or label.startswith("attack:"):
            if not allow_battle:
                battle_pruned += 1
                continue
        if action_blocks and _action_blocked(label, action_blocks):
            action_pruned += 1
            continue
        used_filler = any(r["player"] == self_player and r["code"] in forbidden
                          for r in c.get("cards", ()))
        if used_filler and (not forbidden_action_only
                            or label.split(":", 1)[0] in action_prefixes):
            filler_pruned += 1
            continue
        legal.append(c)
    sym = spec.get("symmetry_prune", True)
    if isinstance(sym, dict):
        prune_unselect = sym.get("unselect", True)
        prune_position = sym.get("position", True)
        prune_place = sym.get("place", True)
    else:
        prune_unselect = prune_position = prune_place = bool(sym)
    if prune_unselect or prune_position or prune_place:
        t = prompt["type"]
        if t == 26 and prune_unselect:
            nsel = len(prompt["select"])
            unsel = prompt.get("unselect", [])
            last_key = None
            if unsel:
                last = unsel[-1]
                last_key = (last["info"]["player"], last["info"]["location"],
                            last["info"]["sequence"], last["code"])
            kept = []
            for c in legal:
                if not c["label"].startswith("unselect_pick:"):
                    kept.append(c)
                    continue
                idx = int(c["label"].split(":i")[-1])
                if idx >= nsel:
                    continue
                ref = c["cards"][0]
                key = (ref["player"], ref["location"], ref["sequence"], ref["code"])
                if last_key is not None and key <= last_key:
                    continue
                kept.append(c)
            if kept:
                symmetry_pruned += len(legal) - len(kept)
                legal = kept
        elif t == 19 and prune_position and len(legal) > 1:
            symmetry_pruned += len(legal) - 1
            legal = legal[:1]
        elif t in (18, 24) and prune_place and len(legal) > 1:
            seen, kept = set(), []
            for c in legal:
                parts = c["label"].split(":")[-1].split(",")
                key = []
                for part in parts:
                    pl, loc, seq = (int(x) for x in part.split("/"))
                    cls = "main" if (loc in (4, 8) and seq < 5) else seq
                    key.append((pl, loc, cls))
                key = tuple(key)
                if key in seen:
                    symmetry_pruned += 1
                    continue
                seen.add(key)
                kept.append(c)
            legal = kept
    return legal, {"blocked": None, "filler_filtered": filler_pruned,
                   "shuffle_pruned": shuffle_pruned, "battle_pruned": battle_pruned,
                   "action_pruned": action_pruned,
                   "symmetry_pruned": symmetry_pruned,
                   "raw_choices": len(raw), "legal_choices": len(legal)}


def order_choices(legal):
    weights = (("activate", 6), ("spsummon", 5), ("sset", 4), ("yes", 3),
               ("chain", 3), ("select", 2), ("tribute", 2), ("option", 2),
               ("unselect", 2), ("summon", 1), ("mset", 0))

    def key(pair):
        idx, c = pair
        label = c["label"]
        weight = -1
        if not label.startswith(("no_chain", "no:", "to_ep", "to_bp", "cancel", "finish")):
            weight = 0
            for prefix, w in weights:
                if label.startswith(prefix):
                    weight = w
                    break
        cards = len(c.get("cards", ()))
        return (-weight, -cards, idx)
    return [c for _, c in sorted(enumerate(legal), key=key)]
