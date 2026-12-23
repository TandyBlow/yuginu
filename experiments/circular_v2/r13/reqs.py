"""ReqMixin: generic satisfaction of V2 effect requirements and costs."""
import json

from . import schema
from ..r12 import v2_filters as F


class ReqMixin:

    def profile_of(self, cid, eid):
        key = (int(cid), eid)
        if key not in self._prof:
            self._prof[key] = schema.profile(self.ctx, cid, eid)
        return self._prof[key]

    def meta_matches(self, cid, filt):
        if not filt:
            return True
        return F.match_filter(self.ctx.meta(cid), filt)

    def forbidden_card(self, cid):
        return int(cid) in self.cfg.get("forbidden_cards", set())

    def forbidden_effect(self, cid, eid):
        fe = self.cfg.get("forbidden_effects", set())
        return (int(cid), eid) in fe or (int(cid), "*") in fe

    def _req_groups(self, prof):
        """Merge targeting-side atoms (same call/filter) into OR groups."""
        atoms = list(prof["targets"]) + list(prof["exists"])
        groups, index = [], {}
        for a in atoms:
            if a.get("call") in schema.TARGET_CALLS:
                key = (a.get("call"),
                       tuple(sorted(a.get("locations") or ())),
                       json.dumps(a.get("filter") or {}, sort_keys=True),
                       a.get("min_count"))
                if key in index:
                    index[key].append(a)
                else:
                    index[key] = [a]
                    groups.append(index[key])
            else:
                groups.append([a])
        return groups

    def satisfy_effect_reqs(self, b, prof, target_var=None, purpose=""):
        groups = self._req_groups(prof)
        for nb in self._sat_groups(b, groups, target_var, purpose):
            for nb2 in self._pay_costs(nb, prof, target_var):
                yield nb2

    def _sat_groups(self, b, groups, target_var, purpose):
        if not groups:
            yield b
            return
        g, rest = groups[0], groups[1:]
        for nb in self._sat_group(b, g, target_var, purpose):
            yield from self._sat_groups(nb, rest, target_var, purpose)

    def _sat_group(self, b, group, target_var, purpose):
        tv = b.resolve(target_var) if target_var else None
        seen = set()
        for atom in group:
            self.budget.propagations += 1
            if atom.get("negated"):
                nb = b.clone()
                nb.open_conditions.append({"kind": "negated_exists",
                                           "req": atom, "purpose": purpose})
                if self.cfg.get("allow_open"):
                    yield nb
                continue
            if tv is not None and self._atom_by_target(b, atom, target_var, tv):
                if "target" not in seen:
                    seen.add("target")
                    yield b
                continue
            for nb in self._sat_atom(b, atom, target_var, purpose):
                yield nb

    def _atom_by_target(self, b, atom, target_var, tv):
        locs = set(atom.get("locations") or ())
        if locs and not (locs & {"MZONE", "ONFIELD", "SZONE"}):
            return False
        if not self.meta_matches(tv, atom.get("filter")):
            return False
        want = {"self": "self", "opponent": "opp"}.get(atom.get("owner"))
        cur = b.side_of.get(target_var)
        if want is None or cur is None:
            return True
        return cur == want

    def _sat_atom(self, b, atom, target_var, purpose):
        owner = atom.get("owner")
        locs = set(atom.get("locations") or ())
        filt = atom.get("filter") or {}
        if atom.get("self_card") and owner in ("self", "unknown", None):
            # self-card requirement must be the effect's own card; handled
            # by the caller when relevant.
            nb = b.clone()
            nb.open_conditions.append({"kind": "self_card_exists",
                                       "req": atom, "purpose": purpose})
            if self.cfg.get("allow_open"):
                yield nb
            return
        if owner in ("opponent", "unknown") and (
                locs & {"HAND", "ONFIELD", "MZONE", "SZONE"}):
            if locs & {"MZONE"}:
                for nb in self.ensure_opponent_monster(b):
                    yield nb
                return
            if self.cfg.get("opp_hand", 5) > 0:
                nb = b.clone()
                nb.assume("opponent_initial_hand_%d" % self.cfg["opp_hand"])
                yield nb
            elif self.cfg.get("allow_open"):
                nb = b.clone()
                nb.open_conditions.append({"kind": "opponent_card_exists",
                                           "req": atom})
                yield nb
            return
        if owner == "self" and locs & {"HAND", "DECK"}:
            if b.hand_count() > 0:
                yield b
            elif self.cfg.get("allow_open"):
                nb = b.clone()
                nb.open_conditions.append({"kind": "own_hand_card_exists",
                                           "req": atom})
                yield nb
            return
        if owner == "self" and locs & {"MZONE", "ONFIELD"}:
            for nb in self.ensure_our_monster_any(b, filt):
                yield nb
            return
        nb = b.clone()
        nb.open_conditions.append({"kind": "exists_card", "req": atom,
                                   "purpose": purpose})
        if self.cfg.get("allow_open"):
            yield nb
        elif self.cfg.get("allow_unverified"):
            nb.unverified.append({"kind": "exists_card",
                                  "req_repr": str(atom)[:200]})
            yield nb

    def _pay_costs(self, b, prof, target_var):
        if not prof["costs"]:
            yield b
            return
        nb = b.clone()
        for c in prof["costs"]:
            ck = c.get("cost")
            if ck == "pay_lp":
                nb.note("pay_lp_cost:assumes_LP_enough")
            elif ck == "release" and c.get("self_card"):
                nb.note("release_self_cost:%s" % nb.resolve(prof["card"]))
            elif ck in ("send_self_to_grave", "banish_self"):
                nb.note("%s_cost:%s" % (ck, nb.resolve(prof["card"])))
            elif ck == "discard":
                nb.note("discard_cost:assumes_available")
            elif ck == "send_to_grave" or ck == "release":
                nb.open_conditions.append({"kind": "cost:" + str(ck),
                                           "req": c})
            else:
                nb.open_conditions.append({"kind": "cost:" + str(ck),
                                           "req": c})
        if nb.open_conditions and not (self.cfg.get("allow_open") or
                                       self.cfg.get("allow_unverified")):
            return
        yield nb
