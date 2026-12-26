"""Extra-deck summon planning for Xyz/Link/Synchro/Fusion from a pool."""
import itertools
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import deckbuild as DB

from . import engine_play as EP
from .extra_materials import (MAX_SETS, _combo_sets, _link_rating_ok,  # noqa
                                _upper, body_option, material_sets, playable)


def fusion_spell(index):
    """First pool spell whose effect special-summons a Fusion from EXTRA."""
    for cid in index.main:
        f = index.feat[cid]
        for a in f["actions"]:
            for mv in a.get("moves") or ():
                if str(mv.get("op")) == "special_summon_other" and \
                        "EXTRA" in _upper(mv.get("from")) and \
                        any(g.get("mask") == 64 for g in
                            (mv.get("filter") or {}).get("type_groups") or ()):
                    return cid, a.get("eid")
    return None, None


def build_plan(index, target, materials, spell=None):
    """Order single-card bodies, then extra summon; returns plan or None."""
    kind = index.feat[target]["proc"]
    unique = []
    for c in materials:
        if c not in unique:
            unique.append(c)
    if len(unique) != len(materials):
        return None
    opts = {c: body_option(index, c) for c in unique}
    if any(not v for v in opts.values()):
        return None
    # choose one body option per material (first normal, then non-target)
    chosen, normal_used, field = [], 0, []
    for c in sorted(unique, key=lambda x: (
            min(o["order"] for o in opts[x]), x)):
        cand = sorted(opts[c], key=lambda o: (o["order"], o["normal"]))
        pick = None
        for o in cand:
            if o["normal"] and normal_used:
                continue
            if o["needs_target"] and not field:
                continue
            pick = o
            break
        if pick is None:
            return None
        normal_used += pick["normal"]
        steps = []
        for s in pick["steps"]:
            s = dict(s)
            if pick["needs_target"]:
                s["targets"] = [field[0]]
            steps.append(s)
        chosen.append((c, pick, steps))
        field.append(c)
    steps, hand = [], []
    for c, pick, st in chosen:
        steps.extend(st)
        hand.append(c)
    extra = {"xyz": "xyz_summon", "link": "link_summon",
             "synchro": "synchro_summon", "contact_fusion": "contact_fusion",
             "fusion": "fusion_summon"}.get(kind)
    if extra is None:
        return None
    ordered = list(materials)
    if kind == "synchro":
        ordered.sort(key=lambda c: (0 if C.is_tuner(c) else 1, materials.index(c)))
    if kind == "fusion":
        if spell is None:
            spell, eid = fusion_spell(index)
            if spell is None:
                return None
        else:
            eid = index.feat[spell]["actions"][0].get("eid") if spell else None
            for a in index.feat[spell]["actions"]:
                if a.get("eid") and any(str(m.get("op")) == "special_summon_other"
                                        for m in a.get("moves") or ()):
                    eid = a.get("eid")
                    break
        steps.append({"op": "fusion_summon", "card": spell, "effect": eid,
                      "target": target, "materials": ordered})
        hand.append(spell)
    else:
        steps.append({"op": extra, "target": target, "materials": ordered})
    return {"steps": steps, "hand_init": hand, "materials": ordered,
            "target": target, "kind": kind}


def witness_deck(plan, extra_limit=15, pool_extra=()):
    req = Counter(plan["hand_init"])
    extra = [int(plan["target"])] + [int(c) for c in pool_extra
                                     if int(c) != int(plan["target"])]
    deck, _ = DB.build_deck(req, Counter(extra[:extra_limit]))
    hand, _ = DB.deal_hand(deck, list(plan["hand_init"]))
    return deck, hand


def verify_plan(index, plan, checks=None, seed=7, pool_extra=()):
    deck, hand = witness_deck(plan, pool_extra=pool_extra)
    chk = list(checks or [{"id": "target_field", "kind": "in_field",
                           "cid": int(plan["target"])}])
    out = EP.verify_steps(deck, hand, plan["steps"], checks=chk, seed=seed)
    out["deck"] = deck
    out["hand"] = hand
    out["plan"] = plan
    return out


def to_tactic(index, rec):
    from . import tactic_model as TM
    plan = rec["plan"]
    tgt = int(rec["target"])
    hand = [int(c) for c in plan.get("hand_init") or ()]
    si = {"H": [{"zone": "HAND", "k": "named", "cid": c, "source_cid": c}
                for c in hand],
          "D": [], "E": [{"zone": "EXTRA", "k": "named", "cid": tgt,
                          "source_cid": tgt}],
          "required_main": dict(Counter(hand)),
          "required_extra": {str(tgt): 1}}

    def look(cid, eid):
        f = index.feat.get(int(cid)) or {}
        for a in f.get("actions") or ():
            if eid is None or a.get("eid") == eid:
                return a
        return None
    ver = rec.get("verification") or {}
    t = TM.from_plan(plan, si, verification=ver, source="r259_extra",
                     action_lookup=look)
    t["starter"] = hand[0] if hand else tgt
    t["required_main"] = dict(Counter(hand))
    t["required_extra"] = {str(tgt): 1}
    t["slots_info"] = si
    t["slots"] = {"H": si["H"], "D": si["D"], "E": si["E"]}
    t["extra_target"] = tgt
    t["materials"] = rec.get("materials")
    t["evidence"] = "S4" if rec.get("engine_ok") else "S3"
    return t


def discover_extra(index, targets=None, max_verify=24, seed=7, pool_extra=()):
    """Auto-discover verified extra-deck tactics for every extra target."""
    targets = targets if targets is not None else list(index.extra)
    play = playable(index)
    rows, verified = [], []
    tried = 0
    for tgt in targets:
        kind = index.feat[tgt]["proc"]
        if kind not in ("xyz", "link", "synchro", "fusion",
                        "contact_fusion"):
            continue
        sets = material_sets(index, tgt, play=play)
        row = {"target": int(tgt), "kind": kind, "material_sets": len(sets),
               "attempts": 0, "ok": 0, "fail": 0}
        for ms in sets:
            if tried >= max_verify:
                break
            plan = build_plan(index, tgt, ms)
            if plan is None:
                continue
            tried += 1
            row["attempts"] += 1
            res = verify_plan(index, plan, seed=seed, pool_extra=pool_extra)
            if res.get("ok"):
                row["ok"] += 1
                rec = {"target": int(tgt), "kind": kind, "materials": ms,
                       "plan": plan, "hand_init": plan["hand_init"],
                       "required_main": dict(Counter(plan["hand_init"])),
                       "required_extra": {str(int(tgt)): 1},
                       "verification": {k: v for k, v in res.items()
                                        if k not in ("raw",)},
                       "engine_ok": True}
                verified.append(to_tactic(index, rec))
            else:
                row["fail"] += 1
            if row["attempts"] >= 6:
                break
        rows.append(row)
        if tried >= max_verify:
            break
    return {"targets": rows, "verified": verified, "n_attempts": tried,
            "elapsed_targets": len(rows)}
