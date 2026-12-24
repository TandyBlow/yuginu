"""CLI: analyze one card in a deck context."""
import argparse
import json
import sqlite3

from . import identity as ID
from . import paths
from . import roles as RL


def resolve_card(token):
    if str(token).isdigit():
        return int(token)
    con = sqlite3.connect("file:%s?mode=ro" % paths.CARD_DB, uri=True)
    try:
        row = con.execute("select id from texts where name=?",
                          (str(token),)).fetchone()
    finally:
        con.close()
    if not row:
        raise SystemExit("未找到卡名: %s" % token)
    return int(row[0])


def render_zh(r):
    lines = ["%s (%s)  [卡组:%s]" % (r.get("name"), r.get("card"),
                                     r.get("deck")),
             "总体状态: %s；语义状态: %s" % (r.get("overall_status"),
                                            r.get("semantic_status"))]
    if not r.get("roles"):
        lines.append("角色: 未观测到已建模有效转换（不等于无价值）。")
    for k, v in (r.get("roles") or {}).items():
        lines.append("- %s [%s] %s" % (k, v.get("status"),
                                       "；".join(v.get("conditions") or [])))
    ce = {k: v.get("effective") for k, v in (r.get("contexts") or {}).items()}
    lines.append("上下文有效路径: %s" % json.dumps(ce, ensure_ascii=False))
    if r.get("counterexamples"):
        lines.append("反例/未通路径: %s" % json.dumps(
            r["counterexamples"][:4], ensure_ascii=False))
    if r.get("unmodeled"):
        lines.append("未建模语义: %s" % json.dumps(
            r["unmodeled"][:8], ensure_ascii=False))
    lines.append(r.get("unknown_note") or "")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="analyze_card")
    ap.add_argument("card")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--depth", type=int, default=5)
    ap.add_argument("--budget", type=int, default=350)
    ap.add_argument("--choice-cap", type=int, default=4)
    ap.add_argument("--json-out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    cid = resolve_card(args.card)
    r = RL.analyze_card(cid, args.deck, depth=args.depth, budget=args.budget,
                        choice_cap=args.choice_cap)
    if args.json_out:
        paths.write_json(args.json_out, r)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
    else:
        print(render_zh(r))
    return r


if __name__ == "__main__":
    main()
