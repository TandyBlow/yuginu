# -*- coding: utf-8 -*-
"""wire.report — 文本侧原子（评分层现状）与 V2 接线记录的差异报告。

- 文本侧经评分层真实解析器提取（CardDatabase.get_card + segment_card），
  基值列为评分层所有，报告中仅展示不移植；
- 差异按动作原子类型对齐：matched / text_unwired（文本侧有、三类之外，
  只列出不判缺失）/ v2_only；接线粒度差异（如 SEARCH vs SEARCH_ARCHETYPE）
  记入 notes，不静默；
- 本模块只读消费 scorer/，不修改评分层任何文件。
"""
import io
import json
import os
import sys

from .map import map_script

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
_SCORER = os.path.join(_ROOT, "scorer")
_SYS_READY = False


def _scorer_path():
    global _SYS_READY
    if not _SYS_READY:
        sys.path.insert(0, _SCORER)
        if sys.stdout.encoding != "utf-8":
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                          errors="replace")
        _SYS_READY = True


def text_atoms(cid, cdb, strings):
    """评分层文本解析 → [(row, type, sub_type, quantity, base_value)]。"""
    _scorer_path()
    from database.card_db import CardDatabase
    from parser.text_parser import segment_card
    from model.card import ROW_MAIN, ROW_PENDULUM
    db = CardDatabase(cdb, strings)
    card = segment_card(db.get_card(cid))
    out = []
    for row, tag in ((ROW_MAIN, "main"), (ROW_PENDULUM, "pendulum")):
        for a in card.ceffects[row]:
            out.append({"row": tag, "type": a.type, "sub_type": a.sub_type,
                        "quantity": a.quantity, "base_value": a.base_value,
                        "source_locations": sorted(a.source_locations)})
    return out


def _family(atom_type):
    """文本侧检索原子类型即子类（SEARCH_ARCHETYPE/SEARCH_ANY_CARD…），
    按 SEARCH 前缀归并到接线家族；其余类型逐一对应。"""
    return "SEARCH" if atom_type.startswith("SEARCH") else atom_type


def build_report(conn, cdb, strings, cards):
    """cards: [card_id] → 报告 dict（文本侧/V2 记录/对照三层分报）。"""
    wired = {"LP_RECOVER", "DESTROY", "SEARCH"}
    cards_out = []
    for cid in cards:
        row = conn.execute("select json from v2_script where path=?",
                           (f"script/c{cid}.lua",)).fetchone()
        if row is None:
            cards_out.append({"card_id": cid, "error": "V2 缺记录"})
            continue
        records = [r for r in map_script(json.loads(row[0]))
                   if r["atom_type"] in wired]  # 新增族只在 wire-export 中消费
        confirmed = {r["atom_type"] for r in records
                     if r.get("linkage") != "unresolved"}
        unresolved = [r for r in records
                      if r.get("linkage") == "unresolved"]
        texts = text_atoms(cid, cdb, strings)
        text_types = {_family(t["type"]) for t in texts}
        notes = []
        for r in records:
            for t in texts:
                if _family(t["type"]) == r["atom_type"] and \
                        t["type"] != r["atom_type"]:
                    notes.append(f"{r['atom_type']}: 文本侧 type={t['type']}"
                                 "（接线未细分，基值按评分层子类计）")
                    break
        cards_out.append({
            "card_id": cid,
            "text_atoms": texts,
            "v2_records": records,
            "matched": sorted(wired & text_types & confirmed),
            # 已接线类别文本有、V2 未检出：范围内缺失（真实缺口信号）
            "text_missing_wired": sorted((text_types & wired) - confirmed),
            "text_unwired": sorted(text_types - wired),
            "v2_only": sorted(confirmed - text_types),
            "v2_unresolved": [{"atom_type": r["atom_type"],
                               "via": r.get("via"), "span": r.get("span")}
                              for r in unresolved],
            "notes": notes})
    return {"cards": cards_out,
            "declaration": "最小接线仅覆盖 LP_RECOVER/DESTROY/SEARCH 三类"
                           "动作原子；text_missing_wired=范围内缺失（缺口"
                           "信号）；text_unwired 只列出不判缺失；"
                           "base_value 归评分层不随映射移植"}


def write_report(report, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    jp = os.path.join(out_dir, "wire-report.json")
    with open(jp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    lines = ["# ⑤ 最小评分接线：V2 → 评分输入映射差异报告", "",
             f"- 申明：{report['declaration']}。", ""]
    for c in report["cards"]:
        if c.get("error"):
            lines.append(f"## c{c['card_id']}：{c['error']}")
            continue
        lines += [f"## c{c['card_id']}", "",
                  f"- matched：{c['matched']}；v2_only：{c['v2_only']}",
                  f"- 范围内缺失（已接线类别文本有而 V2 未检出，缺口信号）："
                  f"{c['text_missing_wired']}",
                  f"- 文本侧未接线原子（只列出不判缺失）：{c['text_unwired']}"]
        for u in c["v2_unresolved"]:
            lines.append(f"- 检索关联未解析：via={u['via']} "
                         f"@span {u['span']}（不计 matched）")
        for n in c["notes"]:
            lines.append(f"- 粒度差：{n}")
        lines += ["", "| 侧 | 类型 | sub_type | 数量 | 基值/备注 |",
                  "| --- | --- | --- | --- | --- |"]
        for t in c["text_atoms"]:
            lines.append(f"| 文本 | {t['type']} | {t['sub_type']} "
                         f"| {t['quantity']} | {t['base_value']}（评分层） |")
        for r in c["v2_records"]:
            extra = r.get("amount", r.get("target", ""))
            lines.append(f"| V2 | {r['atom_type']} | {r.get('sub_type', '')} "
                         f"| {r.get('quantity')} | {extra}"
                         f" @{r['function']}:{r['span']} |")
        lines.append("")
    mp = os.path.join(out_dir, "wire-report.md")
    with open(mp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return mp, jp
