"""CLI: explain a saved discover/all result in Chinese."""
import argparse
import json

from experiments.circular_v2.r251 import cards as C

from . import paths as P


def _load(path):
    return json.load(open(path, encoding="utf-8"))


def explain(doc):
    routes = doc.get("verified") or doc.get("routes") or []
    if not routes and isinstance(doc.get("discover"), dict):
        routes = doc["discover"].get("verified") or []
    print("目标:", doc.get("target"))
    print("路线数:", doc.get("n_routes", len(routes)))
    for i, r in enumerate(routes[:5], 1):
        ev = r.get("engine_verify") or {}
        print("\n[%d] %s  类型=%s 收益层=%s core=%s 深度=%s 引擎=%s" % (
            i, r.get("route_id"), r.get("route_class"),
            (r.get("yield") or {}).get("tier"), r.get("core_relevance"),
            r.get("depth"), ev.get("ok")))
        print("起手需求:")
        for s in r.get("opening_requirements") or ():
            nm = C.name(s["card"]) if s.get("card") else (
                "任意卡" if not s.get("filter") else s.get("filter_desc"))
            print("  - slot%d %s (%s)" % (s.get("slot"), nm, s.get("role")))
        print("组件: deck=%s extra=%s" % (
            [C.name(int(x)) for x in (r.get("deck_req") or {})],
            [C.name(int(x)) for x in (r.get("extra_req") or {})]))
        print("步骤:")
        for line in r.get("narration") or ():
            print("  " + line)
        fz = r.get("final_zones") or {}
        print("终场: field=%s hand=%s grave=%s" % (
            fz.get("field"), fz.get("hand"), fz.get("grave")))
    if doc.get("plans"):
        print("\n构筑方案:")
        for p in doc["plans"]:
            print("  %s: 主 %d + 类别 %d + 填充 %d, 覆盖率 %.3f" % (
                p["plan"], p["target_count"], p["category_count"],
                p["filler_cards"], p["opening_coverage_primary_route"]))
    if doc.get("necessity"):
        print("\n组件必要性:", doc["necessity"].get("summary"))
        for row in doc["necessity"].get("primary_components") or ():
            print("  %s %s -> %s" % (row["cid"], row["name"],
                                     row["classification"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    explain(_load(args.result))


if __name__ == "__main__":
    main()
