"""Standard .ydk deck reader, validator, and scenario adapter."""
from collections import Counter
import random
import sqlite3
import zipfile
from pathlib import Path

from ..native_duel import find_root

DEFAULT_ENGINE = Path("D:/software/MDPro3")


def load_ydk(path):
    out = {"main": [], "extra": [], "side": []}
    section = None
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if low == "#main":
            section = "main"
            continue
        if low == "#extra":
            section = "extra"
            continue
        if low in ("!side", "#side"):
            section = "side"
            continue
        if line.startswith(("#", "!")):
            continue
        if section is None or not line.isdigit():
            raise ValueError(f"invalid .ydk line {line!r} in {path}")
        out[section].append(int(line))
    return out


def deck_counts(ids):
    return dict(Counter(ids))


def card_names(ids, cdb_path):
    db = sqlite3.connect(f"file:{cdb_path}?mode=ro", uri=True)
    try:
        marks = ",".join("?" for _ in ids)
        rows = db.execute(f"select id,name from texts where id in ({marks})",
                          tuple(ids)).fetchall() if ids else []
        names = {int(i): n for i, n in rows}
        missing = sorted(set(ids) - set(names))
        return names, missing
    finally:
        db.close()


def validate_deck(deck, root=None, engine=None, rules=None):
    root = Path(root or find_root())
    engine = Path(engine or DEFAULT_ENGINE)
    rules = rules or {}
    main_min = rules.get("main_min", 40)
    main_max = rules.get("main_max", 60)
    extra_max = rules.get("extra_max", 15)
    side_max = rules.get("side_max", 15)
    errors = []
    if not (main_min <= len(deck["main"]) <= main_max):
        errors.append(f"main deck size {len(deck['main'])} outside {main_min}-{main_max}")
    if len(deck["extra"]) > extra_max:
        errors.append(f"extra deck size {len(deck['extra'])} > {extra_max}")
    if len(deck["side"]) > side_max:
        errors.append(f"side deck size {len(deck['side'])} > {side_max}")
    all_ids = sorted(set(deck["main"] + deck["extra"] + deck["side"]))
    names, missing_ids = card_names(all_ids, root / "cards.cdb")
    if missing_ids:
        errors.append(f"missing in cards.cdb: {missing_ids[:8]}")
    script_missing = []
    warnings = []
    zip_path = engine / "Data/script.zip"
    if zip_path.exists():
        with zipfile.ZipFile(zip_path) as zf:
            names_in_zip = set(zf.namelist())
        for code in all_ids:
            if f"script/c{code}.lua" not in names_in_zip:
                script_missing.append(code)
        if script_missing:
            msg = f"missing scripts: {script_missing[:8]}"
            if rules.get("strict_scripts", False):
                errors.append(msg)
            else:
                warnings.append(msg)
    else:
        errors.append(f"script archive missing: {zip_path}")
    banlist = rules.get("banlist", {})
    counts = Counter(deck["main"] + deck["extra"] + deck["side"])
    for code, limit in banlist.items():
        if counts.get(int(code), 0) > int(limit):
            errors.append(f"banlist exceeded: {code} count {counts[int(code)]} > {limit}")
    return {
        "valid": not errors, "errors": errors, "warnings": warnings,
        "main": len(deck["main"]), "extra": len(deck["extra"]),
        "side": len(deck["side"]), "names": names,
        "missing_ids": missing_ids, "missing_scripts": script_missing,
    }


def _remove_cards(deck_list, cards):
    remaining = list(deck_list)
    for code in cards:
        if code not in remaining:
            raise ValueError(f"hand card {code} not present in main deck")
        remaining.remove(code)
    return remaining


def build_scenario(deck, opponent=None, hand=None, hand_size=5, seed=7,
                   first_player=0, rules=None, shuffle_deck=True, name="ydk"):
    opponent = opponent or {"main": [], "extra": [], "side": []}
    main = list(deck["main"])
    rng = random.Random(seed)
    if hand is not None:
        hand = list(hand)
        rest = _remove_cards(main, hand)
    else:
        if shuffle_deck:
            rng.shuffle(main)
        hand, rest = main[:hand_size], main[hand_size:]
    extra = list(deck["extra"])
    if shuffle_deck:
        rng.shuffle(rest)
        rng.shuffle(extra)
    opp_main = list(opponent["main"])
    if shuffle_deck:
        rng.shuffle(opp_main)
    self_player = 1 if int(first_player) == 1 else 0
    return {
        "name": name, "seed": seed, "hand": hand, "deck": rest, "extra": extra,
        "opp_hand": [], "opp_mzone": [], "opp_szone": [],
        "opp_deck": opp_main, "opp_policy": {"mode": "passive"},
        "forbidden": set(), "turn_limit": 2,
        "self_player": self_player, "first_player": int(first_player),
        "rules": rules or {},
    }
