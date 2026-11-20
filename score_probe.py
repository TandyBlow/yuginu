#!/usr/bin/env python3
"""score_probe — ISD/dims 直连全精度探针（score_regression 的探针层）。

isd : 直连 calculate_isd，绕过 syn/eff，浮点全精度对比（首跑生成快照）。
dims: 直连 ACC 四子分（ISD/SEARCH/COND/DDA）+ ACC，验证 acc 内部改动时
      比 `diff` 更抗并行编辑噪音。
"""
import json
import os
import sys

from score_regression import BASE as BASE_DIR, SCORER, CDB, STRINGS, REGRESSION_DECKS, _deck_label

ISD_BASELINE_DIR = os.path.join(SCORER, "regression", "isd_baselines")
DIMS_BASELINE_DIR = os.path.join(SCORER, "regression", "dims_baselines")
_DIM_KEYS = ("ISD", "SEARCH", "COND", "DDA", "ACC")


def _load_deck(deck_path):
    sys.path.insert(0, SCORER)
    from database.card_db import CardDatabase
    from parser.text_parser import segment_card
    db = CardDatabase(CDB, STRINGS)
    return [segment_card(c) for c in db.load_deck(deck_path)]


def _run_isd(deck_path: str) -> dict:
    """进程内直连 calculate_isd，返回 {card_name: 全精度ISD}。不经 syn/eff。"""
    deck = _load_deck(deck_path)  # 先行：负责把 SCORER 插入 sys.path
    from scoring.acc import calculate_isd
    return {c.cname: calculate_isd(c, deck) for c in deck}


def _run_dims(deck_path: str) -> dict:
    """进程内直连 ACC 四个子分与总分，返回 {card_name: {维度: 全精度值}}。不经 syn/eff。"""
    deck = _load_deck(deck_path)  # 先行：负责把 SCORER 插入 sys.path
    from scoring.acc import (calculate_acc, _calculate_isd, _calculate_searchability,
                             _calculate_conditions, _calculate_dda)
    out = {}
    for c in deck:
        out[c.cname] = {
            "ISD": _calculate_isd(c, deck),
            "SEARCH": _calculate_searchability(c, deck),
            "COND": _calculate_conditions(c, deck),
            "DDA": _calculate_dda(c, deck),
            "ACC": calculate_acc(c, deck),
        }
    return out


def _diff_values(before: dict, current: dict) -> list:
    diffs = []
    for n in sorted(set(before) & set(current)):
        b, a = before[n], current[n]
        if isinstance(b, dict):  # dims：按维度比
            d = {k: (b[k], a[k]) for k in _DIM_KEYS if b[k] != a[k]}
            if d:
                diffs.append(f"  {n}: {d}")
        elif b != a:  # isd：标量比
            diffs.append(f"  {n}: {b!r} -> {a!r}")
    return diffs


def _probe_cmd(name: str, baseline_dir: str, runner) -> int:
    """isd/dims 共用骨架：快照缺失则生成，否则做全精度 diff。"""
    os.makedirs(baseline_dir, exist_ok=True)
    any_diff = False
    for rel in REGRESSION_DECKS:
        deck_path = os.path.join(BASE_DIR, rel)
        if not os.path.exists(deck_path):
            print(f"[缺失] 卡组未入库: {rel}")
            any_diff = True
            continue
        label = _deck_label(rel)
        base_path = os.path.join(baseline_dir, f"{label}.json")
        try:
            current = runner(deck_path)
        except Exception as e:
            print(f"[失败] {label}: {e}")
            any_diff = True
            continue
        if not os.path.exists(base_path):
            with open(base_path, "w", encoding="utf-8") as f:
                json.dump(current, f, ensure_ascii=False, indent=1, sort_keys=True)
            print(f"[{name}快照] {label}: {len(current)} 张")
            continue
        with open(base_path, encoding="utf-8") as f:
            before = json.load(f)
        diffs = _diff_values(before, current)
        if diffs:
            print(f"[{name}差异] {label}: {len(diffs)} 张")
            print("\n".join(diffs[:10]))
            any_diff = True
        else:
            print(f"[{name}一致] {label}: {len(current)} 张全精度一致")
    print(f"{name}结论: " + ("存在差异" if any_diff else "全部一致"))
    return 1 if any_diff else 0


def isd_cmd() -> int:
    return _probe_cmd("ISD", ISD_BASELINE_DIR, _run_isd)


def dims_cmd() -> int:
    return _probe_cmd("dims", DIMS_BASELINE_DIR, _run_dims)


if __name__ == "__main__":
    import argparse
    _p = argparse.ArgumentParser(
        description="ISD/dims 直连探针（等价 score_regression.py isd|dims）")
    _p.add_argument("cmd", choices=["isd", "dims"])
    _args = _p.parse_args()
    sys.exit({"isd": isd_cmd, "dims": dims_cmd}[_args.cmd]())
