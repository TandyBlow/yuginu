"""P10 256-vector status in real Musket host proxy + representative decks."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r2512 import virtual_model as VM
from experiments.circular_v2.r2512 import musket_host as MH

REP = ("0000", "1000", "1100", "1110", "1111", "2111", "3110", "3311")
PROXY = {"N": 14, "I": 3, "extra_cap": 3}


def _vec(k):
    return tuple(int(ch) for ch in k)


def _deck_for(vec):
    fs = K.COMPONENTS
    fc = {fs[i]: int(vec[i]) for i in range(4) if int(vec[i]) > 0}
    extra = list(MH.MUSKET_EXTRA) + list(K.EXTRA_FS_NEC)
    # keep host core counts and fit Fiendsmith counts into 40 cards
    counts = dict(MH.HOST_CORE)
    for cid, n in fc.items():
        counts[cid] = counts.get(cid, 0) + n
    # trim host monsters/S/T evenly only if over 40 (not needed for <=3 each)
    if sum(counts.values()) > 40:
        overflow = sum(counts.values()) - 40
        for cid in (93356623, 20745268, 31629407, 68024506):
            take = min(overflow, counts.get(cid, 0) - 1)
            counts[cid] -= take
            overflow -= take
            if overflow <= 0:
                break
    d = RT.build_legal_deck(counts, extra)
    d["name"] = "musket_rep_%s" % vec
    ydk = P.OUT / "decks" / ("musket_rep_%s.ydk" % vec)
    RT.write_ydk(ydk, d, name=d["name"])
    return {"vec": vec, "ydk": str(ydk.relative_to(P.OUT)),
            "main": d["main"], "extra": d["extra"],
            "fcounts": {str(k): v for k, v in fc.items()}}


def _status(vec_key, cfg):
    rows = []
    for cap in (2, 3, 4):
        c = dict(cfg, extra_cap=cap)
        r = VM.evaluate_vector(_vec(vec_key), c)
        rows.append({"extra_cap": cap, "profile": VM.objective_summary(r)})
    return rows


def run():
    P.utf8_stdio()
    P.ensure()
    vectors = VM.all_vectors()
    status = {}
    profiles = {}
    for v in vectors:
        key = "".join(str(x) for x in v)
        r = VM.evaluate_vector(v, PROXY)
        profiles[key] = VM.objective_summary(r)
        if key in K.P0_VECTORS:
            st = "p0_full_enum_and_engine_verified"
        elif key == "1000":
            st = "necroquip_single_engraver_engine_verified"
        elif key == "0000":
            st = "pure_musket_host_engine_probe"
        else:
            st = "virtual_proxy_only_untested_not_failed"
        status[key] = {
            "vector": key, "slot_cost": int(sum(v)), "status": st,
            "proxy_profile_cap3": profiles[key],
            "capacity_variants": _status(key, PROXY),
        }
    front = {}
    for cap in (1, 2, 3, 4):
        cfg = dict(PROXY, extra_cap=cap)
        rows = [VM.evaluate_vector(v, cfg) for v in vectors]
        front["cap_%d" % cap] = {
            "pareto_vectors": [r["vector"] for r in VM.pareto_front(rows)],
            "max_joint": max(r["joint"] for r in rows),
            "max_any": max(r["any"] for r in rows),
        }
    reps = {k: _deck_for(k) for k in REP}
    doc = {"proxy_cfg": PROXY, "n_vectors": len(vectors),
           "status": status, "pareto_by_capacity": front,
           "representative_decks": reps,
           "component_roles": {
               str(K.COMPONENTS[0]): "A 锻冶师：弃自身检索魔陷/墓地复活主轴",
               str(K.COMPONENTS[1]): "B 咏圣：通常魔法检索锻冶师并弃牌/墓地融合",
               str(K.COMPONENTS[2]): "C 路里：弃牌自跳，光恶魔连接素材/双卡联合",
               str(K.COMPONENTS[3]): "D 红泪：通召/特召堆墓刻魔卡与墓地回收",
           },
           "extra_roles": {
               "2463794": "镇魂棺 Link-1：解放自身从手/卡组特召刻魔，墓地装备",
               "49867899": "大圣棺 Link-2：墓地融合与装备保护",
               "46640168": "落泪之日 Fusion：融合终端/苏生回收",
               "82135803": "震怒之日 Fusion：无效场卡/墓地除去",
               "11464648": "赫赫君王 Fusion：抗性/墓地回收",
               "79559912": "凯撒 Xyz：两素材阻抗终场",
               "93860227": "灵镜姬 Fusion：接触融合灵镜姬+凯撒路线",
               "71791814": "魔弹马克斯 Link-1：魔弹检索/特召+手发许可",
               "3287359": "魔弹恶魔 卡斯帕 Link-2：魔弹特召/盖放+手发许可",
           }}
    P.write_json("host_count_optimization.json", doc)
    return doc


if __name__ == "__main__":
    run()
