"""ChainMixin: chained activations, type activations and summon windows."""
from . import schema
from . import util_lists as U


class ChainMixin:

    def _constraint_from_prof(self, prof):
        allowed = set()
        for t in prof.get("reason_active_types") or ():
            if t == "TYPE_MONSTER":
                allowed.add("monster")
            elif t == "TYPE_SPELL":
                allowed.add("spell")
            elif t == "TYPE_TRAP":
                allowed.add("trap")
        if not allowed:
            if "EFFECT_TYPE_ACTIVATE" in (prof.get("reason_types") or ()):
                allowed = {"spell", "trap"}
            else:
                allowed = {"spell", "trap", "monster"}
        elif "EFFECT_TYPE_ACTIVATE" in (prof.get("reason_types") or ()):
            # V2 splits compound Lua conditions; keep card activations too
            if allowed == {"monster"}:
                allowed |= {"spell", "trap"}
        return allowed

    def targeting_candidates(self, meta, allowed):
        return U.targeting_candidates(self.ctx, meta, allowed)

    def solve_targeting_activation(self, b, prof, X_var):
        xcid = b.resolve(X_var)
        meta = self.ctx.meta(xcid)
        allowed = self._constraint_from_prof(prof)
        for i, (tcid, teid, tprof) in enumerate(
                self.targeting_candidates(meta, allowed)):
            if i >= self.cfg.get("max_targeting", 40):
                break
            if not self.budget.ok():
                return
            if self.forbidden_card(tcid) or self.forbidden_effect(tcid, teid):
                continue
            if tprof["other_reqs"] and not self.cfg.get("allow_unverified"):
                continue
            if tprof["kind"] != "activate" or tprof["card_type"] not in (
                    "spell", "trap"):
                continue
            self.budget.nodes += 1
            for nb in self._place_activator(b, tprof, "self"):
                for nb2 in self.satisfy_effect_reqs(
                        nb, tprof, target_var=X_var, purpose="targeting"):
                    nb3 = nb2.clone()
                    idx = nb3.add_step({
                        "op": "activate_card", "card": tcid, "card_var": None,
                        "effect_id": teid, "actor": "self",
                        "target": [X_var], "turn": nb3.turn,
                        "outcomes": [{"op": "targets_card", "card": xcid}],
                        "prov": {"rule": "v2:target_select", "card": tcid,
                                 "effect": teid}})
                    nb3.steps[idx]["chain"] = True
                    nb3.steps[idx]["chain_pos"] = len(nb3.chain) + 1
                    nb3.chain.append(idx)
                    nb3.trace.append({
                        "need": "chain_targets_self", "card": xcid,
                        "by": nb3.steps[idx]["sid"],
                        "rule": "v2:chain_info:CHAININFO_TARGET_CARDS"})
                    nb3.provenance.append({
                        "step": nb3.steps[idx]["sid"], "card": tcid,
                        "effect": teid, "rule": "v2:target_select",
                        "span": None,
                        "kind": "v2:requirement:CHAININFO_TARGET_CARDS"})
                    yield nb3

    def _place_activator(self, b, tprof, ctrl):
        cid = tprof["card"]
        ctype = tprof["card_type"]
        if ctype == "spell":
            yield from self.ensure_in_hand(b, cid, "activate_spell")
        elif ctype == "trap":
            for s in self.ensure_trap_set(b, cid, ctrl):
                yield from self.ensure_trap_ready(s, cid, tprof)

    def solve_type_activation(self, b, prof, X_var, allowed):
        xcid = b.resolve(X_var)
        if "monster" in allowed:
            for cid, eid, yprof in U.summon_activators(self.ctx):
                if not self.budget.ok():
                    return
                if cid == xcid or self.forbidden_card(cid):
                    continue
                if self.forbidden_effect(cid, eid):
                    continue
                aprof = self.profile_of(cid, eid)
                if aprof is not None and self._rejected_by_cegar(
                        aprof, "EVENT_SUMMON_SUCCESS", "self"):
                    continue
                var = b.new_var("ACT")
                nb = b.clone()
                if not nb.bind(var, cid):
                    continue
                for nb2 in self._ns_same_turn(nb, var):
                    nb3 = nb2.clone()
                    idx = nb3.add_step({
                        "op": "trigger_effect", "card": var, "card_var": var,
                        "effect_id": eid, "actor": "self", "target": None,
                        "turn": nb3.turn,
                        "outcomes": ["monster_effect_activation"],
                        "prov": {"rule": "v2:trigger", "card": cid,
                                 "effect": eid}})
                    nb3.steps[idx]["chain"] = True
                    nb3.steps[idx]["chain_pos"] = len(nb3.chain) + 1
                    nb3.chain.append(idx)
                    nb3.trace.append({
                        "need": "chained_activation_monster_effect",
                        "card": cid, "effect": eid,
                        "by": nb3.steps[idx]["sid"],
                        "rule": "v2:reason_active_types:TYPE_MONSTER"})
                    self.budget.nodes += 1
                    yield nb3
        if "spell" in allowed or "trap" in allowed:
            for cid, eid, yprof in U.simple_spells(self.ctx)[:12]:
                if not self.budget.ok():
                    return
                if self.forbidden_card(cid) or self.forbidden_effect(cid, eid):
                    continue
                for nb in self.ensure_in_hand(b, cid, "activate_spell"):
                    nb2 = nb.clone()
                    idx = nb2.add_step({
                        "op": "activate_card", "card": cid,
                        "card_var": None, "effect_id": eid, "actor": "self",
                        "target": None, "turn": nb2.turn,
                        "outcomes": ["spell_activation"],
                        "prov": {"rule": "v2:activate", "card": cid,
                                 "effect": eid}})
                    nb2.steps[idx]["chain"] = True
                    nb2.steps[idx]["chain_pos"] = len(nb2.chain) + 1
                    nb2.chain.append(idx)
                    nb2.trace.append({
                        "need": "chained_activation_spell_trap",
                        "card": cid, "effect": eid,
                        "by": nb2.steps[idx]["sid"],
                        "rule": "v2:reason_types:EFFECT_TYPE_ACTIVATE"})
                    self.budget.nodes += 1
                    yield nb2

    def _ns_same_turn(self, nb, var):
        cid = nb.resolve(var)
        meta = self.ctx.meta(cid)
        if schema.is_extra(meta):
            return
        lvl = schema.level_of(meta)
        if lvl > 4:
            return
        for nb2 in self.ensure_in_hand(nb, var, "normal_summon"):
            turn = nb2.alloc_ns_turn_at(nb2.turn)
            if turn is None:
                continue
            idx = nb2.add_step({
                "op": "summon", "card": var, "card_var": var,
                "effect_id": None, "actor": "self", "target": None,
                "turn": turn, "outcomes": ["onfield_monster"],
                "prov": {"rule": "game:normal_summon", "card": cid}})
            nb2.side_of[var] = "self"
            nb2.trace.append({"need": "onfield_monster", "card": cid,
                              "by": nb2.steps[idx]["sid"],
                              "rule": "game:normal_summon"})
            self.budget.nodes += 1
            yield nb2

    def solve_summon_event(self, b, prof, ctrl):
        for cid in U.simple_monsters(self.ctx):
            if not self.budget.ok():
                return
            if self.forbidden_card(cid):
                continue
            var = b.new_var("SUMMONEE")
            nb = b.clone()
            if not nb.bind(var, cid):
                continue
            for nb2 in self.ensure_in_hand(nb, var, "summon_event"):
                turn = nb2.alloc_ns_turn_at(nb2.turn)
                if turn is None:
                    continue
                nb3 = nb2.clone()
                idx = nb3.add_step({
                    "op": "summon", "card": var, "card_var": var,
                    "effect_id": None, "actor": "self", "target": None,
                    "turn": turn, "outcomes": ["summon_event"],
                    "prov": {"rule": "game:normal_summon", "card": cid}})
                nb3.side_of[var] = "self"
                nb3.trace.append({"need": "summon_event", "card": cid,
                                  "by": nb3.steps[idx]["sid"],
                                  "rule": "game:normal_summon"})
                self.budget.nodes += 1
                yield nb3
