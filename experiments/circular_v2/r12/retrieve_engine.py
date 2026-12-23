"""Reverse retrieval engine: goal solver with budgets, memos, candidates."""
import json
from . import retrieve_base as B
from . import retrieve_kinds as K
from .retrieve_rank import _rank_option
from .retrieve_store import Store


class Retriever(Store):

    def solve_goal(self, goal, side="self", depth_left=1, owner_card=None,
                   abs_depth=0, stack=frozenset(), supplied_by_us=False,
                   supplied_locs=(), root_goal=None):
        gk = goal.get("kind")
        uses_owner = gk in ("self_location", "cost", "trap_ready",
                            "self_card")
        uses_supplied = gk == "self_location"
        key = (B.goal_key(goal), side, int(depth_left), int(abs_depth),
               int(owner_card) if (owner_card and uses_owner) else None,
               bool(supplied_by_us) if uses_supplied else False,
               tuple(sorted(supplied_locs or ())) if uses_supplied else ())
        root_goal = root_goal or B.goal_key(goal)
        if not self.budget_ok():
            return {"options": [], "reason": "budget", "n_raw": 0,
                    "n_dropped": 0, "providers": 0}
        if key in self._memo:
            cached = self._memo[key]
            opts = [o for o in cached["options"]
                    if not (set(o.get("providers") or ()) & set(stack))]
            return {**cached, "options": opts, "cached": True}
        self.expansions += 1
        opts = []
        base = B.base_options(goal, side, owner_card, self.meta,
                              supplied_by_us=supplied_by_us)
        if base:
            for o in base:
                o = dict(o)
                o.setdefault("satisfied", o["status"] != "partial")
                o.setdefault("goal", B.goal_brief(goal))
                o["side"] = side
                o["depth"] = abs_depth
                o.setdefault("children", [])
                o.setdefault("subgoals", [])
                o.setdefault("provider", None)
                o.setdefault("providers", [])
                o.setdefault("unresolved", list(o["metrics"].get("unresolved")))
                opts.append(o)
        if (goal.get("kind") == "exists_card" and not goal.get("negated")
                and not base):
            for o in K.exists_presence_options(goal, side, abs_depth):
                o.setdefault("satisfied", True)
                o.setdefault("goal", B.goal_brief(goal))
                o["side"] = side
                opts.append(o)
        if supplied_by_us and goal.get("kind") == "self_location":
            locs = [str(x).replace("LOCATION_", "") for x in
                    goal.get("locations") or ()]
            if set(locs) & set(supplied_locs or ()):
                o = {"status": "base", "satisfied": True,
                     "goal": B.goal_brief(goal), "side": side,
                     "depth": abs_depth, "assumption": "placed_by_transform",
                     "metrics": B._m("placed_by_transform"),
                     "children": [], "subgoals": [], "provider": None,
                     "providers": [], "unresolved": [],
                     "goal_key": B.goal_key(goal)}
                opts.insert(0, o)
        prov_opts = []
        k = goal.get("kind")
        base_sat = any(o.get("status") == "base" and o.get("satisfied", True)
                       for o in opts)
        ev_cov = True
        if k == "event_any":
            evs = {e for e in (goal.get("events") or ()) if isinstance(e, str)}
            ev_cov = len(base or ()) >= len(evs) and bool(evs)
        elif k == "event":
            ev_cov = bool(base)
        if depth_left >= 1:
            if k in ("event", "event_any"):
                if not (base_sat and ev_cov):
                    prov_opts = K.event_options(
                        self, goal, side, depth_left, owner_card, abs_depth,
                        stack, root_goal)
            elif k == "exists_card":
                prov_opts = K.exists_options(self, goal, side, depth_left,
                                             owner_card, abs_depth, stack,
                                             root_goal)
            elif k == "self_location":
                prov_opts = K.selfloc_options(self, goal, side, depth_left,
                                              owner_card, abs_depth, stack,
                                              root_goal)
            elif k == "trap_ready":
                prov_opts = K.trap_options(self, goal, side, depth_left,
                                           owner_card, abs_depth, stack,
                                           root_goal)
            elif k == "cost":
                prov_opts = K.cost_options(self, goal, side, depth_left,
                                           owner_card, abs_depth, stack,
                                           root_goal)
        opts.extend(prov_opts)
        n_raw = len(opts)
        # dedupe by option signature
        seen, uniq = set(), []
        for o in opts:
            sig = (o.get("status"), o.get("assumption"),
                   json.dumps(o.get("provider"), sort_keys=True, default=str),
                   o.get("card_id"), json.dumps(o.get("transform"),
                                                sort_keys=True, default=str),
                   tuple(sorted(o.get("providers") or ())))
            if sig in seen:
                continue
            seen.add(sig)
            uniq.append(o)
        uniq.sort(key=_rank_option)
        dropped = max(0, len(uniq) - self.max_options)
        if dropped:
            self.truncated["max_options"] += dropped
        kept, seen_pk = [], set()
        for o in uniq:
            p = o.get("provider") or {}
            pk = p.get("card_id") or o.get("card_id") or \
                o.get("assumption") or o.get("status")
            if pk in seen_pk:
                continue
            seen_pk.add(pk)
            kept.append(o)
            if len(kept) >= self.max_options:
                break
        if len(kept) < self.max_options:
            for o in uniq:
                if o not in kept:
                    kept.append(o)
                    if len(kept) >= self.max_options:
                        break
        kept = kept[:self.max_options]
        reason = None
        if not kept:
            reason = ("budget" if self.budget_exhausted else
                      "depth_exhausted" if depth_left == 0 else "no_option")
        res = {"options": kept, "reason": reason, "n_raw": n_raw,
               "n_dropped": dropped, "providers": len(prov_opts),
               "goal_key": key[0]}
        if self.budget_exhausted:
            self.incomplete["budget"] += 1
        self._memo[key] = res
        return res

