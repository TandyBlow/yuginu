"""R17 differential verification: original engine vs arena engine."""
import argparse
import json
import os
import random
import time
from pathlib import Path

from ..r16.battle_scenarios import build_cases
from ..r16.policy import policy_greedy
from ..r16 import decks
from ..r16.battle_cases import make_spec, deck
from ..card_data import FILLERS
from .backend import create_engine, shared_corpus_instance
from .verify_util import PolicyAdapter, state_view, compare_views, diff_walk

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "experiments/circular_v2/r17_results"


def sanitize(obj):
    if isinstance(obj, set):
        return sorted(sanitize(x) for x in obj)
    if isinstance(obj, bytes):
        return obj.hex()
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(x) for x in obj]
    return obj


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize(data), ensure_ascii=False, indent=1,
                               default=str), encoding="utf-8")


def custom_scenarios():
    out = {}
    out["wuzhi_r13_d"] = {
        "spec": make_spec(self_player=0, hand=[36458063, 78700060, 7672244, 423585],
                          deck=deck(20), opp_hand=[FILLERS[i] for i in range(5)],
                          opp_deck=deck(20), draw_count=0, opp_draw_count=0,
                          start_count=0),
        "policy": None, "opp_policy": None, "max_prompts": 80,
    }
    s1, _ = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/原神.ydk",
        "experiments/circular_v2/r5_decks/耀圣.ydk", seed=7, self_player=1)
    out["real_40_zhanji_vs_yaosheng"] = {
        "spec": s1, "policy": None, "opp_policy": None, "max_prompts": 80}
    s2, _ = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/耀圣.ydk",
        "experiments/circular_v2/r5_decks/原神.ydk", seed=11, self_player=1)
    out["real_40_yaosheng_vs_zhanji"] = {
        "spec": s2, "policy": None, "opp_policy": None, "max_prompts": 80}
    pend = make_spec(
        self_player=0, hand=[17330916, 89631139], deck=deck(20),
        extra=[44508094, 84013237, 1861629, 17330916],
        opp_deck=deck(20), opp_hand=[], opp_extra=[],
        draw_count=1, opp_draw_count=1, start_count=0)
    out["pendulum_xyz_synchro_link_setup"] = {
        "spec": pend, "policy": None, "opp_policy": None, "max_prompts": 50}
    return out


def run_differential(corpus, out):
    cases = build_cases()
    records = []
    for name, cfg in cases.items():
        rec = diff_walk(
            corpus, name, cfg["spec"], prefix=cfg.get("prefix", ()),
            policy=cfg.get("policy"), opp_policy=cfg.get("opp_policy"),
            stop_fn=cfg.get("stop"),
            max_prompts=min(int(cfg.get("max_prompts", 120)), 120),
            mode="v2")
        records.append(rec)
    out["battle_v2"] = records
    lua_names = ["direct_3000", "attack_position_battle",
                 "honest_damage_step", "target_removed_replay",
                 "two_full_turns_real_draw"]
    lua_records = []
    for name in lua_names:
        cfg = cases[name]
        rec = diff_walk(
            corpus, name, cfg["spec"], prefix=cfg.get("prefix", ()),
            policy=cfg.get("policy"), opp_policy=cfg.get("opp_policy"),
            stop_fn=cfg.get("stop"), max_prompts=80, mode="lua")
        lua_records.append(rec)
    out["battle_lua"] = lua_records
    custom = custom_scenarios()
    custom_records = []
    for name, cfg in custom.items():
        rec = diff_walk(corpus, name, cfg["spec"], policy=cfg.get("policy"),
                        opp_policy=cfg.get("opp_policy"),
                        max_prompts=cfg.get("max_prompts", 80), mode="v2")
        custom_records.append(rec)
    out["custom"] = custom_records


