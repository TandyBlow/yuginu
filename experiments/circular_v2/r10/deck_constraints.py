"""Generic copy-limit / fixed-pool deck constraints."""
from collections import Counter

DEFAULT_MAIN = 40
DEFAULT_EXTRA = 15


class DeckConstraints:
    def __init__(self, main_size=DEFAULT_MAIN, max_copies=3,
                 fixed_cards=None, allowed_pool=None, forbidden_cards=None,
                 card_bounds=None, banlist=None, extra_cards=None,
                 fixed_extra=True, extra_size=DEFAULT_EXTRA,
                 min_copies=None, max_copies_per_card=None):
        self.main_size = int(main_size)
        self.max_copies = int(max_copies)
        self.fixed_cards = {int(k): int(v) for k, v in dict(fixed_cards or {}).items()
                            if int(v) > 0}
        self.allowed_pool = [int(x) for x in (allowed_pool or ())]
        self.forbidden_cards = set(int(x) for x in (forbidden_cards or ()))
        self.card_bounds = {}
        for c, b in dict(card_bounds or {}).items():
            if isinstance(b, dict):
                self.card_bounds[int(c)] = {"min": b.get("min"),
                                            "max": b.get("max")}
            elif isinstance(b, (list, tuple)) and len(b) == 2:
                self.card_bounds[int(c)] = {"min": b[0], "max": b[1]}
            else:
                self.card_bounds[int(c)] = {"min": None, "max": b}
        self.min_copies = {int(k): int(v) for k, v in
                           dict(min_copies or {}).items()}
        self.max_copies_per_card = {int(k): int(v) for k, v in
                                    dict(max_copies_per_card or {}).items()}
        self.banlist = {int(k): int(v) for k, v in dict(banlist or {}).items()}
        self.extra_cards = [int(x) for x in (extra_cards or ())]
        self.fixed_extra = bool(fixed_extra)
        self.extra_size = int(extra_size)
        self._build()

    def _bounds_for(self, code):
        lo = self.min_copies.get(code, 0)
        hi = self.max_copies
        if code in self.max_copies_per_card:
            hi = min(hi, self.max_copies_per_card[code])
        if code in self.card_bounds:
            b = self.card_bounds[code]
            if b.get("min") is not None:
                lo = max(lo, int(b["min"]))
            if b.get("max") is not None:
                hi = min(hi, int(b["max"]))
        if code in self.banlist:
            hi = min(hi, int(self.banlist[code]))
        if code in self.forbidden_cards:
            hi = 0
        return max(0, lo), max(0, hi)

    def _build(self):
        fixed = dict(self.fixed_cards)
        for c in list(fixed):
            if c in self.forbidden_cards:
                raise ValueError(f"fixed card forbidden: {c}")
        if any(v < 0 for v in fixed.values()):
            raise ValueError("negative fixed count")
        for c, n in fixed.items():
            lo, hi = self._bounds_for(c)
            if n < lo or n > hi:
                raise ValueError(f"fixed count out of bounds: {c}={n}")
        pool = sorted(set(self.allowed_pool) |
                      set(self.card_bounds) | set(self.min_copies))
        pool = [c for c in pool if c not in fixed]
        self.variable_codes = []
        self.bounds = {}
        for c in pool:
            lo, hi = self._bounds_for(c)
            if hi <= 0 and lo <= 0:
                continue
            self.variable_codes.append(c)
            self.bounds[c] = (lo, hi)
        self.fixed_total = sum(fixed.values())
        self.variable_sum = self.main_size - self.fixed_total
        lo_sum = sum(self.bounds[c][0] for c in self.variable_codes)
        hi_sum = sum(self.bounds[c][1] for c in self.variable_codes)
        self.feasible = (self.fixed_total <= self.main_size and
                         lo_sum <= self.variable_sum <= hi_sum)
        if self.fixed_extra:
            self._validate_extra()

    def _validate_extra(self):
        ec = Counter(self.extra_cards)
        if len(self.extra_cards) > self.extra_size:
            raise ValueError("extra deck too large")
        for c, n in ec.items():
            if n > self.max_copies:
                raise ValueError(f"extra copy out of range: {c}={n}")

    @classmethod
    def from_partition(cls, part, **kw):
        args = dict(main_size=40, max_copies=3,
                    fixed_cards=part["fixed_counts"],
                    allowed_pool=part["variable_codes"],
                    extra_cards=part.get("extra", []),
                    fixed_extra=True)
        args.update(kw)
        return cls(**args)

    def validate_variable(self, vc):
        vc = {int(k): int(v) for k, v in dict(vc).items()}
        if set(vc) - set(self.variable_codes):
            raise ValueError("unknown variable cards")
        for c in self.variable_codes:
            n = vc.get(c, 0)
            lo, hi = self.bounds[c]
            if n < lo or n > hi:
                raise ValueError(f"variable out of bounds: {c}={n}")
        if sum(vc.values()) != self.variable_sum:
            raise ValueError(f"variable sum {sum(vc.values())} != "
                             f"{self.variable_sum}")
        return vc

    def deck_counts(self, vc):
        vc = self.validate_variable(vc)
        out = Counter(self.fixed_cards)
        out.update(vc)
        out = {int(c): int(n) for c, n in sorted(out.items()) if n > 0}
        if sum(out.values()) != self.main_size:
            raise ValueError("deck size mismatch")
        return out

    def variable_ranges(self):
        return [(c, self.bounds[c][0], self.bounds[c][1])
                for c in self.variable_codes]

    def enumerate_variable_counts(self, limit=None):
        codes = self.variable_codes
        rem_max = [0] * (len(codes) + 1)
        for i in range(len(codes) - 1, -1, -1):
            rem_max[i] = rem_max[i + 1] + self.bounds[codes[i]][1]
        rem_min = [0] * (len(codes) + 1)
        for i in range(len(codes) - 1, -1, -1):
            rem_min[i] = rem_min[i + 1] + self.bounds[codes[i]][0]
        n = 0

        def rec(i, left, acc):
            nonlocal n
            if limit is not None and n >= limit:
                return
            if i == len(codes):
                if left == 0:
                    n += 1
                    yield dict(acc)
                return
            c = codes[i]
            lo, hi = self.bounds[c]
            hi = min(hi, left)
            lo = max(lo, left - rem_max[i + 1])
            if hi < lo:
                return
            for v in range(lo, hi + 1):
                if v:
                    acc[c] = v
                yield from rec(i + 1, left - v, acc)
                if v:
                    del acc[c]

        yield from rec(0, self.variable_sum, {})

    def count_size(self):
        return sum(1 for _ in self.enumerate_variable_counts())

    def feasible_decks(self, limit=None):
        out = []
        for vc in self.enumerate_variable_counts(limit=limit):
            out.append(self.deck_counts(vc))
        return out

    def write_ydk(self, path, vc):
        from pathlib import Path
        from ..r9 import deck_config
        return deck_config.write_ydk(Path(path), self.deck_counts(vc),
                                     self.extra_cards)

    def to_dict(self):
        return {"main_size": self.main_size, "max_copies": self.max_copies,
                "fixed_cards": {str(k): v for k, v in self.fixed_cards.items()},
                "allowed_pool": list(self.allowed_pool),
                "forbidden_cards": sorted(self.forbidden_cards),
                "bounds": {str(c): list(self.bounds[c])
                           for c in self.variable_codes},
                "variable_sum": self.variable_sum,
                "feasible": self.feasible,
                "extra_cards": list(self.extra_cards),
                "fixed_extra": self.fixed_extra}
