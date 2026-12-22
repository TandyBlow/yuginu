"""Semantic route operation executors over the real engine driver."""
from ..r6.continuation_util import _pref_choice
from .route_errors import RouteStepError, _labels
from .route_step_place import RoutePlaceMixin


class StepExecutor(RoutePlaceMixin):
    def __init__(self, driver):
        self.drv = driver
        self.step_index = 0

    def _raw(self):
        raw, err = self.drv.raw()
        if err:
            raise RouteStepError(f"unsupported prompt: {err}", "protocol_decode_error",
                                 {"error": err})
        return raw

    def expect(self, ptype, pred, note, max_steps=100):
        for _ in range(max_steps):
            if self.drv.ev["kind"] != "prompt":
                raise RouteStepError(
                    f"duel ended before {note}", "route_description_missing_condition",
                    {"expected": ptype, "note": note})
            p = self.drv.ev["prompt"]
            raw = self._raw()
            if p.get("player") != self.drv.self_player:
                self.drv.set_current_raw(raw)
                self.drv.capture(_pref_choice(raw) or raw[0], "opponent_pass")
                continue
            if len(raw) == 1:
                self.drv.set_current_raw(raw)
                self.drv.capture(raw[0], f"{note} [auto]")
                continue
            if p["name"] == ptype and any(pred(c["label"], p) for c in raw):
                hit = next(c for c in raw if pred(c["label"], p))
                self.drv.set_current_raw(raw)
                self.drv.capture(hit, note)
                return hit
            if p["name"] == "SELECT_CHAIN" and any(c["label"] == "no_chain" for c in raw):
                ch = next(c for c in raw if c["label"] == "no_chain")
                self.drv.set_current_raw(raw)
                self.drv.capture(ch, "pass_chain")
                continue
            raise RouteStepError(
                f"cannot find {note} at {p['name']}",
                "legal_action_generation_omission",
                {"expected_prompt": ptype, "actual_prompt": p["name"],
                 "available": _labels(raw), "note": note})
        raise RouteStepError(f"too many auto steps before {note}",
                             "route_description_missing_condition")

    def expect_label(self, pred, note, max_steps=100):
        for _ in range(max_steps):
            if self.drv.ev["kind"] != "prompt":
                raise RouteStepError(f"duel ended before {note}",
                                     "route_description_missing_condition")
            p = self.drv.ev["prompt"]
            raw = self._raw()
            if p.get("player") != self.drv.self_player:
                self.drv.set_current_raw(raw)
                self.drv.capture(_pref_choice(raw) or raw[0], "opponent_pass")
                continue
            if len(raw) == 1:
                self.drv.set_current_raw(raw)
                self.drv.capture(raw[0], f"{note} [auto]")
                continue
            hit = [c for c in raw if pred(c["label"], p)]
            if hit:
                self.drv.set_current_raw(raw)
                self.drv.capture(hit[0], note)
                return hit[0]
            if p["name"] == "SELECT_CHAIN" and any(c["label"] == "no_chain" for c in raw):
                self.drv.set_current_raw(raw)
                self.drv.capture(next(c for c in raw if c["label"] == "no_chain"),
                                 "pass_chain")
                continue
            raise RouteStepError(
                f"cannot find {note} at {p['name']}",
                "legal_action_generation_omission",
                {"actual_prompt": p["name"], "available": _labels(raw),
                 "note": note})
        raise RouteStepError(f"too many auto steps before {note}",
                             "route_description_missing_condition")

    def maybe(self, ptype, pred, note):
        if not self.drv.settle_auto():
            return None
        p = self.drv.ev["prompt"]
        raw = self._raw()
        if p.get("player") != self.drv.self_player:
            return None
        if p["name"] == ptype and any(pred(c["label"], p) for c in raw):
            hit = next(c for c in raw if pred(c["label"], p))
            self.drv.set_current_raw(raw)
            self.drv.capture(hit, note)
            return hit
        return None

    def pick_card(self, code_sub, note):
        token = f"c{code_sub}" if isinstance(code_sub, int) else str(code_sub)
        for _ in range(100):
            if self.drv.ev["kind"] == "prompt":
                p = self.drv.ev["prompt"]
                if p.get("player") == self.drv.self_player and p["name"] == "SELECT_CARD":
                    raw = self._raw()
                    hit = [c for c in raw if token in c["label"]]
                    if hit:
                        self.drv.set_current_raw(raw)
                        self.drv.capture(hit[0], note)
                        return hit[0]
                    if len(raw) == 1:
                        self.drv.set_current_raw(raw)
                        self.drv.capture(raw[0], note)
                        return raw[0]
                    raise RouteStepError(
                        f"card {code_sub} not offered for {note}",
                        "effect_recognition_error",
                        {"available": _labels(raw), "note": note})
            n0 = len(self.drv.records)
            if not self.drv.settle_auto():
                raise RouteStepError(f"duel ended before {note}",
                                     "route_description_missing_condition")
            for rec in self.drv.records[n0:]:
                if rec["prompt"] == "SELECT_CARD" and token in rec["chosen"]["label"]:
                    return None
            p = self.drv.ev["prompt"]
            raw = self._raw()
            if p["name"] == "SELECT_CARD":
                hit = [c for c in raw if token in c["label"]]
                if hit:
                    self.drv.set_current_raw(raw)
                    self.drv.capture(hit[0], note)
                    return hit[0]
                if len(raw) == 1:
                    self.drv.set_current_raw(raw)
                    self.drv.capture(raw[0], note)
                    return raw[0]
                raise RouteStepError(
                    f"card {code_sub} not offered for {note}",
                    "effect_recognition_error",
                    {"available": _labels(raw), "note": note})
            raise RouteStepError(
                f"unexpected prompt before {note}: {p['name']}",
                "effect_recognition_error",
                {"prompt": p["name"], "available": _labels(raw), "note": note})
        raise RouteStepError(f"too many steps in {note}", "route_description_missing_condition")

    def effectyn_yes(self, code, note):
        return self.expect("SELECT_EFFECTYN",
                           lambda l, p: l.startswith(f"yes:c{code}"), note)

    def yesno_no(self, note):
        return self.expect("SELECT_YESNO", lambda l, p: l.startswith("no"), note)