def _branch_suite(corpus, backend):
    engine = create_engine(backend=backend, corpus=corpus)
    cfg = build_cases()["direct_3000"]
    spec, prefix = cfg["spec"], cfg["prefix"]
    res = {"backend": backend, "ok": True, "errors": []}

    def chk(cond, msg):
        if not cond:
            res["ok"] = False
            res["errors"].append(msg)

    state = engine.start(spec, prefix=prefix)
    parent = state_view(state)
    legal = state.legal_actions()
    chk(len(legal) >= 2, "need >=2 legal actions")
    a0, a1 = legal[0]["label"], legal[1]["label"]
    cp = state.save()
    state.apply(a0)
    view_a_inplace = state_view(state)
    state.restore(cp)
    chk(compare_views(state_view(state), parent) is None, "restore parent")
    state.apply(a1)
    view_b_inplace = state_view(state)
    state.restore(cp)
    chk(compare_views(state_view(state), parent) is None, "restore parent 2")
    state.pop(cp)
    chk(compare_views(state_view(state), parent) is None, "pop parent")
    state.close()

    state = engine.start(spec, prefix=prefix)
    parent = state_view(state)
    ca = state.fork()
    ca.apply(a0)
    view_a = state_view(ca)
    cb = state.fork()
    cb.apply(a1)
    view_b = state_view(cb)
    chk(compare_views(state_view(state), parent) is None, "parent after forks")
    chk(compare_views(view_a, view_a_inplace) is None, "fork vs in-place a0")
    chk(compare_views(view_b, view_b_inplace) is None, "fork vs in-place a1")
    cb2 = state.fork()
    cb2.apply(a1)
    ca2 = state.fork()
    ca2.apply(a0)
    chk(compare_views(state_view(cb2), view_b) is None, "reverse order b")
    chk(compare_views(state_view(ca2), view_a) is None, "reverse order a")
    ca.close()
    legal_b = cb.legal_actions()
    if legal_b:
        cb.apply(legal_b[0]["label"])
    chk(compare_views(state_view(state), parent) is None, "parent after delete")
    gc = ca2.fork()
    gc_legal = gc.legal_actions()
    if gc_legal:
        gc.apply(gc_legal[0]["label"])
    chk(compare_views(state_view(ca2), view_a) is None, "nested parent isolated")
    cp2 = ca2.save()
    if gc_legal:
        ca2.apply(gc_legal[0]["label"])
        ca2.restore(cp2)
    chk(compare_views(state_view(ca2), view_a) is None, "nested restore")
    if gc_legal:
        ca2.apply(gc_legal[0]["label"])
        ca2.pop(cp2)
        chk(compare_views(state_view(ca2), view_a) is None, "nested pop")
    gc.close()
    cb.close()
    cb2.close()
    ca2.close()
    state.close()
    engine.close()
    res["parent"] = parent
    res["child_a0"] = view_a
    res["child_a1"] = view_b
    return res


def run_branches(corpus, out):
    arena = _branch_suite(corpus, "arena")
    orig = _branch_suite(corpus, "original")
    cross_ok = True
    diffs = []
    for key in ("parent", "child_a0", "child_a1"):
        d = compare_views(arena.get(key), orig.get(key))
        if d is not None:
            cross_ok = False
            diffs.append({"key": key, **d})
    out["branches"] = {"arena": arena, "original": orig, "cross_ok": cross_ok,
                       "cross_diffs": diffs}


def run_mid_chain(corpus, out):
    cfg = build_cases()["honest_damage_step"]
    eo = create_engine(backend="original", corpus=corpus)
    ea = create_engine(backend="arena", corpus=corpus)
    so = eo.start(cfg["spec"], prefix=cfg["prefix"])
    sa = ea.start(cfg["spec"], prefix=cfg["prefix"])
    rec = {"ok": True, "found": False, "errors": []}
    try:
        for step in range(40):
            if so.win_info() or not so.runner.at_prompt():
                break
            adapter = PolicyAdapter(so)
            legal = so.legal_actions()
            lo = [c["label"] for c in legal]
            la = [c["label"] for c in sa.legal_actions()]
            if lo != la:
                rec["ok"] = False
                rec["errors"].append(f"legal mismatch step {step}")
                break
            p = so.runner.prompt()
            pol = cfg.get("policy") or policy_greedy
            if p.get("player") != adapter.self_player and cfg.get("opp_policy"):
                pol = cfg["opp_policy"]
            choice = pol(adapter, p, legal) or legal[0]
            label = choice["label"]
            ro = so.apply(label)
            ra = sa.apply(label)
            if ro.get("events") != ra.get("events"):
                rec["ok"] = False
                rec["errors"].append(f"events mismatch step {step}")
                break
            d = compare_views(state_view(so), state_view(sa))
            if d is not None:
                rec["ok"] = False
                rec["errors"].append({"step": step, "view": d})
                break
            if (sa.runner.session.chain_active
                    or sa.runner.prompt().get("name") == "SELECT_CHAIN"):
                rec["found"] = True
                rec["step"] = step
                rec["prompt"] = sa.prompt_info()
                rec["chain_active"] = list(sa.runner.session.chain_active)
                cp_o, cp_a = so.save(), sa.save()
                base_o, base_a = state_view(so), state_view(sa)
                legal_a = sa.legal_actions()
                for ch in legal_a[:2]:
                    so.restore(cp_o); sa.restore(cp_a)
                    ro2 = so.apply(ch["label"]); ra2 = sa.apply(ch["label"])
                    if ro2.get("events") != ra2.get("events"):
                        rec["ok"] = False
                        rec["errors"].append({"chain_branch": ch["label"]})
                    d2 = compare_views(state_view(so), state_view(sa))
                    if d2 is not None:
                        rec["ok"] = False
                        rec["errors"].append({"chain_view": d2})
                    so.restore(cp_o); sa.restore(cp_a)
                    if compare_views(state_view(so), base_o) is not None:
                        rec["ok"] = False
                        rec["errors"].append("chain restore original")
                    if compare_views(state_view(sa), base_a) is not None:
                        rec["ok"] = False
                        rec["errors"].append("chain restore arena")
                    if list(sa.runner.session.chain_active) != rec["chain_active"]:
                        rec["ok"] = False
                        rec["errors"].append("chain_active restore")
                so.pop(cp_o); sa.pop(cp_a)
                return rec
        if not rec["found"]:
            rec["note"] = "no chain state reached"
    except Exception as exc:
        rec["ok"] = False
        rec["errors"].append(f"{type(exc).__name__}: {exc}")
    finally:
        try:
            so.close(); sa.close()
        except Exception:
            pass
        eo.close(); ea.close()
    return rec

