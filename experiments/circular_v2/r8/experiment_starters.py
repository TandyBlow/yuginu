"""Per-starter independent discovery report: initial actions and outcomes."""
import glob
import json
from collections import Counter

from ..choice_filter import p0_legal_choices, prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from . import core
from .semantics import SemanticSource

STARTERS = [13597785, 59581480, 56651978, 64491754, 97556336,
            70488851, 25661743]


def initial_actions(spec, corpus):
    work = resolve_spec(spec, "conservative", False)
    session = DuelSession(work, mode="conservative", corpus=corpus,
                          root=core.find_root(), extended=True,
                          script_source="lua", strict_scripts=False,
                          allow_missing_scripts=True)
    try:
        ev = session.advance()
        if ev.get("kind") != "prompt":
            return {"prompt": ev.get("kind"), "labels": []}
        p = ev["prompt"]
        raw, err = prompt_choices(p)
        if err:
            return {"prompt": p.get("name"), "error": err, "labels": []}
        legal, meta = p0_legal_choices(p, spec)
        return {"prompt": p.get("name"),
                "labels": [c.get("label") for c in legal],
                "blocked": meta.get("blocked")}
    finally:
        session.close()


def _usable_effects(facts, final):
    codes = set()
    for k in ("field_codes", "faceup_szone", "set_szone", "hand_codes",
              "grave"):
        codes.update(int(c) for c in (final.get(k) or ()))
    out = []
    for c in sorted(codes):
        f = facts.get(c) or {}
        if f.get("missing_source"):
            continue
        for e in f.get("effects", ()):
            if e.get("kind") in ("ignition", "quick", "trigger_optional",
                                 "trigger_forced", "activate") and \
                    (e.get("actions") or e.get("level_change")):
                out.append({"code": c, "effect_id": e.get("id"),
                            "kind": e.get("kind"), "event": e.get("event"),
                            "actions": list(e.get("actions") or ())})
    return out


def _read_dir(dname):
    d = core.R8_DIR / "r8_independent" / dname
    if not (d / "summary.json").exists():
        return None
    summary = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    rows = [json.loads(open(p, encoding="utf-8").read())
            for p in sorted(glob.glob(str(d / "targets" / "*.json")))]
    return summary, rows


def run_starters(out_sub="r8_starters"):
    src = SemanticSource("hybrid")
    out = {"schema": "r8_starters_v1", "starters": {}}
    for s in STARTERS:
        spec = core.starter_spec(core.ELF_CAND, s)
        facts = src.load_all(core.semantic_scope(spec))
        dname = (f"elf_{s}" if s != 13597785 else "elf_s12")
        data = _read_dir(dname)
        if s == 13597785:
            d2 = _read_dir("elf_s3")
        else:
            d2 = None
        init = initial_actions(spec, src.corpus)
        rec = {"starter": s, "name": core.card_name(core.load_cards(), s),
               "deck": core.ELF_CAND, "initial_legal_actions": init,
               "summary_dirs": []}
        verified = []
        for dname_i, pair in ((dname, data), ("elf_s3", d2)):
            if pair is None:
                continue
            summary, rows = pair
            rec["summary_dirs"].append({
                "dir": dname_i, "target_count": summary.get("target_count"),
                "outcomes": summary.get("outcome_counts"),
                "elapsed_sec": summary.get("elapsed_sec"),
                "config": summary.get("cfg")})
            for r in rows:
                if r.get("outcome") == "engine_verified":
                    verified.append(r)
        codes = Counter()
        for r in verified:
            for c in r.get("codes") or ():
                codes[int(c)] += 1
        rec["verified_targets"] = [
            {"size": r.get("size"), "codes": r.get("codes"),
             "outcome": r.get("outcome"),
             "steps": (r.get("exec") or {}).get("steps_done"),
             "plan_length": (r.get("exec") or {}).get("plan_length")}
            for r in verified if r.get("size") == 1]
        rec["verified_pairs"] = [
            {"codes": r.get("codes"),
             "steps": (r.get("exec") or {}).get("steps_done")}
            for r in verified if r.get("size") == 2]
        rec["verified_triples"] = [
            {"codes": r.get("codes"),
             "steps": (r.get("exec") or {}).get("steps_done")}
            for r in verified if r.get("size") == 3]
        sz = Counter()
        hands = Counter()
        graves = Counter()
        effects = []
        for r in verified[:8]:
            fin = (r.get("exec") or {}).get("final") or {}
            sz.update(fin.get("faceup_szone") or ())
            sz.update(fin.get("set_szone") or ())
            for c in fin.get("hand_codes") or ():
                if int(c) not in set(core.FILLERS):
                    hands[int(c)] += 1
            graves.update(fin.get("grave") or ())
            effects = _usable_effects(facts, fin)
        rec["co_retained_szone_codes"] = {str(k): v for k, v in sz.items()}
        rec["co_retained_hand_codes"] = {str(k): v for k, v in hands.items()}
        rec["grave_resource_codes"] = {str(k): v for k, v in graves.items()}
        rec["representative_usable_effects"] = effects[:20]
        rec["representative_routes"] = [
            {"codes": r.get("codes"), "goal": r.get("goal"),
             "plan": (r.get("plan") or {}).get("steps") or [],
             "final": (r.get("exec") or {}).get("final")}
            for r in verified[:2]]
        out["starters"][str(s)] = rec
    path = core.R8_DIR / out_sub / "starters.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    src.close()
    return path


def main():
    print(json.dumps({"starters": str(run_starters())}))


if __name__ == "__main__":
    main()
