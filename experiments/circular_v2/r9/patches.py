"""In-memory R9 fixes for frozen R8 solver modules (source files untouched)."""
import re

import experiments.circular_v2.r8.actions as _actions
import experiments.circular_v2.r8.executor as _executor
import experiments.circular_v2.r8.executor_select as _exec_select
import experiments.circular_v2.r8.planner as _planner
import experiments.circular_v2.r8.state_util as _state_util
from experiments.circular_v2.r8 import core
from experiments.circular_v2.r8.guide import choice_codes, parse_label

_APPLIED = False
_ATTR_DYNAMIC = re.compile(r"GetOriginalAttribute\(\)\s*&\s*\w+\s*==\s*0")
_LOC_BITS = {"LOCATION_DECK": 1, "LOCATION_HAND": 2, "LOCATION_MZONE": 4,
             "LOCATION_SZONE": 8, "LOCATION_GRAVE": 16,
             "LOCATION_REMOVED": 32, "LOCATION_EXTRA": 64}
_SELECT_LOC = re.compile(r"@p\d+:(\d+):(\d+)")


def events_after(facts, prev_state, step):
    """R8 events_after plus EVENT_SPSUMMON_SUCCESS for self_summon steps."""
    op = step.get("op")
    out = set()
    if op == "normal_summon":
        out.add(("EVENT_SUMMON_SUCCESS", int(step.get("target", 0) or 0)))
    if op in ("self_special", "self_summon", "special_summon", "synchro",
              "xyz", "link"):
        out.add(("EVENT_SPSUMMON_SUCCESS", int(step.get("target", 0) or 0)))
    if op in ("synchro", "xyz", "link"):
        result = int(step.get("target", 0) or 0)
        for m in step.get("materials") or ():
            out.add(("EVENT_BE_MATERIAL", int(m), result))
    if op in ("search", "recover", "place_zone"):
        out.add(("EVENT_CUSTOM_ABSTRACT", 0))
    actor = int(step.get("actor", 0) or 0)
    fact = facts.get(actor) or {}
    e = next((x for x in fact.get("effects", ())
              if x.get("id") == step.get("effect_id")), None)
    kind = (e or {}).get("kind", "")
    if kind.startswith("trigger") or kind == "quick":
        out |= set(prev_state.get("events") or ())
    return frozenset(out)


def _step_codes(step):
    out = set()
    for k in ("actor", "target", "cost", "tuner"):
        if step.get(k) is not None:
            out.add(int(step[k]))
    for k in ("materials", "tribute_codes", "cost_detach", "non_tuner"):
        for x in step.get(k) or ():
            out.add(int(x))
    return out


def generate_ops_filtered(state, facts, constraints=None,
                          forbidden=frozenset()):
    """Wrap R8 generate_ops, excluding forbidden cards from every step role."""
    forb = set(int(x) for x in (forbidden or ()))
    for ns, step in _ORIG_GEN(state, facts, constraints=constraints,
                              forbidden=forbidden):
        if forb and (_step_codes(step) & forb):
            continue
        yield ns, step


_ORIG_GEN = _actions.generate_ops
_ORIG_CHOOSE = _executor.choose_card
_ORIG_CHOOSE_METHOD = _executor.PlanExecutor._choose


def enrich_fact(source, cid, fact):
    """Mark dynamic original-attribute filters missed by the raw parser."""
    lua = source.raw_lua(cid) if source is not None else ""
    if not lua or not _ATTR_DYNAMIC.search(lua):
        return fact
    for e in fact.get("effects", ()):
        sel = e.get("selection") or {}
        filt = sel.get("filter") or {}
        if filt.get("setcards") or filt.get("type_masks"):
            filt["attribute_diff"] = True
    return fact


def enrich_facts(source, facts):
    for cid, fact in facts.items():
        enrich_fact(source, cid, fact)
    return facts


def _select_loc(label):
    m = _SELECT_LOC.search(label or "")
    return int(m.group(1)) if m else None


def choose_card_location(legal, prompt_name, pending, facts):
    """Prefer the plan's cost location when the same code exists in hand/field."""
    step = (pending or {}).get("step") or {}
    if pending is not None and "remaining" not in pending:
        pending["remaining"] = _exec_select.wanted_sequence(step)
        pending["selected"] = []
    cost_from = step.get("cost_from")
    rem = (pending or {}).get("remaining")
    cost_code = step.get("cost")
    if cost_code is not None and rem and int(rem[0]) == int(cost_code):
        want_loc = _LOC_BITS.get(cost_from)
        by_code = [c for c in legal
                   if int(cost_code) in choice_codes(c)]
        if by_code:
            legal = by_code
        if want_loc:
            preferred = [c for c in legal
                         if _select_loc(c.get("label")) == want_loc]
            if preferred:
                legal = preferred
    return _ORIG_CHOOSE(legal, prompt_name, pending, facts)


def _future_codes(plan, idx):
    out = set()
    for st in plan[idx + 1:]:
        for k in ("actor", "target", "cost", "tuner"):
            if st.get(k) is not None:
                out.add(int(st[k]))
        for k in ("materials", "tribute_codes", "non_tuner"):
            for x in st.get(k) or ():
                out.add(int(x))
    return out


def _goal_codes(goal):
    out = set()
    for k in ("field", "faceup_szone", "set_szone", "hand"):
        for x in (goal or {}).get(k) or ():
            out.add(int(x))
    return out


def choose_with_fallback(self, p, legal, raw):
    """Allow unmodeled effect selections to pick a non-plan, non-goal card."""
    res = _ORIG_CHOOSE_METHOD(self, p, legal, raw)
    choice, note, err, st = res
    if choice is not None or err != "card_selection_target_unavailable":
        return res
    step = (self.pending or {}).get("step") or {}
    if p.get("name") != "SELECT_CARD" or step.get("op") != "self_summon":
        return res
    future = _future_codes(self.plan, int(self.pending.get("step_index", 0)))
    protect = future | _goal_codes(self.goal)
    safe = [c for c in legal
            if not (set(choice_codes(c)) & protect)]
    safe.sort(key=lambda c: (0 if _select_loc(c.get("label")) == 4 else 1,
                             c.get("label", "")))
    if not safe:
        return res
    pick = safe[0]
    self._note("unmodeled_selection_fallback",
               label=pick.get("label"), actor=step.get("actor"))
    if "remaining" in self.pending:
        self.pending["remaining"] = []
    return pick, f"fallback_select:{pick.get('label')}", None, step


def apply(extra_events=None):
    global _APPLIED
    _actions.events_after = events_after
    _state_util.events_after = events_after
    _actions.generate_ops = generate_ops_filtered
    _planner.generate_ops = generate_ops_filtered
    _executor.choose_card = choose_card_location
    _executor.PlanExecutor._choose = choose_with_fallback
    _APPLIED = True
    return True


def is_applied():
    return _APPLIED


def semantic_facts(source, spec):
    return source.load_all(core.semantic_scope(spec))
