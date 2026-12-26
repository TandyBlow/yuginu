"""P1 native r2510 probe and formal first-layer helpers."""
import time

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25101 import events as EVM
from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r2510 import forward as FW
from experiments.circular_v2.r2510 import forward_move_common as FMC
from experiments.circular_v2.r2510 import forward_move_ops as FMO
from experiments.circular_v2.r2510 import search as S
from experiments.circular_v2.r2510 import state as ST
from experiments.circular_v2.r2510 import semantics as SM

def db_identity():
    rows = {}
    for cid in (97651498, 97651499):
        try:
            row = P.cdb_row(cid)
        except Exception as exc:
            row = {"error": repr(exc)}
        raw = C.raw_lua(cid) or ""
        v2 = []
        for a in C.pool_actions(cid) if hasattr(C, "pool_actions") else ():
            v2.append(a)
        rows[str(cid)] = {"cdb": row, "raw_lua_sha": P.sha_obj(raw),
                          "raw_lua_len": len(raw), "raw_head": raw[:160]}
    same_raw = rows["97651498"]["raw_lua_sha"] == rows["97651499"]["raw_lua_sha"]
    return {"rows": rows, "raw_lua_equal": same_raw,
            "name_498": C.name(97651498), "name_499": C.name(97651499)}

def _lurrie_probe(pool):
    FP.patch_formal()
    opts = FP.formal_opts()
    st0 = S.make_state(98567237)
    orig = FMO.candidate_targets
    try:
        FMO.candidate_targets = lambda *a, **k: {
            "all": [97651498], "chosen": [97651498], "n_total": 1,
            "truncated": 0}
        out = {}
        for mv in FW.expand(st0, pool, dict(S.DEFAULT_OPTS)):
            for x in FW.apply_move(st0, pool, mv, dict(S.DEFAULT_OPTS)):
                s = x["steps"][-1]
                if 97651498 not in (s.get("search") or ()):
                    continue
                nxt = FW.expand(x, pool, dict(S.DEFAULT_OPTS))
                out["after_discard_moves"] = [
                    [m[0], m[1], m[2].get("eid") if len(m) > 2 and
                     isinstance(m[2], dict) else None] for m in nxt]
                out["grave"] = dict(x["grave"])
                trig = [m for m in nxt if m[0] == "action" and
                        m[1] == 97651498 and m[2].get("eid") == "e1"]
                if trig:
                    after = FW.apply_move(x, pool, trig[0],
                                          dict(S.DEFAULT_OPTS))
                    out["after_trigger_field"] = bool(
                        after and 97651498 in after[0]["field"])
                    out["after_trigger_moves"] = len(
                        FW.expand(after[0], pool, dict(S.DEFAULT_OPTS)))
        return out
    finally:
        FMO.candidate_targets = orig

def formal_first_layer(pool):
    FP.patch_formal()
    opts = FP.formal_opts()
    st0 = __import__(
        "experiments.circular_v2.r25101.formal_search",
        fromlist=["make_initial"]).make_initial(98567237)
    mvs = FM.expand_formal(st0, pool, opts)
    states = []
    for mv in mvs:
        states.extend(FM.apply_move_formal(st0, pool, mv, opts))
    seen, uniq = set(), []
    for s in states:
        k = FK.state_key(s)
        if k not in seen:
            seen.add(k)
            uniq.append(s)
    lur = [s for s in uniq if any(
        97651498 in (st.get("search") or ()) for st in s["steps"])]
    pend = []
    for s in lur:
        for p in s.get("pending") or ():
            pend.append({"cid": p["cid"], "eid": p["eid"],
                         "forced": bool(p.get("forced"))})
    return {"n_moves": len(mvs), "n_states": len(uniq),
            "n_with_97651498": len(lur),
            "lurrie_pending": pend,
            "has_97651499": any(any(97651499 in (st.get("search") or ())
                                    for st in s["steps"]) for s in uniq)}

def _r2510_one_step(pool):
    st0 = S.make_state(98567237)
    opts = dict(S.DEFAULT_OPTS)
    mvs = FW.expand(st0, pool, opts)
    states = []
    for mv in mvs:
        states.extend(FW.apply_move(st0, pool, mv, opts))
    return {"n_moves": len(mvs), "n_states": len(states),
            "searches": [s["steps"][-1].get("search") for s in states],
            "has_lurrie": any(any(
                c in (97651498, 97651499)
                for c in (s["steps"][-1].get("search") or ())) for s in states)}

def native_numbers(pool):
    flt = {"type_groups": [{"mask": 1, "names": [], "all": False}],
           "race_groups": [{"names": ["RACE_FIEND"], "bits": 8}],
           "attr_groups": [{"names": ["ATTRIBUTE_LIGHT"], "bits": 16}],
           "abilities": ["IsAbleToHand"]}
    allc = sorted(pool.query(flt, zone="DECK"))
    scores = {c: FMC.useful_score(pool, c) for c in allc}
    rows = sorted(allc, key=lambda c: (-scores[c], c))
    rank = rows.index(97651498) + 1
    st0 = S.make_state(98567237)
    opts = dict(S.DEFAULT_OPTS)
    ct = FMC.candidate_targets(pool, flt, st0, opts,
                               cap=opts["search_cap"])
    sig = SM.action_signature(97651498)
    sig_dups = [c for c in allc if SM.action_signature(c) == sig]
    return {
        "legal_targets": len(allc),
        "useful_score": {"score": scores[97651498], "rank": rank,
                          "total": len(rows)},
        "search_cap": {"cap": opts["search_cap"],
                        "chosen": len(ct["chosen"]),
                        "truncated": ct["truncated"],
                        "lurrie_chosen": 97651498 in ct["chosen"]},
        "sig_dedup": {"signature": sig, "same_signature": sig_dups},
    }
