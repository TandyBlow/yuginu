"""Run a real hand against the engine with public-info policy or search."""
import copy
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r16.verify_route import verify_route
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import fairness as F
from ..r20 import paths as P20
from ..r20 import plan_runner
from . import library as L
from . import narrate as N
from . import paths
from . import policy as POL


def _parse_hand(text):
    out = []
    for tok in str(text).replace(" ", ",").split(","):
        tok = tok.strip()
        if not tok:
            continue
        out.append(int(tok))
    return out


def _profile_for(deck_path, explicit=None):
    if explicit in ("yaosheng", "zhanji"):
        return explicit
    s = str(deck_path)
    if "zhanji" in s.lower() or "原神" in s:
        return "zhanji"
    if "yaosheng" in s.lower() or "耀圣" in s:
        return "yaosheng"
    return "yaosheng"


def _opp_for(profile):
    key = "user_zhanji" if profile == "yaosheng" else "user_yaosheng"
    return str(paths.ROOT / P20.DECKS[key])


def build_hand_spec(deck_path, hand, opp_path, seed=1):
    yd = decks.parse_ydk(str(deck_path))
    main = [int(x) for x in yd["main"]]
    avail = Counter(main)
    clean = []
    for c in hand:
        if avail.get(int(c), 0) <= 0:
            raise ValueError(f"card {c} not available in deck (remaining "
                             f"count {avail.get(int(c), 0)})")
        avail[int(c)] -= 1
        clean.append(int(c))
    rest = [int(c) for c, n in avail.items() for _ in range(n)]
    random.Random(int(seed)).shuffle(rest)
    order = clean + rest
    spec, meta = decks.build_initial_state(
        str(deck_path), str(opp_path), seed=int(seed), self_player=1)
    spec = copy.deepcopy(spec)
    spec["deck"] = order
    return spec, meta, clean, list(order)


def _clause_resources(t):
    parts = []
    for cl in t.get("clauses") or []:
        hm = cl.get("hand_min") or {}
        if hm:
            parts.append("手牌：" + "、".join(
                f"{N._card_zh(int(c))}×{n}" for c, n in hm.items()))
        for key, label in (("deck_min", "卡组要求"), ("extra_min", "额外要求")):
            d = cl.get(key) or {}
            if d:
                parts.append(label + "：" + "、".join(
                    f"{N._card_zh(int(c))}×{n}" for c, n in d.items()))
    return "；".join(parts) if parts else "无显式额外资源约束"


