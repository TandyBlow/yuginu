"""Read/write YDK and build documented legal 40+15 copies for R25."""
from collections import Counter

from . import acceptance_cases as AC
from . import paths
from . import v2_db as DB


def parse_ydk_text(text):
    main, extra, side = [], [], []
    cur = main
    for line in str(text or "").splitlines():
        line = line.strip()
        if line.startswith("#main"):
            cur = main
        elif line.startswith("#extra"):
            cur = extra
        elif line.startswith("!side"):
            cur = side
        elif line.isdigit():
            cur.append(int(line))
    return {"main": main, "extra": extra, "side": side}


def read_ydk(path):
    return parse_ydk_text(open(path, encoding="utf-8").read())


def write_ydk(path, deck):
    lines = ["#main"] + [str(c) for c in deck["main"]]
    lines += ["#extra"] + [str(c) for c in deck["extra"]]
    lines += ["!side"] + [str(c) for c in deck.get("side") or ()]
    from pathlib import Path
    path = Path(path)
    paths.ensure(path.parent)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _diff(a, b):
    ca, cb = Counter(a), Counter(b)
    return {"added": sorted((cb - ca).elements()),
            "removed": sorted((ca - cb).elements())}


def build_legal_copies():
    out = {}
    ddir = paths.ensure(paths.OUT / "decks")
    for key, orig, cand in (
            ("zhanji", AC.ZHANJI_ORIGINAL, AC.ZHANJI_CANDIDATE),
            ("yaosheng", AC.YAOSHENG_ORIGINAL, AC.YAOSHENG_CANDIDATE)):
        o = read_ydk(orig)
        c = read_ydk(cand)
        legal = {"main": list(o["main"]), "extra": list(c["extra"]),
                 "side": []}
        if len(legal["main"]) != 40 or len(legal["extra"]) > 15:
            raise ValueError("illegal copy for %s: %d+%d" % (
                key, len(legal["main"]), len(legal["extra"])))
        p = write_ydk(ddir / ("%s_r25_40_15.ydk" % key), legal)
        out[key] = {
            "original": {"path": paths.rel(orig),
                         "main": len(o["main"]), "extra": len(o["extra"]),
                         "extra_ids": o["extra"]},
            "candidate": {"path": paths.rel(cand),
                          "main": len(c["main"]), "extra": len(c["extra"]),
                          "main_diff_vs_original": _diff(o["main"], c["main"]),
                          "extra_diff_vs_original": _diff(o["extra"],
                                                          c["extra"])},
            "legal_copy": {"path": paths.rel(p),
                           "main": len(legal["main"]),
                           "extra": len(legal["extra"]),
                           "source": "original main + candidate extra",
                           "extra_ids": legal["extra"],
                           "note": "candidate main-only card excluded; "
                                   "extra never exceeds 15"},
        }
    return out


if __name__ == "__main__":
    import json
    print(json.dumps(build_legal_copies(), ensure_ascii=False, indent=1))
