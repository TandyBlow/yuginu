"""YDK loading and deck helpers for R23.1."""
from pathlib import Path

from . import paths


def parse_ydk(path):
    main, extra, side = [], [], []
    cur = None
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            if s == "#main":
                cur = main
            elif s == "#extra":
                cur = extra
            elif s == "!side":
                cur = side
            continue
        if s.startswith("!"):
            if s == "!side":
                cur = side
            continue
        try:
            cid = int(s)
        except ValueError:
            continue
        (cur if cur is not None else main).append(cid)
    return {"main": main, "extra": extra, "side": side}


def load_deck(name):
    p = paths.deck_path(name)
    d = parse_ydk(p)
    d["name"] = name
    d["path"] = str(p)
    return d


def has_deck(name):
    return paths.deck_path(name).exists()


def all_decks():
    out = {}
    for name in paths.all_deck_names():
        try:
            if has_deck(name):
                d = load_deck(name)
                if d["main"]:
                    out[name] = d
        except Exception:
            continue
    return out


def counts(cids):
    out = {}
    for c in cids:
        out[int(c)] = out.get(int(c), 0) + 1
    return out


def deck_cids(deck):
    return list(deck.get("main") or []), list(deck.get("extra") or [])


def deck_cards(deck):
    from experiments.circular_v2.r23 import identity as ID
    out = []
    for cid, n in sorted(counts(deck.get("main") or ()).items(),
                         key=lambda kv: (-kv[1], kv[0])):
        out.append({"cid": cid, "count": n, "name": ID.name(cid),
                    "zones": ["main"]})
    for cid, n in sorted(counts(deck.get("extra") or ()).items(),
                         key=lambda kv: (-kv[1], kv[0])):
        out.append({"cid": cid, "count": n, "name": ID.name(cid),
                    "zones": ["extra"]})
    return out