def play_hand(deck, hand, goal="lethal", policy="hybrid", opp=None,
              seed=1, max_steps=700, budget=400, time_limit=5.0,
              selection="coverage", profile=None, library_path=None,
              library_override=None, out_json=None):
    t0 = time.perf_counter()
    deck = str(deck)
    prof = _profile_for(deck, profile)
    opp = str(opp) if opp else _opp_for(prof)
    lib_path = library_path or library_override
    if not lib_path:
        cand = paths.OUT / "libraries" / f"{prof}_r21_library.json"
        lib_path = str(cand if cand.exists() else
                       paths.R20_OUT / "tactics_db_final.json")
    lib = L.load_library(str(lib_path))
    spec, meta, hand_clean, order = build_hand_spec(deck, hand, opp, seed)
    corpus = shared_corpus_instance()
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    dc, ec = L.deck_counts(deck)
    stats = L.empirical_stats_from_audit()
    mass = L.tactic_masses(lib, dc, ec)
    matched = L.match_tactics(hand_clean, dc, ec, lib)
    matched_ord = POL.selection_order(matched, selection, stats, mass)
    out = {
        "deck": deck, "opp": opp, "profile": prof, "hand": hand_clean,
        "goal": goal, "policy": policy, "seed": int(seed),
        "library": paths.rel(lib_path),
        "root_prefix_len": len(root),
        "matched_tactics": [{
            "tactic_id": t["tactic_id"], "plan_id": t.get("plan_id"),
            "ops": len(t.get("ops") or []), "clauses": t.get("clauses"),
            "resources": _clause_resources(t),
            "provenance": t.get("provenance")} for t in matched_ord],
    }
    route, status, failure, attempts = [], None, None, []
    plan_ops = []
    try:
        if policy in ("hybrid", "online", "public"):
            pol = POL.run_public_policy(
                spec, prefix=root, viewer=1, library=lib,
                selection=selection, tactic_stats=stats, tactic_mass=mass,
                policy_seed=int(seed), corpus=corpus, max_steps=max_steps,
                verify=True)
            route = pol.get("route") or []
            status = pol.get("status")
            win = bool(pol.get("win"))
            verified = bool(pol.get("verified_ok"))
            failure = None if win else status
            active = pol.get("active_tactic")
            t = next((x for x in matched_ord if x["tactic_id"] == active),
                     None)
            if t is None and matched_ord:
                t = matched_ord[0]
            plan_ops = t.get("ops") if t else []
            out["policy_detail"] = {
                "status": status, "switches": pol.get("switches"),
                "plan_actions": pol.get("plan_actions"),
                "fallback_actions": pol.get("fallback_actions"),
                "active_tactic": active,
                "final_lp": pol.get("final_lp"),
                "win_info": pol.get("win_info"),
                "trace": pol.get("trace")}
        elif policy == "plan":
            for t in matched_ord[:5]:
                plan = {"plan_id": t["plan_id"], "tactic_id": t["tactic_id"],
                        "ops": t["ops"]}
                r = plan_runner.run_plan(spec, plan, viewer=1,
                                         root_prefix=root, tier="T1",
                                         max_nodes=200, time_limit=4.0,
                                         corpus=corpus)
                attempts.append({"tactic_id": t["tactic_id"],
                                 "status": r.get("status"),
                                 "ok": bool(r.get("ok")),
                                 "failure_class": r.get("failure_class"),
                                 "executed_ops": r.get("executed_ops"),
                                 "planned_ops": r.get("planned_ops")})
                if r.get("ok"):
                    route = r.get("route") or []
                    plan_ops = t.get("ops") or []
                    status = "WIN_CONFIRMED"
                    break
                failure = failure or r.get("failure_class") or r.get("status")
            win = bool(route)
            verified = win
        elif policy == "h1":
            sr = run_search(spec, prefix=root, player=1, algo="H1",
                            budget=int(budget), time_limit=float(time_limit),
                            information_mode="public_info", verify=True,
                            corpus=corpus)
            rep = sr.get("independent_replay") or {}
            win = bool(sr.get("found") and rep.get("ok") and
                       (rep.get("win") or {}).get("status") == "WIN_SELF")
            route = sr.get("route") or []
            status = "WIN_CONFIRMED" if win else sr.get("status")
            failure = None if win else status
            verified = win
        elif policy == "direct":
            win = False
            for t in matched_ord[:5]:
                r = F.semantic_replay(spec, t.get("route") or [], viewer=1,
                                      corpus=corpus, exact=True,
                                      flexible_hand=False,
                                      return_prefix=True)
                pref = r.pop("prefix", []) or []
                ok = False
                if r.get("ok"):
                    chk = verify_route(spec, pref, 1, corpus=corpus)
                    ok = bool(chk.get("ok") and
                              (chk.get("win") or {}).get("status") == "WIN_SELF")
                attempts.append({"tactic_id": t["tactic_id"],
                                 "replay_ok": bool(r.get("ok")), "ok": ok,
                                 "reason": r.get("reason")})
                if ok:
                    route, win, status = pref, True, "WIN_CONFIRMED"
                    break
            verified = win
            failure = None if win else "DIRECT_FAIL"
        else:
            raise ValueError(f"unknown policy {policy}")
    except Exception as exc:
        win, verified, status = False, False, "ERROR"
        failure = f"{type(exc).__name__}: {exc}"
    if win:
        try:
            chk = verify_route(spec, route, 1, corpus=corpus)
            verified = bool(verified and chk.get("ok") and
                            (chk.get("win") or {}).get("status") == "WIN_SELF")
            out["verify"] = {"ok": bool(chk.get("ok")),
                             "win_status": (chk.get("win") or {}).get("status"),
                             "final_lp": (chk.get("final") or {}).get("lp")}
        except Exception as exc:
            out["verify"] = {"ok": False, "error": str(exc)}
    nar = N.narrate_route(spec, route, viewer=1, corpus=corpus) if route \
        else {"ok": False, "lines": []}
    out.update({
        "win": bool(win), "verified_ok": bool(verified),
        "status": status, "failure_reason": failure,
        "attempts": attempts,
        "route_len": len(route), "route": route,
        "plan_ops": plan_ops,
        "narration_lines": nar.get("lines") or [],
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    })
    if out_json:
        paths.write_json(out_json, out)
    return out


