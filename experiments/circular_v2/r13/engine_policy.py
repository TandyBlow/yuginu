"""Prompt policy replaying a planner schedule against engine prompts."""
from .engine_labels import codes_in, finder
from .engine_policy_moves import place, select


class PlanPolicy:

    def __init__(self, driver, plan, opp_mode="pass", opp_choice_index=0):
        self.opp_mode = opp_mode
        self.opp_choice_index = int(opp_choice_index)
        self.d = driver
        self.plan = plan
        self.steps = list(plan.get("schedule") or ())
        self.target = int(plan.get("target_card"))
        self.used = set()
        self.pending = None
        self.target_chosen = False
        self.target_i = None
        self.failures = []
        self.notes = []
        self.offered = []

    def our_turn(self):
        n = sum(1 for e in self.d.session.events
                if e.get("kind") == "new_turn")
        return max(1, (n + 1) // 2)

    def _mark(self, j, st):
        self.used.add(j)
        self.pending = j
        s = self.steps[j]
        if (s.get("card") == self.target and
                (s.get("prov") or {}).get("rule") == "v2:activate"):
            self.target_chosen = True
            self.target_i = st.get("i")
        return True

    def choose(self, p, raw, st, snap):
        name = p.get("name")
        player = p.get("player")
        labs = [str(c.get("label")) for c in raw]
        t = "c%d" % self.target
        for l in labs:
            if l.startswith("activate:%s:" % t) or \
                    (l.startswith("chain:") and t in l):
                self.offered.append({"i": st.get("i"), "prompt": name,
                                     "player": player, "label": l})
        if name == "SELECT_CHAIN":
            return self._chain(raw, st, player, labs)
        if any(l.startswith("place:") for l in labs):
            s = self.steps[self.pending] if self.pending is not None else None
            return place(raw, player, s, self.opp_mode,
                         self.opp_choice_index)
        if any(l.startswith("select:") for l in labs):
            s = self.steps[self.pending] if self.pending is not None else None
            return select(raw, st, player, s, self.failures,
                          self.opp_mode, self.opp_choice_index)
        if any(l.startswith("position:") for l in labs):
            return finder(raw, exact="position:1") or raw[0]
        if any(l.startswith("yes:") or l.startswith("no:") for l in labs):
            return self._yesno(raw, player)
        if any(l in ("to_ep", "to_bp") for l in labs) or \
                name in ("SELECT_IDLECMD", "SELECT_BATTLECMD"):
            return self._idle(raw, st, player, labs)
        return raw[0]

    def _idle(self, raw, st, player, labs):
        if player != 0:
            if self.opp_mode == "adversarial":
                acts = [c for c in raw if str(c.get("label")).split(":")[0]
                        in ("activate", "summon", "spsummon", "mset", "sset")]
                if acts:
                    return acts[self.opp_choice_index % len(acts)]
            return finder(raw, exact="to_ep") or \
                finder(raw, exact="to_bp") or raw[0]
        turn = self.our_turn()
        for j, s in enumerate(self.steps):
            if j in self.used or s.get("chain"):
                continue
            if s.get("turn", 1) > turn:
                break
            op, cid = s.get("op"), s.get("card")
            c = None
            if op == "summon":
                c = finder(raw, prefix="summon:c%d:" % cid)
            elif op == "set_trap":
                c = finder(raw, prefix="sset:c%d:" % cid)
            elif op == "mset":
                c = finder(raw, prefix="mset:c%d:" % cid)
            elif op in ("activate_card", "activate_spell") and \
                    not s.get("chain"):
                c = finder(raw, prefix="activate:c%d:" % cid)
            elif op in ("trigger_effect", "chain_activate"):
                continue
            if c is not None:
                self._mark(j, st)
                return c
            if op in ("summon", "set_trap", "mset", "activate_card",
                      "activate_spell"):
                self.failures.append({
                    "i": st.get("i"), "kind": "planned_idle_action_unavailable",
                    "turn": turn, "step": s.get("sid"), "op": op,
                    "card": cid, "labels": labs[:30]})
        return finder(raw, exact="to_ep") or finder(raw, exact="to_bp") \
            or raw[0]

    def _chain(self, raw, st, player, labs):
        codes = set()
        for l in labs:
            codes.update(codes_in(l))
        turn = self.our_turn()
        for j, s in enumerate(self.steps):
            if j in self.used or not s.get("chain"):
                continue
            if s.get("turn", 1) > turn:
                continue
            want_self = (s.get("actor") or "self") == "self"
            if want_self != (player == 0):
                continue
            if s.get("card") in codes:
                for c in raw:
                    if s.get("card") in codes_in(c.get("label")):
                        self._mark(j, st)
                        return c
        nc = finder(raw, exact="no_chain")
        if player != 0 and self.opp_mode == "adversarial":
            acts = [c for c in raw if str(c.get("label")) != "no_chain"]
            if acts:
                return acts[self.opp_choice_index % len(acts)]
        if player != 0 and self.opp_mode == "any_choice" and raw:
            return raw[self.opp_choice_index % len(raw)]
        if nc is not None:
            return nc
        return raw[0]

    def _yesno(self, raw, player):
        yes = next((c for c in raw
                    if str(c.get("label")).startswith("yes:")), None)
        no = next((c for c in raw
                   if str(c.get("label")).startswith("no:")), None)
        if player != 0:
            if self.opp_mode == "any_choice" and raw:
                return raw[self.opp_choice_index % len(raw)]
            return no if no is not None else raw[0]
        if yes is not None:
            cs = codes_in(yes.get("label"))
            for j, s in enumerate(self.steps):
                if j in self.used or s.get("card") not in cs:
                    continue
                want_self = (s.get("actor") or "self") == "self"
                if want_self == (player == 0):
                    self.used.add(j)
                    self.pending = j
                    return yes
        if no is not None:
            return no
        return raw[0]

    def should_stop(self, st, snap2, session, i):
        if self.target_chosen and i > self.target_i:
            ch = (snap2 or {}).get("chain") or []
            if not ch:
                return True
        if self.our_turn() > 4:
            return True
        return False
