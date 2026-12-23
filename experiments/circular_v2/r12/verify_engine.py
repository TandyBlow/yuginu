"""Directed-state real-ocgcore verification runner for R12 candidates."""
import json
import time

from ..native_duel import DuelSession
from ..choice_filter import prompt_choices
from ..r11.prefix_util import choice_plain
from . import common

_EVENT_KINDS = {"chain_activate", "chain_negated", "chain_solved",
                "chain_end", "move", "summon", "special_summon", "sset",
                "destroy", "damage", "recover", "flip"}


def comp_zone(entries):
    return [{"code": e.get("code"), "pos": e.get("position"),
             "controller": e.get("controller")}
            for e in (entries or ())]


def compact(snap):
    z = snap.get("zones") or {}
    return {
        "turn": snap.get("turn_player"), "phase": snap.get("phase"),
        "lp": snap.get("lp"),
        "chain": [(c.get("code"), c.get("controller"))
                  for c in (snap.get("chain") or ())],
        "zones": {side: {loc: comp_zone(z.get(side, {}).get(loc))
                         for loc in ("hand", "mzone", "szone", "grave",
                                     "removed", "fzone", "extra")}
                  for side in ("0", "1")},
    }


def event_trace(session):
    return [{"kind": e.get("kind"), "code": e.get("code")}
            for e in session.events
            if e.get("kind") in _EVENT_KINDS or e.get("code") is not None]


def zone_codes(snap, side, loc):
    return [x.get("code") for x in
            (snap.get("zones") or {}).get(side, {}).get(loc) or ()]


class Driver:
    def __init__(self, spec, mode="v2"):
        self.spec = spec
        self.session = DuelSession(spec, mode=mode, extended=True)
        self.ev = self.session.advance()
        self.actions = []
        self.step_snaps = []
        self.legal_observed = []

    def run(self, chooser, stop=None, max_prompts=160):
        st = {}
        for i in range(max_prompts):
            p = self.ev.get("prompt")
            if not p:
                break
            raw, err = prompt_choices(p)
            if err or not raw:
                st["prompt_error"] = err or "empty_choices"
                break
            if p.get("name") == "SELECT_CHAIN":
                labs = [str(c.get("label")) for c in raw]
                self.legal_observed.append(
                    {"i": i, "prompt": p.get("name"),
                     "player": p.get("player"),
                     "labels": labs[:40]})
            snap = self.session.snapshot2()
            st["i"] = i
            choice = chooser(p, raw, st, snap)
            if choice is None:
                choice = raw[0]
            self.actions.append({
                "i": i, "prompt": p["name"], "player": p.get("player"),
                "label": choice.get("label"),
                "choice": choice_plain(choice)})
            self.step_snaps.append({"i": i, "label": choice.get("label"),
                                    "snap": compact(snap)})
            self.session.respond(choice)
            self.ev = self.session.advance()
            snap2 = self.session.snapshot2()
            if stop and stop(st, snap2, self.session, i):
                break
        final = self.session.snapshot2()
        return {
            "st": st, "actions": self.actions,
            "step_snaps": self.step_snaps,
            "final": compact(final), "final_raw_zones":
                final.get("zones"),
            "events": event_trace(self.session),
            "legal_observed": self.legal_observed,
            "prompt_count": len(self.actions),
        }

    def close(self):
        self.session.close()


def find(raw, substr=None, prefix=None, exact=None):
    for c in raw:
        lab = str(c.get("label"))
        if exact is not None and lab != exact:
            continue
        if prefix is not None and not lab.startswith(prefix):
            continue
        if substr is not None and substr not in lab:
            continue
        return c
    return None


def no_chain(raw):
    return find(raw, exact="no_chain") or raw[-1]


def replayable(record):
    """Strip bulky snapshots but keep replayable actions + evidence."""
    out = {k: v for k, v in record.items() if k != "step_snaps"}
    out["step_snaps"] = [
        {"i": x["i"], "label": x["label"],
         "chain": x["snap"]["chain"], "lp": x["snap"]["lp"],
         "opp_mzone": [e["code"] for e in x["snap"]["zones"]["1"]["mzone"]],
         "our_mzone": [e["code"] for e in x["snap"]["zones"]["0"]["mzone"]],
         "opp_hand": len(x["snap"]["zones"]["1"]["hand"]),
         "our_szone": [e["code"] for e in x["snap"]["zones"]["0"]["szone"]],
         "our_grave": [e["code"] for e in x["snap"]["zones"]["0"]["grave"]]}
        for x in record.get("step_snaps") or ()]
    return out


def run_scenario(fn):
    t0 = time.perf_counter()
    rec = fn()
    rec["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    return rec