def render_text(out, max_plan_lines=60):
    lines = ["=== 真实手牌决策 ===",
             f"卡组: {out['deck']}",
             f"手牌: " + "、".join(N._card_zh(c) for c in out["hand"]),
             f"策略: {out['policy']}  目标: {out['goal']}  "
             f"匹配战术数: {len(out['matched_tactics'])}", ""]
    lines.append("【匹配到的战术】")
    if not out["matched_tactics"]:
        lines.append("- 无（战术库静态子句不匹配）")
    for t in out["matched_tactics"]:
        lines.append(f"- {t['tactic_id']} 计划 {t['plan_id']} "
                     f"操作数 {t['ops']}")
        lines.append(f"  资源: {t['resources']}")
    lines.append("")
    lines.append("【可用操作计划】")
    if out.get("plan_ops"):
        for op in out["plan_ops"][:max_plan_lines]:
            refs = "、".join(N._card_zh(int(r["code"]))
                            for r in (op.get("refs") or [])
                            if r.get("code"))
            lines.append(f"- {op.get('op_id')}. [{op.get('prompt')}] "
                         f"{op.get('type')} {op.get('label')}"
                         + (f" → {refs}" if refs else ""))
    else:
        lines.append("- 无（未选择到参数化计划；将由策略回退）")
    lines.append("")
    lines.append("【预计需要的资源】")
    for t in out["matched_tactics"][:1]:
        lines.append(f"- {t['resources']}")
    if not out["matched_tactics"]:
        lines.append("- 无匹配战术，不存在预计资源")
    lines.append("")
    lines.append(f"【真实结果】{'胜利确认' if out['win'] else '未获胜'}"
                 f"（引擎重放校验: {out.get('verified_ok')}，"
                 f"状态: {out.get('status')}）")
    if out.get("failure_reason"):
        lines.append(f"未成功原因: {out['failure_reason']}")
    if out.get("verify"):
        lines.append(f"最终 LP: {out['verify'].get('final_lp')}")
    lines.append("")
    lines.append("【实际执行路线 / 中文展开步骤】")
    for i, l in enumerate(out.get("narration_lines") or []):
        lines.append(f"{i + 1}. {l}")
    if not out.get("narration_lines"):
        lines.append("- （无已验证执行路线）")
    return "\n".join(lines)


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--deck", required=True)
    p.add_argument("--hand", required=True)
    p.add_argument("--goal", default="lethal")
    p.add_argument("--policy", default="hybrid",
                   choices=("hybrid", "online", "plan", "h1", "direct"))
    p.add_argument("--opp", default=None)
    p.add_argument("--profile", default=None)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--max-steps", type=int, default=700)
    p.add_argument("--budget", type=int, default=400)
    p.add_argument("--time-limit", type=float, default=5.0)
    p.add_argument("--library", default=None)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    out = play_hand(a.deck, _parse_hand(a.hand), goal=a.goal,
                    policy=a.policy, opp=a.opp, seed=a.seed,
                    max_steps=a.max_steps, budget=a.budget,
                    time_limit=a.time_limit, profile=a.profile,
                    library_path=a.library)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n\n")
    sys.stdout.write(render_text(out))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
