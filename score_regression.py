#!/usr/bin/env python3
"""score_regression — 打分回归工具

用途：改动 scorer 后机械化验证"只有该变的分数变了"。

    # 生成/刷新基线快照（对 REGRESSION_DECKS 里全部卡组）
    python score_regression.py snapshot

    # 对比当前代码 vs 基线；有差异则退出码 1 并打印差异明细
    python score_regression.py diff

    # ISD/dims 直连探针见 score_probe.py（isd/dims 子命令仍从本入口进入）

    # 把当前分数固化为新基线（确认差异是预期行为变更后使用）
    python score_regression.py accept

快照存放于 scorer/regression/baselines/<deck名>.json，含每张卡五维分数+总分。
"""

import argparse
import json
import os
import sys
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
SCORER = os.path.join(BASE, "scorer")
CDB = os.path.join(SCORER, "cards.cdb")
STRINGS = os.path.join(BASE, "strings.conf")
BASELINE_DIR = os.path.join(SCORER, "regression", "baselines")

# 覆盖面卡组：常规卡组 + 跨卡种合成卡组（回归覆盖的多样性来源）
REGRESSION_DECKS = [
    "best_deck.ydk",
    os.path.join("decks", "他妈西.ydk"),
    os.path.join("decks", "_regression_coverage.ydk"),
]

SCORE_KEYS = ("D1_ICP", "D2_ACC", "D3_SYN", "D4_MAT", "D5_EFF", "total")


def _run_score(deck_path: str) -> dict:
    """跑一次 main.py --json，返回 {card_name: {维度分}}。"""
    import io
    proc = subprocess.run(
        [sys.executable, os.path.join(SCORER, "main.py"),
         "--cdb", CDB, "--strings", STRINGS, "--deck", deck_path, "--json"],
        capture_output=True, encoding="utf-8", errors="replace", cwd=BASE,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"main.py 失败({proc.returncode}): {proc.stderr[-500:]}")
    # stdout 前段是进度文本，JSON 从第一个行首 '{' 开始
    out = proc.stdout
    idx = out.find('{"')
    if idx < 0:
        idx = out.find("{\n")
    data = json.loads(out[idx:])
    cards = data if isinstance(data, list) else data.get("cards", [])
    return {c["card_name"]: {k: c[k] for k in SCORE_KEYS} for c in cards}


def _deck_label(deck_path: str) -> str:
    return os.path.splitext(os.path.basename(deck_path))[0]


def snapshot() -> int:
    os.makedirs(BASELINE_DIR, exist_ok=True)
    failed = 0
    for rel in REGRESSION_DECKS:
        deck_path = os.path.join(BASE, rel)
        if not os.path.exists(deck_path):
            print(f"[缺失] 卡组未入库: {rel}")
            failed += 1
            continue
        label = _deck_label(rel)
        try:
            scores = _run_score(deck_path)
        except Exception as e:
            print(f"[失败] {label}: {e}")
            failed += 1
            continue
        out_path = os.path.join(BASELINE_DIR, f"{label}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"deck": rel, "scores": scores}, f, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"[快照] {label}: {len(scores)} 张卡 -> {out_path}")
    return 1 if failed else 0


def _load_baseline(label: str) -> dict:
    path = os.path.join(BASELINE_DIR, f"{label}.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"无基线快照: {path}（先跑 snapshot）")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["scores"]


def _diff_deck(rel: str) -> bool:
    """返回 True=有差异。打印差异明细。"""
    label = _deck_label(rel)
    before = _load_baseline(label)
    after = _run_score(os.path.join(BASE, rel))
    changed = []
    for name in sorted(set(before) | set(after)):
        b, a = before.get(name), after.get(name)
        if b is None:
            changed.append(f"  [新增] {name}: {a}")
        elif a is None:
            changed.append(f"  [消失] {name}: 原分 {b}")
        elif b != a:
            deltas = {k: (b[k], a[k]) for k in SCORE_KEYS if b[k] != a[k]}
            changed.append(f"  [变化] {name}: {deltas}")
    if changed:
        print(f"[差异] {label}: {len(changed)} 张卡")
        print("\n".join(changed))
    else:
        print(f"[一致] {label}: {len(after)} 张卡全部一致")
    return bool(changed)





def diff() -> int:
    any_diff = False
    for rel in REGRESSION_DECKS:
        if not os.path.exists(os.path.join(BASE, rel)):
            print(f"[缺失] 卡组未入库: {rel}")
            any_diff = True
            continue
        try:
            any_diff = _diff_deck(rel) or any_diff
        except Exception as e:
            print(f"[失败] {_deck_label(rel)}: {e}")
            any_diff = True
    print("结论: " + ("存在差异——确认是否为预期行为变更" if any_diff else "全部一致，行为未变"))
    return 1 if any_diff else 0



def accept() -> int:
    return snapshot()

def main():
    p = argparse.ArgumentParser(description="打分回归工具")
    p.add_argument("cmd", choices=["snapshot", "diff", "accept", "isd", "dims"])
    args = p.parse_args()
    import score_probe
    sys.exit({"snapshot": snapshot, "diff": diff, "accept": accept,
              "isd": score_probe.isd_cmd, "dims": score_probe.dims_cmd}[args.cmd]())


if __name__ == "__main__":
    main()
