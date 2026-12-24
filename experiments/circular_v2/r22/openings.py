"""Structural single-card and two-card opening enumeration from tactic DBs."""
import json
from .openings_util import (_assign_hand, _base_ok, _flags, _req_hand_kind, _req_matches)
from collections import Counter, defaultdict
from itertools import combinations

from . import card_meta as CM
from . import decks_map as DM
from . import graph as GR
from . import paths
from . import plan_state as PS
from ..r16 import decks as DK




def analyze(tag):
    ydk = str(DM.DECKS[tag]["deck"])
    yd = DK.parse_ydk(ydk)
    main = Counter(yd.get("main") or [])
    extra = Counter(yd.get("extra") or [])
    db = json.loads((paths.OUT / "db" / f"{tag}.json").read_text(
        encoding="utf-8"))
    tactics = db.get("tactics") or []
    single = defaultdict(list)
    pairs = defaultdict(list)
    for t in tactics:
        reqs = list(t.get("P") or []) + list(t.get("C") or [])
        if not any(_req_hand_kind(r) for r in reqs):
            continue
        fl = _flags(t)
        # single card: one-card hand can satisfy all hand requirements
        for c in sorted(main):
            if _assign_hand(reqs, [c]) and _base_ok(t, main, extra, 1):
                single[c].append({"tactic_id": t["id"],
                                  "stage": t.get("stage"),
                                  "flags": fl})
        # two distinct codes (allow same code if count>=2 via hand [a,b])
        codes = sorted(main)
        for a, b in combinations(codes, 2):
            if not _assign_hand(reqs, [a, b]):
                continue
            if not _base_ok(t, main, extra, 2):
                continue
            pairs[(a, b)].append({
                "tactic_id": t["id"], "relation": "same_tactic",
                "stage": t.get("stage"), "flags": fl})
    # trivial two-card chains: one-card tactic outputs hand/field card that
    # another tactic needs as a concrete hand requirement.
    one_by_card = {}
    for c, lst in single.items():
        one_by_card[c] = lst
    producers = defaultdict(set)
    for t in tactics:
        own = []
        for r in list(t.get("P") or []) + list(t.get("C") or []):
            if _req_hand_kind(r):
                own.append(r)
        if not own:
            continue
        cons_codes = set()
        for r in own:
            if r.get("kind") == "card":
                cons_codes.add(r.get("code"))
            else:
                for c in main:
                    if _req_matches(r, c):
                        cons_codes.add(c)
        for o in t.get("O") or []:
            if o.get("kind") == "card" and o.get("zone") in (
                    "hand", "deck", "mzone"):
                producers[o.get("code")].add(t["id"])
    for (a, b), lst in list(pairs.items()):
        pass
    chain_pairs = []
    for c, s1 in single.items():
        for t1 in s1:
            t = next((x for x in tactics if x["id"] == t1["tactic_id"]),
                     None)
            if not t:
                continue
            for o in t.get("O") or []:
                if o.get("kind") != "card":
                    continue
                code = o.get("code")
                for b in sorted(main):
                    if b == c:
                        continue
                    for b1 in single.get(b, []):
                        t2 = next((x for x in tactics
                                   if x["id"] == b1["tactic_id"]), None)
                        if not t2:
                            continue
                        if any(_req_matches(r, code) for r in
                               list(t2.get("P") or []) +
                               list(t2.get("C") or []) if
                               r.get("zone") in ("hand", "mzone")):
                            chain_pairs.append({
                                "cards": [c, b], "first": t["id"],
                                "second": t2["id"], "via_output": code,
                                "normal_summon_contention":
                                bool(_flags(t)["normal_summon"] and
                                     _flags(t2)["normal_summon"]),
                                "self_lock_conflict": bool(
                                    _flags(t)["self_lock"] and
                                    _flags(t2)["self_lock"]),
                            })
    def card_info(c):
        return {"code": c, "name": CM.name(c),
                "single_tactics": len(single.get(c, [])),
                "pair_tactics": sum(1 for (a, b), v in pairs.items()
                                    if c in (a, b)),
                "flags": {k: sum(1 for x in single.get(c, [])
                                 if x["flags"].get(k)) for k in
                          ("normal_summon", "self_lock", "extra_deck",
                           "generic_material")}}
    top_single = sorted(single, key=lambda c: (-len(single[c]), c))
    top_pairs = sorted(pairs.items(), key=lambda kv: (-len(kv[1]),
                                                      kv[0]))
    out = {
        "deck": tag, "main_cards": len(main),
        "extra_cards": len(extra),
        "n_single_cards": len(single), "n_two_card_pairs": len(pairs),
        "top_single_cards": [card_info(c) for c in top_single[:15]],
        "top_two_card_pairs": [
            {"cards": list(k), "names": [CM.name(k[0]), CM.name(k[1])],
             "n_tactics": len(v), "tactics": v[:6]}
            for k, v in top_pairs[:20]],
        "chain_pairs": chain_pairs[:30],
        "n_chain_pairs": len(chain_pairs),
        "limitations": ("structural enumeration from tactic P/C/O factors; "
                        "candidates require engine execution, not strength "
                        "labels or hand-authored combo lists"),
    }
    paths.write_json(paths.OUT / f"openings_{tag}.json", out)
    return out
