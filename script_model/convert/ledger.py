# -*- coding: utf-8 -*-
"""ledger — ③完成率台账：逐脚本明细 ledger.tsv.gz + 分类汇总 ledger.md，
④消费层的直接输入。放行门槛与 convert-report 相同：build_complete=1 且
build_zip_hash 与当前 --zip 一致（中断/错配即拒绝，先校验后写盘）。
数字当次动态生成不写死；unexplained 按效果 JSON 的 unexplained.code 分类。
TSV 的 code 与 unexplained_ids 按位置一一对应（分号分隔）。位置由 @handler
后缀结合 functions 表定位；无后缀为 initial_effect 体，不是顶层 chunk。
partial 卡按 unexplained 数分桶（完成度分布）；rt_det 按 card 密度分桶。
"""
import gzip
import json
import os
import re

from .build import ensure_buildable, get_meta, load_report_rows

_CARD_ID = re.compile(r"script/c(\d+)\.lua\Z")
_TSV_COLS = ("path", "kind", "card_id", "status", "unexplained", "rt_det",
             "unexplained_ids", "code", "error")
_RT_BUCKETS = (("0", 0, 0), ("1-20", 1, 20), ("21-100", 21, 100),
               ("101-500", 101, 500), (">500", 501, None))
_UX_BUCKETS = (("1", 1, 1), ("2", 2, 2), ("3-5", 3, 5), (">5", 6, None))


def _bucket(n, buckets):
    for label, lo, hi in buckets:
        if lo <= n and (hi is None or n <= hi):
            return label
    return buckets[-1][0]


def _entries(script):
    """按 unexplained_ids 顺序关联效果记录；缺 code 显式留账，不猜前缀。"""
    effects = {e["node_id"]: e for e in script.get("effects", [])}
    for uid in script.get("unexplained_ids") or []:
        code = (effects.get(uid, {}).get("unexplained") or {}).get("code")
        yield uid, code or "missing_code"


def _location(uid, functions):
    tag = uid.rsplit("@", 1)[1] if "@" in uid and not uid.startswith(
        "reg@") else None
    if uid.startswith("reg@") and uid.count("@") >= 2:
        tag = uid.rsplit("@", 1)[1]
    matches = [name for name, fn in functions.items()
               if (name.rsplit(".", 1)[-1] == tag if tag else
                   fn.get("role") == "initial")]
    return "|".join(sorted(matches)) if matches else (
        f"unmapped@{tag}" if tag else "initial_effect")


def classify(path, script):
    """效果 JSON → (code Counter, 函数位置 Counter, 缺 code 明细)。"""
    cls, slots, other = {}, {}, []
    for u, code in _entries(script):
        cls[code] = cls.get(code, 0) + 1
        loc = _location(u, script.get("functions") or {})
        slots[loc] = slots.get(loc, 0) + 1
        if code == "missing_code":
            other.append((path, u))
    return cls, slots, other


def _card_id(path):
    m = _CARD_ID.fullmatch(path)
    return m.group(1) if m else ""


def _collect(conn, rows):
    """逐行展开 → (tsv 行, 分类/桶/明细聚合)。unexplained>0 才解析 JSON。"""
    scripts = {p: json.loads(js)
               for p, js in conn.execute(
                   "SELECT path,json FROM v2_script WHERE unexplained>0")}
    tsv, tally, cls_all, slots_all, others = [], {}, {}, {}, []
    ux, rt_card = {}, []
    for path, kind, status, n_un, n_rt, err in rows:
        script = scripts.get(path) or {}
        entries = list(_entries(script))
        ids = [uid for uid, _ in entries]
        tsv.append((path, kind, _card_id(path), status or "", n_un or 0,
                    n_rt or 0, ";".join(ids),
                    ";".join(code for _, code in entries), err or ""))
        t = tally.setdefault(kind, {"files": 0, "complete": 0, "partial": 0,
                                    "fail": 0, "unexplained": 0, "rt_det": 0})
        t["files"] += 1
        t["unexplained"] += n_un or 0
        t["rt_det"] += n_rt or 0
        if err:
            t["fail"] += 1
        elif status in ("complete", "partial"):
            t[status] += 1
        if kind == "card" and not err:
            rt_card.append(n_rt or 0)
            if status == "partial":
                b = _bucket(n_un or 0, _UX_BUCKETS)
                ux[b] = ux.get(b, 0) + 1
        cls, slots, other = classify(path, script)
        for m in (cls, slots):
            dst = cls_all if m is cls else slots_all
            for k, v in m.items():
                dst[k] = dst.get(k, 0) + v
        others += other
    return tsv, tally, cls_all, slots_all, others, ux, rt_card


