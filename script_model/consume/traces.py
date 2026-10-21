"""每卡派生轨迹 JSONL：不混合根结果与条件推导，不回写 V2。"""
import json


def payload(it):
    return {"halted": it.halted, "path_conditions": it.path_conditions,
            "claimed": it.claimed,
            "instances": [i.to_json() for i in it.instances],
            "events": it.events, "unresolved_register": it.unresolved,
            "unsupported": it.unsupported}


def write_traces(runs, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for card_path, run in runs.items():
            it = run.get("interp")
            d = {"path": card_path, "input_unchanged": run.get("unchanged", False)}
            if it:
                d.update(payload(it))
                d["alternatives"] = [payload(b) for b in it.alternatives]
                d["path_limit_reached"] = it.path_limit_reached
            else:
                d["error"] = run.get("error")
            f.write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    return path
