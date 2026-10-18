# -*- coding: utf-8 -*-
"""reports — ①-2 结构统计 + ①-3 解析失败与依赖未确认清单。

统计口径（①-2 全部条目共用）：
- 统计对象：script.zip 内 c*.lua 卡片脚本；仅 parse_ok=1 的文件参与聚合，
  失败文件单独进①-3。
- calls：点分静态调用 a.b(...)（含裸全局 f(...)）；完整名计数，跨文件求和。
- methods：方法调用 a:b(...) 按方法名计数，不区分接收者。
- Set* 三类：接收者为"Effect.CreateEffect/GlobalEffect/Clone 赋值目标变量"
  且方法名以 Set 开头的调用 → handler_slot（SetCondition/SetCost/SetTarget/
  SetOperation 且首参为函数或名字引用）/ setvalue_param（SetValue 按首参参数
  类型分桶）/ attr_set（其余，含 SetLabel——标签写入、后写覆盖）。
- chk：函数参数含 chk 记 funcs_with_chk；其体内直接 If 的 test 同时含 chk 名与
  数字字面量记 chk0_if；含 chkc 记 chkc_if。
- files_affected：该结构出现在多少个解析成功文件中。
"""
from .run import load_all


def _fmt_counter(c, top=40, total_files=None):
    lines = ["| 名称 | 次数 |" + (" 出现文件数 |" if total_files else "")]
    lines.append("|---|---|" + ("---|" if total_files else ""))
    for k, v in c.most_common(top):
        lines.append(f"| {k} | {v} |" + ("" if not total_files else "|"))
    return lines


def structures_md(agg, meta, out_path, zip_path, db_path):
    cmd = (f"python -m script_model.cli inventory --zip {zip_path} --db {db_path} "
           f"&& python -m script_model.cli report --db {db_path}")
    n = agg["n_files"]
    L = [f"# ①-2 结构统计（解析成功 {n} 文件）", "",
         f"> 生成命令：`{cmd}`", "",
         f"> 运行元数据：{meta}", "",
         "## 命名空间调用面（calls，Top 40 / 全部见 sqlite）", ""]
    L += _fmt_counter(agg["calls"], 40)
    L += ["", "## 方法调用面（methods，Top 40）", ""]
    L += _fmt_counter(agg["methods"], 40)
    L += ["", "## Set* 三类分类（接收者=效果变量）", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["set_class"].items())]
    L += ["", "### SetValue 首参参数类型", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["setvalue_param"].items())]
    L += ["", "### 处理函数槽位（SetCondition/SetCost/SetTarget/SetOperation）", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["slot"].items())]
    L += ["", "## Effect 对象生命周期", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["lifecycle"].items())]
    L += ["", "## 函数与 chk 形态", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["chk"].items())]
    L += [f"- {k}：{v}" for k, v in sorted(agg["func"].items())]
    L += ["", "## 控制流与表达式形态", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["ctrl"].items())]
    L += ["", "## 关键结构出现文件数（files_affected）", ""]
    L += [f"- {k}：{v}" for k, v in sorted(agg["files_affected"].items())]
    L += ["", "## 状态读写相关调用（calls 静态 + methods 方法两口径）", ""]
    for name in ("Duel.GetChainInfo", "Duel.SetTargetPlayer", "Duel.SetTargetParam",
                 "Duel.GetFirstTarget", "Duel.SetOperationInfo",
                 "Duel.RegisterEffect", "GetChainInfo", "SetTargetPlayer",
                 "GetFirstTarget", "SetOperationInfo", "IsRelateToEffect",
                 "GetLabel", "SetLabel", "GetLabelObject", "SetLabelObject",
                 "SetReset", "SetHintTiming", "SetDescription"):
        c = agg["calls"].get(name, 0) + agg["methods"].get(name, 0)
        if c:
            L.append(f"- {name}：{c}")
    L += ["", "### SetValue 三参数类型备注", "",
          "- 本语料卡片脚本中 SetValue(function)/SetValue(boolean) 为 0 次；"
          "函数与布尔形态由公共库内部使用（如 SetValue(function)），V2 仍须支持三态。", ""]
    _write(out_path, L)


def failures_md(conn, unconfirmed, out_path, db_path):
    parse_fail, decode_fail = [], []
    for path, sha, enc, okf, err, stats in load_all(conn):
        if okf:
            continue
        (decode_fail if err and err.startswith("DECODE") else parse_fail).append(
            (path, err or "?"))
    L = ["# ①-3 解析失败与依赖未确认清单", "",
         f"> 生成命令：`python -m script_model.cli report --db {db_path}`", "",
         f"## 语法解析失败：{len(parse_fail)} 件", ""]
    L += [f"- `{p}`：{e}" for p, e in parse_fail] or ["- （无）"]
    L += ["", f"## 解码失败：{len(decode_fail)} 件", ""]
    L += [f"- `{p}`：{e}" for p, e in decode_fail] or ["- （无）"]
    L += ["", f"## 依赖未确认脚本：{len(unconfirmed)} 件", "",
          "（引用了公共库与全部脚本定义面均没有的 aux 名——成因可能是脚本笔误、",
          "脚本包与公共库版本错配、或动态构造；逐件人工裁决）", ""]
    L += [f"- `{p}`：引用 {n}" for p, n in unconfirmed] or ["- （无）"]
    _write(out_path, L)


def _write(out_path, lines):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
