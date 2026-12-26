"""P11 paired sampling, CI and route library helpers (split module)."""
import math
from collections import Counter

from experiments.circular_v2.r2512 import paths as P


def _slots(vec):
    """40 shared slot positions mapped to component cids (None=filler)."""
    comps = list(K.COMPONENTS)
    out = []
    for cid, n in zip(comps, vec):
        out += [int(cid)] * int(n)
    return out + [None] * (40 - len(out))


def _pair_slots(va, vb):
    """Shared 40-slot mapping where identical cards align by name."""
    sa, sb = [], []
    counts_a = Counter({c: va[i] for i, c in enumerate(K.COMPONENTS)})
    counts_b = Counter({c: vb[i] for i, c in enumerate(K.COMPONENTS)})
    used = set()
    for c in K.COMPONENTS:
        n = min(counts_a.get(c, 0), counts_b.get(c, 0))
        for _ in range(n):
            sa.append(int(c)); sb.append(int(c))
        used.add(c)
    for c in K.COMPONENTS:
        for _ in range(counts_a.get(c, 0) - min(counts_a.get(c, 0),
                                               counts_b.get(c, 0))):
            sa.append(int(c)); sb.append(None)
        for _ in range(counts_b.get(c, 0) - min(counts_a.get(c, 0),
                                               counts_b.get(c, 0))):
            sa.append(None); sb.append(int(c))
    while len(sa) < 40:
        sa.append(None); sb.append(None)
    return sa[:40], sb[:40]


def _sample_pair(vec_a, vec_b, n, rng):
    sa, sb = _pair_slots(vec_a, vec_b)
    rows = []
    for i in range(n):
        perm = list(range(40))
        rng.shuffle(perm)
        pick = perm[:5]
        ha = Counter(sa[j] for j in pick if sa[j] is not None)
        hb = Counter(sb[j] for j in pick if sb[j] is not None)
        ka = "".join(str(ha.get(int(c), 0)) for c in K.COMPONENTS)
        kb = "".join(str(hb.get(int(c), 0)) for c in K.COMPONENTS)
        rows.append({"i": i, "va": "".join(map(str, vec_a)),
                     "vb": "".join(map(str, vec_b)),
                     "ha": ka, "hb": kb})
    return rows


def _ci_diff(x, y):
    n = len(x)
    n11 = sum(a and b for a, b in zip(x, y))
    n10 = sum(a and not b for a, b in zip(x, y))
    n01 = sum(not a and b for a, b in zip(x, y))
    n00 = n - n11 - n10 - n01
    p1 = sum(x) / n
    p2 = sum(y) / n
    diff = p1 - p2
    se = math.sqrt(max(0.0, ((n10 + n01) - (n10 - n01) ** 2 / n))) / n
    return {"n": n, "n11": n11, "n10": n10, "n01": n01, "n00": n00,
            "p_a": p1, "p_b": p2, "diff": diff,
            "ci95": [diff - 1.96 * se, diff + 1.96 * se]}


def _route_library():
    out = []
    np = P.read_json("necroquip_probes.json", {}) or {}
    mp = P.read_json("musket_probes.json", {}) or {}
    mc = P.read_json("musket_column.json", {}) or {}
    defs = [
        ("necroquip_manual", "灵镜姬人工路线",
         "通常召唤光恶魔→连接镇魂棺→解放镇魂棺召唤锻冶师→墓地镇魂棺装备→"
         "锻冶师+装备镇魂棺接触融合灵镜姬→锻冶师墓地复活→凯撒",
         np.get("manual_main")),
        ("necroquip_hand_cost_equip", "灵镜姬②装备分支",
         "手牌怪兽作为效果发动代价送墓→灵镜姬触发二选一选装备+500",
         np.get("hand_cost_trigger_equip")),
        ("necroquip_hand_cost_draw", "灵镜姬②抽卡分支",
         "手牌怪兽作为效果发动代价送墓→灵镜姬触发二选一选抽1",
         np.get("hand_cost_trigger_draw")),
        ("necroquip_grave_after_material", "起始怪兽素材后墓地收益",
         "场上的索尔基乌斯连接镇魂棺→墓地效果送2手牌复活留场→"
         "完成灵镜姬+凯撒路线",
         np.get("grave_after_material")),
        ("musket_keep_host", "魔弹留场手发魔陷",
         "魔弹怪兽通常召唤留场→手牌魔弹陷阱发动破坏对方表侧卡",
         mp.get("hand_activation_keep_host")),
        ("musket_consume_host", "消耗唯一魔弹宿主后失去手发权",
         "唯一魔弹怪兽作为镇魂棺连接素材→手牌同名魔弹陷阱不再被提供",
         mp.get("hand_activation_after_consuming_host")),
        ("musket_keep_host_joint", "魔弹+刻魔联合连续路线",
         "魔弹宿主+路里在场→路里连接镇魂棺→锻冶师→灵镜姬→凯撒；"
         "魔弹宿主始终留场→手牌魔弹陷阱破坏对方卡",
         mp.get("keep_host_joint_line")),
        ("musket_same_column_trigger", "魔弹同列触发",
         "卡斯帕在场→手牌陷阱放同列→同列触发检索魔弹；异列无触发",
         mc.get("same_column")),
    ]
    for rid, zh, ops, doc in defs:
        d = doc or {}
        out.append({"route_id": rid, "zh_name": zh, "operations_zh": ops,
                    "engine_ok": bool(d.get("ok")),
                    "final": d.get("final"),
                    "did": d.get("did"),
                    "trace": (d.get("trace") or [])[:40]})
    P.write_json("route_library.json", {"routes": out})
    return {"n": len(out)}


if __name__ == "__main__":
    run()
