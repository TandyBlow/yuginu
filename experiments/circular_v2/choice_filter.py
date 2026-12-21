"""Filter and order engine-reported legal choices."""
from .native_choices import choices, UnsupportedPrompt


def prompt_choices(prompt):
    try:
        return choices(prompt), None
    except UnsupportedPrompt as exc:
        return None, {"reason": exc.reason, "prompt": prompt["name"],
                      "raw": prompt.get("raw_payload_hex", prompt["raw"])}


def p0_legal_choices(prompt, spec):
    raw, err = prompt_choices(prompt)
    if err:
        return None, {"blocked": err, "filler_filtered": 0, "shuffle_pruned": 0}
    forbidden = spec.get("forbidden", set())
    legal, filler_pruned, shuffle_pruned, battle_pruned = [], 0, 0, 0
    symmetry_pruned = 0
    for c in raw:
        label = c["label"]
        if label == "shuffle_hand":
            shuffle_pruned += 1
            continue
        if label in ("to_bp", "to_m2") or label.startswith("attack:"):
            battle_pruned += 1
            continue
        used_filler = any(r["player"] == 0 and r["code"] in forbidden
                          for r in c.get("cards", ()))
        if used_filler:
            filler_pruned += 1
            continue
        legal.append(c)
    if spec.get("symmetry_prune", True):
        t = prompt["type"]
        if t == 26:
            nsel = len(prompt["select"])
            picks, has_finish = [], False
            for c in legal:
                if c["kind"] == "i" and c["label"] in ("finish", "cancel"):
                    has_finish = True
                elif c["label"].startswith("unselect_pick:"):
                    picks.append(c)
            unsel = prompt.get("unselect", [])
            kept = []
            if unsel:
                min_key = min((c["info"]["player"], c["info"]["location"],
                               c["info"]["sequence"], c["code"]) for c in unsel)
                for c in picks:
                    ref = c["cards"][0]
                    if len(c["cards"]) == 1 and c["label"].split(":")[-1].startswith("i"):
                        idx = int(c["label"].split(":i")[-1])
                        if idx < nsel:
                            key = (ref["player"], ref["location"], ref["sequence"], ref["code"])
                            if key < min_key:
                                kept.append(c)
            else:
                for c in picks:
                    idx = int(c["label"].split(":i")[-1])
                    if idx < nsel:
                        kept.append(c)
            kept = kept + [c for c in legal if c["kind"] == "i" and c["label"] in ("finish", "cancel")]
            symmetry_pruned += len(legal) - len(kept)
            legal = kept
        elif t == 19 and len(legal) > 1:
            symmetry_pruned += len(legal) - 1
            legal = legal[:1]
        elif t in (18, 24) and len(legal) > 1:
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
                   "symmetry_pruned": symmetry_pruned}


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
