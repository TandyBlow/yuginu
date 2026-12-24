"""O/P: automatic tactic extraction, counterfactual validation, coverage."""
import math
import time

from ..r16 import decks
from ..r16.duel import normalize_spec
from ..r16.search_core import _do
from ..r16.turns import prefix_to_turn
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from . import info as I
from . import paths
from . import v2_features as VF
from .tactic_validate import _counterfactual, _obs_summary

TACTIC_KINDS = ("search", "deck_search", "extra_summon", "normal_summon",
                "battle_attack")


def _code_from_label(label):
    for part in label.split(":"):
        if part.startswith("c") and part[1:].isdigit():
            return int(part[1:])
    return 0


def _classify(prompt, label, choice, obs):
    name = prompt.get("name", "")
    if name == "SELECT_BATTLECMD" and label.startswith("attack:"):
        return "battle_attack"
    if name == "SELECT_CARD":
        locs = {(c.get("info") or {}).get("location")
                for c in prompt.get("cards", [])}
        if 1 in locs:
            return "deck_search"
    if name == "SELECT_IDLECMD":
        code = _code_from_label(label)
        if pref(label) == "spsummon" and VF.meta(code).get("extra"):
            return "extra_summon"
        if pref(label) == "summon":
            return "normal_summon"
        if pref(label) == "activate" and VF.features(code).get("search"):
            return "search"
    return None


def pref(label):
    return label.split(":", 1)[0]


def extract_tactics(spec, prefix, route, player=1, corpus=None,
                    max_tactics=4, horizon=12):
    corpus = corpus or shared_corpus_instance()
    spec = normalize_spec(spec)
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=prefix, stop_gc=True)
    tactics, seen_kinds = [], set()
    route_prompt = []
    try:
        for ridx, entry in enumerate(route):
            if r.win_info() or r.ev["kind"] != "prompt":
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if not legal:
                break
            snap = r.snapshot2()
            obs = I.public_observation(snap, player)
            label = entry.get("label")
            ch = next((c for c in legal if c["label"] == label), None)
            route_prompt.append({"idx": ridx, "prompt": p.get("name"),
                                 "label": label})
            if ch is None:
                ch = legal[0]
                label = ch["label"]
            if p.get("player") == player and len(legal) > 1:
                kind = _classify(p, label, ch, obs)
                if (kind in TACTIC_KINDS and kind not in seen_kinds and
                        len(tactics) < max_tactics):
                    seen_kinds.add(kind)
                    cf = _counterfactual(r, p, legal, label, player, horizon)
                    codes = [x.get("code") for x in (ch.get("cards") or [])
                             if x.get("code")]
                    code = codes[0] if codes else _code_from_label(label)
                    tactics.append({
                        "tactic_id": f"T{len(tactics) + 1}",
                        "kind": kind, "route_index": ridx,
                        "prompt": p.get("name"), "chosen": label,
                        "card_code": code,
                        "card_name": VF.card_label(code) if code else label,
                        "legal_count": len(legal),
                        "obs": _obs_summary(obs, player),
                        "counterfactual": cf,
                        "validated": cf["alternative_wins"] == 0,
                    })
            if r.win_info():
                break
            _, retry = _do(r, ch, p)
            if retry:
                break
        win = r.win_info()
        win_ev = dict(win) if win else None
    finally:
        r.close()
    return {"tactics": tactics, "win": win_ev,
            "route_steps": len(route_prompt)}


def coverage_probability(deck_codes, key_codes, hand_size=5):
    """P(random 5-card hand contains >=1 copy of any key card)."""
    total = len(deck_codes)
    n_key = sum(1 for c in deck_codes if c in set(key_codes))
    if total < hand_size or n_key == 0:
        return 0.0
    miss = math.comb(total - n_key, hand_size) / math.comb(total, hand_size)
    return round(1.0 - miss, 4)


def run_tactic_discovery(cases=None, horizon=12, save=True):
    corpus = shared_corpus_instance()
    queries = None
    try:
        queries = paths.read_json(paths.OUT / "testset_queries.json")["cases"]
        answers = paths.read_json(paths.OUT / "testset_answers.json")["answers"]
    except Exception:
        queries, answers = [], {}
    chosen = cases or ["D1_A_zhanji_vs_yaosheng_seed7",
                       "D2_B_yaosheng_vs_zhanji_seed7",
                       "D3_C_r10_vs_zhanji_seed7"]
    qmap = {q["case_id"]: q for q in queries}
    t0 = time.perf_counter()
    results = {}
    for cid in chosen:
        q = qmap.get(cid)
        a = answers.get(cid)
        if not q or not a:
            continue
        spec, meta = decks.build_initial_state(paths.GROUPS[q["group"]][0],
                                               paths.GROUPS[q["group"]][1],
                                               seed=q["seed"], self_player=1)
        adv = prefix_to_turn(spec, player=1, corpus=corpus)
        ext = extract_tactics(spec, adv["prefix"], a["route"], player=1,
                              corpus=corpus, horizon=horizon)
        main = decks.parse_ydk(paths.GROUPS[q["group"]][0])["main"]
        for t in ext["tactics"]:
            t["coverage_opening_prob"] = coverage_probability(
                main, [t["card_code"]])
        first_cards = [t["card_code"] for t in ext["tactics"][:3]
                       if t["card_code"]]
        ext["route_starter_coverage"] = coverage_probability(main, first_cards)
        results[cid] = ext
    out = {"cases": results, "elapsed_sec": round(time.perf_counter() - t0, 2)}
    if save:
        paths.write_json(paths.OUT / "tactic_discovery.json", out)
        rows = []
        for cid, ext in results.items():
            for t in ext["tactics"]:
                rows.append({"case_id": cid, **{k: t[k] for k in
                             ("tactic_id", "kind", "route_index", "prompt",
                              "chosen", "card_code", "card_name",
                              "validated", "coverage_opening_prob")},
                             "alt_wins": t["counterfactual"]["alternative_wins"]})
        if rows:
            paths.write_csv(paths.OUT / "tactic_discovery.csv", rows)
    return out


if __name__ == "__main__":
    print(run_tactic_discovery())
