"""CLI: explain one four-card allocation vector exactly."""
import argparse
import json

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import library as LB
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL

MAIN = ("effective_terminal_any", "effective_terminal_normal_preserved",
        "two_terminal_types", "caesar_2mat", "desirae_negate_two",
        "rextremende_immune", "expand", "protection_any",
        "next_turn_resource")
ZH = dict(zip(K.COMPONENTS, K.NAMES_ZH))
ZH.update(K.EXTRA_NAMES_ZH)
ZH.update({83764718: "死者苏生", 5318639: "旋风", 53129443: "黑洞",
           97268402: "效果遮蒙者", 14558127: "灰流丽", 23434538: "增殖的G",
           89631139: "青银蓝眼白龙"})


def _nm(cid):
    return ZH.get(int(cid), str(cid))


def _load_hands(mode, filler="A"):
    out = {}
    for h in HS.HANDS:
        p = RL.hand_file(mode, h, "main", filler)
        if p.exists():
            out[K.hand_key(h)] = json.loads(p.read_text(encoding="utf-8"))
    return out


def _bit_caps(hands, mode, variant):
    gm = LB.global_groups(hands)
    all_caps = set(LB.DERIVED_CAPS)
    for cs in gm.values():
        all_caps.update(cs)
    names, cap_idx = LB._bit_index(all_caps)
    hidx = LB.build_hand_index(gm, variant, cap_idx)
    return names, cap_idx, hidx


def _hand_bits(hidx, hi, x, h, cap_idx):
    rem = [x[k] - h[k] for k in range(K.N)]
    bits = 0
    for dv, b in hidx[hi]:
        if all(dv[k] <= rem[k] for k in range(K.N)):
            bits |= b
    return LB._derive(bits, cap_idx)


def _trace(hands, hk, cap, variant):
    hd = hands.get(hk) or {}
    r = ((hd.get("evidence") or {}).get(variant) or {}).get(cap)
    if r is None:
        return None
    steps = []
    for s in r.get("steps") or ():
        txt = str(s.get("op") or "") + " " + _nm(s.get("card") or 0)
        if s.get("effect"):
            txt += " " + str(s.get("effect"))
        if s.get("target"):
            txt += " tgt=" + _nm(s.get("target"))
        if s.get("materials"):
            txt += " mats=" + ",".join(_nm(c) for c in s.get("materials"))
        if s.get("search"):
            txt += " search=" + ",".join(_nm(c) for c in s.get("search"))
        if s.get("discard"):
            txt += " discard=" + ",".join(_nm(c) for c in s.get("discard"))
        steps.append(txt)
    return {"route_id": r.get("route_id"), "steps": steps,
            "final_zones": r.get("final_zones"),
            "extra_used": r.get("extra_used"),
            "deck_used": r.get("deck_used")}


def _verified_ok(mode, variant, hk, cap):
    p = P.OUT / "engine_verified_routes.json"
    if not p.exists():
        return False
    d = json.loads(p.read_text(encoding="utf-8"))
    rec = ((d.get("%s|%s|main|A" % (mode, variant)) or {}).get(hk) or {})
    r = rec.get(cap) or {}
    return bool(r.get("ok"))


def explain(vec, mode="strict", variant="loose", filler="A", top=12):
    vec = tuple(int(v) for v in vec)
    if len(vec) != K.N or any(v < 0 or v > K.MAX_COPIES for v in vec):
        raise SystemExit("counts must be 4 ints in 0..3")
    arr = json.loads((P.CACHE / ("count_arrays_%s_%s.json" %
                                 (mode, variant))).read_text(encoding="utf-8"))
    caps = arr["caps"]
    idx = {c: i for i, c in enumerate(caps)}
    xi = HS.VECTORS.index(vec)
    hands = _load_hands(mode, filler)
    names, cap_idx, hidx = _bit_caps(hands, mode, variant)
    W = [HS.weight(vec, h) / HS.C40_5 for h in HS.HANDS]
    print("计数向量 X=%s  总投入=%d  mode=%s extra=%s filler=%s" % (
        list(vec), sum(vec), mode, variant, filler))
    print("卡位: " + ", ".join("%s=%d" % (K.NAMES_ZH[i], vec[i])
                               for i in range(K.N)))
    print("\n概率表 (精确超几何; 106 手型):")
    print("%-40s %8s %8s %8s %8s %8s" % (
        "capability", "P_model", "P_verif", "P_dead", "U", "unknown"))
    for c in MAIN:
        if c not in idx:
            continue
        j = idx[c]
        pm = float(arr["P_model"][xi][j])
        pv = float(arr["P_verified"][xi][j])
        pd = float(arr["P_dead"][xi][j])
        print("%-40s %8.4f %8.4f %8.4f %8.4f %8.4f" % (
            c, pm, pv, pd, 1 - pd, 1 - pm - pd))
    print("\n非零手型贡献 (按权重降序, top %d):" % top)
    rows = []
    for hi, h in enumerate(HS.HANDS):
        w = W[hi]
        if w <= 0:
            continue
        bits = _hand_bits(hidx, hi, vec, h, cap_idx)
        cs = [names[k] for k in range(len(names)) if (bits >> k) & 1]
        rows.append((w, h, cs))
    rows.sort(key=lambda x: -x[0])
    for w, h, cs in rows[:top]:
        flag = "有效终场" if "effective_terminal_any" in cs else "-"
        print("  H=%s w=%.4f %s caps=%s" % (
            "".join(str(x) for x in h), w, flag,
            ",".join(c for c in cs if c in MAIN) or "none"))
    print("\n引擎已复验样例:")
    shown = 0
    for w, h, cs in rows:
        hk = K.hand_key(h)
        for cap in ("effective_terminal_any", "desirae_negate_two",
                    "caesar_2mat", "rextremende_immune"):
            if cap in cs and _verified_ok(mode, variant, hk, cap):
                tr = _trace(hands, hk, cap, variant)
                if tr:
                    print("  手型 %s 权重 %.4f cap=%s route=%s" % (
                        hk, w, cap, tr["route_id"]))
                    for st in tr["steps"]:
                        print("    -", st)
                    shown += 1
                    break
        if shown >= 3:
            break
    return {"vector": list(vec), "mode": mode, "variant": variant,
            "P_model": arr["P_model"][xi], "P_verified":
                arr["P_verified"][xi], "P_dead": arr["P_dead"][xi],
            "caps": caps, "top_hands": [{
                "hand": list(h), "weight": w, "caps": cs}
                for w, h, cs in rows[:top]]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--counts", default="1,1,1,1")
    ap.add_argument("--mode", default="strict", choices=list(K.MODES))
    ap.add_argument("--variant", default="loose",
                    choices=["base", "loose"])
    ap.add_argument("--filler", default="A")
    ap.add_argument("--top", type=int, default=12)
    args = ap.parse_args(argv)
    vec = [int(x) for x in args.counts.split(",")]
    explain(vec, args.mode, args.variant, args.filler, args.top)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