def run_long_branch(corpus, out):
    cfg = build_cases()["two_full_turns_real_draw"]
    spec = cfg["spec"]
    eo = create_engine(backend="original", corpus=corpus)
    ea = create_engine(backend="arena", corpus=corpus)
    so = eo.start(spec)
    sa = ea.start(spec)
    rec = {"ok": True, "errors": [], "children": []}
    try:
        # walk until a prompt with >=2 legal actions
        for _ in range(30):
            if so.win_info() or not so.runner.at_prompt():
                break
            lo = so.legal_actions()
            if len(lo) >= 2:
                break
            adapter = PolicyAdapter(so)
            p = so.runner.prompt()
            pol = cfg.get("opp_policy") if (cfg.get("opp_policy") and
                  p.get("player") != adapter.self_player) else cfg["policy"]
            ch = pol(adapter, p, lo) or lo[0]
            so.apply(ch["label"]); sa.apply(ch["label"])
        lo = so.legal_actions()
        if len(lo) < 2:
            rec["ok"] = False
            rec["errors"].append(f"fewer than 2 legal: {len(lo)}")
            return rec
        rec["branch_prompt"] = so.prompt_info()
        for idx in range(2):
            label = lo[idx]["label"]
            ca = sa.fork(); co = so.fork()
            ca.apply(label); co.apply(label)
            child = {"first_action": label, "steps": 1, "ok": True,
                     "errors": []}
            for step in range(100):
                if co.win_info() or not co.runner.at_prompt():
                    break
                adapter = PolicyAdapter(co)
                p = co.runner.prompt()
                pol = cfg.get("opp_policy") if (cfg.get("opp_policy") and
                      p.get("player") != adapter.self_player) else cfg["policy"]
                legal = co.legal_actions()
                if not legal:
                    break
                ch = pol(adapter, p, legal) or legal[0]
                la = ca.legal_actions()
                if ch["label"] not in [c["label"] for c in la]:
                    child["ok"] = False
                    child["errors"].append(f"label missing step {step}")
                    break
                ra = ca.apply(ch["label"]); ro = co.apply(ch["label"])
                child["steps"] += 1
                for key in ("status", "win", "prompt", "turn_state",
                            "events", "message_types"):
                    if ra.get(key) != ro.get(key):
                        child["ok"] = False
                        child["errors"].append(
                            {"step": step, "key": key,
                             "arena": ra.get(key), "orig": ro.get(key)})
                        break
                if not child["ok"]:
                    break
                d = compare_views(state_view(ca), state_view(co))
                if d is not None:
                    child["ok"] = False
                    child["errors"].append({"step": step, "view": d})
                    break
            if child["ok"]:
                fresh = ea.start(spec, prefix=ca.history)
                d = compare_views(state_view(fresh), state_view(ca))
                if d is not None:
                    child["ok"] = False
                    child["errors"].append({"fresh_replay": d})
                fresh.close()
            if not child["ok"]:
                rec["ok"] = False
            child["final_prompt"] = ca.prompt_info()
            child["final_digest"] = ca.cross_digest()
            rec["children"].append(child)
            ca.close(); co.close()
    finally:
        try:
            so.close(); sa.close()
        except Exception:
            pass
        eo.close(); ea.close()
    return rec


