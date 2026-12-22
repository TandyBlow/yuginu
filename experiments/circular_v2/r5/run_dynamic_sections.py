"""Dynamic R5 sections: performance, interference, traps, hidden, deck order."""
from pathlib import Path

from ..card_data import FILLERS
from . import (defaults, exp_interference, exp_interference_extra,
               hidden_study, openings, specs)
from .io_utils import item_cache, load_json, save_json
from .run_core_sections import deck_key


def section_interference(root, corpus, names, results_dir, cache_dir,
                         n_openings=6,
                         decks_to_run=("原神.ydk", "耀圣.ydk")):
    cfg = defaults.make_cfg(node_budget=60, time_budget=15.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    out = {}
    for deck_name in decks_to_run:
        deck = decks[deck_name]
        rows = openings.sample_openings(deck["main"], n_openings, seed=5100)
        recs = []
        for i, row in enumerate(rows):
            sp = specs.hand_spec(deck, row["hand"], seed=51000 + i,
                                 opp_deck=opp, opp_seed=61000 + i)
            rec = exp_interference.cached_opening(
                deck_name, i, sp, root, corpus, cfg, cache_dir,
                replan_nodes=8, replan_time=8.0, max_windows=6,
                max_options=2, max_routes=2)
            rec["sample"] = {"prob": row["prob"], "weight": row["weight"]}
            recs.append(rec)
        payload = {"deck": deck_name, "cfg": cfg.as_dict(),
                   "openings": recs,
                   "summaries": [exp_interference.summarize_opening(r)
                                 for r in recs],
                   "sample_n": n_openings, "sample_seed": 5100}
        save_json(results_dir / f"interference_{deck_key(deck_name)}.json",
                  payload)
        out[deck_name] = payload["summaries"]
    return out


def section_conditional(root, corpus, names, results_dir, cache_dir):
    cfg = defaults.make_cfg(node_budget=60, time_budget=15.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    out = {}
    for deck_name in ("原神.ydk", "耀圣.ydk"):
        data = load_json(results_dir / f"interference_{deck_key(deck_name)}.json")
        chosen = []
        for idx, rec in enumerate(data["openings"]):
            if ((rec.get("baseline_best") or {}).get("criteria") or {}).get(
                    "extension"):
                chosen.append((idx, rec["hand"]))
            if len(chosen) >= 2:
                break
        if not chosen:
            chosen = [(i, r["hand"]) for i, r in enumerate(data["openings"][:2])]
        rows = []
        for trap in exp_interference_extra.TRAP_CARDS:
            for oi, hand in chosen:
                res = exp_interference_extra.conditional_trap(
                    deck_name, decks[deck_name], hand, trap,
                    60000 + oi * 100 + trap % 97, root, corpus, cfg, opp,
                    names, cache_dir)
                rows.append({"opening_index": oi, "trap": trap,
                             "trap_name": names.get(trap),
                             "legal_windows": res["trap"]["legal_windows"],
                             "windows": res["trap"]["windows"],
                             "summary": res["summary"]})
        out[deck_name] = {"chosen_openings": [{"index": i, "hand": h}
                                             for i, h in chosen],
                          "rows": rows}
    save_json(results_dir / "conditional.json", out)
    return out


def section_hidden(root, corpus, names, results_dir):
    cfg = defaults.make_cfg(node_budget=50, time_budget=12.0)
    decks = specs.load_all(root)
    opp_hand = [14558127, 59438930] + list(FILLERS[:3])
    choices = {
        "原神.ydk": (36521307, [14558127, 23434538, 94145021], 10045474, 57160136),
        "耀圣.ydk": (13597785, [14558127, 23434538, 94145021], 97268402, 59581480),
    }
    out = {}
    for deck_name, (starter, shared, ha, hb) in choices.items():
        out[deck_name] = hidden_study.hidden_lockstep_study(
            deck_name, decks[deck_name], starter, shared, ha, hb,
            decks["耀圣.ydk"], opp_hand, root, corpus, cfg,
            replan_nodes=20, replan_time=12.0)
    save_json(results_dir / "hidden.json", out)
    return out


def section_orders(root, corpus, names, results_dir):
    cfg = defaults.make_cfg(node_budget=60, time_budget=15.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    out = {}
    for deck_name in ("原神.ydk", "耀圣.ydk"):
        data = load_json(results_dir / f"interference_{deck_key(deck_name)}.json")
        rec = next((r for r in data["openings"]
                    if ((r.get("baseline_best") or {}).get("criteria") or {})
                    .get("extension")), data["openings"][0])
        out[deck_name] = exp_interference_extra.deck_order_study(
            deck_name, decks[deck_name], rec["hand"], root, corpus, cfg, opp)
    save_json(results_dir / "orders.json", out)
    return out


def section_deep(root, corpus, names, results_dir):
    from ..r4.coverage import summarize_terminals
    cfg = defaults.make_cfg(node_budget=250, time_budget=30.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    out = {}
    for deck_name in ("原神.ydk", "math_no_laplacian.ydk"):
        sp = specs.opening_spec(decks[deck_name], 7, opp_deck=opp,
                                opp_seed=90007)
        res = run_search(sp, cfg, root=root, corpus=corpus)["result"]
        terms = res["terminals"]
        fields = [((t.get("features") or {})) for t in terms]
        lap = sum(1 for f in fields if any(88021907 in (f.get(k) or [])
                                          for k in ("field_codes", "grave_codes",
                                                    "removed_codes", "overlay_codes")))
        chao = sum(1 for f in fields
                   if 87804365 in ((f.get("szone_codes") or []) +
                                   (f.get("grave_codes") or [])) or
                   any(a[0] == 87804365 for a in (f.get("activated") or [])))
        boards = sorted({(tuple(f.get("field_codes") or ()),
                          tuple(f.get("szone_codes") or ())) for f in fields},
                        key=str)
        out[deck_name] = {
            "hand": sp["hand"], "nodes": res["stats"]["nodes_explored"],
            "terminals": len(terms), "laplacian_terminals": lap,
            "chaoheng_terminals": chao,
            "distinct_field_szone_boards": len(boards),
            "coverage": summarize_terminals(terms, res["stats"]),
            "field_sets_sample": [list(b[0]) for b in boards[:12]],
        }
    save_json(results_dir / "deep_laplacian.json", out)
    return out


def results_base(root):
    return Path(root) / "experiments" / "circular_v2" / "r5_results"
