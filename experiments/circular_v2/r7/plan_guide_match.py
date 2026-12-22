"""Matching methods for plan-guided contextual action ordering."""
from .plan_guide_parse import _parse_label


class PlanGuideMatch:
    def _effect(self, step):
        fact = self.facts.get(int(step.get("actor", 0))) or {}
        for e in fact.get("effects", ()):
            if e.get("id") == step.get("effect_id"):
                return e
        return None

    def _effect_kind(self, step):
        e = self._effect(step)
        return (e or {}).get("kind", "")

    def _desc(self, step):
        e = self._effect(step)
        if e is not None:
            return e.get("desc_idx")
        return step.get("desc_idx")

    def _primary_match(self, label, step):
        info = _parse_label(label)
        op = step.get("op")
        if op in ("self_special", "synchro"):
            return info["prefix"] == "spsummon" and \
                info["code"] == int(step.get("target", 0))
        if op == "normal_summon":
            return info["prefix"] == "summon" and \
                info["code"] == int(step.get("target", 0))
        if op == "search":
            if info["prefix"] == "yes":
                return info["code"] == int(step["actor"])
            return (info["prefix"] == "activate" and
                    info["code"] == int(step["actor"]) and
                    info["desc_idx"] == self._desc(step))
        if op == "place_zone":
            return (info["prefix"] == "activate" and
                    info["code"] == int(step["actor"]) and
                    info["desc_idx"] == self._desc(step))
        if op == "level_change":
            return (info["prefix"] == "activate" and
                    info["code"] == int(step["actor"]) and
                    info["desc_idx"] == self._desc(step))
        if op in ("special_summon", "self_summon"):
            kind = self._effect_kind(step)
            if kind.startswith("trigger"):
                return info["prefix"] == "yes" and \
                    info["code"] == int(step["actor"])
            return (info["prefix"] == "activate" and
                    info["code"] == int(step["actor"]) and
                    info["desc_idx"] == self._desc(step))
        if op == "recover":
            return info["prefix"] == "yes" and \
                info["code"] == int(step["actor"])
        return False

    def _chain_match(self, label, step):
        if not label.startswith("chain:"):
            return False
        info = _parse_label(label)
        if info["code"] != int(step.get("actor", -1)):
            return False
        if step.get("op") in ("search", "recover", "place_zone",
                              "special_summon", "level_change"):
            return info["desc_idx"] == self._desc(step)
        return True

    def _matches_entry(self, label, step):
        if label.startswith("chain:"):
            return self._chain_match(label, step)
        return self._primary_match(label, step)

    def _cursor(self, prefix):
        idx = 0
        for ent in prefix:
            lab = ent.get("label", "")
            if idx < len(self.plan) and self._matches_entry(lab, self.plan[idx]):
                idx += 1
        return idx

    def _recent_action(self, prefix):
        for i in range(len(prefix) - 1, -1, -1):
            ent = prefix[i]
            pt = ent.get("pt")
            lab = ent.get("label", "")
            if pt in ("SELECT_IDLECMD", "SELECT_EFFECTYN"):
                return i, ent
            if pt == "SELECT_CHAIN" and lab.startswith("chain:"):
                return i, ent
        return None, None

    def _step_for_action(self, entries, prompt, cursor):
        idx, ent = entries
        if ent is None:
            return None, None
        info = _parse_label(ent.get("label", ""))
        cands = []
        for i, st in enumerate(self.plan):
            if not self._matches_entry(ent.get("label", ""), st):
                continue
            if i < max(0, cursor - 2):
                continue
            cands.append((i, st))
        if not cands:
            for i, st in enumerate(self.plan):
                if info["code"] == st.get("actor") and i >= max(0, cursor - 2):
                    cands.append((i, st))
        if not cands:
            return None, None
        if prompt.get("name") in ("SELECT_CARD", "SELECT_SUM"):
            with_sel = [x for x in cands if x[1].get("op") in
                        ("search", "place_zone", "special_summon",
                         "level_change", "self_summon") or
                        x[1].get("op") in ("synchro", "normal_summon")]
            if with_sel:
                return with_sel[0]
        return cands[0]

    def _step_for_place(self, prefix, cursor):
        for i in range(len(prefix) - 1, -1, -1):
            ent = prefix[i]
            lab = ent.get("label", "")
            pt = ent.get("pt")
            if pt in ("SELECT_IDLECMD", "SELECT_EFFECTYN", "SELECT_CARD",
                      "SELECT_PLACE", "SELECT_POSITION", "SELECT_CHAIN"):
                if pt == "SELECT_CARD" and i == len(prefix) - 1:
                    continue
                for j, st in enumerate(self.plan):
                    if j < max(0, cursor - 2):
                        continue
                    if self._primary_match(lab, st):
                        return j, st, i
                if pt in ("SELECT_IDLECMD", "SELECT_EFFECTYN"):
                    info = _parse_label(lab)
                    for j, st in enumerate(self.plan):
                        if j < max(0, cursor - 2):
                            continue
                        if info["code"] == st.get("actor") and \
                                st.get("op") in ("special_summon", "place_zone",
                                                 "synchro", "normal_summon"):
                            return j, st, i
        return None, None, None

    def _snapshot_state(self, snap):
        z = (snap or {}).get("zones", {}).get(str(self.self_player), {})
        field = {x["sequence"]: x["code"] for x in z.get("mzone", ())}
        szone = {x["sequence"]: x["code"] for x in z.get("szone", ())}
        return field, szone
