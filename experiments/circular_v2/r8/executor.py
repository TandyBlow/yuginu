"""Strict real-engine execution and validation of an abstract plan."""
from pathlib import Path

from ..goaless_options import resolve_spec
from ..native_duel import find_root
from .core import normalize_goal
from .executor_run import run_plan
from .executor_select import (choose_card, choose_place, choose_position,
                              match_chain, match_effectyn, match_idle)
from .guide_match import choice_codes, primary_match, wanted

ACTION_PREFIXES = ("activate", "spsummon", "summon", "sset", "mset")


class PlanExecutor:
    def __init__(self, spec, plan, goal, facts, root=None, corpus=None,
                 script_source="lua", self_player=None):
        self.spec = resolve_spec(spec, "conservative", False)
        self.root = Path(root or find_root())
        self.corpus = corpus
        self.owns_corpus = corpus is None
        self.script_source = script_source
        self.plan = list(plan or [])
        self.goal = normalize_goal(goal)
        self.facts = facts or {}
        self.self_player = int(self_player if self_player is not None
                               else spec.get("self_player", 0))
        self.cursor = 0
        self.pending = None
        self.trace = []
        self.entries = []
        self.notes = []
        self.goal_snapshot = None
        self.goal_hit_step = None

    def _note(self, kind, **kw):
        rec = {"kind": kind, **kw}
        self.notes.append(rec)
        return rec

    def _absorb_selection(self, prompt_name, choice):
        if self.pending is None:
            return
        if prompt_name in ("SELECT_CARD", "SELECT_SUM"):
            step = self.pending["step"]
            if "remaining" not in self.pending:
                self.pending["remaining"] = wanted(step)
                self.pending["selected"] = []
            codes = choice_codes(choice)
            for code in codes:
                if code in self.pending["remaining"]:
                    self.pending["remaining"].remove(code)
            self.pending["selected"].extend(codes)

    def _absorb_auto(self, p, choice):
        name = p["name"]
        lab = choice.get("label", "")
        if name in ("SELECT_CARD", "SELECT_SUM"):
            self._absorb_selection(name, choice)
            return None
        if name == "SELECT_IDLECMD":
            lab_prefix = lab.split(":", 1)[0]
            for i in range(self.cursor, len(self.plan)):
                if primary_match(lab, self.plan[i], self.facts):
                    self.cursor = i + 1
                    self.pending = {"step": self.plan[i], "step_index": i}
                    return None
            if lab_prefix in ACTION_PREFIXES:
                return f"auto_action_not_in_plan:{lab}"
            return None
        if name == "SELECT_EFFECTYN" and lab.startswith("yes:"):
            idx, st, _c = match_effectyn([choice], self.plan, self.cursor,
                                         self.facts)
            if st is not None:
                self.cursor = idx + 1
                self.pending = {"step": st, "step_index": idx}
            return None
        if name == "SELECT_CHAIN" and lab.startswith("chain:"):
            idx, st, _c = match_chain([choice], self.plan, self.cursor,
                                      self.facts)
            if st is not None:
                self.cursor = idx + 1
                self.pending = {"step": st, "step_index": idx}
            return None
        if name == "SELECT_PLACE":
            st = (self.pending or {}).get("step") or self._lookahead()
            _c, note = choose_place([choice], st)
            if note and note.startswith("place_zone_fallback"):
                self._note("place_zone_fallback", note=note)
            return None
        if name == "SELECT_POSITION":
            st = (self.pending or {}).get("step") or self._lookahead()
            _c, note = choose_position([choice], st)
            if note:
                self._note("position_fallback", note=note)
            return None
        return None

    def _lookahead(self):
        if self.cursor < len(self.plan):
            return self.plan[self.cursor]
        return None

    def _choose(self, p, legal, raw):
        name = p["name"]
        if name == "SELECT_IDLECMD":
            idx, st, choice = match_idle(legal, self.plan, self.cursor,
                                         self.facts)
            if choice is None:
                if self.cursor >= len(self.plan):
                    return None, None, "plan_exhausted_goal_missing", None
                return None, None, "no_matching_action_at_step", None
            if idx > self.cursor:
                self._note("skipped_plan_steps",
                           skipped=list(range(self.cursor, idx)),
                           matched=idx)
            self.cursor = idx + 1
            self.pending = {"step": st, "step_index": idx}
            return choice, f"plan_step_{idx}:{st.get('op')}", None, st
        if name == "SELECT_EFFECTYN":
            idx, st, choice = match_effectyn(legal, self.plan, self.cursor,
                                             self.facts)
            if choice is None:
                return None, None, "effectyn_no_choice", None
            if st is not None:
                self.cursor = idx + 1
                self.pending = {"step": st, "step_index": idx}
                return choice, f"plan_step_{idx}:{st.get('op')}", None, st
            return choice, "decline_optional_effect", None, None
        if name == "SELECT_CHAIN":
            idx, st, choice = match_chain(legal, self.plan, self.cursor,
                                          self.facts)
            if choice is None:
                return None, None, "chain_required_unmatched", None
            if st is not None:
                self.cursor = idx + 1
                self.pending = {"step": st, "step_index": idx}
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
