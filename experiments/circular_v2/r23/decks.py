"""YDK loading and deck registry helpers for R23."""
from pathlib import Path

from . import identity as ID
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
    p = paths.DECK_PATHS[name]
    d = parse_ydk(p)
    d["name"] = name
    d["path"] = str(p)
    return d


def all_decks():
    out = {}
    for name in paths.DECK_PATHS:
        try:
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


def deck_cards(deck):
    """Unique cards with counts, names and extras."""
    out = []
    for cid, n in sorted(counts(deck["main"]).items(),
                         key=lambda kv: (-kv[1], kv[0])):
        ident = ID.identity(cid)
        out.append({"cid": cid, "count": n, "name": ident.get("name"),
                    "zones": ["main"]})
    for cid, n in sorted(counts(deck["extra"]).items(),
                         key=lambda kv: (-kv[1], kv[0])):
        ident = ID.identity(cid)
        out.append({"cid": cid, "count": n, "name": ident.get("name"),
                    "zones": ["extra"]})
    return out


def deck_cids(deck):
    return list(deck.get("main") or []), list(deck.get("extra") or [])


def main_hand_deck(deck, hand_cids, extra_override=None):
    main, extra = deck_cids(deck)
    ex = extra if extra_override is None else list(extra_override)
    return main, list(hand_cids), ex
