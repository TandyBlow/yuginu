"""Replay helpers and 天救龙 window detection."""
import re

from ..replay import entry_to_choice, prompt_hash
from .continuation import Driver, _pref_choice
from .tianjiulong_extra import TJ


def _label_code(label):
    for p in label.split(":")[1:]:
        if p.startswith("c") and p[1:].isdigit():
            return int(p[1:])
    m = re.search(r"c(\d+)", label)
    return int(m.group(1)) if m else None


def _has_tj(raw):
    return any(f"c{TJ}" in c["label"] for c in (raw or ()))


def replay_to_window(prefix, spec, stop_idx, root, corpus, decline_all=False):
    drv = Driver(spec, root, corpus)
    windows = []
    for idx, ent in enumerate(prefix):
        matched = False
        for _ in range(10):
            if drv.ev["kind"] != "prompt":
                return drv, windows, {"ok": False, "reason": "ended",
                                      "step": idx}
            p = drv.ev["prompt"]
            raw, err = drv.raw()
            if err:
                return drv, windows, {"ok": False, "reason": "unsupported",
                                      "step": idx, "error": err}
            if p.get("player") == drv.opponent and _has_tj(raw):
                if stop_idx == idx:
                    return drv, windows, {"ok": True, "step": idx,
                                          "prompt": p["name"],
                                          "labels": [c["label"] for c in raw]}
                if decline_all or stop_idx is not None and idx < stop_idx:
                    windows.append({"step": idx, "prompt": p["name"],
                                    "labels": [c["label"] for c in raw],
                                    "state": drv.session.snapshot2()})
                    drv.respond(_pref_choice(raw) or raw[0], "decline_tj")
                    if ent.get("pt") == p["name"] and \
                            str(ent.get("label", "")) in (
                                "no_chain", "no:", "cancel", "finish", "no",
                                "to_ep", "to_bp"):
                        matched = True
                        break
                    continue
            if ent.get("pt") == p["name"] and ent.get("ph") == prompt_hash(p):
                drv.respond(entry_to_choice(ent), "replay")
                matched = True
                break
            if p.get("player") == drv.opponent:
                ch = _pref_choice(raw) or raw[0]
                drv.respond(ch, "opp_pass")
                if ent.get("pt") == p["name"] and str(
                        ent.get("label", "")) in ("no_chain", "no:", "cancel",
                                                 "finish", "no", "to_ep", "to_bp"):
                    matched = True
                    break
                continue
            return drv, windows, {"ok": False, "reason": "prompt_mismatch",
                                  "step": idx, "expected": ent.get("pt"),
                                  "got": p["name"]}
        if not matched:
            return drv, windows, {"ok": False, "reason": "not_matched",
                                  "step": idx}
    return drv, windows, {"ok": True, "step": len(prefix)}


def _choose_reveal(raw, selected, k):
    picks = [c for c in raw if c["label"].startswith("unselect_pick:")]
    if len(selected) < k:
        for c in picks:
            code = _label_code(c["label"])
            if code not in selected:
                selected.append(code)
                return c, code
    fin = next((c for c in raw if c["label"] == "finish"), None)
    return (fin or raw[0]), None
