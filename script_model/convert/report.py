# -*- coding: utf-8 -*-
"""report — ③全池转换报告：card/lib 分列统计后汇总（评审要求分列再汇总），
失败明细逐条列出（可追溯到文件）；数字当次动态生成不写死。
放行条件：build_complete=1 且 build_zip_hash 与当前库一致。
入库校验：card_id/赋值目标/engine_env.libs 全量扫描 + jsonschema 抽样。
"""
import gzip
import json
import os

from .build import ensure_buildable, get_meta, load_report_rows


def _tally(rows, kind=None):
    """→ 分列统计（kind=None 汇总）。"""
    t = {"files": 0, "ok": 0, "fail": 0, "partial": 0, "complete": 0,
         "unexplained": 0, "rt_det": 0, "failures": []}
    for path, k, status, n_un, n_rt, err in rows:
        if kind and k != kind:
            continue
        t["files"] += 1
        t["unexplained"] += n_un or 0
        t["rt_det"] += n_rt or 0
        if err:
            t["fail"] += 1
            t["failures"].append((path, err))
            continue
        t["ok"] += 1
        t[status] = t.get(status, 0) + 1
    return t


def _section(title, t, out):
    out.append(f"## {title}\n")
    out.append(f"- 文件数：{t['files']}（成功 {t['ok']} / 失败 {t['fail']}）")
    out.append(f"- status：partial {t['partial']} / complete {t['complete']}")
    out.append(f"- unexplained 合计：{t['unexplained']}；rt_det 合计："
               f"{t['rt_det']}\n")


def write_report(conn, zip_hash, out_dir, validate_n=200):
    """→ (报告路径, 统计+校验结果)。构建未完成或哈希不符即拒绝。
    校验：card_id/赋值目标/libs 全量扫描 + jsonschema 抽样（入库消费闸门）。"""
    ensure_buildable(conn, zip_hash)
    rows = load_report_rows(conn)
    card, lib, allr = _tally(rows, "card"), _tally(rows, "lib"), _tally(rows)
    val = _validate(conn, validate_n, zip_hash)
    blocking = (val["bad_card_id"] + val["bad_targets"] + val["no_libs"]
                + val["bad_zipsha"] + val["schema_errs"])
    if blocking:   # 校验未过：不落任何报告文件（阻断先于写盘）
        raise SystemExit(f"入库校验未过（{len(blocking)} 处），拒绝出报告："
                         f"{blocking[:3]}")
    out = ["# ③ 全池 V2 转换报告", "",
           f"- zip 哈希：`{zip_hash}`；wall_seconds："
           f"{get_meta(conn, 'wall_seconds')}；workers：{get_meta(conn, 'workers')}",
           ""]
    _section("数字卡（kind=card）", card, out)
    _section("公共库（kind=lib）", lib, out)
    _section("汇总（card+lib）", allr, out)
    if allr["failures"]:
        out.append("## 失败明细\n")
        out.extend(f"- `{p}`：{e}" for p, e in allr["failures"])
        out.append("")
    out.append("## 入库校验\n")
    out.append(f"- card_id 缺失（全量）：{len(val['bad_card_id'])}；"
               f"非法赋值目标（全量）：{len(val['bad_targets'])}；"
               f"libs 为空（全量）：{len(val['no_libs'])}")
    out.append(f"- jsonschema 抽样：{val['sampled']} 张，"
               f"失败 {len(val['schema_errs'])}\n")
    for e in val["schema_errs"][:10]:
        out.append(f"  - {e}")
    skipped = json.loads(get_meta(conn, "skipped_lua") or "[]")
    if skipped:   # 非卡非库的 .lua 不静默：列出未分类清单
        out.append(f"- 未分类 lua（未入池）：{len(skipped)}")
        out.extend(f"  - `{p}`" for p in skipped[:20])
        if len(skipped) > 20:
            out.append(f"  - …其余 {len(skipped) - 20} 条见构建元数据")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "build.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    _export_failures_gz(out_dir, allr["failures"])
    return path, {"card": card, "lib": lib, "all": allr, "validation": val}


def _export_failures_gz(out_dir, failures):
    """失败明细另存 tsv.gz；无失败时清残留（防坏构建旧物误导）。"""
    path = os.path.join(out_dir, "failures.tsv.gz")
    if not failures:
        if os.path.exists(path):
            os.remove(path)
        return None
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for p, e in failures:
            f.write(f"{p}\tFAIL\t{e}\n")
    return path


def _validate(conn, n_sample, zip_hash):
    """入库校验：全量扫 card_id/赋值目标(仅 Name/Field/DynIndex)/libs 非空；
    jsonschema 抽样结构校验。"""
    import jsonschema
    from ..format import check as ck
    schema = json.loads(ck.SCHEMA.read_text(encoding="utf-8"))
    rows = list(conn.execute(
        "SELECT path,kind,json FROM v2_script ORDER BY path"))
    val = {"bad_card_id": [], "bad_targets": [], "no_libs": [],
           "bad_zipsha": [], "schema_errs": [], "sampled": 0}
    step = max(1, len(rows) // max(1, n_sample))
    for i, (path, kind, js) in enumerate(rows):
        if js is None:   # 转换失败行：无 JSON，错误已在失败明细入账
            continue
        d = json.loads(js)
        if kind == "card" and not d.get("card_id"):
            val["bad_card_id"].append(path)
        elif kind == "card" and d.get("card_id") and                 f"script/c{d['card_id']}.lua" != path:
            val["bad_card_id"].append(path)
        if d.get("source", {}).get("zip_sha256") != zip_hash:
            val["bad_zipsha"].append(path)
        if not d.get("engine_env", {}).get("libs"):
            val["no_libs"].append(path)
        if not _targets_ok(d):
            val["bad_targets"].append(path)
        if i % step == 0 and val["sampled"] < n_sample:
            val["sampled"] += 1
            try:
                jsonschema.validate(d, schema)
            except Exception as e:
                val["schema_errs"].append(f"{path}: {str(e)[:120]}")
    return val


def _targets_ok(d):
    """子树内赋值目标合法：Assign 为 Name/Field/DynIndex；LocalAssign 仅
    Name（比 schema 宽松项收紧到逐节点口径）。"""
    stack = [d]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("node") in ("Assign", "LocalAssign"):
                for t in x.get("targets") or []:
                    ok = t.get("node") in ("Name", "Field", "DynIndex")
                    if x["node"] == "LocalAssign" and \
                            t.get("node") != "Name":
                        ok = False
                    if not ok:
                        return False
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    return True
