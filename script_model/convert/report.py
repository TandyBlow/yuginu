# -*- coding: utf-8 -*-
"""report — ③全池转换报告：card/lib 分列统计后汇总（评审要求分列再汇总），
失败明细逐条列出（可追溯到文件）；数字当次动态生成不写死。
放行条件：build_complete=1 且 build_zip_hash 与当前 --zip 一致。
"""
import gzip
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


def write_report(conn, zip_path, zip_hash, out_dir):
    """→ (报告路径, 汇总统计)。构建未完成或哈希不符即拒绝。"""
    ensure_buildable(conn, zip_hash)
    rows = load_report_rows(conn)
    card, lib, allr = _tally(rows, "card"), _tally(rows, "lib"), _tally(rows)
    zh = get_meta(conn, "build_zip_hash") or ""
    out = ["# ③ 全池 V2 转换报告", "",
           f"- zip 哈希：`{zh[:16]}…`；wall_seconds："
           f"{get_meta(conn, 'wall_seconds')}；workers：{get_meta(conn, 'workers')}",
           ""]
    _section("数字卡（kind=card）", card, out)
    _section("公共库（kind=lib）", lib, out)
    _section("汇总（card+lib）", allr, out)
    if allr["failures"]:
        out.append("## 失败明细\n")
        out.extend(f"- `{p}`：{e}" for p, e in allr["failures"])
        out.append("")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "build.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    _export_failures_gz(out_dir, allr["failures"])
    return path, {"card": card, "lib": lib, "all": allr}


def _export_failures_gz(out_dir, failures):
    """失败明细另存 tsv.gz（可追溯：path\\tstatus\\terror）。"""
    if not failures:
        return None
    path = os.path.join(out_dir, "failures.tsv.gz")
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for p, e in failures:
            f.write(f"{p}\tFAIL\t{e}\n")
    return path
