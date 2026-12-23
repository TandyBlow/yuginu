"""Resource-flow simulation of engine-verified abstract plans.

Counts give exact minimum initial hand/deck/extra copies; events carry
synthetic instance ids for per-action input/output provenance.
"""
from collections import Counter, defaultdict, deque

from ..card_data import FILLERS
from ..r8.filters import LOCATION_BITS

FILLER_SET = set(int(x) for x in FILLERS)
INITIAL_LOCS = ("hand", "deck", "extra")


def _loc(x):
    if x is None:
        return None
    s = str(x)
    if s in LOCATION_BITS:
        s = LOCATION_BITS[s]
    s = s.lower().replace("location_", "")
    return {"mzone": "field", "onfield": "field", "hand": "hand",
            "deck": "deck", "extra": "extra", "grave": "grave",
            "removed": "removed", "szone": "szone", "field": "field"}.get(s, s)


class FlowLedger:
    def __init__(self, spec, facts):
        self.spec = spec
        self.facts = facts
        self.seq = 0
        self.initial = {
            "hand": Counter(int(c) for c in spec.get("hand", ())),
            "deck": Counter(int(c) for c in spec.get("deck", ())),
            "extra": Counter(int(c) for c in spec.get("extra", ())),
        }
        self.pools = defaultdict(deque)
        self.next_id = 0
        for loc in INITIAL_LOCS:
            for code, n in sorted(self.initial[loc].items()):
                for _ in range(n):
                    self.pools[(loc, code)].append(self._new_id(loc, code))
        self.consumed = defaultdict(Counter)
        self.returned = defaultdict(Counter)
        self.required = defaultdict(Counter)
        self.events = []
        self.errors = []
        self.field = {}
        self.szone = {}
        self.stock = {"grave": Counter(), "removed": Counter()}
        self.effect_uses = []
        self.normal_rights = 0
        self.generic_costs = []
        self.filler_costs = []

    def _new_id(self, loc, code):
        self.next_id += 1
        return {"id": f"{loc}:{code}:{self.next_id}", "code": int(code),
                "origin": loc, "loc": loc}

    def _take_id(self, loc, code, zone=None):
        code = int(code)
        if loc == "field":
            for s, v in sorted(self.field.items()):
                if v["code"] == code and v["instance"]["loc"] == "field":
                    del self.field[s]
                    return dict(v["instance"])
            inst = self._new_id("synthetic_field", code)
            inst["loc"] = "field"
            return inst
        if loc == "szone":
            for s, v in sorted(self.szone.items()):
                if v["code"] == code:
                    del self.szone[s]
                    return dict(v["instance"])
            inst = self._new_id("synthetic_szone", code)
            inst["loc"] = "szone"
            return inst
        q = self.pools.get((loc, code))
        if q:
            return dict(q.popleft())
        inst = self._new_id("synthetic_" + str(loc), code)
        inst["loc"] = loc
        return inst

    def _put_id(self, loc, code, inst, zone=None):
        code = int(code)
        inst = dict(inst)
        inst["loc"] = loc
        if loc == "field":
            self.field[int(zone if zone is not None else 0)] = {
                "code": code, "instance": inst, "materials": [], "level": None}
        elif loc == "szone":
            self.szone[int(zone if zone is not None else 0)] = {
                "code": code, "instance": inst}
        else:
            self.pools[(loc, code)].append(inst)

    def consume(self, loc, code, step_i, op, role):
        loc = _loc(loc)
        code = int(code)
        if loc in INITIAL_LOCS:
            self.consumed[loc][code] += 1
            self.required[loc][code] = max(
                self.required[loc][code],
                self.consumed[loc][code] - self.returned[loc][code])
        else:
            if loc in self.stock:
                if self.stock[loc][code] <= 0:
                    self.errors.append({"step": step_i, "op": op, "role": role,
                                        "error": "empty_source",
                                        "loc": loc, "code": code})
                else:
                    self.stock[loc][code] -= 1
        inst = self._take_id(loc, code)
        ev = {"step": step_i, "op": op, "role": role, "code": code,
              "from": loc, "to": None, "instance_id": inst["id"],
              "origin": inst.get("origin")}
        self.events.append(ev)
        self.seq += 1
        return inst, ev

    def produce(self, loc, code, inst, zone=None, step=None, op=None,
                role="result", ev=None):
        loc = _loc(loc)
        code = int(code)
        if loc in INITIAL_LOCS:
            self.returned[loc][code] += 1
        elif loc in self.stock:
            self.stock[loc][code] += 1
        self._put_id(loc, code, inst, zone=zone)
        if ev is None:
            ev = {"step": step, "op": op, "role": role, "code": code,
                  "from": None, "to": loc, "instance_id": inst["id"],
                  "origin": inst.get("origin"), "zone": zone}
            self.events.append(ev)
        else:
            ev["to"] = loc
            ev["zone"] = zone
        return ev

    def move(self, loc_from, loc_to, code, step_i, op, role="move",
             zone=None, cost=False):
        if cost and int(code) in FILLER_SET:
            self.filler_costs.append({"step": step_i, "op": op, "code": int(code),
                                      "from": _loc(loc_from)})
        inst, ev = self.consume(loc_from, code, step_i, op, role)
        ev["to"] = _loc(loc_to)
        ev["zone"] = zone
        self.produce(loc_to, code, inst, zone=zone, step=step_i, op=op,
                     role=role, ev=ev)
        return inst, ev

    def detach(self, codes, step_i, op):
        for code in codes or ():
            found = None
            for s, v in sorted(self.field.items()):
                if int(code) in [int(m["code"]) for m in v["materials"]]:
                    found = (s, v)
                    break
            if found is None:
                self.errors.append({"step": step_i, "op": op,
                                    "error": "detach_material_not_found",
                                    "code": int(code)})
                continue
            s, v = found
            inst = next(m for m in v["materials"] if int(m["code"]) == int(code))
            v["materials"].remove(inst)
            ev = {"step": step_i, "op": op, "role": "cost_detach",
                  "code": int(code), "from": "field", "to": "grave",
                  "instance_id": inst["id"], "origin": inst.get("origin")}
            self.events.append(ev)
            self.produce("grave", code, inst, step=step_i, op=op,
                         role="cost_detach", ev=ev)

    def consume_field(self, code, step_i, op, role, zone=None):
        if zone is not None and int(zone) in self.field and \
                int(self.field[int(zone)]["code"]) == int(code):
            v = self.field[int(zone)]
            inst = v["instance"]
            del self.field[int(zone)]
            ev = {"step": step_i, "op": op, "role": role, "code": int(code),
                  "from": "field", "to": None, "instance_id": inst["id"],
                  "origin": inst.get("origin"), "zone": int(zone)}
            self.events.append(ev)
            return inst, ev
        return self.consume("field", code, step_i, op, role)


def simulate(spec, plan, facts):
    from .resource_flow_sim import simulate as _sim
    return _sim(spec, plan, facts)


def summarize(led):
    from .resource_flow_sim import summarize as _sum
    return _sum(led)
