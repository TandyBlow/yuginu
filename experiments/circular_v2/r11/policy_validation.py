"""Validate legal-information policy consistency and no future leakage."""
import copy
import json

from . import common, policies as POL, semantics_r11
from .interference_core import replay


def _hidden_mutate(snap):
    s = copy.deepcopy(snap)
    z1 = s.get("zones", {}).get("1", {})
    hand = z1.get("hand") or []
    for i, c in enumerate(hand):
        c["code"] = 999000 + i
    s["deck_order"] = list(reversed(s.get("deck_order") or []))
    return s


def run(out_dir=None):
    out_dir = out_dir or common.ensure("policies")
    semantics_r11.apply()
    p = common.OUT / "endboards" / "endboards_E.jsonl"
    rec = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
    rp = replay(rec)
    snap = rp["snap"]
    if rp.get("ok"):
        rp["session"].close()
        if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
            rp["corpus"].close()
    mat = json.loads((common.OUT / "interference" / "matrix_r11.json")
                     .read_text(encoding="utf-8"))
    row = next(r for r in mat["rows"] if r.get("baseline_windows"))
    opt_labels = [o["label"] for o in row["baseline_windows"][0]["options"]]
    raw = [{"kind": "i", "value": i, "label": lab}
           for i, lab in enumerate(opt_labels)]
    raw.append({"kind": "i", "value": -1, "label": "no_chain"})
    prompt = {"name": "SELECT_CHAIN", "player": 0}
    pol = POL.ResponsePolicy(mode="first_legal", budget=1)
    c1 = pol(prompt, raw, snap, None, None)
    log1 = POL.public_info_signature(pol.log)
    snap2 = _hidden_mutate(snap)
    pol2 = POL.ResponsePolicy(mode="first_legal", budget=1)
    c2 = pol2(prompt, raw, snap2, None, None)
    log2 = POL.public_info_signature(pol2.log)
    keys = sorted(POL.public_state(snap).keys())
    hidden_keys = ("deck_order", "opp_hand_codes", "opp_hand")
    out = {
        "schema": "r11_policy_validation_v1",
        "endboard_id": rec.get("id"),
        "real_window_options": opt_labels,
        "public_state_keys": keys,
        "hidden_fields_excluded": (keys_in := [k for k in hidden_keys
                                               if k not in keys]),
        "hidden_mutation_consistent": c1 == c2 and log1 == log2,
        "decision_1": c1.get("label"), "decision_2": c2.get("label"),
        "policy_log_1": pol.log, "policy_log_2": pol2.log,
        "no_future_info_check": keys_in == list(hidden_keys),
        "note": "policy decisions use prompt/labels and public_state only; "
                "hidden opp hand codes and deck_order are not read",
    }
    common.write_json(out_dir / "policy_validation.json", out)
    return out


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=1))
