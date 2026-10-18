# -*- coding: utf-8 -*-
"""gaps — ①-4 V2 表达缺口表。

口径：把全池清点出现的结构/写法逐项对照 V2 草案（历轮评审已接受的表达清单），
标注：有表达 / 缺表达（②必须补）/ 待②裁决（表达方式需设计决策）。
次数与出现文件数来自①-2 同一聚合（stats_json 全量求和）。
"""
from .run import load_all

# 状态：OK=草案有表达；MISS=草案缺表达，②必须补；TBD=待②裁决
# 第二列是 (bucket, key) 列表——同一结构可能同时出现在静态调用与方法调用面
_ROWS = [
    ("repeat…until 循环", [("ctrl", "Repeat")], "循环节点已纳入", "OK"),
    ("while / for 循环", [("ctrl", "While"), ("ctrl", "Fornum")], "循环节点已纳入", "OK"),
    ("goto", [("ctrl", "Goto")], "草案未提 goto——②须定义或证伪", "MISS"),
    ("数值标签 Label", [("ctrl", "Label")], "同上（goto 的落点）", "MISS"),
    ("break 提前退出", [("ctrl", "Break")], "已纳入", "OK"),
    ("多返回值", [("ctrl", "multi_return")], "已纳入", "OK"),
    ("多重赋值", [("ctrl", "multi_assign"), ("ctrl", "multi_local")], "已纳入", "OK"),
    ("可变参数 …", [("ctrl", "vararg_use")], "已纳入", "OK"),
    ("匿名函数（内联处理函数）", [("func", "anon")], "处理函数优先模型可表达", "OK"),
    ("pcall 错误保护", [("calls", "pcall")], "草案未提错误处理语义——②须定义", "MISS"),
    ("动态分派（<complex> 调用）", [("complex", None)], "接收者/函数动态构造，静态不可见——②须定边界", "TBD"),
    ("Effect.GlobalEffect（全局效果授予）", [("calls", "Effect.GlobalEffect"), ("lifecycle", "global_effect")], "效果授予槽位", "OK"),
    ("Effect.Clone / :Clone（效果复制）", [("calls", "Effect.Clone"), ("methods", "Clone")], "效果复制槽位", "OK"),
    ("GetChainInfo（链上参数读）", [("calls", "Duel.GetChainInfo")], "链上参数模型", "OK"),
    ("SetTargetPlayer/Param（链上参数写）", [("calls", "Duel.SetTargetPlayer"), ("calls", "Duel.SetTargetParam")], "链上参数模型", "OK"),
    ("SetLabel/GetLabel（标签数据，后写覆盖）", [("methods", "SetLabel"), ("methods", "GetLabel")], "Effect 标签模型", "OK"),
    ("SetLabelObject/GetLabelObject（标签对象引用）", [("methods", "SetLabelObject"), ("methods", "GetLabelObject")], "标签对象为引用节点——②须明确", "TBD"),
    ("GetFirstTarget（连锁目标卡多返回值）", [("calls", "Duel.GetFirstTarget"), ("methods", "GetFirstTarget")], "引用模型：指向/关联有效性/清除事件分开记录", "OK"),
    ("IsRelateToEffect（关联有效性检查）", [("methods", "IsRelateToEffect")], "引用模型", "OK"),
    ("SetOperationInfo（脚本原生操作信息）", [("calls", "Duel.SetOperationInfo"), ("methods", "SetOperationInfo")], "脚本原生语义保留", "OK"),
    ("引擎注入全局（GetID/self_code 等）", [("calls", "GetID")], "依赖清单已记录；转换需引擎环境假设——②须列全", "TBD"),
]


def _count(agg, sources):
    if sources == [("complex", None)]:
        return agg["calls"].get("<complex>", 0)
    return sum(agg[b].get(k, 0) for b, k in sources)


def gaps_md(agg, out_path, db_path):
    L = ["# ①-4 V2 表达缺口表", "",
         f"> 生成命令：`python -m script_model.cli report --db {db_path}`", "",
         "状态：OK=草案有表达；**MISS=草案缺表达，②必须补**；TBD=待②裁决。", "",
         "| 结构/写法 | 全池次数 | 状态 | 草案对应 |",
         "|---|---:|---|---|"]
    n_miss = 0
    for label, sources, draft, status in _ROWS:
        cnt = _count(agg, sources)
        if status == "MISS" and cnt:
            n_miss += 1
        mark = {"OK": "有表达", "MISS": "**缺表达**", "TBD": "待②裁决"}[status]
        L.append(f"| {label} | {cnt} | {mark} | {draft} |")
    L += ["", f"结论：MISS 且全池出现的条目 **{n_miss} 项**，②格式定稿前必须逐项给出表达。", ""]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return n_miss
