"""P4 generic target-role reallocation probes (no card-id rules)."""
import argparse
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import paths as P

ROLE_MAP = {
    ("DECK", "HAND"): "search_to_hand",
    ("DECK", "MZONE"): "special_from_deck",
    ("DECK", "GRAVE"): "dump_from_deck",
    ("DECK", "REMOVED"): "banish_from_deck",
    ("GRAVE", "MZONE"): "revive_from_grave",
    ("GRAVE", "HAND"): "recycle_to_hand",
    ("GRAVE", "DECK"): "recycle_to_deck",
}


def _move_role(m):
    op = str(m.get("op") or "")
    frm = [str(x).upper() for x in (m.get("from") or [])]
    to = [str(x).upper() for x in (m.get("to") or [])]
    for (f, t), role in ROLE_MAP.items():
        if f in frm and t in to:
            if f == "DECK" and op in ("search", "to_hand", "add_hand"):
                return "search_to_hand"
            if f == "DECK" and op in ("summon_deck", "special_summon",
                                      "spsummon", "revive"):
                return "special_from_deck"
            if f == "DECK" and op in ("send", "send_deck", "dump", "to_grave",
                                      "send_grave"):
                return "dump_from_deck"
            if f == "DECK" and op in ("banish", "remove"):
                return "banish_from_deck"
            if f == "GRAVE" and op in ("revive", "special_summon"):
                return "revive_from_grave"
            if f == "GRAVE" and op in ("to_hand", "add_hand", "return_hand",
                                       "recycle"):
                return "recycle_to_hand"
            if f == "GRAVE" and op in ("to_deck", "return_deck", "shuffle"):
                return "recycle_to_deck"
    return None


def discover_targets(pool, deck):
    main_set = set(int(c) for c in deck["main"])
    extra_set = set(int(c) for c in deck.get("extra") or [])
    roles = []
    seen = set()
    for cid in sorted(main_set | extra_set):
        for a in pool.actions(int(cid)):
            for m in a.get("moves") or ():
                role = _move_role(m)
                if role is None:
                    continue
                flt = m.get("filter") or {}
                if role.startswith("special_") or role.startswith("dump_") \
                        or role.startswith("banish_") or \
                        role.startswith("revive_") or \
                        role.startswith("recycle_"):
                    cands = [c for c in pool.query(flt, zone="DECK")
                             if int(c) in main_set]
                else:
                    cands = [c for c in pool.query(flt, zone="DECK")
                             if int(c) in main_set]
                cands = [int(c) for c in cands if int(c) != int(cid)]
                if role == "revive_from_grave":
                    cands = [int(c) for c in main_set
                             if pool.matches(int(c), flt)]
                if not cands:
                    continue
                key = (role, int(cid), cands[0])
                if key in seen:
                    continue
                seen.add(key)
                roles.append({
                    "role": role, "source_card": int(cid),
                    "source_name": DK.name_of(int(cid)),
                    "effect": a.get("eid"), "target": int(cands[0]),
                    "target_name": DK.name_of(int(cands[0])),
                    "candidate_count": len(cands),
                    "filter": flt})
    # keep up to 2 examples per role
    out, cnt = [], {}
    for r in roles:
        if cnt.get(r["role"], 0) >= 2:
            continue
        cnt[r["role"]] = cnt.get(r["role"], 0) + 1
        out.append(r)
    return out


def _solve(label, deck, hand, inert, args):
    return {
        "job_id": label, "tag": label, "hand_name": label, "deck": deck,
        "hand": hand, "opts": {"inert_cids": inert,
                               "inert_mode": "strict"},
        "max_depth": 8, "max_expansions": args.expansions,
        "time_limit": args.time_limit, "max_states": 1500,
        "route_cap": 2, "compute_capabilities": "routes",
        "experiment": "P4r:" + label}


def _summary(r):
    routes = r.get("routes") or []
    return {
        "status": r.get("status"), "n_routes": len(routes),
        "quick_tags": sorted({str(c).split(":")[1] + ":" + str(c).split(":")[2]
                              for c in r.get("quick_capability_union") or []
                              if str(c).startswith("tag:") and
                              len(str(c).split(":")) >= 3}),
        "best_units": r.get("best_units") or {},
        "routes": [EU.compact_route(x) for x in routes[:1]]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=300)
    ap.add_argument("--time-limit", type=float, default=6.0)
    ap.add_argument("--out", default="reallocation.json")
    ap.add_argument("--md", default="REALLOCATION_REPORT.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    deck, fillers = EU.component_deck(extra_copies=2, counts=3)
    f = [int(c) for c in fillers[:5]]
    base_hand = [98567237, f[0], f[1], f[2], f[3]]
    inert = [f[0], f[1], f[2], f[3]]
    roles = discover_targets(pool, deck)
    jobs = [_solve("base", deck, base_hand, inert, args)]
    variants = []
    for i, r in enumerate(roles):
        tgt = int(r["target"])
        hand = list(base_hand)
        if tgt in hand:
            continue
        hand[-1] = tgt
        if not DK.validate_hand(deck, hand).get("ok"):
            continue
        jid = "role%02d_%s_%d" % (i, r["role"], tgt)
        variants.append({"variant": jid, **r, "hand": hand})
        jobs.append(_solve(jid, deck, hand, inert, args))
    print("roles=%d jobs=%d" % (len(roles), len(jobs)), flush=True)
    results = EU.parallel_map(jobs, workers=args.workers, fn=EU.run_job)
    raw = {r["job_id"]: _summary(r) for r in results}
    base = raw.get("base") or {}
    rows = []
    for v in variants:
        r = raw.get(v["variant"]) or {}
        rows.append({**v, "base_tags": base.get("quick_tags"),
                     "variant_result": r})
    out = {
        "base_hand": base_hand, "base": base,
        "discovered_roles": roles,
        "ritual_check": {
            "ritual_move_ops_in_scanned_deck_actions": [
                a.get("eid") for cid in sorted(set(deck["main"]) |
                                               set(deck["extra"]))
                for a in pool.actions(int(cid))
                for m in a.get("moves") or ()
                if "RITUAL" in str(m.get("op", "")).upper() or
                "RITUAL" in str(m.get("to", "")).upper()],
            "note": "ritual material reallocation not applicable if empty"},
        "variants": rows}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"roles": len(roles), "variants": len(rows)},
                     ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 目标角色重分配推广（R25.10.2 P4）", "",
             "- 基础手牌: `%s`；目标候选由动作 move filter + 具体卡组"
             "查询得到，不使用卡号硬编码。" % out.get("base_hand"),
             "- 基础求解: status=`%s` tags=`%s`" % (
                 (out.get("base") or {}).get("status"),
                 (out.get("base") or {}).get("quick_tags")), ""]
    lines += ["| 角色 | 来源卡/效果 | 目标 | 候选数 | 上手后状态 | 上手后标签 |",
              "|---|---|---|---|---|---|"]
    for v in out.get("variants") or []:
        vr = v.get("variant_result") or {}
        lines.append("| %s | %s %s/%s | %s %s | %s | %s | %s |" % (
            v["role"], v["source_card"], v["source_name"], v["effect"],
            v["target"], v["target_name"], v["candidate_count"],
            vr.get("status"), vr.get("quick_tags")))
    lines += ["", "## 仪式素材/未覆盖角色", "",
              "- 扫描结果: `%s`" % json.dumps(
                  out.get("ritual_check"), ensure_ascii=False),
              "- 额外使用副本限制见 TARGET_IN_HAND_REPORT.md 的 "
              "extra_copy_check；多候选目标由 candidate_count 与上手后标签"
              "共同给出。", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
