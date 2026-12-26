"""Counterfactual re-evaluation of the frozen R25.6 handtrap distortion."""
import copy
from collections import Counter

from experiments.circular_v2.r256 import eval_sem as ESEM
from experiments.circular_v2.r257 import audit_helpers as AH

from experiments.circular_v2.r258 import deck_eval as DE, env_table as ET
from experiments.circular_v2.r258 import paths as P

KEYS = ("target", "startup", "handtrap", "robust", "routes", "caps",
        "extra_used")


def _variants(base_main):
    def rep(changes):
        c = Counter(base_main)
        for cid, d in changes:
            c[int(cid)] = c.get(int(cid), 0) + int(d)
            if c[int(cid)] <= 0:
                c.pop(int(cid), None)
        return c
    out = {"base": Counter(base_main)}
    for name, ch in {
        "replace_all": [(87988305, -3), (88240999, -1), (14558127, 3),
                        (23434538, 1)],
        "grudge3_to_ash3": [(87988305, -3), (14558127, 3)],
        "armor1_to_g1": [(88240999, -1), (23434538, 1)],
        "grudge1_to_ash1": [(87988305, -1), (14558127, 1)],
        "grudge1_to_g1": [(87988305, -1), (23434538, 1)],
        "conditional_identity": [(87988305, -3), (88240999, -1),
                                 (67750322, 3), (73642296, 1)],
        "zero_benefit_identity": [(87988305, -3), (88240999, -1),
                                  (62015408, 3), (94145021, 1)],
    }.items():
        out[name] = rep(ch)
    return out


def _old_eval(main_c, extra_c, sem0, tactics, groups):
    need = {int(c) for c in main_c}
    sem = dict(sem0)
    for c in sorted(need):
        if c not in sem:
            sem[c] = ESEM.card_sem(c)
    r, v = AH.eval_counts(main_c, extra_c, tactics, sem, groups)
    return {k: round(float(v.get(k, 0.0)), 6) for k in KEYS}


def run():
    pool, sem0, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    yd = P.read_ydk(P.R256_OUT / "decks" / "exp_A_target_laplace.ydk")
    base_main = Counter(yd["main"])
    extra_c = Counter(yd["extra"])
    table = ET.build_table(("yaosheng", "zhanji"))
    out = {}
    for name, main_c in _variants(base_main).items():
        old = _old_eval(main_c, extra_c, sem0, tactics, groups)
        ev = DE.eval_deck(main_c, extra_c, envs=("yaosheng", "zhanji"),
                          table=table, include_r256=False)
        out[name] = {
            "main_counts": {str(k): v for k, v in sorted(main_c.items())},
            "old_r256_vec": old,
            "new": {env: {
                "P_have_any": ev["envs"][env]["P_have_any_handtrap"],
                "P_legal_any": ev["envs"][env]["P_legal_any_measured"],
                "P_resolve_any": ev["envs"][env]["P_resolve_any_measured"],
                "P_impact_any": ev["envs"][env]["P_impact_any_measured"],
                "legal_cards": ev["envs"][env]["legal_cards"],
                "impact_cards": ev["envs"][env]["impact_cards"],
            } for env in ("yaosheng", "zhanji")},
        }
    # disable-effect control: same identity, env impact rates forced to zero
    t2 = copy.deepcopy(table)
    for env in ("yaosheng", "zhanji"):
        cards = t2["envs"][env]["cards"]
        for cid in (14558127, 23434538):
            if str(cid) in cards:
                cards[str(cid)] = dict(cards[str(cid)], impact_rate=0.0)
    c_rep = _variants(base_main)["replace_all"]
    ev2 = DE.eval_deck(c_rep, extra_c, envs=("yaosheng", "zhanji"),
                       table=t2, include_r256=False)
    out["disable_effect_control"] = {
        "main_counts": {str(k): v for k, v in sorted(c_rep.items())},
        "old_r256_vec": out["replace_all"]["old_r256_vec"],
        "new": {env: {
            "P_have_any": ev2["envs"][env]["P_have_any_handtrap"],
            "P_legal_any": ev2["envs"][env]["P_legal_any_measured"],
            "P_resolve_any": ev2["envs"][env]["P_resolve_any_measured"],
            "P_impact_any": ev2["envs"][env]["P_impact_any_measured"],
        } for env in ("yaosheng", "zhanji")},
        "note": "impact_rate zeroed in table; old R25.6 vector unchanged",
    }
    return {"schema": "r258_r256_study_v1", "variants": out}


if __name__ == "__main__":
    doc = run()
    P.write_json(P.OUT / "r256_study.json", doc)
    print("variants", list(doc["variants"]))
