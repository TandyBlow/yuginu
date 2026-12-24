"""Exact opening-hand coverage for tactic constraints (hand_size=6)."""
import math
import time
from collections import defaultdict

from .coverage_match import _match_items

COMB = [[math.comb(x, h) for h in range(7)] for x in range(61)]


def _norm_deck(deck_counts):
    return {int(k): int(v) for k, v in dict(deck_counts).items()
            if int(v) > 0}


def _all_refs(tactics):
    hand_codes, role_sets = set(), []
    seen_roles = set()
    for t in tactics:
        for cl in t.get("clauses") or [t]:
            hand_codes |= {int(c) for c in (cl.get("hand_min") or {})}
            hand_codes |= {int(c) for c in (cl.get("deck_min") or {})}
            for g in list(cl.get("hand_roles") or []) + list(
                    cl.get("generic_costs") or []):
                if g.get("any"):
                    continue
                r = frozenset(int(x) for x in (g.get("eligible") or ()))
                if r not in seen_roles:
                    seen_roles.add(r)
                    role_sets.append(r)
    return hand_codes, role_sets


class CoverageEngine:
    def __init__(self, tactics, hand_size=6, include_random=False,
                 extra_codes=None):
        self.tactics = list(tactics)
        self.hand_size = int(hand_size)
        self.include_random = bool(include_random)
        self.hand_codes, self.role_sets = _all_refs(self.tactics)
        self.hand_codes |= set(int(c) for c in (extra_codes or ()))

    def active_tactics(self, extra_counts=None):
        out = []
        for t in self.tactics:
            if t.get("random_required") and not self.include_random:
                continue
            if t.get("extra_min") and any(
                    int((extra_counts or {}).get(int(c), 0)) < int(n)
                    for c, n in t["extra_min"].items()):
                continue
            out.append(t)
        return out

    def prepare(self, deck_counts, extra_counts=None):
        d = _norm_deck(deck_counts)
        tactics = self.active_tactics(extra_counts)
        indiv = sorted(c for c in self.hand_codes if d.get(c, 0) > 0)
        indiv_set = set(indiv)
        buckets = defaultdict(int)
        for c in sorted(d):
            if c in indiv_set:
                continue
            sig = tuple(i for i, r in enumerate(self.role_sets) if c in r)
            buckets[sig] += d[c]
        bsigns = sorted(buckets)
        items = [("i", c, d[c]) for c in indiv] + [
            ("b", sig, buckets[sig]) for sig in bsigns]
        code_idx = {c: i for i, c in enumerate(indiv)}
        role_items = {}
        for ridx, r in enumerate(self.role_sets):
            elig = []
            for i, (kind, key, _n) in enumerate(items):
                if kind == "i" and key in r:
                    elig.append(i)
                elif kind == "b" and key and all(
                        self.role_sets[rj] <= r for rj in key):
                    elig.append(i)
            role_items[ridx] = elig
        comp_tactics = []
        for t in tactics:
            comps = []
            for cl in t.get("clauses") or [t]:
                needs = []
                raw = list(cl.get("hand_roles") or []) + list(
                    cl.get("generic_costs") or [])
                for g in raw:
                    need = int(g.get("need", 1))
                    if g.get("any"):
                        for _ in range(need):
                            needs.append({"any": True})
                    else:
                        r = frozenset(int(x) for x in (g.get("eligible") or ()))
                        ridx = self.role_sets.index(r)
                        for _ in range(need):
                            needs.append({"elig_idx": role_items[ridx]})
                hmin = {int(c): int(n) for c, n in
                        (cl.get("hand_min") or {}).items() if int(n) > 0}
                hmin_idx = {code_idx[c]: n for c, n in hmin.items()
                            if c in code_idx}
                missing = any(c not in code_idx for c in hmin)
                comps.append({
                    "hmin": hmin, "hmin_idx": hmin_idx,
                    "dmin": [(int(c), int(n)) for c, n in
                             (cl.get("deck_min") or {}).items() if int(n) > 0],
                    "needs": needs,
                    "static_false": bool(cl.get("static_false")) or missing,
                })
            comp_tactics.append(comps)
        return {"deck": d, "indiv": indiv, "bsigns": bsigns,
                "items": items, "code_idx": code_idx,
                "tactics": tactics, "comp": comp_tactics}

    def evaluate(self, deck_counts, extra_counts=None, per_tactic=False,
                 fixed_hand=None):
        t0 = time.perf_counter()
        p = self.prepare(deck_counts, extra_counts)
        d, items, comp = p["deck"], p["items"], p["comp"]
        fixed_hand = {int(k): int(v) for k, v in (fixed_hand or {}).items()}
        n_t = len(comp)
        total = sum(d.values())
        denom = COMB[total][self.hand_size]
        hs = self.hand_size
        hcounts = [0] * len(items)
        hbycode = {}
        num = 0
        per = [0] * n_t if per_tactic else None
        profiles = 0

        def clause_ok(cl):
            if cl["static_false"]:
                return False
            for idx, n in cl["hmin_idx"].items():
                if hcounts[idx] < n:
                    return False
            for c, n in cl["dmin"]:
                if d.get(c, 0) - hbycode.get(c, 0) < n:
                    return False
            needs = cl["needs"]
            if not needs:
                return True
            avail = {}
            for i, cnt in enumerate(hcounts):
                if cnt > 0:
                    left = cnt - cl["hmin_idx"].get(i, 0)
                    if left > 0:
                        avail[i] = left
            return _match_items(needs, avail)

        def rec(i, left, weight):
            nonlocal num, profiles
            if i == len(items):
                if left != 0:
                    return
                profiles += 1
                hit = False
                for ti, comps in enumerate(comp):
                    ok = False
                    for cl in comps:
                        if clause_ok(cl):
                            ok = True
                            break
                    if ok:
                        hit = True
                        if per_tactic:
                            per[ti] += weight
                if hit:
                    num += weight
                return
            kind, key, x = items[i]
            h_range = range(min(x, left) + 1)
            if kind == "i" and key in fixed_hand:
                fk = fixed_hand[key]
                h_range = [fk] if 0 <= fk <= min(x, left) else []
            for h in h_range:
                if h:
                    hcounts[i] = h
                    if kind == "i":
                        hbycode[key] = h
                rec(i + 1, left - h, weight * COMB[x][h])
                if h:
                    hcounts[i] = 0
                    if kind == "i":
                        hbycode.pop(key, None)

        rec(0, hs, 1)
        out = {"numerator": int(num), "denominator": int(denom),
               "probability": num / denom if denom else 0.0,
               "percent": round(100.0 * num / denom, 6) if denom else 0.0,
               "profiles": profiles, "tactics": n_t,
               "elapsed_sec": round(time.perf_counter() - t0, 5),
               "items": len(items)}
        if per_tactic:
            out["per_tactic"] = {
                (t.get("tactic_id") or str(i)):
                    {"numerator": int(per[i]),
                     "probability": per[i] / denom if denom else 0.0}
                for i, t in enumerate(p["tactics"])}
        return out


def coverage_for_deck(tactics, deck_counts, extra_counts=None,
                      hand_size=6, per_tactic=False, include_random=False):
    return CoverageEngine(tactics, hand_size=hand_size,
                          include_random=include_random).evaluate(
        deck_counts, extra_counts=extra_counts, per_tactic=per_tactic)
