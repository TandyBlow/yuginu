"""EventMixin: reverse search over event providers in the V2 index."""
from . import schema


class EventMixin:

    def event_entries(self, ev):
        if ev in self._ev_cache:
            self.budget.cache_hits += 1
        if ev not in self._ev_cache:
            rows = []
            for e in self.ctx.provs("event", ev):
                if self.forbidden_card(e["card_id"]):
                    continue
                prof = self.profile_of(e["card_id"], e["effect_id"])
                if prof is None:
                    continue
                rows.append((e, prof))
            rows.sort(key=lambda rp: self.provider_est(rp[1], rp[0]["atom"]))
            self._ev_cache[ev] = rows
        return self._ev_cache[ev]

    def provider_est(self, prof, atom):
        est = 0
        if prof["card_type"] == "trap":
            est += 6
        if prof["is_extra"]:
            est += 8
        if prof["chain_target_self"]:
            est += 2
        if prof["events"] or prof["events_any"]:
            est += 1
        if prof["other_reqs"]:
            est += 6
        est += 3 * len(prof["exists"])
        est += 2 * len(prof["costs"])
        if not prof["mandatory"]:
            est += 1
        est += min(prof["level"], 10)
        if (atom.get("actor") or "self") == "any":
            est += 1
        return est

    def solve_event(self, b, ev, actor_rel):
        actor_abs = {"opponent": "opp", "self": "self"}.get(actor_rel, "any")
        entries = self.event_entries(ev)
        for i, (e, prof) in enumerate(entries):
            if i >= self.cfg.get("max_providers", 200):
                break
            if not self.budget.ok():
                return
            self.budget.nodes += 1
            yield from self.solve_provider(b, e, prof, ev, actor_abs)

    def solve_provider(self, b, e, prof, ev, actor_abs):
        atom = e["atom"]
        role = atom.get("actor") or "self"
        if role == "chain_disabler":
            return
        if actor_abs == "any":
            ctrls = ["self", "opp"]
        elif role == "self":
            ctrls = [actor_abs]
        elif role == "opponent":
            ctrls = [self.opp(actor_abs)]
        else:
            return
        for ctrl in ctrls:
            yield from self._solve_provider_ctrl(b, e, prof, ev, ctrl)

    def _solve_provider_ctrl(self, b, e, prof, ev, ctrl):
        if self.forbidden_effect(prof["card"], prof["effect"]):
            return
        if prof["other_reqs"] and not self.cfg.get("allow_unverified"):
            return
        if not prof["active"]:
            return
        ctype = prof["card_type"]
        if ctype == "monster" and prof["kind"] not in (
                "quick", "quick_forced", "trigger_optional",
                "trigger_forced", "ignition"):
            return
        if ctype in ("trap", "spell") and prof["kind"] != "activate":
            return
        if self._rejected_by_cegar(prof, ev, ctrl):
            return
        base = b.clone()
        var = base.new_var("PROV")
        if not base.bind(var, prof["card"]):
            return
        for nb in self._provider_placements(base, var, prof, ctrl):
            for nb2 in self._provider_context(nb, prof, var, ctrl):
                for nb3 in self.satisfy_effect_reqs(
                        nb2, prof, target_var=var, purpose="provider_pre"):
                    yield from self._emit_provider_step(
                        nb3, prof, var, ctrl, e, ev)

    def _rejected_by_cegar(self, prof, ev, ctrl):
        for rule in self.cfg.get("cegar_rules", ()):
            try:
                if rule(prof, ev, ctrl):
                    self.budget.pruned += 1
                    return True
            except Exception:
                continue
        return False

    def _provider_placements(self, b, var, prof, ctrl):
        ctype = prof["card_type"]
        if ctype == "monster":
            yield from self.ensure_monster_on_field(b, var, ctrl)
        elif ctype == "trap":
            for s in self.ensure_trap_set(b, var, ctrl):
                yield from self.ensure_trap_ready(s, var, prof)
        elif ctype == "spell":
            if ctrl == "self":
                yield from self.ensure_in_hand(b, var, "activate_spell")
            else:
                yield from self.given(b, "opp", "SZONE", var, faceup=True,
                                      reason="opponent spell")

    def _provider_context(self, b, prof, var, ctrl):
        ev_names = [ev for item in prof["events"] + prof["events_any"]
                    for ev in item["events"]]
        if prof["chain_target_self"]:
            yield from self.solve_targeting_activation(b, prof, var)
            return
        if any(e in ("EVENT_CHAINING", "EVENT_CHAIN_ACTIVATING")
               for e in ev_names):
            allowed = self._constraint_from_prof(prof)
            yield from self.solve_type_activation(b, prof, var, allowed)
            return
        if any(e in self.SUMMON_EVENTS for e in ev_names):
            yield from self.solve_summon_event(b, prof, ctrl)
            return
        if not ev_names:
            yield b
            return
        if self.cfg.get("allow_unverified"):
            nb = b.clone()
            nb.note("unmodeled_trigger_events:" + ",".join(ev_names))
            yield nb
        return

    def _emit_provider_step(self, b, prof, var, ctrl, e, ev):
        nb = b.clone()
        atom = e["atom"]
        outcomes = [{"op": "event", "event": ev, "actor": ctrl,
                     "mandatory": prof["mandatory"]}]
        for c in prof["provisions"]["caps"]:
            outcomes.append({"op": "capability", "name": c.get("name"),
                             "actor": ctrl})
        if prof["kind"] == "activate" or prof["card_type"] == "trap":
            op = "activate_card"
        elif prof["kind"] in schema.QUICK_KINDS:
            op = "chain_activate"
        elif prof["kind"] in schema.TRIGGER_KINDS:
            op = "trigger_effect"
        else:
            op = "activate_effect"
        is_chain = bool(nb.chain or prof["events"] or prof["events_any"]
                        or prof["kind"] in schema.QUICK_KINDS
                        or prof["kind"] in schema.TRIGGER_KINDS
                        or prof["card_type"] == "trap")
        idx = nb.add_step({
            "op": op, "card": var, "card_var": var,
            "effect_id": prof["effect"], "actor": ctrl,
            "target": None, "turn": nb.turn, "outcomes": outcomes,
            "prov": {"rule": atom.get("rule"), "span": atom.get("span"),
                     "card": prof["card"], "effect": prof["effect"]}})
        if is_chain:
            nb.steps[idx]["chain"] = True
            nb.steps[idx]["chain_pos"] = len(nb.chain) + 1
            nb.chain.append(idx)
        nb.trace.append({"need": "event:" + ev, "card": prof["card"],
                         "effect": prof["effect"], "by": nb.steps[idx]["sid"],
                         "rule": atom.get("rule"), "span": atom.get("span")})
        nb.provenance.append({"step": nb.steps[idx]["sid"],
                              "card": prof["card"],
                              "effect": prof["effect"],
                              "rule": atom.get("rule"),
                              "span": atom.get("span"),
                              "kind": "v2:provision:event:" + ev})
        if prof["other_reqs"]:
            for rq in prof["other_reqs"]:
                nb.add_unverified(prof, rq)
        self.budget.nodes += 1
        yield nb

    SUMMON_EVENTS = {"EVENT_SUMMON", "EVENT_SUMMON_SUCCESS",
                     "EVENT_NORMAL_SUMMON", "EVENT_NORMAL_SUMMON_SUCCESS",
                     "EVENT_SPSUMMON", "EVENT_SPSUMMON_SUCCESS",
                     "EVENT_FLIP_SUMMON", "EVENT_FLIP_SUMMON_SUCCESS"}
