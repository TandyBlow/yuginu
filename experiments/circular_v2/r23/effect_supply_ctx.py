"""Mutable builder state for supply normalization."""


class _Builder:
    def __init__(self, meta):
        self.meta = meta
        self.supplies = []
        self.unmodeled = []
        self.used = set()
        self.fresh_meta = {
            "exists": [dict(x) for x in meta["exists"]],
            "cost_atoms": meta["cost_atoms"],
        }
        for x in self.fresh_meta["exists"]:
            x["_used"] = False
        self.seen_supply = set()

    def add(self, sup):
        key = (sup["kind"], str(sup.get("filter")),
               tuple(sup.get("zones") or ()), sup.get("owner"),
               sup.get("count"), sup.get("alt"))
        if key in self.seen_supply:
            return
        self.seen_supply.add(key)
        self.supplies.append(sup)

    def mark(self, ex):
        if ex is not None:
            ex["_used"] = True
            self.used.add(ex["i"])
