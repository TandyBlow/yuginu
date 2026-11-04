# -*- coding: utf-8 -*-
"""reports — ①-2 结构统计（卡片脚本/公共库分列）+ ①-3 失败与依赖未解析 + 明细导出。

口径：
- 分列：kind=card（13,222 卡片脚本）与 kind=lib（utility/procedure）各自聚合；
  缺口表用合并口径。
- **所有结论从当次聚合动态生成，无写死数字**（评审要求）。
- 术语：Goto/Label=Lua 跳转语法（goto 与其落点标签）；Effect 的 SetLabel/
  GetLabel=数值标签读写——两者无关，报告中不混用。
- 明细导出：detail 表全量 → docs/inventory/5-detail.tsv.gz（path,construct,key,
  line,extra），可追溯到文件与行号。
"""
import gzip
import os

from .run import load_all


def _scrub(s):
    """产物中的路径脱敏：家目录以 ~ 呈现，不携带部署机用户名/绝对路径。"""
    home = os.path.expanduser("~")
    return s.replace(home, "~") if home and home != "/" else s


def _table(counter, top=40):
    lines = ["| 名称 | 次数 |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in counter.most_common(top)]
    return lines


def _kv(counter):
    return [f"- {k}：{v}" for k, v in sorted(counter.items())] or ["- （无）"]


def structures_md(agg_card, agg_lib, meta, out_path, zip_path, db_path):
    zip_path, db_path = _scrub(zip_path), _scrub(db_path)
    cmd = (f"python -m script_model.cli inventory --zip {zip_path} --db {db_path} "
           f"&& python -m script_model.cli report --zip {zip_path} --db {db_path}")
    L = [f"# ①-2 结构统计（卡片脚本 {agg_card['n_files']} + 公共库 {agg_lib['n_files']}）",
         "", f"> 生成命令：`{cmd}`", "", f"> 运行元数据：{meta}", "",
         "> 计时口径：parse_seconds/analyze_seconds 为各 worker 分段耗时的跨进程累加"
         "（累计值，大于墙钟）；wall_seconds 为清点段（并行 parse+分类+入库）墙钟，"
         "不含 zip 读取与构建清空、报告生成、作业排队与启动；作业总耗时以调度器"
         " Elapsed 为准。各轮同口径数值可不同，以本库元数据为准。",
         "> 术语：Goto/Label=Lua 跳转语法；SetLabel/GetLabel=Effect 数值标签，两者无关。",
         "",
         "## A. 卡片脚本（kind=card）", "",
         "### 调用面（calls，Top 40）", ""]
    L += _table(agg_card["calls"])
    L += ["", "### 方法调用面（methods，Top 40）", ""]
    L += _table(agg_card["methods"])
    L += ["", "### Set* 三类（接口含义口径，接收者=效果变量）", ""]
    L += _kv(agg_card["set_class"])
    L += ["", "#### SetValue 首参参数类型（当次聚合实测，动态输出）", ""]
    L += _kv(agg_card["setvalue_param"])
    L += ["", "#### 处理函数槽位", ""]
    L += _kv(agg_card["slot"])
    L += ["", "### 未知接收者的 Set*（receiver_unknown，保留记录）", ""]
    L += _table(agg_card["receiver_unknown"], 20)
    L += ["", "### Effect 对象生命周期", ""]
    L += _kv(agg_card["lifecycle"])
    L += ["", "### 函数与 chk", ""]
    L += _kv(agg_card["chk"]) + _kv(agg_card["func"])
    L += ["", "### 控制流", ""]
    L += _kv(agg_card["ctrl"])
    L += ["", "### 特殊结构出现文件数", ""]
    L += _kv(agg_card["files_affected"])
    L += ["", "### 状态读写相关调用（calls+methods 两口径合计）", ""]
    for name in ("Duel.GetChainInfo", "Duel.SetTargetPlayer", "Duel.SetTargetParam",
                 "Duel.GetFirstTarget", "Duel.SetOperationInfo", "Duel.RegisterEffect",
                 "IsRelateToEffect", "GetLabel", "SetLabel", "GetLabelObject",
                 "SetLabelObject", "SetReset", "SetHintTiming", "SetDescription",
                 "Clone"):
        c = agg_card["calls"].get(name, 0) + agg_card["methods"].get(name, 0)
        if c:
            L.append(f"- {name}：{c}")
    L += ["", "## B. 公共库（kind=lib，utility.lua+procedure.lua）", "",
          "### 调用面（Top 20）", ""]
    L += _table(agg_lib["calls"], 20)
    L += ["", "### 控制流与函数形态", ""]
    L += _kv(agg_lib["ctrl"]) + _kv(agg_lib["func"])
    L += ["", "### aux 定义面", ""]
    L += [f"- 定义名总数：{len(agg_lib['aux_defs'])}（明细见 detail 导出）"]
    L += ["", "## 汇总口径说明", "",
          "- 缺口表（①-4）使用 card+lib 合并聚合；本文件 A/B 分列满足", 
          "  「分别输出卡片脚本和公共库统计」要求。", ""]
    _write(out_path, L)


def failures_md(conn, xc, out_path, db_path):
    db_path = _scrub(db_path)
    parse_fail, decode_fail = [], []
    for path, kind, okf, err, stats in load_all(conn):
        if okf:
            continue
        (decode_fail if err and err.startswith("DECODE") else parse_fail).append(
            (path, err or "?"))
    L = ["# ①-3 解析失败与依赖未确认清单", "",
         f"> 生成命令：`python -m script_model.cli report --zip <zip> --db {db_path}`", "",
         f"## 语法解析失败：{len(parse_fail)} 件", ""]
    L += [f"- `{p}`：{e}" for p, e in parse_fail] or ["- （无）"]
    L += ["", f"## 解码失败：{len(decode_fail)} 件", ""]
    L += [f"- `{p}`：{e}" for p, e in decode_fail] or ["- （无）"]
    L += ["", "## aux 依赖未解析", "",
          f"- 全池 aux 调用 {xc['calls']} / 引用 {xc['refs']} / 已覆盖 {xc['covered']}",
          f"- **未解析 {len(xc['unresolved'])} 条**（口径：调用要求可调用定义；"
          "引用要求有声明；=nil 不算函数定义；跨脚本定义静态不可知加载顺序）", ""]
    L += [f"- `{p}`：{use} `aux.{name}` → {where}"
          for p, name, use, where in xc["unresolved"]] or ["- （无）"]
    _write(out_path, L)


def export_detail(conn, out_dir):
    """detail 表全量 → 3 份 gzip TSV 分片（单批 ~0.65MB，适配推送网络阈值）。"""
    rows = conn.execute(
        "SELECT path,construct,key,line,extra FROM detail ORDER BY path,line").fetchall()
    k = 3
    n_total = 0
    for i in range(k):
        part = rows[i * len(rows) // k:(i + 1) * len(rows) // k]
        out_path = os.path.join(out_dir, f"5-detail.part{i + 1}of{k}.tsv.gz")
        with gzip.open(out_path, "wt", encoding="utf-8", compresslevel=9) as f:
            if i == 0:
                f.write("path\tconstruct\tkey\tline\textra\n")
            for r in part:
                f.write("\t".join(str(x) for x in r) + "\n")
        n_total += len(part)
    return n_total


def _write(out_path, lines):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
