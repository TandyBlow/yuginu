"""P9 real disruption windows: Ash/Veiler/Imperm on Fiendsmith and Musket."""
import json

from experiments.circular_v2.r25102 import interrupt_engine as IE
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import musket_column as MC
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

TRAPS = {"ash": 14558127, "veiler": 97268402, "imperm": 10045474}


def _p0_case(vkey, hkey):
    p = P.OUT.parent / "r2512_results" / "cache" / "p0" / "strict" / vkey / (
        hkey + ".json")
    d = json.loads(p.read_text(encoding="utf-8"))
    rid = next((r for r, e in (d.get("engine") or {}).items()
                if e.get("ok")), None)
    if rid is None:
        return None
    fill = RT.fillers("A")
    deck = RT.vector_deck(K.vec_from_key(vkey), fill=fill,
                          extra_variant="loose")
    hand = RT.make_hand(K.vec_from_key(hkey), fill)
    return {"kind": "p0", "vkey": vkey, "hkey": hkey, "deck": deck,
            "hand": hand, "route": d["routes"][rid], "route_id": rid}


def _musket_case():
    deck = RT.build_legal_deck(
        {MC.HOST: 3, MC.TRAP: 3, 5230799: 2, K.COMPONENTS[0]: 1},
        list(K.EXTRA_FS_NEC))
    hand = RT.hand_with([MC.HOST, MC.TRAP], "A")
    route = {"steps": [
        {"op": "normal_summon", "card": MC.HOST},
        {"op": "activate", "card": MC.TRAP, "effect": "e1",
         "targets": [89631139]},
        {"op": "trigger", "card": MC.HOST, "effect": "e2"},
    ]}
    return {"kind": "musket", "deck": deck, "hand": hand, "route": route}


def _scan(case):
    out = {}
    for name, cid in TRAPS.items():
        r = IE.probe_trap(case["deck"], case["hand"], case["route"], cid,
                          activate_index=None, max_prompts=200)
        offers = [{"offer_index": o.get("offer_index"),
                   "prompt": o.get("prompt"), "label": o.get("label"),
                   "self_idx": o.get("self_idx"),
                   "step": o.get("step")} for o in (r.get("offers") or [])]
        rows = []
        for i in range(min(3, len(offers))):
            rr = IE.probe_trap(case["deck"], case["hand"], case["route"],
                               cid, activate_index=i, max_prompts=200)
            post = (rr.get("post_zones") or {}).get("0") or {}
            rows.append({
                "offer_index": i, "ok": bool(rr.get("ok")),
                "activated": bool(rr.get("activated")),
                "post_zones": {k: post.get(k) for k in
                               ("hand", "mzone", "szone", "grave", "removed")},
                "post_prompt": rr.get("post_prompt"),
                "mismatch": rr.get("mismatch"),
                "post_meta": rr.get("post_meta"),
                "core_errors": rr.get("core_errors")})
        out[name] = {"ok": bool(r.get("ok")), "offers": offers,
                     "injections": rows,
                     "mismatch": r.get("mismatch")}
    return out


def run():
    P.utf8_stdio()
    P.ensure()
    cases = {}
    c1 = _p0_case("1111", "0011")
    if c1:
        cases["fiendsmith_1111_hand0011"] = _scan(c1)
    c2 = _p0_case("3311", "1111")
    if c2:
        cases["fiendsmith_3311_hand1111"] = _scan(c2)
    cases["musket_normal_trap"] = _scan(_musket_case())
    doc = {"traps": TRAPS, "cases": cases,
           "notes": "each scan and injection starts from the same initial "
                    "hand; paid resources/used normal summon are never "
                    "restored; post zones are captured directly from ocgcore"}
    P.write_json("disruption.json", doc)
    return doc


if __name__ == "__main__":
    run()
