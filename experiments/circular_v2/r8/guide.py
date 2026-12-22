"""Plan-guided action ordering for search (stateless) using strict matching."""
from .guide_match import (EFFECT_OPS, TRIGGER_KINDS, chain_match,
                          choice_codes, desc_of, effect_for, is_effect_step,
                          kind_of, label_codes, parse_label, primary_match,
                          wanted)


class PlanGuide:
    """Stateless ordering hook for search; strict matching lives in executor."""

    def __init__(self, plan, facts, goals=None, self_player=0):
        self.plan = list(plan or [])
        self.facts = facts or {}
        self.goals = goals or {}
        self.self_player = int(self_player)
        relevant = set()
        for st in self.plan:
            for k in ("actor", "target", "tuner", "non_tuner", "cost"):
                if st.get(k):
                    relevant.add(int(st[k]))
            for m in st.get("materials") or ():
                relevant.add(int(m))
            for m in st.get("tribute_codes") or ():
                relevant.add(int(m))
        self.relevant = relevant

    def _matches_entry(self, ent, step):
        return primary_match(ent.get("label", ""), step, self.facts)

    def _cursor(self, prefix):
        idx = 0
        for ent in prefix:
            if idx < len(self.plan) and self._matches_entry(ent, self.plan[idx]):
                idx += 1
        return idx

    def _step_for_entry(self, ent, cursor):
        lab = ent.get("label", "")
        for i in range(max(0, cursor - 3), min(len(self.plan), cursor + 2)):
            if self._matches_entry(lab, self.plan[i]):
                return i, self.plan[i]
        info = parse_label(lab)
        if info["prefix"] == "yes" and info["code"]:
            for i in range(max(0, cursor - 3), min(len(self.plan), cursor + 2)):
                st = self.plan[i]
                if int(st.get("actor", 0) or 0) == info["code"] and \
                        is_effect_step(st, self.facts):
                    return i, st
        return None, None

    def _recent_step(self, prefix, cursor):
        for i in range(len(prefix) - 1, -1, -1):
            ent = prefix[i]
            pt = ent.get("pt")
            if pt in ("SELECT_IDLECMD", "SELECT_EFFECTYN", "SELECT_CHAIN"):
                j, st = self._step_for_entry(ent, cursor)
                if st is not None:
                    return j, st
        if cursor < len(self.plan):
            return cursor, self.plan[cursor]
        return None, None

    def order(self, legal, ctx):
        prompt = ctx.get("prompt") or {}
        name = prompt.get("name")
        prefix = ctx.get("prefix") or []
        cursor = self._cursor(prefix)
        if name == "SELECT_CHAIN":
            def key(c):
                lab = c["label"]
                if lab == "no_chain":
                    return (2, 0)
                for i in range(cursor, len(self.plan)):
                    if chain_match(lab, self.plan[i], self.facts):
                        return (0, i)
                return (3, 0)
            return sorted(legal, key=key)
        if name == "SELECT_EFFECTYN":
            def key(c):
                lab = c["label"]
                if lab.startswith("yes:c"):
                    code = parse_label(lab)["code"]
                    for i in range(cursor, min(len(self.plan), cursor + 6)):
                        st = self.plan[i]
                        if int(st.get("actor", 0) or 0) == code and \
                                (is_effect_step(st, self.facts) or
                                 st.get("op") == "recover"):
                            return (0, i)
                    return (2, 0)
                return (1, 0)
            return sorted(legal, key=key)
        if name == "SELECT_YESNO":
            return sorted(legal, key=lambda c: (
                0 if c["label"].startswith("no") else 1))
        if name == "SELECT_POSITION":
            _j, st = self._recent_step(prefix, cursor)
            want_pos = int((st or {}).get("position", 1) or 1)
            if want_pos == 4:
                return sorted(legal, key=lambda c: (
                    0 if c["label"] == "position:4" else 1))
            return sorted(legal, key=lambda c: (
                0 if c["label"] == "position:1" else 1))
        if name in ("SELECT_IDLECMD", "SELECT_EFFECTYN"):
            def key(c):
                lab = c["label"]
                for i in range(cursor, len(self.plan)):
                    if primary_match(lab, self.plan[i], self.facts):
                        return (0, i)
                if lab in ("to_ep", "to_bp"):
                    return (1, 0)
                return (1, 1)
            return sorted(legal, key=key)
        if name in ("SELECT_CARD", "SELECT_SUM"):
            _j, st = self._recent_step(prefix, cursor)
            want_cards = wanted(st) if st else []
            counts = {}
            for x in want_cards:
                counts[x] = counts.get(x, 0) + 1

            def key(c):
                codes = set(choice_codes(c))
                hit = sum(1 for x in codes if counts.get(x, 0) > 0)
                exact = 1 if codes and all(counts.get(x, 0) > 0
                                           for x in codes) else 0
                return (0 if hit else 1, -exact, -hit, c.get("label", ""))
            return sorted(legal, key=key)
        if name == "SELECT_PLACE":
            _j, st = self._recent_step(prefix, cursor)
            zone = None
            want_loc = 4
            if st:
                if st.get("op") in ("place_zone", "activate_szone",
                                    "set_szone"):
                    want_loc = 8
                    zone = st.get("szone_seq", st.get("zone"))
                else:
                    zone = st.get("zone")

            def key(c):
                info = parse_label(c["label"])
                pl = info["place"]
                if pl is None:
                    return (2, 0)
                loc_hit = pl[1] == want_loc
                seq_hit = zone is not None and pl[2] == zone
                return (0 if loc_hit and seq_hit else 1 if loc_hit else 2,
                        0 if pl[2] == 2 else 1)
            return sorted(legal, key=key)
        return self._fallback(legal)

    def _fallback(self, legal):
        def key(c):
            codes = set(choice_codes(c))
            lab = c.get("label", "")
            if lab in ("no_chain", "finish", "cancel"):
                return (2, 0, lab)
            return (0, -len(codes & self.relevant), lab)
        return sorted(legal, key=key)
