"""P5 Musket host metadata and legal 40-card test decks (YDK)."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

HOST_CORE = {
    5230799: 3, 31629407: 2, 32841045: 3, 68024506: 2, 68246154: 2,
    94418111: 1, 30907810: 1,
    20745268: 2, 29628180: 2, 47810543: 2, 66149377: 1,
    67901914: 1, 92534075: 1, 93356623: 2,
}
MUSKET_EXTRA = [71791814, 71791814, 3287359, 3287359]


def _texts():
    out = {}
    for cid in (list(K.MUSKET_MONSTERS) + list(K.MUSKET_LINKS) +
                list(K.MUSKET_SPELLTRAPS)):
        m = C.meta(cid)
        out[str(cid)] = {
            "name": m.get("name"), "type": int(m.get("type") or 0),
            "attribute": int(m.get("attribute") or 0),
            "race": int(m.get("race") or 0),
            "level": m.get("level"),
            "desc": m.get("desc") or "",
            "is_light_fiend": bool(
                (int(m.get("type") or 0) & C.TYPE_MONSTER) and
                int(m.get("attribute") or 0) == 16 and
                int(m.get("race") or 0) == 8),
        }
    return out


def _deck(name, extra, fcounts=None):
    main = dict(HOST_CORE)
    for cid, n in (fcounts or {}).items():
        main[int(cid)] = int(n)
    d = RT.build_legal_deck(main, extra)
    d["name"] = name
    # verify no host core count lost
    return d


def build_decks():
    fs = K.COMPONENTS
    specs = {
        "musket_pure_host": ({}, MUSKET_EXTRA),
        "musket_fiendsmith_engraver_only": ({fs[0]: 1},
                                             MUSKET_EXTRA + list(K.EXTRA_FS_NEC)),
        "musket_fiendsmith_1111": ({fs[0]: 1, fs[1]: 1, fs[2]: 1, fs[3]: 1},
                                    MUSKET_EXTRA + list(K.EXTRA_FS_NEC)),
        "musket_fiendsmith_2111": ({fs[0]: 2, fs[1]: 1, fs[2]: 1, fs[3]: 1},
                                    MUSKET_EXTRA + list(K.EXTRA_FS_NEC)),
        "musket_fiendsmith_3311": ({fs[0]: 3, fs[1]: 3, fs[2]: 1, fs[3]: 1},
                                    MUSKET_EXTRA + list(K.EXTRA_FS_NEC)),
    }
    out = {}
    deck_dir = P.OUT / "decks"
    for name, (fc, extra) in specs.items():
        d = _deck(name, extra, fc)
        if len(d["main"]) != 40:
            raise ValueError("%s main size %d" % (name, len(d["main"])))
        ydk = deck_dir / (name + ".ydk")
        RT.write_ydk(ydk, d, name=name)
        out[name] = {
            "name": name, "ydk": str(ydk.relative_to(P.OUT)),
            "main": d["main"], "extra": d["extra"],
            "main_counts": {str(c): d["main"].count(c)
                            for c in sorted(set(d["main"]))},
            "fcounts": {str(k): v for k, v in fc.items()},
            "extra_count": len(d["extra"]),
            "n_fillers": len(d["fillers"]),
        }
    return out


def run():
    P.utf8_stdio()
    P.ensure()
    doc = {"card_texts": _texts(), "decks": build_decks(),
           "host_core_counts": {str(k): v for k, v in HOST_CORE.items()},
           "musket_extra": MUSKET_EXTRA,
           "notes": "Host decks are independent environments; no human "
                    "Fiendsmith-Musket ratios were used as solver input."}
    P.write_json("musket_host_data.json", doc)
    return doc


if __name__ == "__main__":
    run()
