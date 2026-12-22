"""Base state and auto-choice absorption for the strict plan executor."""
from pathlib import Path

from ..goaless_options import resolve_spec
from ..native_duel import find_root
from .core import normalize_goal
from .executor_select import choose_place, choose_position, match_chain, match_effectyn
from .guide_match import choice_codes, primary_match, wanted

ACTION_PREFIXES = ("activate", "spsummon", "summon", "sset", "mset")


class PlanExecutorBase:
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
        self.done_steps = set()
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
            self._skip_done()
            idx, st, _c = match_effectyn([choice], self.plan, self.cursor,
                                         self.facts)
            if st is not None:
                self._consume_step(idx, st)
            return None
        if name == "SELECT_CHAIN" and lab.startswith("chain:"):
            if self._pending_needs_selection():
                return None
            self._skip_done()
            idx, st, _c = match_chain([choice], self.plan, self.cursor,
                                      self.facts)
            if st is not None:
                self._consume_step(idx, st)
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
