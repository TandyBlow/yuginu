"""Shared R8 paths, card metadata, specs, artifacts, snapshot helpers."""
import hashlib
import json
import sqlite3
from collections import Counter
from functools import lru_cache
from pathlib import Path

from ..card_data import FILLERS, NINE
from ..native_duel import find_root
from ..r5 import specs as r5_specs
from ..r6.core import (ELF_CAND, ELF_ORIG, MATH_CAND, MATH_ORIG,
                       load_r6_deck, read_json, sha256_file, write_json)
from .goalcheck import (goal_fn_for, goal_holds, goal_missing, normalize_goal,
                        snapshot_summary)

__all__ = [
    "HERE", "V2_DIR", "R8_DIR", "TYPE_MONSTER", "TYPE_SPELL", "TYPE_TRAP",
    "TYPE_FUSION", "TYPE_SYNCHRO", "TYPE_XYZ", "TYPE_LINK", "TYPE_TUNER",
    "TYPE_EFFECT", "TYPE_PENDULUM", "ALL_DECKS", "ELF_CAND", "ELF_ORIG",
    "MATH_CAND", "MATH_ORIG", "ensure_dir", "load_cards", "decode_level",
    "pendulum_scales", "card_name", "card_type", "is_monster",
    "is_extra_monster", "extra_monster_codes", "hand_spec", "starter_spec",
    "nine_spec", "natural_spec", "semantic_scope", "field_entries",
    "snapshot_summary",
    "normalize_goal", "goal_missing", "goal_holds", "goal_fn_for",
    "artifact_path", "write_artifact", "sha256_obj", "counter_to_dict",
    "read_json", "sha256_file", "write_json", "load_r6_deck",
]

HERE = Path(__file__).resolve().parent
V2_DIR = HERE.parent
R8_DIR = V2_DIR / "r8_results"

TYPE_MONSTER = 0x1
TYPE_SPELL = 0x2
TYPE_TRAP = 0x4
TYPE_FUSION = 0x40
TYPE_SYNCHRO = 0x2000
TYPE_XYZ = 0x800000
TYPE_LINK = 0x4000000
TYPE_TUNER = 0x1000
TYPE_EFFECT = 0x20
TYPE_PENDULUM = 0x1000000

ALL_DECKS = (ELF_CAND, ELF_ORIG, MATH_CAND, MATH_ORIG)


def ensure_dir(sub):
    path = R8_DIR / str(sub)
    path.mkdir(parents=True, exist_ok=True)
    return path


@lru_cache(maxsize=None)
def _cards_cached(root_s):
    root = Path(root_s)
    db = sqlite3.connect(f"file:{root / 'cards.cdb'}?mode=ro", uri=True)
    db.text_factory = bytes
    out = {}
    try:
        rows = db.execute(
            "select datas.id,texts.name,datas.type,datas.atk,datas.def,"
            "datas.level,datas.race,datas.attribute,datas.setcode "
            "from datas join texts on datas.id=texts.id")
        for cid, name, typ, atk, df, lv, race, attr, sc in rows:
            nm = name.decode("utf-8", "replace") if isinstance(name, bytes) else name
            out[int(cid)] = {"id": int(cid), "name": nm, "type": int(typ),
                             "atk": int(atk), "def": int(df),
                             "level_raw": int(lv), "race": int(race),
                             "attribute": int(attr), "setcode": int(sc)}
    finally:
        db.close()
    return out


def load_cards(root=None):
    root = Path(root or find_root())
    return _cards_cached(str(root))


def decode_level(db):
    """Return real level/rank/link rating; pendulum stores scales in high bytes."""
    raw = int((db or {}).get("level_raw", 0))
    typ = int((db or {}).get("type", 0))
    if typ & TYPE_PENDULUM:
        return raw & 0xFF
    return raw


def pendulum_scales(db):
    raw = int((db or {}).get("level_raw", 0))
    return ((raw >> 16) & 0xFF, (raw >> 24) & 0xFF)


def card_name(cards, code):
    row = cards.get(int(code))
    return row["name"] if row else str(code)


def card_type(db):
    return int((db or {}).get("type", 0))


def is_monster(db):
    return bool(card_type(db) & TYPE_MONSTER)


def is_extra_monster(db):
    return is_monster(db) and bool(card_type(db) &
                                   (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK))


def extra_monster_codes(spec, cards=None):
    cards = cards or load_cards()
    out, seen = [], set()
    for c in spec.get("extra", ()):
        c = int(c)
        if c in seen or not is_extra_monster(cards.get(c)):
            continue
        seen.add(c)
        out.append(c)
    return out


def hand_spec(deck_name, hand, seed=7, root=None, forbid_fillers=True, **kw):
    deck = load_r6_deck(deck_name, root)
    forb = set(FILLERS) if forbid_fillers else set()
    return r5_specs.hand_spec(deck, list(hand), seed=seed, forbidden=forb,
                              forbidden_action_only=bool(forb), **kw)


def starter_spec(deck_name, starter, seed=7, extra_hand=(), root=None):
    hand = [int(starter)] + [int(x) for x in extra_hand]
    rest = max(0, 4 - len(extra_hand))
    hand = hand + list(FILLERS[:rest])
    return hand_spec(deck_name, hand, seed=seed, root=root)


def nine_spec(starter=36521307, seed=7):
    main = [36521307, 27182739, 17946349, 87804365] + list(FILLERS) * 3
    extra = [85692042, 59859086, 61245672, 24842059, 88021907]
    deck = {"main": main, "extra": extra}
    hand = [int(starter)] + list(FILLERS[:4])
    return r5_specs.hand_spec(deck, hand, seed=seed,
                              forbidden=set(FILLERS),
                              forbidden_action_only=True)


def natural_spec(deck_name, seed, opp_deck_name=MATH_CAND, root=None):
    deck = load_r6_deck(deck_name, root)
    opp = load_r6_deck(opp_deck_name, root)
    return r5_specs.opening_spec(deck, seed, opp_deck=opp, opp_seed=seed + 9000,
                                 name=f"r8_natural_{seed}")


def semantic_scope(spec):
    codes = set()
    for k in ("hand", "deck", "extra"):
        codes.update(int(c) for c in spec.get(k, ()))
    return sorted(codes)


def field_entries(snap, player=0):
    z = (snap or {}).get("zones", {}).get(str(int(player)), {})
    return [dict(x) for x in z.get("mzone", ())]


def artifact_path(sub, name):
    return ensure_dir(sub) / name


def write_artifact(sub, name, obj):
    path = artifact_path(sub, name)
    rec = write_json(path, obj)
    return {"path": str(path), "sha256": rec["sha256"], "bytes": rec["bytes"]}


def sha256_obj(obj):
    text = json.dumps(obj, sort_keys=True, ensure_ascii=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def counter_to_dict(counter):
    return {str(k): int(v) for k, v in sorted(Counter(counter).items())}
