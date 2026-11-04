# -*- coding: utf-8 -*-
"""consume.runner — 逐卡消费与 76 条对账：状态分类逐条留账不漏记（L13）。

- consume_card：读 JSON → 深拷贝快照 → Interp 执行 → 输入不可变校验
  （消费不改输入）→ 认领对账；
- 对账口径：记录归属函数与 ledger._location 同解（无 @ 为 initial_effect，
  @x 为末段 x 的函数）；归属函数已执行而未认领 → 输入缺口或 helper 待实现，
  不放宽口径；
- classify_row：executed_structural / helper_pending / input_gap /
  exec_error / record_missing / handler_scope，76 条各恰好一行状态。
"""
import copy
import json

from .interp import Interp

TSV_COLS = ("path", "card_id", "function", "node_id", "helper",
            "scope_profile", "status", "detail", "trace")


def load_rows(tsv_path):
    import csv
    with open(tsv_path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_script(conn, path):
    row = conn.execute("select json from v2_script where path=?",
                       (path,)).fetchone()
    return json.loads(row[0]) if row else None


def consume_card(conn, registry, path, card_id=None):
    """单卡消费：执行+对账 → CardRun 字典（不回填③记录）。"""
    d = load_script(conn, path)
    if d is None:
        return {"path": path, "error": "record_missing"}
    snap = copy.deepcopy(d)
    interp = Interp(d, registry).run()
    unchanged = copy.deepcopy(d) == snap
    owned = _owned_by_executed(interp)
    return {"path": path, "interp": interp, "unchanged": unchanged,
            "owned": owned, "functions": d.get("functions") or {},
            "records": {e["node_id"]: e for e in d.get("effects", [])},
            "card_id": card_id or d.get("card_id")}


def _owned_by_executed(interp):
    """已执行函数集合：initial_effect（含 top_body 中的装配）；其余为
    handler 作用域，载入期不进入。"""
    return set(interp.executed_functions)


def owner_of(node_id, functions):
    """与③ ledger._location 同解：记录归属函数键。"""
    if "@" in node_id:
        tag = node_id.rsplit("@", 1)[1]
        for k in functions:
            if k.rsplit(".", 1)[-1] == tag:
                return k
        return None
    for k in functions:
        if k.endswith(".initial_effect"):
            return k
    return None


def classify(run, node_id):
    """单条记录 → (status, detail, trace)。76 条逐条有状态（L13）。"""
    rec = run["records"].get(node_id)
    if rec is None:
        return "record_missing", "卡 JSON 无此 node_id", ""
    owner = owner_of(node_id, run["functions"])
    if owner not in run["owned"]:
        return "handler_scope", f"创建位于未执行函数 {owner}（载入期不进入）", ""
    claim = run["interp"].claim_for(node_id)
    if run["interp"].halted:
        return "execution_pending", f"执行未完成：{run['interp'].halted}（候选路径另账）", ""
    if claim:
        tr = _trace(run, claim)
        return "executed_structural", "结构装配已执行（快照/绑定见 trace）", tr
    reason = _pending_helper(rec, run["interp"].registry)
    if reason:
        return "helper_pending", f"{reason}（定义已定位，未执行装配）", ""
    return "input_gap", "归属函数已执行但无创建认领（输入缺口）", ""


def _pending_helper(rec, registry):
    cre = rec.get("creation") or {}
    if cre.get("node") != "Call":
        return None
    cal = cre.get("callee") or {}
    if cal.get("node") == "Field" and (cal.get("obj") or {}).get("id") in (
            "aux", "Auxiliary"):
        name = cal.get("name")
        if not registry.entry(name).supported:
            return f"helper {name} 尚未支持"
    return None


def _trace(run, claim):
    interp = run["interp"]
    eff_id = claim.get("effect")
    steps = [f"{e['kind']}@{e.get('span')}" for e in interp.events
             if e.get("effect") == eff_id]
    inst = next((i for i in interp.instances if i.id == eff_id), None)
    reg = [r["via"] for r in (inst.registrations if inst else [])]
    return f"{eff_id} [{' '.join(steps)}] reg={reg or '-'}"


def consume_rows(conn, registry, rows, runs_out=None):
    """按 TSV 逐行产出状态行；同卡只执行一次（L13 计数与基线对表）。
    返回 (状态行, 输入不可变校验全过标志)。"""
    out, cache = [], {}
    for r in rows:
        path = r["path"]
        if path not in cache:
            cache[path] = consume_card(conn, registry, path,
                                       _int(r.get("card_id")))
        run = cache[path]
        if run.get("error"):
            status, detail, trace = "record_missing", run["error"], ""
        else:
            status, detail, trace = classify(run, r["node_id"])
        out.append({"path": path, "card_id": r.get("card_id"),
                    "function": r.get("function"), "node_id": r["node_id"],
                    "helper": r.get("helper"),
                    "scope_profile": r.get("scope_profile"),
                    "status": status, "detail": detail, "trace": trace})
    unchanged = all(run.get("unchanged") for run in cache.values())
    if runs_out is not None:
        runs_out.update(cache)
    return out, unchanged


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None
