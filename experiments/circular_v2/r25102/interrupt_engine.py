"""Real-engine handtrap window scanning and post-interference capture."""
import time

from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r255.engine_verify import _zones
from experiments.circular_v2.r259 import engine_choose as EC

TRAP_NAMES = {
    "ash": "灰流丽", "veiler": "效果遮蒙者", "imperm": "无限泡影",
    "ghost_ogre": "幽鬼兔", "dd_crow": "D.D.乌鸦", "ghost_belle": "屋敷童",
    "droll": "小丑与锁鸟", "nibiru": "原始生命态 尼比鲁",
    "maxx_c": "增殖的G",
}
TRAP_CIDS = {
    "ash": 14558127, "veiler": 97268402, "imperm": 10045474,
    "ghost_ogre": 59438930, "dd_crow": 24508238,
    "ghost_belle": 73642296, "droll": 94145021,
    "nibiru": 27204311, "maxx_c": 23434538,
}


def _offer_hits(raw, trap_cid):
    token = "c%d" % int(trap_cid)
    out = []
    for c in raw or ():
        lab = str(c.get("label", ""))
        if token in lab and any(lab.startswith(p) for p in
                                ("chain", "activate", "effectyn", "yes")):
            out.append(c)
    return out


def probe_trap(deck, hand, route, trap_cid, activate_index=None, seed=7,
               max_prompts=400, opp_fill=89631139, trace_limit=200,
               continue_steps=None):
    EB._patch_choose()
    orig = EC.choose
    sp = EE.make_controlled_spec(
        deck, list(hand), mzone=[], szone=[], grave=[],
        opp_hand=[int(trap_cid)] + [opp_fill] * 4, opp_mzone=[],
        opp_szone=[], opp_deck=[opp_fill] * 30, opp_extra=[], seed=seed)
    sp["turn_limit"] = max(int(sp.get("turn_limit") or 2), 12)
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    d = EE.Driver(sp, root, corpus)
    self_st = {"steps": [dict(s) for s in EH._route_steps(route)], "idx": 0,
               "started": False, "pending": []}
    opp_st = {"steps": [], "idx": 0, "started": False, "pending": []}
    dummy = {"steps": [], "idx": 0, "started": False, "pending": []}
    offers, trace = [], []
    pending_offers = []
    injected = False
    trap_chain_seen = False
    post_continuing = False
    pre, post = None, None
    post_meta = None
    post_prompt = None
    mismatch = None
    plan_ok = None
    plan_completed = False
    t0 = time.time()
    try:
        for _ in range(max_prompts):
            ev = d.ev
            if ev.get("kind") != "prompt":
                if not injected:
                    mismatch = {"reason": "duel_ended",
                                "ev": ev.get("kind")}
                break
            p = ev["prompt"]
            name, pl = p["name"], p.get("player")
            raw, err = d.raw()
            if err or not raw:
                mismatch = {"reason": "prompt_error", "prompt": name,
                            "error": err}
                break
            is_self = (pl == d.self_player)
            if not injected and pending_offers and not d.session.chain_active:
                za = _zones(d)
                for oi in pending_offers:
                    offers[oi]["no_trap_after"] = za
                pending_offers = []
            if not is_self:
                hits = _offer_hits(raw, trap_cid)
                if hits:
                    step = (self_st["steps"][self_st["idx"]]
                            if self_st["idx"] < len(self_st["steps"]) else None)
                    offers.append({
                        "offer_index": len(offers), "prompt": name,
                        "label": hits[0]["label"],
                        "self_idx": self_st["idx"],
                        "self_started": bool(self_st["started"]),
                        "step": step})
                    pending_offers.append(len(offers) - 1)
                    if activate_index is not None and \
                            len(offers) - 1 == int(activate_index) and \
                            not injected:
                        injected = True
                        pre = _zones(d)
                        d.respond(hits[0], "inject_trap")
                        trap_chain_seen = True
                        trace.append({"prompt": name, "player": pl,
                                      "label": hits[0]["label"],
                                      "note": "inject_trap"})
                        continue
            if injected and not post_continuing:
                if trap_chain_seen and not d.session.chain_active:
                    post = _zones(d)
                    snap = d.session.snapshot2()
                    dis = []
                    for e in snap.get("zones", {}).get("0", {}).get("mzone", []):
                        if isinstance(e, dict) and e.get("disabled"):
                            dis.append(int(e.get("code") or 0))
                    post_meta = {
                        "turn": snap.get("turn_count"),
                        "phase": snap.get("phase"),
                        "normal_summon_activity":
                            snap.get("normal_summon_activity"),
                        "disabled_mzone": dis,
                        "deck_remaining_codes": [
                            int(x.get("code")) for x in
                            (snap.get("deck_order") or [[], []])[0]],
                    }
                    post_prompt = {
                        "prompt": name, "player": pl,
                        "labels": [str(c.get("label", "")) for c in raw[:6]]}
                    if continue_steps is None:
                        break
                    post_continuing = True
                    self_st = {"steps": [dict(s) for s in continue_steps],
                               "idx": 0, "started": False, "pending": []}
                else:
                    ch, note = EC.choose(name, raw,
                                         self_st if is_self else opp_st,
                                         is_self, self_st, opp_st)
                    if ch is None:
                        ch = raw[0]
                    d.respond(ch, note or "after_inject")
                    trace.append({"prompt": name, "player": pl,
                                  "label": ch["label"], "note": note or ""})
                    continue
            if post_continuing:
                if name == "SELECT_IDLECMD" and is_self and \
                        not self_st["started"] and \
                        self_st["idx"] >= len(self_st["steps"]):
                    plan_ok = True
                    plan_completed = True
                    break
                if name == "SELECT_IDLECMD" and is_self and \
                        self_st["started"] and self_st.get("pending"):
                    plan_ok = False
                    mismatch = {"reason": "continued_plan_pending_unresolved",
                                "prompt": name, "player": pl}
                    break
                ch, note = EC.choose(name, raw, self_st if is_self else opp_st,
                                     is_self, self_st, opp_st)
                if ch is None:
                    plan_ok = False
                    mismatch = {"reason": "continued_plan_interrupted",
                                "prompt": name, "player": pl,
                                "note": note}
                    break
                d.respond(ch, note or "")
                trace.append({"prompt": name, "player": pl,
                              "label": ch["label"], "note": note or ""})
                continue
            st = self_st if is_self else opp_st
            if name == "SELECT_IDLECMD" and is_self and not self_st["started"] \
                    and self_st["idx"] >= len(self_st["steps"]):
                mismatch = {"reason": "route_finished"}
                break
            ch, note = EC.choose(name, raw, st, is_self, self_st, opp_st)
            if ch is None:
                mismatch = {"reason": "plan_step_not_offered",
                            "prompt": name, "player": pl, "note": note,
                            "available": [c["label"] for c in raw][:20]}
                break
            d.respond(ch, note or "")
            if len(trace) < trace_limit:
                trace.append({"prompt": name, "player": pl,
                              "label": ch["label"], "note": note or ""})
        ok_mm = mismatch is None or mismatch.get("reason") == "route_finished"
        out = {
            "ok": ok_mm and (injected or activate_index is None or not offers),
            "offers": offers, "activated": injected,
            "activate_index": activate_index,
            "mismatch": mismatch, "pre_zones": pre, "post_zones": post,
            "post_meta": post_meta, "post_prompt": post_prompt,
            "plan_ok": plan_ok, "plan_completed": plan_completed,
            "self_progress": {"idx": self_st["idx"],
                              "started": bool(self_st["started"]),
                              "n_steps": len(self_st["steps"])},
            "trace": trace,
            "core_errors": list(d.session.core.errors),
            "seconds": round(time.time() - t0, 3)}
        return out
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc),
                "offers": offers, "activated": injected,
                "mismatch": mismatch, "pre_zones": pre, "post_zones": post,
                "post_meta": post_meta, "trace": trace,
                "core_errors": list(d.session.core.errors)}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass
