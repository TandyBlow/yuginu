"""R25.11.1 P1: export and classify the 185 R25.11 capability conditions."""
import argparse
import json

import numpy as np

from experiments.circular_v2.r25111 import paths as P
from experiments.circular_v2.r25111 import probe_lib as PL


def classify(k):
    if k == "expand":
        return "A_process_state", "template has depth>0 (any action)"
    if k == "lethal":
        return "F_win_condition", "attack>=8000 terminal flag"
    if k.startswith("reach:") or k.startswith("normal_reach:"):
        return "E_conditional_ability", "capability tag appears in terminal profile"
    if k.startswith("legal:") or k.startswith("normal_legal:"):
        return "D_legal_now", "capability legal in current terminal state"
    if k.startswith(("total_ge:", "legal_ge:", "joint_", "cat_", "beh_")):
        return "D_counted_metric", "count/threshold/joint metric of tags"
    if k.startswith(("normal_unused", "hand_ge:", "field_ge:", "grave_lf_ge:")):
        return "B_intermediate_resource", "retained resource or zone count"
    if k.startswith(("hand_ge_reach:", "hand_ge_legal:")):
        return "C_realized_resource_dep", "hand-size conditioned capability"
    return "G_uncertain_or_meta", "derived/meta condition needing review"


def bits(mask_arr):
    x = 0
    for i in np.where(mask_arr)[0]:
        x |= 1 << int(i)
    return x


def run(args):
    P.utf8_stdio(); P.ensure()
    PU, PLow, vecs, keys = PL.load_arrays()
    recs = []
    bset = {}
    for g, k in enumerate(keys):
        cat, why = classify(k)
        pos = PU[:, g] > 0
        neg = pos & (PLow[:, g] > 0)
        tag = None
        for pref in ("reach:", "normal_reach:", "legal:", "normal_legal:",
                     "normal_", "hand_ge_reach:", "hand_ge_legal:",
                     "total_ge:", "legal_ge:", "joint_reach:", "joint_legal:",
                     "beh_", "cat_"):
            if k.startswith(pref):
                tag = k[len(pref):]
                break
        recs.append({
            "g": g, "condition": k, "class": cat, "reason": why,
            "source_tag_or_card": tag,
            "n_vectors_positive": int(pos.sum()),
            "n_vectors_positive_L": int(neg.sum()),
            "max_U": float(PU[:, g].max()), "max_L": float(PLow[:, g].max()),
            "depends_on_opponent": False,
            "note": "class is syntactic/structural; no utility weights assigned",
        })
        bset[k] = bits(pos)
    eq_pairs = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if np.array_equal(PU[:, i], PU[:, j]):
                eq_pairs.append([keys[i], keys[j]])
    imp = {}
    for a in keys:
        ba = bset[a]
        sup = [b for b in keys if b != a and (ba & ~bset[b]) == 0]
        imp[a] = {"implied_by_count": len(sup),
                  "examples_broader": sup[:8]}
    dead = [r["condition"] for r in recs if r["n_vectors_positive"] == 0]
    out = {"n_conditions": len(keys),
           "class_counts": {c: sum(1 for r in recs if r["class"] == c)
                            for c in sorted(set(r["class"] for r in recs))},
           "dead_conditions": dead,
           "exact_equivalent_pairs": eq_pairs[:100],
           "n_exact_equivalent_pairs": len(eq_pairs),
           "implications": imp,
           "conditions": recs,
           "downgrade_notes": [
               "expand is classified A and downgraded to debug statistic",
               "reach/normal_reach/legal families include repeated metrics; "
               "exact-equivalent pairs are listed for no-weight dedupe",
               "dead conditions (never positive over all 16384 vectors) can "
               "be dropped from optimization masks without changing ordering",
               "no cross-class value ranking is introduced"]}
    P.write_json("capability_predicates.json", out)
    lines = ["# 185 个终场能力条件审计（R25.11.1 P1）", "",
             "- 条件总数: %d；按结构分类计数: %s；从未出现的死条件: %d；"
             "精确等价(概率向量全等)条件对: %d。" % (
                 len(keys), json.dumps(out["class_counts"], ensure_ascii=False),
                 len(dead), len(eq_pairs)),
             "- 分类是键名/结构映射（无权重）；原始信息全部保存在 "
             "`capability_predicates.json`。", "",
             "## 分类说明", "",
             "- A 搜索/过程状态: expand 等（已降级）。",
             "- B 中间资源: normal_unused、hand_ge、field_ge、grave_lf_ge。",
             "- C 已兑现资源/依赖手牌: hand_ge_reach/legal。",
             "- D 当前可发动能力/计数: legal:*、total/legal_ge、joint_*。",
             "- E 条件性后续能力: reach:* / normal_reach:*。",
             "- F 胜利条件: lethal。",
             "- G 不确定/元条件: 其余。", "",
             "## 条件明细", "",
             "| g | condition | class | pos | maxU | maxL |",
             "|---|---|---|---|---|---|"]
    for r in recs:
        lines.append("| %d | %s | %s | %d | %.4f | %.4f |" % (
            r["g"], r["condition"], r["class"], r["n_vectors_positive"],
            r["max_U"], r["max_L"]))
    lines += ["", "## 删除/合并/降级原因记录", ""]
    lines += ["- " + x for x in out["downgrade_notes"]]
    lines += ["", "- 死条件示例: `%s`" % "`, `".join(dead[:20]),
              "- 精确等价条件对示例: `%s`" % json.dumps(eq_pairs[:10])]
    P.write_text("CAPABILITY_PREDICATE_AUDIT.md", "\n".join(lines) + "\n")
    print(json.dumps({"class_counts": out["class_counts"],
                      "dead": len(dead), "eq_pairs": len(eq_pairs)},
                     ensure_ascii=False))
    return out


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
