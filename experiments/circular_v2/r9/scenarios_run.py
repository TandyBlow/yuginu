"""Run explicit interruption scenarios for program and original decks."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r8 import core
from . import library, scenarios

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "scenarios"
STARTERS = [13597785, 59581480, 56651978, 64491754, 97556336,
            70488851, 25661743]


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    opt = json.loads((Path(__file__).resolve().parent.parent / "r9_results" /
                      "deck_optimization" / "optimization.json")
                     .read_text(encoding="utf-8"))
    rb, _, _ = library.routes_from_matrix()
    prog = {int(k): int(v) for k, v in opt["program_deck_counts"].items()}
    orig = core.load_r6_deck(core.ELF_ORIG)
    orig_main = Counter(int(x) for x in orig["main"])
    t0 = time.perf_counter()
    out = {
        "schema": "r9_scenarios_v1",
        "assumptions": "deterministic hand-loss scenarios; no opponent "
                       "probability or arbitrary handtrap score",
        "decks": {
            "program": scenarios.evaluate(prog, rb["full"], STARTERS),
            "original": scenarios.evaluate(orig_main, rb["full"], STARTERS),
        },
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
    path = out_dir / "scenarios.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p),
                      "program_s0":
                      res["decks"]["program"]["scenarios"][
                          "s0_normal_opening"]["percent"],
                      "original_s0":
                      res["decks"]["original"]["scenarios"][
                          "s0_normal_opening"]["percent"]}))
