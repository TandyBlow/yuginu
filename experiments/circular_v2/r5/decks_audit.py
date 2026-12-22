"""R5 deck compatibility audit: YDK, DB, Lua, V2, engine, rules."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import sqlite3
import zipfile

from ..native_duel import find_root
from ..r4.ydk import DEFAULT_ENGINE, load_ydk
from .card_probe import engine_smoke, probe_cards
from .specs import MAIN_FILES, BEST_FILE, load_deck

TYPE_NORMAL = 0x10
TYPE_EFFECT = 0x20


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_ydk_info(path):
    data = Path(path).read_bytes()
    text = data.decode("utf-8-sig", errors="replace")
    lines = [ln.strip() for ln in text.splitlines()]
    config, section, raw = [], None, Counter()
    markers = {"#main", "#extra", "!side", "#side"}
    for ln in lines:
        low = ln.lower()
        if low in markers:
            section = "side" if low in ("!side", "#side") else low[1:]
            continue
        if not ln or ln.startswith(("#", "!")):
            if section is not None:
                config.append(ln)
            continue
        if ln.isdigit():
            raw[section or "none"] += 1
        else:
            config.append(ln)
    return {"bom": data.startswith(b"\xef\xbb\xbf"), "raw_counts": dict(raw),
            "config_tail": [x for x in config if x][:40]}


def _load_ids(root):
    db = sqlite3.connect(f"file:{Path(root) / 'cards.cdb'}?mode=ro", uri=True)
    try:
        rows = {r[0]: r[1:] for r in db.execute(
            "select id,type,level,race,attribute,atk,def,setcode from datas")}
        names = {r[0]: r[1] for r in db.execute("select id,name from texts")}
        return rows, names
    finally:
        db.close()


def _v2_paths(root):
    db = sqlite3.connect(f"file:{Path(root) / 'script_model/_out/v2.sqlite3'}?mode=ro",
                         uri=True)
    try:
        out = {}
        for path, js in db.execute("select path, json from v2_script"):
            try:
                out[path] = json.loads(js).get("format_version")
            except Exception:
                out[path] = None
        return out
    finally:
        db.close()


def _banlist(engine):
    path = Path(engine) / "Data/lflist.conf"
    if not path.exists():
        return {"path": str(path), "exists": False}
    text = path.read_text(encoding="utf-8", errors="replace")
    section, limits = None, {}
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("!"):
            if section is not None:
                break
            section = line[1:].strip()
            continue
        if section is not None and line and not line.startswith("#"):
            parts = line.split()
            if len(parts) >= 2 and parts[0].isdigit():
                limits[int(parts[0])] = int(parts[1])
    return {"path": str(path), "exists": True, "section": section,
            "entries": len(limits), "limits": limits}


def _check_banlist(deck, ban, names):
    if not ban.get("exists"):
        return {"section": None, "violations": []}
    limits = ban["limits"]
    counts = Counter(deck["main"] + deck["extra"] + deck["side"])
    violations = []
    for code, n in sorted(counts.items()):
        lim = limits.get(code, 3)
        if n > lim:
            violations.append({"code": code, "name": names.get(code, "?"),
                               "count": n, "limit": lim})
    return {"section": ban["section"], "violations": violations}


def audit_deck(name, root, engine, data_rows, names, v2_paths, script_names, bans):
    path = (Path(root) / name) if name == BEST_FILE else (
        Path(__file__).resolve().parent.parent / "r5_decks" / name)
    deck = load_ydk(path)
    raw_info = raw_ydk_info(path)
    cards, missing_ids, missing_scripts, vanilla_missing = [], [], [], []
    for zone in ("main", "extra", "side"):
        for code, count in sorted(Counter(deck[zone]).items()):
            row = data_rows.get(code)
            script_path = f"script/c{code}.lua"
            script = script_path in script_names
            v2 = v2_paths.get(script_path)
            typ = row[0] if row else 0
            vanilla = bool(typ & TYPE_NORMAL and not typ & TYPE_EFFECT)
            entry = {"zone": zone, "code": code, "name": names.get(code, "MISSING"),
                     "count": count, "in_cdb": row is not None,
                     "type": typ, "level": row[1] if row else None,
                     "attack": row[5] if row else None,
                     "defense": row[6] if row else None,
                     "script": script, "v2_format": v2,
                     "vanilla_no_script": vanilla and not script}
            cards.append(entry)
            if row is None:
                missing_ids.append(code)
            if not script:
                missing_scripts.append(code)
                if vanilla:
                    vanilla_missing.append(code)
    smoke = engine_smoke(deck, root)
    return {
        "path": str(path), "bom": raw_info["bom"],
        "raw_counts": raw_info["raw_counts"], "config_tail": raw_info["config_tail"],
        "main": len(deck["main"]), "extra": len(deck["extra"]),
        "side": len(deck["side"]), "cards": cards,
        "missing_ids": sorted(set(missing_ids)),
        "missing_scripts": sorted(set(missing_scripts)),
        "missing_scripts_vanilla": sorted(set(vanilla_missing)),
        "missing_scripts_nonvanilla": sorted(set(missing_scripts) - set(vanilla_missing)),
        "v2_missing_scripted": sorted(
            {c["code"] for c in cards if not c["v2_format"] and not c["vanilla_no_script"]}),
        "banlist": _check_banlist(deck, bans, names) if bans else None,
        "engine_smoke": smoke,
    }


def audit_all(root=None, engine=DEFAULT_ENGINE, probe=False):
    root = root or find_root()
    engine = Path(engine)
    rows, names = _load_ids(root)
    v2_paths = _v2_paths(root)
    with zipfile.ZipFile(engine / "Data/script.zip") as zf:
        script_names = set(zf.namelist())
    ban = _banlist(engine)
    bans = ban if ban.get("exists") else None
    decks = {}
    for name in list(MAIN_FILES) + [BEST_FILE]:
        decks[name] = audit_deck(name, root, engine, rows, names, v2_paths,
                                 script_names, bans)
    out = {
        "engine_dir": str(engine),
        "script_zip_sha256": sha256_file(engine / "Data/script.zip"),
        "lflist": {"path": ban.get("path"), "section": ban.get("section"),
                   "entries": ban.get("entries")},
        "dll_sha256": sha256_file(engine / "MDPro3_Data/Plugins/x86_64/ocgcore.dll"),
        "cards_cdb_sha256": sha256_file(Path(root) / "cards.cdb"),
        "decks": decks,
    }
    if probe:
        codes = set()
        for name in ("原神.ydk", "耀圣.ydk", BEST_FILE):
            d = load_deck(name, root)
            codes.update(d["main"])
        main_a = load_deck("原神.ydk")["main"]
        main_b = load_deck("耀圣.ydk")["main"]
        out["card_probe"] = probe_cards(codes, main_a, main_b, root)
    return out
