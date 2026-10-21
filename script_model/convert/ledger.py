# -*- coding: utf-8 -*-
"""ledger — ③完成率台账：逐脚本明细 ledger.tsv.gz + 分类汇总 ledger.md，
④消费层的直接输入。放行门槛与 convert-report 相同：build_complete=1 且
build_zip_hash 与当前 --zip 一致（中断/错配即拒绝，先校验后写盘）。
数字当次动态生成不写死；unexplained 前缀分类口径：
- reg@行号        → register/顶层；
- reg@行号@末段名 → register/处理函数（按末段名分槽统计）；
- 裸 e<编号>      → effect_var（效果变量未解析，node_id 可回溯）；
- 其余            → other（量少，逐条列出可追溯）。
partial 卡按 unexplained 数分桶（完成度分布）；rt_det 按 card 密度分桶。
"""
import gzip
import json
import os
import re

from .build import ensure_buildable, get_meta, load_report_rows

_CARD_ID = re.compile(r"script/c(\d+)\.lua\Z")
_TSV_COLS = ("path", "kind", "card_id", "status", "unexplained", "rt_det",
             "unexplained_ids", "error")
_RT_BUCKETS = (("0", 0, 0), ("1-20", 1, 20), ("21-100", 21, 100),
               ("101-500", 101, 500), (">500", 501, None))
_UX_BUCKETS = (("1", 1, 1), ("2", 2, 2), ("3-5", 3, 5), (">5", 6, None))


def _bucket(n, buckets):
    for label, lo, hi in buckets:
        if lo <= n and (hi is None or n <= hi):
            return label
    return buckets[-1][0]


def classify(path, ids):
    """unexplained id 清单 → (分类 Counter, 处理函数槽位 Counter,
    other 明细 [(path, id)])。"""
    cls, slots, other = {}, {}, []
    for u in ids or []:
        if u.startswith("reg@"):
            parts = u.split("@")
            key = "register/top" if len(parts) == 2 else "register/handler"
            cls[key] = cls.get(key, 0) + 1
            if len(parts) >= 3:
                slots[parts[2]] = slots.get(parts[2], 0) + 1
        elif re.fullmatch(r"e\d+\Z", u):
            cls["effect_var"] = cls.get("effect_var", 0) + 1
        else:
            cls["other"] = cls.get("other", 0) + 1
            other.append((path, u))
    return cls, slots, other


def _card_id(path):
    m = _CARD_ID.fullmatch(path)
    return m.group(1) if m else ""


def _collect(conn, rows):
    """逐行展开 → (tsv 行, 分类/桶/明细聚合)。unexplained>0 才解析 JSON。"""
    ids_map = {p: json.loads(js).get("unexplained_ids") or []
               for p, js in conn.execute(
                   "SELECT path,json FROM v2_script WHERE unexplained>0")}
    tsv, tally, cls_all, slots_all, others = [], {}, {}, {}, []
    ux, rt_card = {}, []
    for path, kind, status, n_un, n_rt, err in rows:
        ids = ids_map.get(path) or []
        tsv.append((path, kind, _card_id(path), status or "", n_un or 0,
                    n_rt or 0, ";".join(ids), err or ""))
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
        cls, slots, other = classify(path, ids)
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
    out.append("## unexplained 分类\n")
    reg = cls_all.get("register/top", 0) + cls_all.get("register/handler", 0)
    out.append(f"- register：{reg}（顶层 {cls_all.get('register/top', 0)} / "
               f"处理函数 {cls_all.get('register/handler', 0)}）")
    slot_line = " / ".join(f"{k} {v}" for k, v in
                           sorted(slots_all.items(), key=lambda x: -x[1]))
    out.append(f"- 处理函数槽位分布：{slot_line}")
    out.append(f"- effect_var：{cls_all.get('effect_var', 0)}")
    out.append(f"- other：{cls_all.get('other', 0)}")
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
