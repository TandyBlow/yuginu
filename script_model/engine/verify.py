"""真实引擎差分、变异负例、live 清单消费及独立报告。"""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from script_model.consume.gate import check_meta, scan_pool
from .corpus import Corpus, sha
from .emitsteps import script
from .extended import cases_extra
from .run import run
from .runtime_report import runtime_report
from .scenarios import cases


def isolated(case, mode, root):
    try:
        result = subprocess.run([sys.executable, "-m", "script_model.engine.worker", case["name"], mode],
                                cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=30)
        if result.returncode:
            return {"errors": [f"native worker exit {result.returncode}", result.stderr[-3000:]]}
        return json.loads(result.stdout)
    except (subprocess.TimeoutExpired, ValueError) as exc:
        return {"errors": [str(exc)]}


def wellformed(result, name):
    """分支结果须自证完成：错误为空、事件全部合法（非 dict 不得绕过收尾
    校验）、含场景起止标记（两侧名称都匹配、begin 在 done 之前且 done
    收尾）与必要字段；双方各自成立才进入差分，否则一律失败（双空比较
    不得判通过）。"""
    if not isinstance(result, dict) or result.get("errors") != []:
        return ["errors"]
    events = result.get("events")
    if not isinstance(events, list) or not events:
        return ["events"]
    if not all(isinstance(e, dict) for e in events):
        return ["events"]
    seq = [e.get("name") for e in events]
    if "scenario.begin" not in seq or "scenario.done" not in seq:
        return ["scenario_markers"]
    if seq.index("scenario.begin") > seq.index("scenario.done"):
        return ["scenario_order"]
    if seq[-1] != "scenario.done":
        return ["scenario_done_last"]
    named = [e for e in events
             if e.get("name") in ("scenario.begin", "scenario.done")]
    if not all(e.get("args") and e["args"][0] == name for e in named):
        return ["scenario_name"]
    states, loaded = result.get("states"), result.get("loaded")
    if not isinstance(states, list) or len(states) < 2:
        return ["states"]
    if not isinstance(loaded, list) or not loaded:
        return ["loaded"]
    if not isinstance(result.get("responses_used"), int):
        return ["responses_used"]
    return []


def mutation_check(corpus):
    case = cases()[0]
    path = f"script/c{case['card_id']}.lua"
    d = copy.deepcopy(corpus.document(path))
    fn = d["functions"]["c2139640.operation"]
    fn["body"]["body"][0]["expr"]["args"][1]["value"] = 301
    reference = run(corpus, case, "lua")
    mutated = run(corpus, case, "v2", {path: script(d)})
    detected = (not wellformed(reference, case["name"])
                and not wellformed(mutated, case["name"])
                and reference["states"] != mutated["states"])
    return {"detected": bool(detected), "mutation": "first Recover amount 300 -> 301 in V2",
            "reference_after": reference["states"][-1], "mutated_after": mutated["states"][-1]}


def verify(out):
    corpus = Corpus()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    db_path = corpus.root / "script_model/_out/v2.sqlite3"
    before = sha(db_path)
    try:
        bad = check_meta(corpus.db, corpus.baseline)
        scan = scan_pool(corpus.db, corpus.baseline)
        if bad or scan["bad"]:
            raise ValueError(f"input gate: {bad}, {scan['bad']}")
        comparisons = []
        for case in cases() + cases_extra():
            reference = isolated(case, "lua", corpus.root)
            native = isolated(case, "v2", corpus.root)
            gate_lua = wellformed(reference, case["name"])
            gate_v2 = wellformed(native, case["name"])
            differences = [key for key in ("events", "states", "messages", "responses_used", "loaded")
                           if reference.get(key) != native.get(key)]
            passed = not gate_lua and not gate_v2 and not differences
            comparisons.append({"name": case["name"], "card_id": case["card_id"],
                                "passed": passed, "differences": differences,
                                "gate_failures": [gate_lua, gate_v2],
                                "fixture": case, "lua": reference, "v2": native})
        runtime = runtime_report(corpus)
        mutation = mutation_check(corpus)
        paths = sorted({path for c in comparisons for path in c["v2"].get("loaded", [])})
        provenance = [{"path": path, "source_sha256": corpus.document(path)["source"]["sha256"],
                       "emitted_sha256": hashlib.sha256(corpus.load(path)).hexdigest()}
                      for path in paths]
        report = {"inputs": corpus.hashes, "v2_db_unchanged": before == sha(db_path),
                  "v2_db_sha256": before, "v2_scripts": provenance,
                  "scan": scan, "comparisons": comparisons, "runtime": runtime,
                  "mutation": mutation, "passed": all(c["passed"] for c in comparisons)
                  and runtime["input_unchanged"] and runtime["requests_passed"] and mutation["detected"]}
        report["passed"] = report["passed"] and report["v2_db_unchanged"]
        (out / "engine-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        lines = ["# ④ 同版引擎场景对照与运行时适配", "",
                 f"- 场景：{sum(c['passed'] for c in comparisons)}/{len(comparisons)} 通过，覆盖六张固定样例。",
                 "- 两边使用同一 ocgcore.dll、CDB、初始场面、种子与响应；逐项比较引擎事件、最终状态和原始消息字节。",
                 "- V2 后端编译 functions/top_body（含三库与依赖卡），不使用原 Lua 补漏；源 Lua 仅用作独立参考分支。",
                 f"- 运行时清单：真实引擎完成 {runtime['resolved_total']} 次读取/副作用请求：{runtime['resolved']}。",
                 f"- 清单外仍有 {runtime['native_actions_pending']} 次原生动作待实现；详见 JSON，不宣称整卡完全适配。",
                 f"- live 创建点状态：{runtime['counts']}；L11/L12 的 handler 不提前进入。",
                 f"- 变异负例检出：{mutation['detected']}（V2 首次 Recover 300 改为 301，最终 LP 出现差异）。",
                 f"- V2 SQLite 原文件字节不变：{report['v2_db_unchanged']}；rt_det={scan['rt_det']}，unresolved_register={scan['unresolved_register']}。",
                 "", "| 场景 | 卡 | 结果 |", "| --- | --- | --- |"]
        lines += [f"| {c['name']} | {c['card_id']} | {'通过' if c['passed'] else '失败'} |" for c in comparisons]
        lines += ["", "完整证据见 [engine-results.json](engine-results.json)；范围与限制见 [engine-acceptance.md](../engine-acceptance.md)。"]
        (out / "engine-run.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return report
    finally:
        corpus.close()
