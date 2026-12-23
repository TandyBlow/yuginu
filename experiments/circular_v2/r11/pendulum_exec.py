"""Executor patches for pendulum placement, pendulum summon, and pzone effects."""
from ..r8 import executor as ex8
from ..r8 import executor_base as eb8
from ..r8 import executor_select as es8
from ..r8 import guide as g8
from ..r8 import guide_match as gm8
from . import pendulum_exec_match as M
from .pendulum_ops import NEW_OPS

_ORIG = {}


def _safe_card(self, raw):
    protect = set()
    idx = int((self.pending or {}).get("step_index", 0) or 0)
    for s2 in self.plan[idx + 1:]:
        for k in ("actor", "target", "cost", "tuner"):
            if s2.get(k) is not None:
                protect.add(int(s2[k]))
        for k in ("materials", "tribute_codes", "non_tuner"):
            for x in s2.get(k) or ():
                protect.add(int(x))
    for k in ("field", "faceup_szone", "set_szone", "hand"):
        for x in (self.goal or {}).get(k) or ():
            protect.add(int(x))
    cands = []
    for c in raw:
        codes = set(g8.label_codes(c.get("label", ""))) | {
            int(x["code"]) for x in c.get("cards", ()) if "code" in x}
        if not (codes & protect):
            cands.append(c)
    if cands:
        pref = [c for c in cands if ":2:" in c.get("label", "")]
        return (pref or cands)[0]
    return raw[0] if raw else None

def choose_r11(self, p, legal, raw):
    name = p.get("name")
    st = (self.pending or {}).get("step") or {}
    op = st.get("op")
    if name == "SELECT_UNSELECT_CARD" and op == "pendulum_summon":
        if "remaining" not in self.pending:
            self.pending["remaining"] = [
                int(x) for x in st.get("targets") or ()]
        rem = self.pending["remaining"]
        pool = list(raw) + [c for c in legal if c not in raw]
        if rem:
            for code in list(rem):
                cand = next((c for c in pool
                             if c.get("label", "").startswith("unselect_pick:")
                             and int(code) in set(g8.label_codes(
                                 c.get("label", "")))), None)
                if cand is not None:
                    rem.remove(code)
                    return cand, f"ps_pick:{code}", None, st
        fin = next((c for c in pool if c.get("label") == "finish"), None) or \
            next((c for c in pool if c.get("label") == "cancel"), None)
        if fin is not None:
            return fin, "ps_finish", None, st
        return (legal or raw)[0], "ps_fallback", None, st
    if name == "SELECT_PLACE" and op == "pendulum_summon":
        cells = []
        for c in legal:
            pl = g8.parse_label(c["label"]).get("place")
            if pl and pl[1] == 4:
                cells.append((pl[2], c))
        if cells:
            seq, c = min(cells, key=lambda x: x[0])
            return c, f"ps_place:{seq}", None, st
    if name == "SELECT_PLACE" and op == "place_pzone":
        slot = int(st.get("slot") or 0)
        for c in legal:
            pl = g8.parse_label(c["label"]).get("place")
            if pl and pl[1] == 8 and pl[2] == slot:
                return c, f"pzone_place:{slot}", None, st
    if name == "SELECT_OPTION":
        fact = (self.facts or {}).get(int(st.get("actor", 0) or 0)) or {}
        eff = next((e for e in fact.get("effects", ())
                    if e.get("id") == st.get("effect_id")), None)
        oc = (eff or {}).get("option_choice")
        if oc:
            key = "destroy" if op == "pzone_destroy" else "special_summon"
            idx = int(oc.get(key, 0))
            opts = [c for c in legal
                    if c.get("label", "").startswith("option:")]
            if 0 <= idx < len(opts):
                return opts[idx], f"option:{key}:{idx}", None, st
    if name in ("SELECT_CARD", "SELECT_SUM") and op == "pzone_destroy_draw":
        c = _safe_card(self, raw or legal)
        if c is not None:
            return c, "discard_safe", None, st
    return _ORIG["choose"](self, p, legal, raw)

def install():
    if not _ORIG:
        _ORIG["choose"] = ex8.PlanExecutor._choose
    if not M.BASE:
        M.BASE["wanted_seq"] = es8.wanted_sequence
        M.BASE["wanted"] = gm8.wanted
        M.BASE["primary_match"] = gm8.primary_match
        M.BASE["choose_place"] = es8.choose_place
        M.BASE["match_chain"] = es8.match_chain
    gm8.primary_match = M.primary_match_r11
    es8.primary_match = M.primary_match_r11
    gm8.wanted = M.wanted_r11
    es8.wanted_sequence = M.wanted_sequence_r11
    es8.choose_place = M.choose_place_r11
    eb8.choose_place = M.choose_place_r11
    es8.match_chain = M.match_chain_r11
    eb8.match_chain = M.match_chain_r11
    ex8.PlanExecutor._choose = choose_r11
    from ..r8 import guide as guide_module
    guide_module.primary_match = M.primary_match_r11
