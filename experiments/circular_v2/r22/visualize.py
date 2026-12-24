"""Generate self-contained Chinese HTML visualizations for three decks."""
import json
from pathlib import Path

from . import card_meta as CM
from . import decks_map as DM
from . import paths
from ..r16 import decks as DK


def _res_label(r):
    name = r.get("name") or (CM.name(r.get("code")) if r.get("code")
                             else "")
    return {
        "kind": r.get("kind"), "zone": r.get("zone"),
        "code": r.get("code"), "name": name,
        "patterns": r.get("patterns") or [],
        "count": r.get("count") or 1,
        "absorb_effect": bool(r.get("absorb_effect")),
        "desc": r.get("desc_text") or "",
        "material_rule": r.get("material_rule"),
        "consume": r.get("consume"),
        "key": r.get("key"),
        "value": r.get("value"),
        "absent": bool(r.get("absent")),
    }


def _tactic_row(t, gc, ge=None):
    sup = t.get("support") or []
    seeds = sorted({s.get("seed") for s in sup
                    if isinstance(s, dict) and s.get("seed") is not None})
    ge = ge or {}
    return {
        "id": t["id"], "stage": t.get("stage") or [],
        "inputs": ge.get("inputs") or [],
        "outputs": ge.get("outputs") or [],
        "root_safe": bool(t.get("root_safe")),
        "n_sources": t.get("n_sources"), "n_win": t.get("n_win_sources"),
        "n_fail": t.get("n_fail_sources"), "support_seeds": seeds,
        "source": t.get("source"),
        "P": [_res_label(r) for r in t.get("P") or []],
        "C": [_res_label(r) for r in t.get("C") or []],
        "O": [_res_label(r) for r in t.get("O") or []],
        "R": [_res_label(r) for r in t.get("R") or []],
        "B": t.get("B") or [],
        "n_ops": len(t.get("ops") or []),
        "op_labels": [o.get("label") or o.get("type")
                      for o in (t.get("ops") or [])[:12]],
        "verification": t.get("verification") or {},
        "conservation": (gc.get(t["id"]) or {}),
        "context_start": t.get("context_start"),
        "windows": t.get("windows") or [],
    }


