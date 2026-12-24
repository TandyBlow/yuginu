"""YDK loading, real 40-card initial states, opening hands and deck inventory."""
import os
import random
import sqlite3

from script_model.engine.corpus import Corpus
from .battle_cases import make_spec

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
R5 = os.path.join(ROOT, "experiments", "circular_v2", "r5_decks")
R10 = os.path.join(ROOT, "experiments", "circular_v2", "r10_results",
                   "reoptimize")
R11 = os.path.join(ROOT, "experiments", "circular_v2", "r11_results", "decks")
BANLIST_NOTE = ("no verified local official banlist loaded; experiments use "
                "same-name cap <= 3 as an explicit legality assumption and "
                "preserve non-40-card originals as separate controls")
_CORPUS = None
_CDB = None


def parse_ydk(path):
    sec, out = None, {"main": [], "extra": [], "side": []}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#") or line.startswith("!"):
                key = line[1:].lower()
                if key in out:
                    sec = key
                continue
            if line.isdigit() and sec:
                out[sec].append(int(line))
    return out


def write_ydk(path, main, extra=(), side=()):
    lines = ["#main"] + [str(c) for c in main]
    lines += ["#extra"] + [str(c) for c in extra]
    lines += ["!side"] + [str(c) for c in side]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def corpus():
    global _CORPUS
    if _CORPUS is None:
        _CORPUS = Corpus()
    return _CORPUS


def cdb():
    global _CDB
    if _CDB is None:
        _CDB = sqlite3.connect(os.path.join(ROOT, "cards.cdb"))
        _CDB.text_factory = bytes
    return _CDB


def card_name(code):
    row = cdb().execute("select name from texts where id=?", (int(code),)).fetchone()
    if not row:
        return None
    raw = row[0]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("gbk", "replace")


def card_data(code):
    row = cdb().execute(
        "select type,atk,def,level,race,attribute from datas where id=?",
        (int(code),)).fetchone()
    if not row:
        return None
    return {"type": row[0], "atk": row[1], "def": row[2], "level": row[3],
            "race": row[4], "attribute": row[5]}


def script_flags(code):
    c = corpus()
    path = f"script/c{int(code)}.lua"
    lua = path in set(c.zip.namelist())
    try:
        c.load(path, "v2")
        v2 = True
    except Exception:
        v2 = False
    return {"lua": lua, "v2": v2}


def inventory(path):
    d = parse_ydk(path)
    counts = {}
    for c in d["main"]:
        counts[c] = counts.get(c, 0) + 1
    cards = []
    for c, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        info = card_data(c) or {}
        cards.append({
            "code": c, "name": card_name(c), "count": n,
            "script": script_flags(c), "type": info.get("type"),
            "atk": info.get("atk"), "def": info.get("def"),
            "level": info.get("level"), "race": info.get("race"),
            "attribute": info.get("attribute"),
        })
    extra = []
    for c in d["extra"]:
        extra.append({"code": c, "name": card_name(c),
                      "script": script_flags(c)})
    return {
        "file": os.path.basename(path), "path": path,
        "main_count": len(d["main"]), "extra_count": len(d["extra"]),
        "side_count": len(d["side"]), "main_is_40": len(d["main"]) == 40,
        "max_copies": max(counts.values()) if counts else 0,
        "same_name_cap_3_ok": all(v <= 3 for v in counts.values()),
        "banlist": BANLIST_NOTE, "cards": cards, "extra": extra,
    }


def key_deck_paths():
    out = {}
    for d, tag in ((R5, "r5"), (R10, "r10"), (R11, "r11")):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".ydk"):
                out[f"{tag}/{f}"] = os.path.join(d, f)
    return out


def shuffle_cards(cards, seed):
    rng = random.Random(int(seed))
    out = list(cards)
    rng.shuffle(out)
    return out


def build_initial_state(self_deck, opp_deck, seed=1, self_player=0,
                        lp=8000, opp_lp=8000, cap=3):
    d1, d2 = parse_ydk(self_deck), parse_ydk(opp_deck)
    if len(d1["main"]) != 40 or len(d2["main"]) != 40:
        raise ValueError("formal experiment requires 40-card main decks")
    for d in (d1, d2):
        counts = {}
        for c in d["main"]:
            counts[c] = counts.get(c, 0) + 1
        if cap is not None and any(v > cap for v in counts.values()):
            raise ValueError(f"same-name cap {cap} violated")
    main1 = shuffle_cards(d1["main"], seed)
    main2 = shuffle_cards(d2["main"], seed + 1000003)
    extra1 = shuffle_cards(d1["extra"], seed + 2000003)
    extra2 = shuffle_cards(d2["extra"], seed + 3000017)
    spec = make_spec(
        seed=seed, self_player=self_player, hand=[], deck=main1,
        extra=extra1, opp_hand=[], opp_deck=main2, opp_extra=extra2,
        lp=lp, opp_lp=opp_lp, start_count=5, draw_count=1,
        opp_draw_count=1, mzone=[], szone=[], opp_mzone=[], opp_szone=[],
    )
    return spec, {
        "seed": seed, "self_player": self_player,
        "first_player": 0, "self_is_first": self_player == 0,
        "self_deck": os.path.basename(self_deck),
        "opp_deck": os.path.basename(opp_deck),
        "self_main_order": main1, "opp_main_order": main2,
        "self_extra_order": extra1, "opp_extra_order": extra2,
        "expected_self_opening": main1[:5],
        "expected_opp_opening": main2[:5],
        "expected_next_draw_self": main1[5],
        "expected_next_draw_opp": main2[5],
        "banlist": BANLIST_NOTE,
    }


def opening_hands(spec):
    from .duel import make_runner
    r = make_runner(spec, extended=True)
    try:
        snap = r.snapshot2()
        return {
            "hands": {p: [c["code"] for c in snap["zones"][str(p)]["hand"]]
                      for p in (0, 1)},
            "decks": {p: [c["code"] if isinstance(c, dict) else c
                          for c in snap["deck_order"][p]]
                      for p in (0, 1)},
            "draw_events": [(e["player"], e["count"], e["codes"])
                            for e in r.session.events if e["kind"] == "draw"],
            "first_prompt": r.prompt()["name"] if r.at_prompt() else None,
        }
    finally:
        r.close()
