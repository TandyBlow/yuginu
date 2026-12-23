"""TargetMixin: hand / field / trap-timing / control-transfer placement."""
from . import schema


class PlacementMixin:

    def opp(self, side):
        return "opp" if side == "self" else "self"

    # ---- basic resource ways --------------------------------------------
    def ensure_in_hand(self, b, ref, purpose):
        cid = b.resolve(ref)
        if cid is None:
            return
        if b.initial["hand"].count(cid) >= 3:
            return
        if b.hand_count() >= self.cfg["max_hand"]:
            return
        self.budget.candidates += 1
        nb = b.clone()
        nb.add_hand(cid, purpose)
        yield nb

    def given(self, b, side, zone, ref, faceup=True, set_flag=False,
              reason="", generic=False):
        nb = b.clone()
        if nb.add_given(side, zone, ref, faceup=faceup, set_flag=set_flag,
                        generic=generic, reason=reason):
            self.budget.candidates += 1
            yield nb

    def add_normal_summon(self, nb, var, at_turn=None):
        turn = (nb.alloc_ns_turn() if at_turn is None
                else nb.alloc_ns_turn_at(at_turn))
        if turn is None or turn > self.cfg["max_turns"]:
            return
        cid = nb.resolve(var)
        idx = nb.add_step({
            "op": "summon", "card": var, "card_var": var,
            "effect_id": None, "actor": "self", "target": None,
            "turn": turn, "outcomes": ["onfield_monster"],
            "prov": {"rule": "game:normal_summon", "card": cid}})
        nb.side_of[var] = "self"
        nb.trace.append({"need": "onfield_monster", "card": cid,
                         "by": nb.steps[idx]["sid"],
                         "rule": "game:normal_summon"})
        self.budget.candidates += 1
        yield nb

    # ---- monster placement ----------------------------------------------
    def ensure_monster_on_field(self, b, var, controller,
                                allow_transfer=True):
        cid = b.resolve(var)
        if cid is None:
            return
        meta = self.ctx.meta(cid)
        if schema.norm_type(meta) != "monster":
            return
        if b.has_initial(controller, "MZONE", cid):
            nb = b.clone()
            nb.side_of[var] = controller
            nb.trace.append({"need": "onfield_monster", "card": cid,
                             "rule": "initial_state"})
            yield nb
            return
        for nb in self.given(b, controller, "MZONE", var, faceup=True,
                             reason="monster on field"):
            nb.side_of[var] = controller
            yield nb
        if controller == "self":
            if not schema.is_extra(meta):
                lvl = schema.level_of(meta)
                trib = 0 if lvl <= 4 else (1 if lvl <= 6 else 2)
                if trib == 0:
                    for nb in self.ensure_in_hand(b, var, "normal_summon"):
                        yield from self.add_normal_summon(nb, var)
                elif self.cfg.get("allow_our_given", False):
                    for nb in self._given_tributes(b, trib):
                        for nb2 in self.ensure_in_hand(nb, var,
                                                       "normal_summon"):
                            yield from self.add_normal_summon(nb2, var)
        elif controller == "opp" and allow_transfer:
            yield from self.transfer_to_opponent(b, var)

    def _given_tributes(self, b, count):
        nb = b.clone()
        for _ in range(count):
            if not nb.add_given("self", "MZONE", None, faceup=True,
                                generic=True, reason="tribute material"):
                return
        self.budget.candidates += 1
        yield nb

    # ---- trap placement / timing ----------------------------------------
    def ensure_trap_set(self, b, var, controller):
        cid = b.resolve(var)
        if cid is None:
            return
        if schema.norm_type(self.ctx.meta(cid)) != "trap":
            return
        if b.has_initial(controller, "SZONE", cid):
            nb = b.clone()
            nb.trap_set_turn[var] = 0
            nb.trace.append({"need": "trap_set", "card": cid,
                             "rule": "initial_state"})
            yield nb
            return
        if controller == "self":
            for nb in self.given(b, "self", "SZONE", var, faceup=False,
                                 set_flag=True, reason="trap set"):
                nb.trap_set_turn[var] = 0
                yield nb
            for nb in self.ensure_in_hand(b, var, "set_trap"):
                nb2 = nb.clone()
                idx = nb2.add_step({
                    "op": "set_trap", "card": var, "card_var": var,
                    "effect_id": None, "actor": "self", "target": None,
                    "turn": 1, "outcomes": ["set_szone"],
                    "prov": {"rule": "game:set_trap", "card": cid}})
                nb2.trap_set_turn[var] = 1
                nb2.trace.append({"need": "trap_set", "card": cid,
                                  "by": nb2.steps[idx]["sid"],
                                  "rule": "game:set_trap"})
                self.budget.candidates += 1
                yield nb2
        else:
            for nb in self.given(b, "opp", "SZONE", var, faceup=False,
                                 set_flag=True, reason="opponent trap set"):
                nb.trap_set_turn[var] = 0
                yield nb

    def has_card_property(self, cid, name):
        card = self.ctx.card(cid) or {}
        for e in card.get("effects") or ():
            for p in e.get("provisions") or ():
                if p.get("kind") == "property" and p.get("name") == name:
                    return True
        return False

    def ensure_trap_ready(self, b, var, prof):
        need = prof.get("trap_ready")
        if not need or self.cfg.get("ignore_time_constraints"):
            yield b
            return
        cid = b.resolve(var)
        if self.has_card_property(cid, "set_available"):
            nb = b.clone()
            nb.note("set_available_property:%s" % cid)
            yield nb
            return
        set_turn = b.trap_set_turn.get(var)
        if set_turn == 0:
            yield b
            return
        if set_turn is not None and set_turn + 1 <= self.cfg["max_turns"]:
            nb = b.clone()
            nb.bump_turn(set_turn + 1)
            yield nb
        yield from self.ensure_trap_enabler(b, var)

    def ensure_trap_enabler(self, b, var):
        for e in self.ctx.provs("capability", "trap_same_turn"):
            cid = e["card_id"]
            atom = e["atom"]
            if self.forbidden_card(cid):
                continue
            if atom.get("scope") == "self_card" and cid != b.resolve(var):
                continue
            prof = self.profile_of(cid, e["effect_id"])
            if prof is None or cid == b.resolve(var):
                continue
            for nb in self.given(b, "self", "SZONE", cid, faceup=True,
                                 reason="trap same-turn enabler"):
                yield nb
            if (prof["card_type"] == "spell" and not prof["other_reqs"]
                    and not prof["costs"]):
                for nb in self.ensure_in_hand(b, cid, "trap enabler"):
                    nb2 = nb.clone()
                    nb2.add_step({
                        "op": "activate_spell", "card": cid,
                        "card_var": None, "effect_id": e["effect_id"],
                        "actor": "self", "target": None,
                        "turn": nb2.turn, "outcomes": ["field_faceup"],
                        "prov": {"rule": "v2:capability:trap_same_turn",
                                 "card": cid, "effect": e["effect_id"]}})
                    self.budget.candidates += 1
                    yield nb2

