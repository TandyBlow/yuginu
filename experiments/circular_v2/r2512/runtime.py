"""Shared pool/deck/hand/options builders for R25.12."""
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25112 import runtime as RT12
from experiments.circular_v2.r25112 import templates as TP12
from experiments.circular_v2.r2512 import constants as K


def get_pool():
    return RT12.get_pool()


def fillers(variant="A"):
    pool = get_pool()
    return RT12.fillers(pool, variant)


def make_hand(hvec, fill=None):
    fill = fill or fillers("A")
    hand = []
    for cid, n in zip(K.COMPONENTS, hvec):
        hand += [int(cid)] * int(n)
    need = K.HAND_SIZE - len(hand)
    hand += [int(c) for c in fill[:need]]
    return hand


def vector_deck(vector, fill=None, extra_variant="loose", necroquip=False,
                extra_override=None):
    pool = get_pool()
    fill = fill or fillers("A")
    counts = {int(c): int(x) for c, x in zip(K.COMPONENTS, vector)
              if int(x) > 0}
    if extra_override is not None:
        extra = list(extra_override)
    else:
        extra = list(K.EXTRA_FS)
        if extra_variant == "loose":
            extra = extra + extra
        if necroquip:
            extra = extra + [K.NECROQUIP]
    return DK.build_component_deck(pool, counts=counts, extra=extra,
                                   size=K.DECK_SIZE, fillers=fill)


def opts_for(deck, mode="strict", **over):
    fill = [int(c) for c in deck["fillers"]]
    o = {"inert_cids": fill, "inert_mode": mode,
         "forbid_deck_cids": fill, "forbid_extra_cids": fill}
    o.update(over)
    return o


def self_hand_fn():
    return RT12.self_hand_fn(get_pool())


def compile_template(st, hand, pool, opts, mode):
    tpl, err = TP12.compile_template(st, hand, pool, opts, mode,
                                     self_hand_fn())
    if tpl is None:
        return None, err
    from experiments.circular_v2.r2512 import caps as CAP2
    tpl["caps"] = sorted(set(tpl.get("caps") or ()) |
                         set(CAP2.evaluate(pool, st, opts)))
    return tpl, err


def all_hands():
    from experiments.circular_v2.r25112 import handspace as HS
    return HS.HANDS


def legal_hands(vector):
    """All component-card hand multisets h with h_i <= x_i and sum <= 5."""
    out = []
    for h in all_hands():
        if all(int(h[i]) <= int(vector[i]) for i in range(K.N)):
            out.append(tuple(int(x) for x in h))
    return out


def weight(vector, hand):
    from experiments.circular_v2.r25112 import handspace as HS
    return HS.weight(tuple(int(x) for x in vector),
                     tuple(int(x) for x in hand)) / HS.C40_5


def build_legal_deck(counts, extra, filler_variant="A"):
    """Legal 40-card deck from {cid: n} plus distinct neutral fillers."""
    fill = [int(c) for c in fillers(filler_variant)]
    main = []
    for cid, n in counts.items():
        main += [int(cid)] * int(n)
    if len(main) > K.DECK_SIZE:
        raise ValueError("core exceeds 40 cards")
    used = set(int(c) for c in counts)
    fi = 0
    while len(main) < K.DECK_SIZE:
        c = fill[fi % len(fill)]
        fi += 1
        if c in used or main.count(c) >= 3:
            continue
        main.append(c)
        if fi > len(fill) * 4:
            raise ValueError("not enough fillers")
    fl = sorted(set(main) - used)
    return {"name": "r2512_deck", "main": main, "extra": [int(c) for c in extra],
            "fillers": fl}


def hand_with(core, filler_variant="A"):
    fill = [int(c) for c in fillers(filler_variant)]
    used = set(int(c) for c in core)
    hand = [int(c) for c in core]
    for c in fill:
        if len(hand) >= K.HAND_SIZE:
            break
        if c not in used:
            hand.append(c)
    return hand[:K.HAND_SIZE]


def make_musket_deck(entries, extra):
    """Build a concrete deck from [(cid, count), ...] + extra list."""
    main = []
    for cid, n in entries:
        main += [int(cid)] * int(n)
    if len(main) != K.DECK_SIZE:
        raise ValueError("main deck size %d != 40" % len(main))
    return {"name": "musket_host", "main": main,
            "extra": [int(c) for c in extra],
            "fillers": []}


def write_ydk(path, deck, name=None):
    lines = ["#created by yuginu", "#main"]
    lines += [str(int(c)) for c in deck["main"]]
    lines += ["#extra"]
    lines += [str(int(c)) for c in deck.get("extra") or []]
    lines += ["!side"]
    p = path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p