def _pct(n, d):
    return round(n * 100.0 / d, 2) if d else 0.0


def _section(t, title, out):
    out.append(f"## {title}\n")
    out.append(f"- 文件数：{t['files']}（complete {t['complete']} = "
               f"{_pct(t['complete'], t['files'])}%，partial {t['partial']}"
               f" = {_pct(t['partial'], t['files'])}%，fail {t['fail']}）")
    out.append(f"- unexplained 合计：{t['unexplained']}；rt_det 合计："
               f"{t['rt_det']}\n")


def _md(tally, cls_all, slots_all, others, ux, rt_card, zip_hash, wall,
        workers, out):
    card, lib = tally["card"], tally["lib"]
    allr = {k: sum(t[k] for t in (card, lib)) for k in
            ("files", "complete", "partial", "fail", "unexplained", "rt_det")}
    out.append("# ③ 完成率台账（ledger）\n")
    out.append(f"- zip 哈希：`{zip_hash}`；wall_seconds：{wall}；"
               f"workers：{workers}\n")
    _section(card, "数字卡（kind=card）", out)
    _section(lib, "公共库（kind=lib）", out)
    _section(allr, "汇总（card+lib）", out)
    out.append("## unexplained 分类（JSON unexplained.code）\n")
    for code in sorted(set(cls_all) | {"lib_created_effect", "unresolved_register"}):
        out.append(f"- {code}：{cls_all.get(code, 0)}")
    out.append("- TSV 的 code 与 unexplained_ids 逐项对应，以分号分隔。")
    out.append("- 定位：@handler 后缀结合 functions 表；无后缀是 "
               "initial_effect 体，不是顶层 chunk。\n")
    slot_line = " / ".join(f"{k} {v}" for k, v in
                           sorted(slots_all.items(), key=lambda x: -x[1]))
    out.append(f"- 缺口所在函数：{slot_line}")
    out.extend(f"  - `{p}`：`{u}`" for p, u in others)
    out.append("\n## partial 卡完成度（按 unexplained 数分桶）\n")
    out.append("- " + " / ".join(f"{b}：{ux.get(b, 0)}"
                                 for b, *_ in _UX_BUCKETS))
    rt = sorted(rt_card)
    mid = rt[len(rt) // 2] if rt else 0
    mean = round(sum(rt) / len(rt), 2) if rt else 0
    out.append("\n## rt_det 密度（card）\n")
    out.append(f"- 合计 {sum(rt_card)}；均值 {mean}；中位 {mid}")
    dist = {b: 0 for b, *_ in _RT_BUCKETS}
    for n in rt_card:
        dist[_bucket(n, _RT_BUCKETS)] += 1
    out.append("- " + " / ".join(f"{b}：{dist[b]}" for b, *_ in _RT_BUCKETS))
    out.append("")


def write_ledger(conn, zip_hash, out_dir):
    """→ (ledger.md 路径, 汇总 dict)。门槛未过抛 SystemExit 不落盘。"""
    ensure_buildable(conn, zip_hash)
    rows = load_report_rows(conn)
    wall, workers = (get_meta(conn, k) for k in ("wall_seconds", "workers"))
    tsv, tally, cls_all, slots_all, others, ux, rt_card = _collect(conn, rows)
    out = []
    _md(tally, cls_all, slots_all, others, ux, rt_card, zip_hash, wall,
        workers, out)
    os.makedirs(out_dir, exist_ok=True)
    path_md = os.path.join(out_dir, "ledger.md")
    with open(path_md, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    path_tsv = os.path.join(out_dir, "ledger.tsv.gz")
    with gzip.open(path_tsv, "wt", encoding="utf-8") as f:
        f.write("\t".join(_TSV_COLS) + "\n")
        for row in tsv:
            f.write("\t".join(str(x) for x in row) + "\n")
    return path_md, {"rows": len(tsv), "card": tally["card"],
                     "lib": tally["lib"], "cls": cls_all, "slots": slots_all,
                     "others": others, "ux_buckets": ux, "rt_card": rt_card}