def build_data(tag):
    db = json.loads((paths.OUT / "db" / f"{tag}.json").read_text(
        encoding="utf-8"))
    gr = json.loads((paths.OUT / f"graph_{tag}.json").read_text(
        encoding="utf-8"))
    yd = DK.parse_ydk(str(DM.DECKS[tag]["deck"]))
    main, extra = yd.get("main") or [], yd.get("extra") or []
    eqp = paths.OUT / f"equivalence_{tag}.json"
    eq = json.loads(eqp.read_text(encoding="utf-8")) if eqp.exists() else {}
    dap = paths.OUT / f"deck_analysis_{tag}.json"
    da = json.loads(dap.read_text(encoding="utf-8")) if dap.exists() else {}
    codes = []
    for c in main + extra:
        if c not in codes:
            codes.append(c)
    for t in db.get("tactics") or []:
        for r in list(t.get("P") or []) + list(t.get("C") or []) + \
                list(t.get("O") or []):
            c = r.get("code")
            if c and c not in codes:
                codes.append(c)
    cards = {}
    for c in codes:
        m = CM.meta(c)
        fl = CM.type_flags(c)
        cards[str(c)] = {
            "code": c, "name": CM.name(c),
            "desc": m.get("desc") or "",
            "copies": main.count(c) + extra.count(c),
            "in_main": c in main, "in_extra": c in extra,
            "kind": ("额外" if CM.is_extra_deck(c) else
                     "主卡组" if c in main else "引用"),
            "type_flags": [k for k, v in fl.items() if v],
            "level": m.get("level"), "atk": m.get("atk"),
            "def": m.get("def"), "race": m.get("race_name"),
            "attr": m.get("attr_name"),
        }
    gc = {e["id"]: e.get("conservation") for e in gr.get("edges") or []}
    ge = {e["id"]: e for e in gr.get("edges") or []}
    edges = [_tactic_row(t, gc, ge.get(t["id"]))
             for t in db.get("tactics") or []]
    classes = []
    for i, cl in enumerate(eq.get("classes") or []):
        classes.append({"id": i, "category": cl.get("category"),
                        "cards": cl.get("cards"), "names": cl.get("names"),
                        "matched_requirements": cl.get("matched_requirements"),
                        "total_generic_requirements":
                        cl.get("total_generic_requirements")})
    examples = []
    example_edges = []
    win_artifact = paths.OUT / "zhanji_composed_win.json"
    if tag == "zhanji" and win_artifact.exists():
        wa = json.loads(win_artifact.read_text(encoding="utf-8"))
        ex = wa.get("result") if isinstance(wa.get("result"), dict) else wa
        steps = ex.get("steps") or wa.get("steps") or []
        for s in steps:
            sup_tags = s.get("support_tags") or []
            seeds = sorted({int(x.split(":")[1]) for x in sup_tags
                            if ":" in str(x)})
            ins = s.get("inputs") or []
            row = {
                "id": s.get("tactic_id"),
                "stage": s.get("stage") or [], "root_safe": True,
                "n_sources": len(sup_tags), "n_win": len(sup_tags),
                "n_fail": 0, "support_seeds": seeds,
                "source": s.get("source"),
                "P": [_res_label(r) for r in ins
                      if not r.get("consume")],
                "C": [_res_label(r) for r in ins if r.get("consume")],
                "O": [_res_label(r) for r in (s.get("outputs") or [])],
                "R": [_res_label(r) for r in
                      (s.get("restrictions") or [])],
                "inputs": [], "outputs": [],
                "B": [], "n_ops": len(s.get("ops") or []),
                "op_labels": [o.get("label") or o.get("type")
                              for o in (s.get("ops") or [])[:12]],
                "verification": {"engine_replay": True,
                                 "verified": (ex.get("execution") or {})
                                 .get("verified")},
                "conservation": {}, "context_start": None,
                "windows": [],
            }
            example_edges.append(row)
            examples.append({
                "type": "composed_win_step", "seed": 14003,
                "tactic_id": s.get("tactic_id"), "support_seeds": seeds,
                "n_sources": len(sup_tags),
                "execution": (ex.get("execution") or {}).get("verified"),
            })
    for t in (db.get("tactics") or []):
        if (t.get("n_win_sources") or 0) > 0 and t.get("root_safe"):
            examples.append({
                "type": "winning_trajectory_tactic",
                "seed": ((t.get("support") or [{}])[0]).get("seed")
                if t.get("support") else None,
                "tactic_id": t["id"],
                "win_seeds": sorted({s.get("seed") for s in
                                     (t.get("support") or [])
                                     if s.get("win")}),
            })
            if len(examples) >= 25:
                break
    return {
        "deck": tag, "label": DM.DECKS[tag]["label"],
        "deck_file": paths.rel_path(DM.DECKS[tag]["deck"]),
        "opp_file": paths.rel_path(DM.DECKS[tag]["opp"]),
        "meta": db.get("meta") or {}, "stats": db.get("stats") or {},
        "graph_stats": gr.get("stats") or {},
        "nodes": gr.get("nodes") or [],
        "cards": cards, "edges": edges,
        "example_edges": example_edges,
        "deck_analysis": {k: v for k, v in da.items()
                          if k not in ("substitutes",)},
        "classes": classes,
        "examples": examples,
        "seed_summaries": [
            {"seed": s.get("seed"), "win": s.get("win"),
             "nodes_used": s.get("nodes_used")}
            for s in (db.get("seeds") or [])],
    }


HTML = (Path(__file__).resolve().parent / "visual_template.html").read_text(encoding="utf-8")




def generate(tag):
    data = build_data(tag)
    blob = json.dumps(data, ensure_ascii=False, default=str)
    blob = blob.replace("</", "<\\/")
    html = HTML.replace("__TITLE__", data["label"]).replace("__DATA__",
                                                            blob)
    p = paths.OUT / f"visual_{tag}.html"
    p.write_text(html, encoding="utf-8")
    return p


if __name__ == "__main__":
    for t in ("zhanji", "yaosheng", "hero"):
        print(generate(t))
