"""Plan-guided contextual action ordering for real-engine search."""
from .plan_guide_match import PlanGuideMatch
from .plan_guide_parse import _choice_codes, _parse_label
from .symbolic_planner import normalize_goals, plan_goal, required_codes


class PlanGuide(PlanGuideMatch):
    def __init__(self, plan, facts, goals, self_player=0):
        self.plan = plan or []
        self.facts = facts
        self.goals = normalize_goals(goals)
        self.self_player = int(self_player)
        self.goal_codes = set(self.goals["field"]) | set(
            self.goals["faceup_szone"]) | set(self.goals["hand"])
        self.relevant = set(self.goal_codes)
        for st in self.plan:
            for k in ("actor", "target", "tuner", "non_tuner", "cost"):
                if st.get(k):
                    self.relevant.add(int(st[k]))
            for m in st.get("materials") or ():
                self.relevant.add(int(m))

    def order(self, legal, ctx):
        prompt = ctx.get("prompt") or {}
        name = prompt.get("name")
        prefix = ctx.get("prefix") or []
        snap = ctx.get("snapshot")
        cursor = self._cursor(prefix)
        if name == "SELECT_CHAIN":
            def chain_key(c):
                lab = c["label"]
                if lab == "no_chain":
                    return (1, 0)
                for i, st in enumerate(self.plan):
                    if self._chain_match(lab, st):
                        return (0, i)
                return (2, 0)
            ordered = sorted(enumerate(legal), key=lambda p: chain_key(p[1]))
            return [c for _, c in ordered]
        if name == "SELECT_YESNO":
            return sorted(legal, key=lambda c: 0 if c["label"].startswith("no") else 1)
        if name == "SELECT_POSITION":
            return sorted(legal, key=lambda c: (
                0 if c["label"] == "position:1" else 1))
        if name in ("SELECT_IDLECMD", "SELECT_EFFECTYN"):
            matched = {i for i, st in enumerate(self.plan)
                       for c in legal if self._primary_match(c["label"], st)}
            if matched:
                def act_key(c):
                    for i, st in enumerate(self.plan):
                        if self._primary_match(c["label"], st):
                            return (0, i)
                    if c["label"] in ("to_ep", "to_bp"):
                        return (1, 0)
                    return (1, 1)
                return sorted(legal, key=act_key)
            if name == "SELECT_EFFECTYN":
                return sorted(legal, key=lambda c: (
                    0 if c["label"].startswith("no") else 1))
            return sorted(legal, key=lambda c: (
                0 if c["label"] in ("to_ep", "to_bp") else 1))
        if name in ("SELECT_CARD", "SELECT_SUM"):
            idx, ent = self._recent_action(prefix)
            step = None
            if idx is not None:
                _si, step = self._step_for_action((idx, ent), prompt, cursor)
            if step is None and cursor < len(self.plan):
                step = self.plan[cursor]
            if step is None:
                return self._fallback(legal, prompt, snap)
            if prompt.get("name") == "SELECT_SUM":
                want = set(int(x) for x in (step.get("materials") or ()))
            elif step.get("op") == "special_summon" and step.get("cost"):
                n_sel = sum(1 for e in prefix[idx + 1:]
                            if e.get("pt") == "SELECT_CARD") if idx is not None else 0
                want = {int(step["cost"])} if n_sel == 0 else {int(step["target"])}
            elif step.get("op") == "synchro":
                want = set(int(x) for x in (step.get("materials") or ()))
            else:
                want = {int(step["target"])} if step.get("target") else set()
            def sel_key(c):
                codes = set(_choice_codes(c))
                hit = len(codes & want)
                exact = 1 if want and codes == want else 0
                return (0 if hit else 1, -exact, -hit,
                        0 if c.get("label", "").startswith("select") else 1)
            return sorted(legal, key=sel_key)
        if name == "SELECT_PLACE":
            j, step, _ = self._step_for_place(prefix, cursor)
            field, szone = self._snapshot_state(snap)
            zone = step.get("zone") if step else None
            if step and step.get("op") == "place_zone":
                zone = step.get("szone_seq")
                want_loc = 8
            else:
                want_loc = 4
            def place_key(c):
                info = _parse_label(c["label"])
                pl = info["place"]
                if pl is None:
                    return (2, 0)
                hit = (zone is not None and pl[2] == zone and pl[1] == want_loc)
                return (0 if hit else 1, 0 if pl[2] == 2 else 1)
            return sorted(legal, key=place_key)
        return self._fallback(legal, prompt, snap)

    def _fallback(self, legal, prompt, snap):
        def key(c):
            codes = set(_choice_codes(c))
            rel = len(codes & self.relevant)
            lab = c.get("label", "")
            if lab in ("no_chain", "finish", "cancel"):
                return (1, 0, lab)
            return (0, -rel, lab)
        return sorted(legal, key=key)


def build_plan_guide(spec, goals, index, facts=None, max_expansions=30000,
                     time_limit=20.0):
    goals_n = normalize_goals(goals)
    if facts is None:
        facts = index.load_all(required_codes(spec, goals_n))
    res = plan_goal(spec, goals_n, index=index,
                    max_expansions=max_expansions, time_limit=time_limit)
    plan = res.get("plan") or []
    guide = PlanGuide(plan, facts, goals_n,
                      self_player=int(spec.get("self_player", 0)))
    return guide, res
