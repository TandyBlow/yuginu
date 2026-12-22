"""Strict real-engine execution and validation of an abstract plan."""
from .executor_base import PlanExecutorBase
from .executor_run import run_plan
from .executor_select import (choose_card, choose_place, choose_position,
                              match_chain, match_effectyn, match_idle)
from .guide_match import choice_codes, primary_match


class PlanExecutor(PlanExecutorBase):
    def _pending_needs_selection(self):
        p = self.pending
        if not p:
            return False
        st = p.get("step") or {}
        op = st.get("op")
        if "remaining" in p:
            return bool(p["remaining"]) and op != "level_change"
        return op in ("synchro", "xyz", "link", "special_summon",
                      "self_summon", "search", "place_zone", "send_to_grave")

    def _skip_done(self):
        while self.cursor < len(self.plan) and self.cursor in self.done_steps:
            self.cursor += 1

    def _consume_step(self, idx, st):
        if idx > self.cursor:
            self.done_steps.add(idx)
            self._note("trigger_reordered", matched=idx,
                       cursor=self.cursor)
        else:
            self.cursor = idx + 1
        self.pending = {"step": st, "step_index": idx}

    def _remaining_steps(self):
        self._skip_done()
        return [i for i in range(len(self.plan))
                if i >= self.cursor and i not in self.done_steps]

    def _lookahead(self):
        self._skip_done()
        if self.cursor < len(self.plan):
            return self.plan[self.cursor]
        return None

    def _choose(self, p, legal, raw):
        name = p["name"]
        self._skip_done()
        if name == "SELECT_IDLECMD":
            idx, st, choice = match_idle(legal, self.plan, self.cursor,
                                         self.facts)
            if choice is None:
                if self.cursor >= len(self.plan):
                    return None, None, "plan_exhausted_goal_missing", None
                return None, None, "no_matching_action_at_step", self.plan[self.cursor]
            self.cursor = idx + 1
            self.pending = {"step": st, "step_index": idx}
            return choice, f"plan_step_{idx}:{st.get('op')}", None, st
        if name == "SELECT_EFFECTYN":
            idx, st, choice = match_effectyn(legal, self.plan, self.cursor,
                                             self.facts)
            if choice is None:
                return None, None, "effectyn_no_choice", None
            if st is not None:
                self._consume_step(idx, st)
                return choice, f"plan_step_{idx}:{st.get('op')}", None, st
            return choice, "decline_optional_effect", None, None
        if name == "SELECT_CHAIN":
            if self._pending_needs_selection():
                no_chain = next((c for c in legal
                                 if c["label"] == "no_chain"), None)
                if no_chain is not None:
                    self._note("chain_deferred",
                               pending=(self.pending or {}).get("step_index"),
                               available=[c["label"] for c in legal])
                    return no_chain, "pass_chain_defer", None, None
            idx, st, choice = match_chain(legal, self.plan, self.cursor,
                                          self.facts)
            if choice is None:
                return None, None, "chain_required_unmatched", None
            if st is not None:
                self._consume_step(idx, st)
                return choice, f"plan_step_{idx}:{st.get('op')}", None, st
            return choice, "pass_chain", None, None
        if name == "SELECT_YESNO":
            choice = next((c for c in legal if c["label"].startswith("no")),
                          legal[0])
            if not choice["label"].startswith("no"):
                self._note("yesno_yes_only", label=choice["label"])
            return choice, "default_no", None, None
        if name == "SELECT_POSITION":
            st = (self.pending or {}).get("step") or self._lookahead()
            choice, note = choose_position(legal, st)
            if choice is None:
                return None, None, "position_unavailable", st
            if note:
                self._note("position_fallback", note=note)
            return choice, "position", None, st
        if name == "SELECT_PLACE":
            st = (self.pending or {}).get("step") or self._lookahead()
            choice, note = choose_place(legal, st)
            if choice is None:
                return None, None, "place_zone_unavailable", st
            if note:
                self._note("place_zone_fallback", note=note)
            return choice, "place", None, st
        if name == "SELECT_OPTION":
            opt = next((c for c in legal
                        if c["label"].startswith("option:")), legal[0])
            return opt, "default_option", None, None
        if name in ("SELECT_CARD", "SELECT_SUM"):
            st = (self.pending or {}).get("step")
            choice, err = choose_card(legal, name, self.pending, self.facts)
            if choice is None:
                return None, None, err or "card_selection_failed", st
            return choice, f"select:{choice.get('label')}", None, st
        return self._fallback_prompt(name, legal)

    def _fallback_prompt(self, name, legal):
        for c in legal:
            if choice_codes(c):
                return c, f"fallback:{name}", None, None
        return None, None, f"unsupported_prompt:{name}", None

    def run(self, max_prompts=600, stop_on_goal=True):
        return run_plan(self, max_prompts=max_prompts,
                        stop_on_goal=stop_on_goal)
