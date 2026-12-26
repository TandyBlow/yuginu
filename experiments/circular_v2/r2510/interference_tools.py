"""One-interruption engine probes with real handtraps (R25.10 P11-J)."""
import sqlite3

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r259 import engine_checks as ECK
from experiments.circular_v2.r259 import engine_choose as EC
from experiments.circular_v2.r259 import engine_play as EP

from . import engine_verify as EV, paths as P, state as ST

TRAP_NAMES = {
    "ash": "灰流丽", "veiler": "效果遮蒙者", "imperm": "无限泡影",
    "ghost_ogre": "幽鬼兔", "dd_crow": "D.D.乌鸦", "ghost_belle": "屋敷童",
    "droll": "小丑与锁鸟", "nibiru": "原始生命态 尼比鲁",
    "maxx_c": "增殖的G", "fuwalos": "欢聚友伴·茸茸长尾山雀",
}


def trap_ids():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        out = {}
        for key, nm in TRAP_NAMES.items():
            row = con.execute("select id from texts where name=? limit 1",
                              (nm,)).fetchone()
            if row:
                out[key] = int(row[0])
    finally:
        con.close()
    return out


def _replay(deck, hand, steps, checks, trap_cid=None, max_prompts=360,
            opp_hand=(), opp_deck=None):
    EV._patch_choose()
    orig = EC.choose
    state = {"injected": False, "label": None, "prompt": None}
    target = "c%d" % int(trap_cid) if trap_cid else None

    def choose(name, raw, st, is_self, self_st, opp_st):
        if name == "SELECT_IDLECMD" and st.get("started"):
            st["idx"] += 1
            st["started"] = False
            st["pending"] = []
        if target and not is_self and not state["injected"] and \
                name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
            for c in raw:
                lab = c.get("label") or ""
                if target in lab and (lab.startswith("chain:") or
                                      "effectyn" in lab or lab.startswith("yes")):
                    state["injected"] = True
                    state["label"] = lab
                    state["prompt"] = name
                    return c, "inject_trap"
        return orig(name, raw, st, is_self, self_st, opp_st)
    EC.choose = choose
    try:
        res = EP.replay(deck, hand, steps, opp_hand=list(opp_hand),
                        opp_deck=opp_deck, seed=7, max_prompts=max_prompts,
                        label="r2510_interference")
    finally:
        EC.choose = orig
    ck = ECK.check_outcome2(res, checks) if checks else {}
    ex = ECK.executed(res) if checks else bool(res and res.get("ok"))
    ok = bool(ex and ck and all(ck.values())) if checks else bool(
        res and res.get("ok"))
    return {"ok": ok, "executed": bool(ex), "checks": ck,
            "mismatch": res.get("mismatch") if res else {"reason": "no_res"},
            "events": res.get("events") if res else None,
            "trace": res.get("trace") if res else None,
            "zones": res.get("zones") if res else None,
            "unclosed_steps": res.get("unclosed_steps") if res else None,
            "injection": state}


def _opp(trap, pool, deck_main):
    fills = EV._neutral_fillers(pool, exclude_cids=[trap])
    hand = [trap] + [c for c in fills[:4]]
    return hand, (fills[:40] if len(fills) >= 40 else (fills * 8)[:40])


def _zones_state(z0):
    st = ST.new_state()
    for cid in z0.get("hand") or ():
        st["hand"][int(cid)] += 1
    for cid in z0.get("mzone") or ():
        st["field"][int(cid)] += 1
    for cid in z0.get("grave") or ():
        st["grave"][int(cid)] += 1
    for cid in z0.get("removed") or ():
        st["banished"][int(cid)] += 1
    return st


def _fusion_zones(pool, card, target):
    for a in pool.actions(int(card)):
        fus = a.get("fusion") or {}
        tf = fus.get("target_filter") or {}
        if fus and (pool.matches(int(target), tf)):
            return fus.get("material_zones") or ["HAND", "FIELD"]
    return ["HAND", "FIELD"]


def _cost_filter(pool, card, idx):
    for a in pool.actions(int(card)):
        cs = a.get("costs") or []
        if idx < len(cs):
            return cs[idx].get("filter") or {}, cs[idx].get("zones") or []
    return {}, []


def _zlist(z0, zones):
    m = {"HAND": z0.get("hand"), "FIELD": z0.get("mzone"),
         "MZONE": z0.get("mzone"), "GRAVE": z0.get("grave"),
         "REMOVED": z0.get("removed")}
    return [int(c) for z in zones for c in (m.get(str(z).upper()) or ())]
