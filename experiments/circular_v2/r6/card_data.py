"""R6 new-card overlay audit and engine smoke."""
import json
import sqlite3
import zipfile
from pathlib import Path

from ..native_duel import DuelSession
from ..r4.ydk import load_ydk
from ..r5 import specs
from ..card_data import FILLERS
from .card_overlay import (OverlayCorpus, make_overlay_corpus,
                           overlay_card_rows)
from .core import (ELF_CAND, ELF_ORIG, MATH_CAND, MATH_ORIG, NEW_CARD_IDS,
                   R6_ACCEPTANCE, R6_DATA, ensure_results, load_r6_deck,
                   root_path, sha256_file, write_json)

ENGINE = Path("D:/software/MDPro3")
REQUIRED_HELPERS = (
    "Auxiliary.AddLinkProcedure", "Auxiliary.AddSynchroProcedure",
    "Auxiliary.NonTuner", "Auxiliary.dsercon", "Auxiliary.NecroValleyFilter",
    "Auxiliary.FilterBoolFunction", "Auxiliary.Stringid",
    "EFFECT_EXTRA_LINK_MATERIAL", "EFFECT_FLAG_ACTIVATE_CONDITION",
    "TYPE_LINK", "RACE_CYBERSE", "RACE_SPELLCASTER")
NEWER_ONLY = ("function Link.", "Link.AddProcedure", "Synchro.AddProcedure",
              "FilterBoolFunctionEx", "EFFECT_EXTRA_MATERIAL")


def _script_texts(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        lib = "\n".join(zf.read(p).decode("utf-8", "ignore")
                        for p in ("script/procedure.lua", "script/utility.lua",
                                  "script/constant.lua") if p in names)
        return names, lib


def _card_audit(name, root, script_names, overlay_corpus, db, names_map):
    deck = load_r6_deck(name, root)
    cards = []
    missing_cdb = missing_scripts = []
    for zone in ("main", "extra", "side"):
        for code in sorted(set(deck[zone])):
            row = db.execute("select type,level,race,attribute,atk,def from datas "
                             "where id=?", (code,)).fetchone()
            base_script = f"script/c{code}.lua" in script_names
            overlay_script = f"script/c{code}.lua" in overlay_corpus.overlay_scripts
            if row is None:
                missing_cdb.append(code)
            if not (base_script or overlay_script):
                missing_scripts.append(code)
            cards.append({
                "zone": zone, "code": code, "name": names_map.get(code, str(code)),
                "count": deck[zone].count(code),
                "in_merged_cdb": row is not None,
                "base_script": base_script, "overlay_script": overlay_script,
                "new_card": code in NEW_CARD_IDS,
            })
    return {
        "main": len(deck["main"]), "extra": len(deck["extra"]),
        "side": len(deck["side"]),
        "missing_in_merged_cdb": sorted(set(missing_cdb)),
        "missing_scripts": sorted(set(missing_scripts)),
        "new_cards": [c for c in cards if c["new_card"]],
        "cards": cards,
    }


def _smoke(corpus, root, deck_name, hand, extra=None):
    deck = load_r6_deck(deck_name, root)
    sp = specs.hand_spec(deck, hand, seed=7, opp_deck=deck, opp_seed=99,
                         forbidden=set(FILLERS), forbidden_action_only=True)
    if extra is not None:
        sp["extra"] = list(extra)
    session = DuelSession(sp, mode="optimized", corpus=corpus, root=root,
                          extended=True, script_source="lua",
                          strict_scripts=False, allow_missing_scripts=True)
    try:
        ev = session.advance()
        overlay = [r for r in session.script_records
                   if corpus.overlay_script_info(r["path"])]
        for r in overlay:
            info = corpus.overlay_script_info(r["path"])
            r["overlay_source"] = info["source"]
            r["overlay_path"] = info["path"]
        return {
            "kind": ev["kind"],
            "prompt": (ev.get("prompt") or {}).get("name"),
            "errors": list(session.core.errors),
            "overlay_records": overlay,
            "loaded_overlay_paths": sorted(
                p for p in session.loaded_scripts
                if corpus.overlay_script_info(p)),
        }
    finally:
        session.close()


def audit(root=None):
    root = Path(root or root_path())
    ensure_results()
    manifest = json.loads((R6_DATA / "manifest.json").read_text(encoding="utf-8"))
    script_names, lib_text = _script_texts(ENGINE / "Data/script.zip")
    helpers = {k: (k in lib_text) for k in REQUIRED_HELPERS}
    newer = {k: (k in lib_text) for k in NEWER_ONLY}
    corpus = make_overlay_corpus(root=root)
    try:
        db = sqlite3.connect(f"file:{corpus.merged_cdb}?mode=ro", uri=True)
        try:
            names = {int(i): n for i, n in db.execute("select id,name from texts")}
            decks = {name: _card_audit(name, root, script_names, corpus, db, names)
                     for name in (MATH_ORIG, MATH_CAND, ELF_ORIG, ELF_CAND)}
        finally:
            db.close()
        math_smoke = _smoke(
            corpus, root, MATH_CAND,
            [64865, 36521307, 27182739, 20455229, 42141493])
        elf_deck = load_r6_deck(ELF_CAND, root)
        elf_smoke = _smoke(
            corpus, root, ELF_CAND,
            [56651978, 13597785, 59581480, 64491754, 12375297],
            extra=[5559570] + elf_deck["extra"])
        base_zip_has_new = [c for c in NEW_CARD_IDS
                            if f"script/c{c}.lua" in script_names]
        overlay_rows, overlay_names = overlay_card_rows()
        out = {
            "root": str(root),
            "engine_dir": str(ENGINE),
            "hashes": {
                "base_cards_cdb": sha256_file(root / "cards.cdb"),
                "script_zip": sha256_file(ENGINE / "Data/script.zip"),
                "ocgcore_dll": sha256_file(
                    ENGINE / "MDPro3_Data/Plugins/x86_64/ocgcore.dll"),
                "overlay_cdb": sha256_file(R6_DATA / "cards_overlay.cdb"),
                "manifest": sha256_file(R6_DATA / "manifest.json"),
            },
            "base_zip_has_new_scripts": base_zip_has_new,
            "overlay_card_ids": sorted(overlay_rows),
            "overlay_names": overlay_names,
            "helpers_present": helpers,
            "newer_api_present_in_local_lib": newer,
            "script_64865_code_dependency_present":
                "script/c34767865.lua" in script_names,
            "manifest_cards": manifest["cards"],
            "decks": decks,
            "smoke": {"math_candidate": math_smoke, "elf_candidate": elf_smoke},
        }
        rec = write_json(ensure_results() / "card_data.json", out)
        out["written"] = rec
        return out
    finally:
        corpus.close()


if __name__ == "__main__":
    a = audit()
    print(json.dumps({"written": a["written"], "missing_in_base":
                      {k: v["missing_scripts"] for k, v in a["decks"].items()},
                      "smoke_errors": {k: v["errors"] for k, v in a["smoke"].items()}},
                     ensure_ascii=False, indent=1))
