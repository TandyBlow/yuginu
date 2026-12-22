"""Placement/position/material-selection methods for RouteStepExecutor."""
from .route_errors import RouteStepError, _labels


class RoutePlaceMixin:
    def select_materials(self, codes, note):
        need = {int(c) for c in codes}
        for _ in range(40):
            n0 = len(self.drv.records)
            if not self.drv.settle_auto():
                raise RouteStepError(f"duel ended in {note}",
                                     "route_description_missing_condition")
            for rec in self.drv.records[n0:]:
                if rec["prompt"] in ("SELECT_CARD", "SELECT_SUM"):
                    for x in list(need):
                        if f"c{x}" in rec["chosen"]["label"]:
                            need.discard(x)
            if not need:
                return self.drv.records[-1]["chosen"]
            p = self.drv.ev["prompt"]
            raw = self._raw()
            if p["name"] not in ("SELECT_CARD", "SELECT_SUM"):
                raise RouteStepError(
                    f"material prompt missing for {note}: {p['name']}",
                    "effect_recognition_error",
                    {"available": _labels(raw)})
            if p["name"] == "SELECT_SUM":
                hit = [c for c in raw if all(f"c{x}" in c["label"] for x in need)]
                if hit:
                    self.drv.set_current_raw(raw)
                    self.drv.capture(hit[0], note)
                    return hit[0]
                if len(raw) == 1:
                    self.drv.set_current_raw(raw)
                    self.drv.capture(raw[0], note)
                    for x in list(need):
                        if f"c{x}" in raw[0]["label"]:
                            need.discard(x)
                    if not need:
                        return raw[0]
                    continue
                raise RouteStepError(f"no material combo for {note}",
                                     "effect_recognition_error",
                                     {"available": _labels(raw)})
            combos = [c for c in raw if all(f"c{x}" in c["label"] for x in need)]
            if combos:
                self.drv.set_current_raw(raw)
                self.drv.capture(combos[0], note)
                return combos[0]
            for c in raw:
                hit = [x for x in need if f"c{x}" in c["label"]]
                if hit:
                    self.drv.set_current_raw(raw)
                    self.drv.capture(c, note)
                    need.discard(hit[0])
                    break
            else:
                raise RouteStepError(
                    f"no material card in {note}",
                    "effect_recognition_error",
                    {"available": _labels(raw), "needed": sorted(need)})
        raise RouteStepError(f"too many material selections in {note}",
                             "route_description_missing_condition")

    def place(self, policy, note):
        if not self.drv.settle_auto():
            return None
        p = self.drv.ev["prompt"]
        if p["name"] != "SELECT_PLACE":
            return None
        raw = self._raw()

        def zone(label):
            body = label.split(":")[-1]
            parts = body.split(",")[0].split("/")
            return int(parts[1]), int(parts[2]) if len(parts) > 2 else -1

        def ok(label):
            loc, seq = zone(label)
            if policy == "center":
                return loc == 4 and seq == 2
            if policy == "non_center":
                return not (loc == 4 and seq == 2)
            if policy == "szone":
                return loc == 8
            return True

        hit = [c for c in raw if ok(c["label"])]
        if not hit:
            raise RouteStepError(
                f"placement {policy} unavailable for {note}",
                "position_selection_error",
                {"available": _labels(raw), "policy": policy})
        self.drv.set_current_raw(raw)
        self.drv.capture(hit[0], note)
        return hit[0]

    def position(self, note):
        if not self.drv.settle_auto():
            return None
        p = self.drv.ev["prompt"]
        if p["name"] != "SELECT_POSITION":
            return None
        raw = self._raw()
        hit = next((c for c in raw if c["label"] == "position:1"),
                   raw[0] if raw else None)
        if hit is None:
            raise RouteStepError(f"no position choice for {note}",
                                 "position_selection_error")
        self.drv.set_current_raw(raw)
        self.drv.capture(hit, note)
        return hit
