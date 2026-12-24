"""Real-engine attack-restriction counterexample (Circular + Minus)."""
import copy
import sys
from collections import Counter

from ..r16 import decks
from ..r16.search_core import _do
from ..r16.turns import prefix_to_turn
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r18 import goals as G
from ..r18 import info as I
from .. import attack_rules as AR
from .paths import USER_ZHANJI, USER_YAOSHENG, rel_path

DECK = USER_ZHANJI
OPP = USER_YAOSHENG
HAND = (36521307, 16360142)  # Circular, Minus
SEED = 90201


def build_spec(opp_lp=1200, seed=SEED):
    spec, meta = decks.build_initial_state(
        str(DECK), str(OPP), seed=seed, self_player=1, opp_lp=opp_lp)
    spec = copy.deepcopy(spec)
    yd = decks.parse_ydk(str(DECK))
    avail = Counter(yd["main"])
    hand = list(HAND)
    for c in hand:
        avail[c] -= 1
    for c in (94145021, 94145021, 17946349, 36521307):
        if avail[c] > 0 and len(hand) < 6:
            hand.append(c)
            avail[c] -= 1
    for c in sorted(avail):
        while len(hand) < 6 and avail[c] > 0:
            hand.append(c)
            avail[c] -= 1
    rest = [c for c, n in avail.items() for _ in range(n)]
    spec["deck"] = hand + rest
    return spec, meta


def _pick(prompt, legal, seen):
    name, labels = prompt.get("name"), [c["label"] for c in legal]
    by = {c["label"]: c for c in legal}
    if name == "SELECT_IDLECMD":
        for code in ("c36521307", "c16360142"):
            for c in legal:
                lab = c["label"]
                if lab.startswith("activate:") and code in lab and \
                        code not in seen:
                    return c
        return by.get("to_bp") or legal[0]
    if name == "SELECT_CARD":
        return legal[0]
    if name == "SELECT_PLACE":
        if "place:1/4/2" in by and len(seen) == 1:
            return by["place:1/4/2"]
        own = [c for c in legal
               if c["label"].startswith("place:1/")]
        return own[0] if own else legal[0]
    if name == "SELECT_POSITION":
        return legal[0]
    if name == "SELECT_CHAIN":
        return by.get("no_chain") or legal[0]
    if name in ("SELECT_EFFECTYN", "SELECT_YESNO"):
        return next((c for c in legal if c["label"].startswith("yes")),
                    legal[0])
    return legal[0]


def capture(opp_lp=1200):
    spec, meta = build_spec(opp_lp=opp_lp)
    corpus = shared_corpus_instance()
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    seen, steps = set(), []
    try:
        for i in range(200):
            if r.win_info():
                break
            if r.ev["kind"] != "prompt":
                break
            p = r.prompt()
            legal, meta_l = r.legal(p)
            if not legal:
                break
            if p.get("player") == 1 and p.get("name") == "SELECT_BATTLECMD":
                snap = r.snapshot2()
                obs = I.public_observation(snap, 1)
                old_sum = sum(max(0, int(x.get("atk") or 0))
                              for x in (snap.get("atkdef") or {}).get(
                                  "1", [])
                              if int(x.get("position") or 0) & 1 and
                              not (int(x.get("position") or 0) & 8))
                attack_opts = [c["label"] for c in legal
                               if c["label"].startswith("attack:")]
                return {
                    "ok": True, "opp_lp": opp_lp,
                    "root_len": len(root), "prefix": root,
                    "steps": steps,
                    "legal_labels": [c["label"] for c in legal],
                    "attack_options": attack_opts,
                    "old_field_attack": old_sum,
                    "old_verified": old_sum >= opp_lp,
                    "new_attack_summary": AR.attack_summary(snap, 1),
                    "new_goal": G.evaluate_goals(obs, 1)["primary"],
                    "public_attack_state": obs.get("attack_state"),
                    "snapshot": snap,
                    "mzone": [(c.get("code"), c.get("sequence"),
                               c.get("position"), c.get("fid"))
                              for c in snap["zones"]["1"].get("mzone", [])],
                    "player_effects": snap.get("player_effects", {}).get(
                        "1"),
                    "dyn_effects": {k: v for k, v in
                                    (snap.get("dyn_effects") or {}).items()
                                    if v},
                }
            ch = _pick(p, legal, seen)
            if ch["label"].startswith("activate:"):
                for code in ("36521307", "16360142"):
                    if code in ch["label"]:
                        seen.add("c" + code)
            entry, retry = _do(r, ch, p)
            steps.append({"pt": p["name"], "player": p.get("player"),
                          "label": ch["label"]})
            if retry:
                break
    finally:
        r.close()
    return {"ok": False, "reason": "no_battle_prompt"}


def main():
    import json
    from .paths import OUT, write_json
    res = capture()
    clean = {k: v for k, v in res.items() if k != "snapshot"}
    clean["snapshot_keys"] = sorted((res.get("snapshot") or {}).keys())
    write_json(OUT / "attack_restriction_counterexample.json", clean)
    print(json.dumps({k: clean.get(k) for k in (
        "ok", "opp_lp", "attack_options", "old_field_attack",
        "old_verified", "new_attack_summary", "new_goal")},
        ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