def run_restore_fuzz(corpus, out, total=10000, states=5):
    engine = create_engine(backend="arena", corpus=corpus)
    cfg = build_cases()["direct_3000"]
    state = engine.start(cfg["spec"], prefix=cfg["prefix"])
    rec = {"ok": True, "checks": 0, "states": 0, "errors": [],
           "elapsed_sec": 0.0}
    t0 = time.perf_counter()
    try:
        for sidx in range(states):
            if not state.runner.at_prompt():
                break
            cp = state.save()
            root_digest = state.native_digest()
            root_prompt = state.prompt_info()
            root_legal = [c["label"] for c in state.legal_actions()]
            if not root_legal:
                break
            expected = {}
            for c in state.legal_actions():
                label = c["label"]
                state.restore(cp)
                res = state.apply(label)
                expected[label] = {
                    "prompt": state.prompt_info(),
                    "legal": [x["label"] for x in state.legal_actions()],
                    "win": state.win_info(),
                    "turn": state.turn_state(),
                    "digest": state.native_digest(),
                    "status": res.get("status"),
                }
            state.restore(cp)
            labels = list(expected)
            per_state = total // states
            rng = random.Random(1000 + sidx)
            for i in range(per_state):
                label = labels[i % len(labels)]
                state.restore(cp)
                chk_root = (state.native_digest() == root_digest
                            and state.prompt_info() == root_prompt
                            and [c["label"] for c in state.legal_actions()] == root_legal)
                if not chk_root:
                    rec["ok"] = False
                    rec["errors"].append({"state": sidx, "iter": i,
                                          "phase": "root"})
                    break
                res = state.apply(label)
                got = {
                    "prompt": state.prompt_info(),
                    "legal": [x["label"] for x in state.legal_actions()],
                    "win": state.win_info(),
                    "turn": state.turn_state(),
                    "digest": state.native_digest(),
                    "status": res.get("status"),
                }
                rec["checks"] += 1
                if got != expected[label]:
                    rec["ok"] = False
                    rec["errors"].append({"state": sidx, "iter": i,
                                          "label": label,
                                          "expected": expected[label],
                                          "got": got})
                    break
                if i % 50 == 0:
                    # two-step continuation check
                    state.restore(cp)
                    state.apply(label)
                    legal2 = state.legal_actions()
                    if legal2:
                        l2 = legal2[0]["label"]
                        expect2_digest = None
                        state.restore(cp)
                        state.apply(label)
                        state.apply(l2)
                        expect2_digest = state.native_digest()
                        state.restore(cp)
                        state.apply(label)
                        state.apply(l2)
                        if state.native_digest() != expect2_digest:
                            rec["ok"] = False
                            rec["errors"].append(
                                {"state": sidx, "iter": i, "phase": "two"})
                            break
                        rec["checks"] += 1
            rec["states"] += 1
            if not rec["ok"]:
                break
            state.restore(cp)
            state.pop(cp)
            adapter = PolicyAdapter(state)
            legal = state.legal_actions()
            if state.win_info() or not state.runner.at_prompt() or not legal:
                break
            pol = policy_greedy
            p = state.runner.prompt()
            ch = pol(adapter, p, legal) or legal[0]
            state.apply(ch["label"])
    finally:
        rec["elapsed_sec"] = round(time.perf_counter() - t0, 4)
        state.close()
        engine.close()
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DIR / "verify_backend.json"))
    ap.add_argument("--fuzz", type=int, default=10000)
    args = ap.parse_args()
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    out = {"schema": "r17_verify_backend_v1", "corpus": "shared",
           "engine_dll_original": str(corpus.dll)}
    run_differential(corpus, out)
    run_branches(corpus, out)
    out["mid_chain"] = run_mid_chain(corpus, out)
    out["long_branch_100"] = run_long_branch(corpus, out)
    out["restore_fuzz"] = run_restore_fuzz(corpus, out, total=args.fuzz)
    def ok(rec):
        return bool(rec.get("ok", True))
    sections = {
        "battle_v2": all(ok(r) for r in out["battle_v2"]),
        "battle_lua": all(ok(r) for r in out["battle_lua"]),
        "custom": all(ok(r) for r in out["custom"]),
        "branches": bool(out["branches"]["arena"]["ok"]
                         and out["branches"]["original"]["ok"]
                         and out["branches"]["cross_ok"]),
        "mid_chain": ok(out["mid_chain"]),
        "long_branch_100": ok(out["long_branch_100"]),
        "restore_fuzz": ok(out["restore_fuzz"]),
    }
    out["sections"] = sections
    out["all_ok"] = all(sections.values())
    out["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    write_json(Path(args.out), out)
    print(json.dumps({"sections": sections, "all_ok": out["all_ok"],
                      "restore_fuzz": {k: out["restore_fuzz"][k] for k in
                                       ("ok", "checks", "states", "elapsed_sec")},
                      "elapsed_sec": out["elapsed_sec"]},
                     ensure_ascii=False, indent=1))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
