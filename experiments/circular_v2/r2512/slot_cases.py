"""P7 slot competition cases over real 40-card Musket host decks."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import slot_competition as SC
from experiments.circular_v2.r2512 import runtime as RT

A, B, Cc, D = K.COMPONENTS
ASH = SC.HT["ash"]
VEILER = SC.HT["veiler"]
HOST_M = 31629407
HOST_ST = 20745268
OBJS = ("host", "host_st", "fs", "joint", "any", "disrupt1")


def _find(main, cat, n=1):
    out = [c for c in main if SC.cat_of(c) == cat]
    return out[:n]


def build_cases():
    base = SC.deck_base()
    z = _find(base, "PB", 6)
    cases = []

    def add(label, removed, added, note):
        cases.append({"label": label, "removed": removed, "added": added,
                      "note": note})

    add("Z->Engraver", [z[0]], [A], "中性填充换刻魔动点A")
    add("Z->Tract", [z[0]], [B], "中性填充换刻魔检索B")
    add("Z->Lurrie", [z[0]], [Cc], "中性填充换路里（连接素材/弃牌身体）")
    add("Z->Lacrima", [z[0]], [D], "中性填充换红泪（通召身体）")
    add("Z->Ash", [z[0]], [ASH], "中性填充换独立手坑")
    add("Z->host monster", [z[0]], [HOST_M], "中性填充换本家通召动点")
    add("Z->host S/T", [z[0]], [HOST_ST], "中性填充换本家魔陷")
    add("host monster->Engraver", [HOST_M], [A], "本家动点换刻魔动点")
    add("host monster->Ash", [HOST_M], [ASH], "本家动点换手坑")
    add("host S/T->Engraver", [HOST_ST], [A], "本家魔陷换刻魔动点")
    add("host S/T->Ash", [HOST_ST], [ASH], "本家魔陷换手坑")
    add("handtrap->Engraver", [VEILER], [A], "手坑换刻魔动点")
    add("handtrap->host S/T", [VEILER], [HOST_ST], "手坑换本家魔陷")
    add("2Z->Tract+Lurrie", z[:2], [B, Cc],
        "两张中性换刻魔双卡联合（B+路里）")
    add("host S/T+Z->Tract+Lurrie", [HOST_ST, z[0]], [B, Cc],
        "本家魔陷+中性换刻魔双卡联合")
    add("host monster+Z->Tract+Lurrie", [HOST_M, z[0]], [B, Cc],
        "本家动点+中性换刻魔双卡联合")
    add("2host monster->Tract+Lurrie", [HOST_M, HOST_M], [B, Cc],
        "两张本家动点换刻魔双卡联合")
    add("2Z->Engraver+Ash", z[:2], [A, ASH],
        "两张中性换刻魔+手坑")
    add("2host S/T->Engraver+Ash", [HOST_ST, HOST_ST], [A, ASH],
        "两张本家魔陷换刻魔+手坑")
    add("2handtraps->host ST+Tract", [ASH, VEILER], [HOST_ST, B],
        "两张手坑换本家魔陷+刻魔检索")
    return base, cases


def run():
    P.utf8_stdio()
    P.ensure()
    base, cases = build_cases()
    if len(base) != 40:
        raise ValueError("base deck size %d" % len(base))
    base_res = {}
    for cap in (2, 3, 4):
        cfg = {"extra_cap": cap, "normal_spent": 0}
        r = SC.conditional_change(base, [], [], cfg=cfg, objs=OBJS)
        base_res["cap_%d" % cap] = {
            "cfg": cfg, "layers": r["layers"],
            "delta_total": r["delta_total"]}
    rows = []
    for case in cases:
        r = SC.conditional_change(base, case["removed"], case["added"],
                                  cfg={"extra_cap": 3, "normal_spent": 0},
                                  objs=OBJS)
        r.update({"label": case["label"], "note": case["note"]})
        rows.append(r)
    extra_caps = {}
    z = _find(base, "PB", 6)
    for label, rem, add in (
            ("Z->Engraver", [z[0]], [A]),
            ("2Z->Tract+Lurrie", z[:2], [B, Cc])):
        extra_caps[label] = {}
        for cap in (1, 2, 3, 4):
            cfg = {"extra_cap": cap, "normal_spent": 0}
            rr = SC.conditional_change(base, rem, add, cfg=cfg, objs=OBJS)
            total_new = {o: sum((L["new"].get(o, 0.0) for L in rr["layers"]),
                                  0.0) for o in OBJS}
            extra_caps[label]["cap_%d" % cap] = {
                "new": total_new, "delta_total": rr["delta_total"],
                "layers": rr["layers"]}
    doc = {"base_deck": base, "base_cat": SC.cat_counts(base),
           "base_by_capacity": base_res, "swaps": rows,
           "extra_capacity_cases": extra_caps,
           "card_names": {str(c): C.name(c) for c in sorted(
               set(base) | {A, B, Cc, D, ASH, VEILER, HOST_M, HOST_ST})}}
    P.write_json("slot_competition.json", doc)
    return doc


if __name__ == "__main__":
    run()
