"""R13 goal-directed constraint planner over the V2 relation index."""
from .common import Budget
from .builders import Builder
from .events import EventMixin
from .chain import ChainMixin
from .targets import TargetMixin
from .reqs import ReqMixin
from .finalize import finalize_plan
from . import schema

DEFAULT_CFG = {
    "group": "custom",
    "max_hand": 5,
    "max_turns": 3,
    "max_normal_summons_per_turn": 1,
    "opp_hand": 5,
    "allow_our_given": False,
    "allow_opp_given": False,
    "allow_opp_generic_monster": False,
    "allow_open": False,
    "allow_unverified": False,
    "max_nodes": 4000,
    "time_limit": 20.0,
    "max_solutions": 8,
    "max_providers": 120,
    "max_targeting": 30,
    "forbidden_cards": set(),
    "forbidden_effects": set(),
    "cegar_rules": (),
}


class Solver(TargetMixin, EventMixin, ChainMixin, ReqMixin):

    def __init__(self, ctx, cfg=None):
        self.ctx = ctx
        self.cfg = dict(DEFAULT_CFG)
        if cfg:
            self.cfg.update(cfg)
        self.budget = Budget(self.cfg["max_nodes"], self.cfg["time_limit"],
                             self.cfg["max_solutions"])
        self._prof = {}
        self._ev_cache = {}

    # ---- target preparation ---------------------------------------------
    def prepare_target(self, b, card, te_prof):
        ctype = te_prof["card_type"]
        if ctype == "trap":
            for sx in self.ensure_trap_set(b, card, "self"):
                for s2 in self.ensure_trap_ready(sx, card, te_prof):
                    yield s2
        elif ctype == "spell":
            for nb in self.given(b, "self", "SZONE", card, faceup=True,
                                 reason="target spell on field"):
                yield nb
            yield from self.ensure_in_hand(b, card, "activate_target")
        elif ctype == "monster":
            yield from self.ensure_monster_on_field(b, card, "self")
        else:
            yield b

    def _target_events(self, b, te_prof):
        cur = [b]
        for item in te_prof.get("events") or ():
            nxt = []
            for x in cur:
                for ev in item.get("events") or ():
                    for nb in self.solve_event(x, ev, item.get("actor")):
                        if nb.hand_count() <= self.cfg["max_hand"]:
                            nxt.append(nb)
            cur = nxt
        for item in te_prof.get("events_any") or ():
            nxt = []
            for x in cur:
                for ev in item.get("events") or ():
                    nxt.extend(self.solve_event(x, ev, item.get("actor")))
            cur = nxt
        for x in cur:
            yield x

    def _target_outcomes(self, te_prof):
        out = []
        for o in te_prof["provisions"]["ops"]:
            out.append({"op": o.get("op"),
                        "target_owner": (o.get("target") or {}).get("owner"),
                        "controller": o.get("controller")})
        for e in te_prof["provisions"]["events"]:
            out.append({"op": "event", "event": e.get("event")})
        for c in te_prof["provisions"]["caps"]:
            out.append({"op": "capability", "name": c.get("name")})
        return out

    def solve_target(self, card, te_prof):
        if te_prof["other_reqs"] and not self.cfg["allow_unverified"]:
            return
        b0 = Builder(self.cfg, self.ctx)
        if self.cfg.get("seed_given"):
            b0.seed_initial(self.cfg["seed_given"])
        for b1 in self.prepare_target(b0, card, te_prof):
            for b2 in self._target_events(b1, te_prof):
                for b3 in self.satisfy_effect_reqs(b2, te_prof,
                                                   target_var=None,
                                                   purpose="target"):
                    if b3.hand_count() > self.cfg["max_hand"]:
                        continue
                    nb = b3.clone()
                    idx = nb.add_step({
                        "op": "activate_card", "card": card, "card_var": None,
                        "effect_id": te_prof["effect"], "actor": "self",
                        "target": None, "turn": nb.turn,
                        "outcomes": self._target_outcomes(te_prof),
                        "prov": {"rule": "v2:activate", "card": card,
                                 "effect": te_prof["effect"]}})
                    if nb.chain or te_prof["events"] or te_prof["events_any"]:
                        nb.steps[idx]["chain"] = True
                        nb.steps[idx]["chain_pos"] = len(nb.chain) + 1
                        nb.chain.append(idx)
                    if te_prof["other_reqs"]:
                        for rq in te_prof["other_reqs"]:
                            nb.add_unverified(te_prof, rq)
                    nb.trace.append({
                        "need": "target_effect", "card": card,
                        "effect": te_prof["effect"],
                        "by": nb.steps[idx]["sid"],
                        "rule": "v2:target_effect"})
                    self.budget.solutions += 1
                    if self.budget.first_solution_sec is None:
                        self.budget.first_solution_sec = \
                            self.budget.elapsed()
                    yield nb

    # ---- public entry -----------------------------------------------------
    def plan_target(self, card_id, effect_id=None, max_plans=6):
        card = self.ctx.card(card_id) or {}
        profs = []
        for eff in card.get("effects") or ():
            eid = eff.get("effect_id")
            if effect_id is not None and eid != effect_id:
                continue
            prof = self.profile_of(card_id, eid)
            if prof is None:
                continue
            if effect_id is None and not prof["active"]:
                continue
            if effect_id is None and not (prof["events"] or prof["events_any"]):
                continue
            profs.append(prof)
        if effect_id is not None and not profs:
            profs = [self.profile_of(card_id, effect_id)]
            profs = [p for p in profs if p]
        plans, seen = [], set()
        for prof in profs:
            for b in self.solve_target(card_id, prof):
                if not self.budget.ok() and len(plans) >= max_plans:
                    break
                pl = finalize_plan(b, card_id, prof, self.cfg,
                                   self.budget.stats())
                sig = _plan_sig(pl)
                if sig in seen:
                    self.budget.duplicates += 1
                    continue
                seen.add(sig)
                plans.append((b.rank_key(), pl))
                if len(plans) >= max_plans * 4:
                    break
        plans.sort(key=lambda x: x[0])
        out = [p for _, p in plans[:max_plans]]
        for i, p in enumerate(out):
            p["rank"] = i
        return out


def _plan_sig(pl):
    st = tuple((s.get("turn"), s.get("op"), s.get("card_id"),
                s.get("effect_id")) for s in pl.get("schedule") or ())
    init_d = pl.get("initial", {})
    init = (tuple(sorted(map(str, init_d.get("hand_ids") or ()))),
            tuple(sorted(str(x.get("card")) for x in
                         init_d.get("our_mzone") or ())),
            tuple(sorted(str(x.get("card")) for x in
                         init_d.get("opp_mzone") or ())),
            tuple(sorted(str(x.get("card")) for x in
                         init_d.get("our_szone") or ())),
            tuple(sorted(str(x.get("card")) for x in
                         init_d.get("opp_szone") or ())))
    return (pl.get("target_effect"), st, init)
