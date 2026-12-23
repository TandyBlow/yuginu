"""Control-transfer and opponent-monster placement mixin."""


class ControlMixin:

    # ---- opponent monsters ----------------------------------------------
    def ensure_opponent_monster(self, b):
        for nb in self.given(b, "opp", "MZONE", None, faceup=True,
                             generic=True, reason="opponent generic monster"):
            yield nb
        for e in self.ctx.provs("op", "special_summon"):
            atom = e["atom"]
            if atom.get("controller") != "opponent":
                continue
            cid = e["card_id"]
            if self.forbidden_card(cid):
                continue
            prof = self.profile_of(cid, e["effect_id"])
            if prof is None or prof["card_type"] != "monster":
                continue
            if prof["other_reqs"] or prof["exists"] or prof["costs"]:
                continue
            if prof["is_extra"] or not prof["active"]:
                continue
            if prof["events"] or prof["events_any"]:
                continue
            if self._rejected_by_cegar(prof, "SPECIAL_SUMMON_TO_OPPONENT",
                                       "self"):
                continue
            for nb in self.ensure_in_hand(b, cid, "summon_to_opponent"):
                nb2 = nb.clone()
                nb2.add_step({
                    "op": "trigger_effect", "card": cid, "card_var": None,
                    "effect_id": e["effect_id"], "actor": "self",
                    "target": None, "turn": nb2.turn,
                    "outcomes": ["special_summon_to_opponent"],
                    "prov": {"rule": atom.get("rule", "v2:duel_call"),
                             "card": cid, "effect": e["effect_id"]}})
                self.budget.candidates += 1
                yield nb2

    # ---- control transfer -------------------------------------------------
    def transfer_to_opponent(self, b, var):
        cid = b.resolve(var)
        meta = self.ctx.meta(cid)
        for kind in ("control_change", "control_swap"):
            for e in self.ctx.provs("op", kind):
                atom = e["atom"]
                if kind == "control_change" and \
                        atom.get("controller") != "opponent":
                    continue
                fcid = e["card_id"]
                if self.forbidden_card(fcid):
                    continue
                fprof = self.profile_of(fcid, e["effect_id"])
                if fprof is None:
                    continue
                if self._target_match(fprof, cid):
                    yield from self._apply_control_effect(b, fprof, var, kind)

    def _target_match(self, fprof, cid):
        for t in (fprof["targets"] + fprof["exists"]):
            if t.get("owner") not in ("self", "unknown", None):
                continue
            locs = set(t.get("locations") or ())
            if locs and not (locs & {"MZONE", "ONFIELD"}):
                continue
            if t.get("negated"):
                continue
            if t.get("self_card") and int(fprof["card"]) != int(cid):
                continue
            if self.meta_matches(cid, t.get("filter")):
                return True
        return False

    def _apply_control_effect(self, b, fprof, var, kind):
        fcid = fprof["card"]
        if fprof["other_reqs"] and not self.cfg.get("allow_unverified"):
            return
        if fprof["card_type"] not in ("spell", "trap"):
            return
        if fprof["kind"] != "activate":
            return
        for nb in self.ensure_monster_on_field(b, var, "self",
                                              allow_transfer=False):
            for nb3 in self.satisfy_effect_reqs(nb, fprof, target_var=var,
                                                purpose=kind):
                if fprof["card_type"] == "spell":
                    bases = list(self.ensure_in_hand(nb3, fcid,
                                                     "control_effect"))
                else:
                    bases = []
                    for sx in self.ensure_trap_set(nb3, fcid, "self"):
                        bases.extend(self.ensure_trap_ready(sx, fcid, fprof))
                for nb4 in bases:
                    nb4 = nb4.clone()
                    outcome = {"op": kind, "card": nb4.resolve(var),
                               "to": "opp"}
                    if kind == "control_swap":
                        outcome["other"] = "opp_monster"
                    idx = nb4.add_step({
                        "op": "activate_card", "card": fcid,
                        "card_var": None, "effect_id": fprof["effect"],
                        "actor": "self", "target": [var],
                        "turn": nb4.turn, "outcomes": [outcome],
                        "prov": {"rule": "v2:op:" + kind, "card": fcid,
                                 "effect": fprof["effect"]}})
                    nb4.side_of[var] = "opp"
                    nb4.trace.append({"need": "controller_opp",
                                      "card": nb4.resolve(var),
                                      "by": nb4.steps[idx]["sid"],
                                      "rule": kind})
                    if fprof["other_reqs"]:
                        for rq in fprof["other_reqs"]:
                            nb4.add_unverified(fprof, rq)
                    self.budget.candidates += 1
                    yield nb4

    # ---- misc -------------------------------------------------------------
    def ensure_in_hand_exists(self, b, filt):
        return b.hand_count() > 0

    def ensure_our_monster_any(self, b, filt):
        if self.cfg.get("allow_our_given", False):
            nb = b.clone()
            if nb.add_given("self", "MZONE", None, faceup=True,
                            generic=True, reason="our monster matching req"):
                yield nb
