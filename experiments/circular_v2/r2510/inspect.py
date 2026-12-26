"""CLI: inspect target semantics and related pool resources."""
import argparse
import json

from . import paths as P, pool as PL, target_semantics as TS


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=98567237)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    pool = PL.load_pool(args.pool)
    sem = TS.build_target_semantics(pool, args.target)
    out = args.out or str(P.OUT / ("inspect_%d.json" % args.target))
    P.write_json(out, sem)
    rel = sem["relations"]
    scan = sem["legal_search_targets"]
    full = sem["full_pool_scan"]["summary"]
    print("目标: %s (%d)  setcode=%s" % (
        sem["name"], sem["target"], sem["setcodes"]))
    print("效果数: %d  效果: %s" % (
        len(sem["actions"]),
        ", ".join(str(a["eid"]) + "/" + ",".join(a["zones"] or ())
                  for a in sem["actions"])))
    print("e1 检索目标: %d 张（全部满足过滤器并已在池中）" % scan["n"])
    print("e2 额外融合目标: %s" % ", ".join(
        t["name"] for t in rel["extra_fusion_targets"]))
    print("检索后可丢弃刚检索的卡: %s" % rel["e1_then_e2_same_duel"][
        "can_discard_just_searched"])
    print("全池: 主卡 %d 额外 %d" % (full["n_main"], full["n_extra"]))
    print("有墓地效果的卡 %d, 丢弃触发 %d, 能检索目标 %d, 提及光属恶魔额外 %d" % (
        full["n_cards_with_gy_actions"], full["n_discard_triggers"],
        full["n_searchers_of_target"],
        full["n_extra_monsters_mentioning_light_fiend"]))
    print("需求推导: 节点 %d 边 %d 角色 %s" % (
        sem["demands"]["n_nodes"], sem["demands"]["n_edges"],
        json.dumps(sem["full_pool_scan"]["demand_summary"]["by_role"],
                   ensure_ascii=False)))
    print("写入:", out)


if __name__ == "__main__":
    main()
