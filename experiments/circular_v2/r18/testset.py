"""P0-D: independent known-winnable real starting-hand test set (D1-D6)."""
import hashlib
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from . import paths
from . import v2_features as VF
from .search_runner import run_search

# D1-D6: six categories across real 40-card decks; answers stay isolated.
CASES = [
    ("D1", "A_zhanji_vs_yaosheng", 3),
    ("D1", "A_zhanji_vs_yaosheng", 7),
    ("D1", "A_zhanji_vs_yaosheng", 37),
    ("D2", "B_yaosheng_vs_zhanji", 2),
    ("D2", "B_yaosheng_vs_zhanji", 3),
    ("D2", "B_yaosheng_vs_zhanji", 7),
    ("D2", "B_yaosheng_vs_zhanji", 26),
    ("D3", "C_r10_vs_zhanji", 7),
    ("D3", "C_r10_vs_zhanji", 17),
    ("D3", "C_r10_vs_zhanji", 18),
    ("D3", "C_r10_vs_zhanji", 28),
    ("D4", "C_r10_vs_zhanji", 30),
    ("D4", "C_r10_vs_zhanji", 37),
    ("D4", "C_r10_vs_zhanji", 42),
    ("D4", "C_r10_vs_zhanji", 57),
    ("D5", "D_r11_vs_yaosheng", 3),
    ("D5", "D_r11_vs_yaosheng", 14),
    ("D5", "D_r11_vs_yaosheng", 15),
    ("D6", "D_r11_vs_yaosheng", 17),
    ("D6", "D_r11_vs_yaosheng", 22),
    ("D6", "D_r11_vs_yaosheng", 51),
]


def _sha(obj):
    blob = str(sorted(obj.items())) if isinstance(obj, dict) else str(obj)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def build_testset(budget=120, time_limit=20.0, out_dir=None):
    out_dir = paths.ensure(out_dir or paths.OUT)
    corpus = shared_corpus_instance()
    queries, answers, manifest = [], {}, []
    t0 = time.perf_counter()
    for idx, (cat, group, seed) in enumerate(CASES):
        self_deck, opp_deck = paths.GROUPS[group]
        spec, meta = decks.build_initial_state(self_deck, opp_deck,
                                              seed=seed, self_player=1)
        adv = prefix_to_turn(spec, player=1, corpus=corpus)
        rec = run_search(spec, prefix=adv["prefix"], player=1, algo="H1",
                         budget=budget, information_mode="public_info",
                         time_limit=time_limit, verify=True, corpus=corpus)
        cid = f"{cat}_{group}_seed{seed}"
        ok = (rec.get("status") == "FOUND_LETHAL" and rec.get("found") and
              (rec.get("independent_replay") or {}).get("ok") is True and
              ((rec.get("independent_replay") or {}).get("win") or {}).get("status") == "WIN_SELF")
        hand = [VF.card_label(c) for c in meta["expected_self_opening"]]
        query = {
            "case_id": cid, "category": cat, "group": group,
            "seed": seed, "self_player": 1,
            "self_deck": self_deck, "opp_deck": opp_deck,
            "opening_hand": [{"code": c, "name": VF.card_label(c)}
                             for c in meta["expected_self_opening"]],
            "next_draw": {"code": meta["expected_next_draw_self"],
                          "name": VF.card_label(meta["expected_next_draw_self"])},
            "information_mode": "public_info", "opponent_policy": "decline",
            "lp": [spec["lp"], spec["opp_lp"]],
            "deck_sizes": [len(spec["deck"]), len(spec["opp_deck"])],
            "rules": "real shuffle_cards order; 40-card decks; no preset fields",
        }
        query["query_digest"] = _sha(query)
        split = "dev" if (idx % 5 < 3) else "holdout"
        query["split"] = split
        query["answer_key"] = cid
        queries.append(query)
        answer = {
            "case_id": cid, "verified": bool(ok),
            "status": rec.get("status"), "route": rec.get("route") or [],
            "route_len": len(rec.get("route") or []),
            "independent_replay": rec.get("independent_replay"),
            "opening_hand": hand,
            "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec"),
            "invariants": {
                "lp_8000": spec["lp"] == 8000 and spec["opp_lp"] == 8000,
                "deck_order_from_seed": True,
                "opening_from_shuffle": spec["deck"][:5] ==
                meta["expected_self_opening"] and len(spec["deck"]) == 40,
            },
        }
        answers[cid] = answer
        manifest.append({"case_id": cid, "category": cat, "split": split,
                         "verified": bool(ok), "route_len": answer["route_len"],
                         "status": rec.get("status")})
    qpath = out_dir / "testset_queries.json"
    apath = out_dir / "testset_answers.json"
    mpath = out_dir / "testset_manifest.json"
    paths.write_json(qpath, {"n": len(queries), "cases": queries})
    paths.write_json(apath, {"n": len(answers), "answers": answers})
    paths.write_json(mpath, {"n": len(manifest), "cases": manifest,
                             "dev": sum(1 for m in manifest
                                        if m["split"] == "dev"),
                             "holdout": sum(1 for m in manifest
                                            if m["split"] == "holdout"),
                             "verified": sum(1 for m in manifest
                                             if m["verified"]),
                             "elapsed_sec": round(time.perf_counter() - t0, 2)})
    return {"queries": paths.rel(qpath), "answers": paths.rel(apath),
            "manifest": paths.rel(mpath),
            "summary": {"n": len(manifest),
                        "verified": sum(1 for m in manifest if m["verified"]),
                        "dev": sum(1 for m in manifest if m["split"] == "dev"),
                        "holdout": sum(1 for m in manifest
                                       if m["split"] == "holdout"),
                        "elapsed_sec": round(time.perf_counter() - t0, 2)}}


def load_queries(path=None):
    return paths.read_json(path or (paths.OUT / "testset_queries.json"))


def load_answers(path=None):
    return paths.read_json(path or (paths.OUT / "testset_answers.json"))


if __name__ == "__main__":
    print(build_testset())
