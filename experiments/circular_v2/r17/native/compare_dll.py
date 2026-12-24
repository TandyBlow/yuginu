"""Compare MDPro3 installed DLL vs locally compiled candidate DLL on R16 cases."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from script_model.engine.corpus import Corpus  # noqa: E402
from experiments.circular_v2.r16.battle_runner import run_directed  # noqa: E402
from experiments.circular_v2.r16.battle_scenarios import build_cases  # noqa: E402

ALT = Path(sys.argv[1]) if len(sys.argv) > 1 else None


class AltCorpus(Corpus):
    def __init__(self, dll):
        super().__init__()
        self.dll = Path(dll)
        self.hashes[str(self.dll)] = "experimental"


def key(res):
    return {
        "status": res["status"],
        "win": res["win_event"],
        "events": res["events"],
        "prompts": [(p["name"], p.get("player"), p.get("desc"), p["legal"], p.get("chosen")) for p in res["prompts"]],
        "final_digest": res["final_digest"],
        "raw_message_types": res["raw_message_types"],
        "actions": [a["label"] for a in res["actions"]],
    }


def main():
    base = Corpus()
    alt = AltCorpus(ALT) if ALT else base
    base.dll = Path(base.dll)
    cases = build_cases()
    out = {}
    for name, cfg in cases.items():
        kw = dict(opp_policy=cfg.get("opp_policy"), prefix=cfg.get("prefix", ()),
                  name=name, stop_fn=cfg.get("stop"),
                  max_prompts=cfg.get("max_prompts", 300),
                  max_turns=cfg.get("max_turns"), mode="v2")
        ra = run_directed(cfg["spec"], cfg["policy"], corpus=base, **kw)
        rb = run_directed(cfg["spec"], cfg["policy"], corpus=alt, **kw)
        ka, kb = key(ra), key(rb)
        same = ka == kb
        out[name] = {"same": same, "status": [ra["status"], rb["status"]]}
        if not same:
            for k in ka:
                if ka[k] != kb[k]:
                    out[name][k] = {"base": str(ka[k])[:600], "alt": str(kb[k])[:600]}
        print(name, "SAME" if same else "DIFF")
    dst = Path("experiments/circular_v2/r17_results/dll_compare.json")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("mismatches", [k for k, v in out.items() if not v["same"]])


if __name__ == "__main__":
    main()
