"""Run P0-E interference capability matrix on stored real endboards."""
import json
import time

from ..r8.semantics import SemanticSource
from . import common, interference as IF, semantics_r11


def run(records=None, max_records=4, out_name="matrix_r11"):
    if records is None:
        p = common.OUT / "endboards" / "endboards_E.jsonl"
        records = [json.loads(x) for x in
                   p.read_text(encoding="utf-8").splitlines() if x.strip()]
    records = records[:max_records]
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    t0 = time.perf_counter()
    out = IF.run_matrix(records, corpus=src.corpus, out_name=out_name)
    out["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    common.write_json(common.ensure("interference") / f"{out_name}.json", out)
    src.close()
    return out


if __name__ == "__main__":
    res = run()
    print(json.dumps({"summary": res["summary"],
                      "elapsed": res["elapsed_sec"]}, ensure_ascii=False))
