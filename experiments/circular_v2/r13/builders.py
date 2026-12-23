"""Mutable partial-plan builder with variable bindings and resource accounting."""
import copy

from .builder_helpers import RankMixin, init_initial


class Builder(RankMixin):
    def __init__(self, cfg, ctx=None):
        self.cfg = cfg
        self.steps = []
        self.bindings = {}
        self.var_roles = {}
        self.initial = init_initial()
        self.givens = []
        self.assumptions = []
        self.unverified = []
        self.open_conditions = []
        self.notes = []
        self.trace = []
        self.turn = 1
        self.side_of = {}            # var -> "self"/"opp" current controller
        self.ns_by_turn = {}
        self.trap_set_turn = {}      # var -> turn when set
        self.chain = []              # step indices in main chain order
        self.orders = []             # (a, b) a before b (same turn)
        self.turn_edges = []         # (a, b) b at least turn(a)+1
        self.provenance = []
        self.counter = 0
        self.closed = False

    def clone(self):
        return copy.deepcopy(self)

    # ---- variables -------------------------------------------------------
    def new_var(self, role):
        self.counter += 1
        v = "%s#%d" % (role, self.counter)
        self.var_roles[v] = role
        return v

    def bind(self, var, card_id):
        card_id = int(card_id)
        cur = self.bindings.get(var)
        if cur is not None and cur != card_id:
            return False
        self.bindings[var] = card_id
        return True

    def resolve(self, ref):
        if isinstance(ref, str) and ref in self.bindings:
            return self.bindings[ref]
        if isinstance(ref, str) and ref not in self.bindings:
            return None
        return int(ref) if ref is not None else None

    def role_of(self, var):
        return self.var_roles.get(var)

    # ---- initial resources ----------------------------------------------
    def hand_count(self):
        return len(self.initial["hand"])

    def add_hand(self, card, purpose=""):
        cid = self.resolve(card)
        if cid is None:
            return False
        if self.hand_count() >= self.cfg.get("max_hand", 5):
            self.notes.append("hand_limit_reached:%s" % purpose)
            return False
        self.initial["hand"].append(cid)
        self.trace.append({"need": "card_in_hand", "card": cid,
                           "purpose": purpose, "rule": "hand_resource"})
        return True

    def add_given(self, side, zone, card, faceup=True, set_flag=False,
                  generic=False, reason=""):
        if side == "self":
            if not self.cfg.get("allow_our_given", False):
                return False
        elif side == "opp":
            if not self.cfg.get("allow_opp_given", False):
                return False
        cid = card if generic else self.resolve(card)
        if cid is None:
            return False
        if generic:
            key = ("our_" if side == "self" else "opp_") + zone.lower()
            self.initial[key].append(
                {"card": "ANY_MONSTER" if zone == "MZONE" else "ANY_CARD",
                 "faceup": faceup, "set": set_flag, "generic": True})
        else:
            key = ("our_" if side == "self" else "opp_") + zone.lower()
            self.initial[key].append({"card": cid, "faceup": faceup,
                                      "set": set_flag})
        self.givens.append({"side": side, "zone": zone, "card": cid,
                            "faceup": faceup, "set": set_flag,
                            "generic": generic, "reason": reason})
        self.trace.append({"need": "initial_field", "side": side,
                           "zone": zone, "card": cid, "rule": "given"})
        return True

    def has_initial(self, side, zone, cid):
        key = ("our_" if side == "self" else "opp_") + zone.lower()
        return any(int(x.get("card")) == int(cid)
                   for x in self.initial.get(key) or ()
                   if not x.get("generic"))

    def seed_initial(self, items):
        for it in items or ():
            side, zone = it["side"], it["zone"]
            entry = {"card": int(it["card"]),
                     "faceup": it.get("faceup", True),
                     "set": it.get("set", False)}
            key = ("our_" if side == "self" else "opp_") + zone.lower()
            self.initial[key].append(entry)
            self.givens.append({"side": side, "zone": zone,
                                "card": entry["card"],
                                "faceup": entry["faceup"],
                                "set": entry["set"], "seed": True})

    # ---- steps -----------------------------------------------------------
    def add_step(self, step):
        sid = "s%d" % len(self.steps)
        step = dict(step)
        step["sid"] = sid
        step.setdefault("turn", self.turn)
        step.setdefault("outcomes", [])
        step.setdefault("prov", {})
        step.setdefault("note", "")
        self.steps.append(step)
        return len(self.steps) - 1

    def step(self, idx):
        return self.steps[idx]

    def add_order(self, a, b, turn_gap=0):
        if a is None or b is None or a == b:
            return
        if turn_gap:
            self.turn_edges.append((a, b, turn_gap))
        else:
            self.orders.append((a, b))

    def bump_turn(self, t):
        if t > self.turn:
            self.turn = t

    def alloc_ns_turn(self):
        if self.cfg.get("ignore_time_constraints"):
            self.ns_by_turn[1] = self.ns_by_turn.get(1, 0) + 1
            return 1
        per = self.cfg.get("max_normal_summons_per_turn", 1)
        for t in range(1, self.cfg["max_turns"] + 1):
            if self.ns_by_turn.get(t, 0) < per:
                self.ns_by_turn[t] = self.ns_by_turn.get(t, 0) + 1
                return t
        return self.cfg["max_turns"] + 1

    def alloc_ns_turn_at(self, turn):
        if self.cfg.get("ignore_time_constraints"):
            self.ns_by_turn[1] = self.ns_by_turn.get(1, 0) + 1
            return turn
        per = self.cfg.get("max_normal_summons_per_turn", 1)
        if self.ns_by_turn.get(turn, 0) < per:
            self.ns_by_turn[turn] = self.ns_by_turn.get(turn, 0) + 1
            return turn
        return None

    def add_step_turn(self, step, turn):
        step["turn"] = turn
        return self.add_step(step)

    def note(self, msg):
        if msg not in self.notes:
            self.notes.append(msg)

    def assume(self, msg):
        if msg not in self.assumptions:
            self.assumptions.append(msg)

    def add_unverified(self, prof, req):
        self.unverified.append({
            "card": prof.get("card"), "effect": prof.get("effect"),
            "kind": req.get("kind"), "span": req.get("span"),
            "rule": req.get("rule")})
