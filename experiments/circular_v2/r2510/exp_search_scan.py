"""P11-B: exhaustive legal search-target scan with real-engine search."""
from . import engine_verify as EV, paths as P


def _fillers(pool, used, n):
    fills = EV._neutral_fillers(pool, exclude_cids=used)
    out = [c for c in fills if c not in used]
    if len(out) < n:
        out = (out * ((n // max(1, len(out))) + 2))[:n]
    return out[:n]


def _case(pool, target, cand):
    used = {int(target), int(cand)}
    fills = _fillers(pool, used, 45)
    hand_fills = fills[:4]
    deck_fills = fills[4:41]
    main = [int(target), int(cand)] + hand_fills + deck_fills
    main = main[:40]
    hand = [int(target)] + hand_fills
    return {"main": main, "extra": []}, hand


def scan_one(pool, target, cand):
    if isinstance(cand, dict):
        cand = cand["cid"]
    cand = int(cand)
    deck, hand = _case(pool, target, cand)
    fodder = hand[1]
    step_fod = {"op": "activate", "card": int(target), "effect": "e1",
                "search": [int(cand)], "discard": [int(fodder)]}
    r1 = EV.run_once(deck, hand, [step_fod],
                     [{"id": "in_hand", "kind": "in_hand", "cid": int(cand)}])
    step_self = {"op": "activate", "card": int(target), "effect": "e1",
                 "search": [int(cand)], "discard": [int(cand)]}
    r2 = EV.run_once(deck, hand, [step_self],
                     [{"id": "in_grave", "kind": "in_grave", "cid": int(cand)}])
    return {
        "cid": int(cand), "search_ok": bool(r1["ok"]),
        "search_executed": bool(r1["executed"]),
        "search_mismatch": r1["mismatch"],
        "search_zones": r1["zones"],
        "discard_self_ok": bool(r2["ok"]),
        "discard_self_mismatch": r2["mismatch"],
        "discard_self_zones": r2["zones"],
    }


def run(pool, target, search_rows, limit=None):
    rows = []
    src = search_rows["rows"] if isinstance(search_rows, dict) else search_rows
    for r in src[:limit] if limit else src:
        eng = scan_one(pool, target, r["cid"])
        row = dict(r)
        row.update(eng)
        rows.append(row)
    n = len(rows)
    return {
        "target": int(target), "n_checked": n,
        "n_search_ok": sum(1 for x in rows if x["search_ok"]),
        "n_discard_self_ok": sum(1 for x in rows if x["discard_self_ok"]),
        "n_usable_hand": sum(1 for x in rows if x["usable_in_hand"]),
        "n_usable_gy": sum(1 for x in rows if x["usable_in_gy"]),
        "n_discard_trigger": sum(1 for x in rows if x["discard_trigger"]),
        "n_normal_summonable": sum(1 for x in rows
                                   if x["normal_summonable"]),
        "n_hand_self_special": sum(1 for x in rows
                                   if x["hand_self_special"]),
        "rows": rows,
        "notes": ["全部合法检索目标逐张在真实 ocgcore 中执行 e1 检索并检查入手",
                  "discard_self_ok 检查检索到的卡可被同一效果丢弃进墓地",
                  "未覆盖：对手干扰、空 deck/特殊召唤限制"],
    }
