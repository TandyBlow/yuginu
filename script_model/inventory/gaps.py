# -*- coding: utf-8 -*-
"""gaps — ①-4 V2 表达缺口表（card+lib 合并口径）。

口径：把全池清点（卡片脚本+公共库）出现的结构/写法逐项对照 V2 草案（历轮评审
已接受的表达清单），标注：有表达 / 缺表达（②必须补）/ 待②裁决。
次数与出现文件数来自①-2 同一聚合；**表内数字全部当次动态生成**。
术语：Goto/Label=Lua 跳转语法；SetLabel/GetLabel=Effect 数值标签，两者无关。
"""
import os

_ROWS = [
    ("repeat…until 循环", [("ctrl", "Repeat")], "循环节点已纳入", "OK"),
    ("while / for（含泛型 for-in）",
     [("ctrl", "While"), ("ctrl", "Fornum"), ("ctrl", "Forin")],
     "循环节点已纳入", "OK"),
    ("goto（Lua 跳转）", [("ctrl", "Goto")], "草案未提 goto——②须定义或证伪", "MISS"),
    ("Lua 跳转标签 Label（goto 落点，与 Effect:SetLabel 无关）",
     [("ctrl", "Label")], "同上", "MISS"),
    ("break 提前退出", [("ctrl", "Break")], "已纳入", "OK"),
    ("多返回值", [("ctrl", "multi_return")], "已纳入", "OK"),
    ("多重赋值", [("ctrl", "multi_assign"), ("ctrl", "multi_local")], "已纳入", "OK"),
    ("可变参数 …（定义位/使用位）",
     [("func", "vararg_defs"), ("ctrl", "vararg_use")], "已纳入", "OK"),
    ("匿名函数（内联处理函数）", [("func", "anon")], "处理函数优先模型可表达", "OK"),
    ("pcall 错误保护", [("calls", "pcall")], "草案未提错误处理语义——②须定义", "MISS"),
    ("动态分派（<complex> 调用）", [("complex", None)],
     "接收者/函数动态构造，静态不可见——②须定边界", "TBD"),
    ("Effect.GlobalEffect（全局效果授予）",
     [("calls", "Effect.GlobalEffect")],
     "效果授予槽位；计数取调用位置（与 lifecycle 单口径，不重复相加）", "OK"),
    ("效果复制：:Clone 方法 + Effect.Clone",
     [("methods", "Clone"), ("calls", "Effect.Clone")],
     "效果复制槽位；**:Clone 后的别名变量入效果变量集**（v2 已修）", "OK"),
    ("GetChainInfo（链上参数读）", [("calls", "Duel.GetChainInfo")], "链上参数模型", "OK"),
    ("SetTargetPlayer/Param（链上参数写）",
     [("calls", "Duel.SetTargetPlayer"), ("calls", "Duel.SetTargetParam")],
     "链上参数模型", "OK"),
    ("SetLabel/GetLabel（Effect 数值标签，后写覆盖）",
     [("methods", "SetLabel"), ("methods", "GetLabel")], "Effect 标签模型", "OK"),
    ("SetLabelObject/GetLabelObject（标签对象引用）",
     [("methods", "SetLabelObject"), ("methods", "GetLabelObject")],
     "标签对象为引用节点——②须明确", "TBD"),
    ("GetFirstTarget（连锁目标卡多返回值）",
     [("calls", "Duel.GetFirstTarget"), ("methods", "GetFirstTarget")],
     "引用模型：指向/关联有效性/清除事件分开记录", "OK"),
    ("IsRelateToEffect（关联有效性检查）", [("methods", "IsRelateToEffect")],
     "引用模型", "OK"),
    ("SetOperationInfo（脚本原生操作信息）",
     [("calls", "Duel.SetOperationInfo"), ("methods", "SetOperationInfo")],
     "脚本原生语义保留", "OK"),
    ("SetValue 实参形态分桶（②更正：按 _param_kind 实测桶聚合）",
     [("setvalue_all", None)],
     "V2 按表达式记录（函数引用/ConstRef/表达式均见样例）；各桶分布见①-2（动态）",
     "OK"),
    ("GetID（②更正：utility.lua 库函数，非引擎注入）", [("calls", "GetID")],
     "utility.lua:8 定义（哈希见①-1）；V2 经普通 Call+顶层绑定（top_body）表达",
     "OK"),
    ("引擎注入全局（self_code/self_table）", [("injected", None)],
     "引擎向每脚本注入，①清点未计引用数；V2 以 engine_env.injected_globals "
     "逐脚本记录（样例 c49721684）", "OK"),
    ("aux 跨脚本依赖", [("cross_script", None)],
     "引用模型须支持脚本间加载依赖——②须定义未解析时的降级表达", "TBD"),
]


def _count(agg, sources):
    if sources == [("complex", None)]:
        return agg["calls"].get("<complex>", 0)
    if sources == [("cross_script", None)]:
        return agg.get("cross_script_uses", 0)
    if sources == [("setvalue_all", None)]:
        return sum(agg.get("setvalue_param", {}).values())
    if sources == [("injected", None)]:
        return "—"  # 引擎注入引用数未入①清点口径
    return sum(agg[b].get(k, 0) for b, k in sources)


def gaps_md(agg, out_path, db_path):
    home = os.path.expanduser("~")
    db_path = db_path.replace(home, "~") if home and home != "/" else db_path
    L = ["# ①-4 V2 表达缺口表（卡片脚本+公共库合并口径）", "",
         f"> 生成命令：`python -m script_model.cli report --zip <zip> --db {db_path}`", "",
         "状态：OK=草案有表达；**MISS=草案缺表达，②必须补**；TBD=待②裁决。", "",
         "| 结构/写法 | 全池次数 | 状态 | 草案对应 |", "|---|---:|---|---|"]
    n_miss = 0
    for label, sources, draft, status in _ROWS:
        cnt = _count(agg, sources)
        if status == "MISS" and cnt:
            n_miss += 1
        mark = {"OK": "有表达", "MISS": "**缺表达**", "TBD": "待②裁决"}[status]
        L.append(f"| {label} | {cnt} | {mark} | {draft} |")
    L += ["", f"结论：MISS 且全池出现的条目 **{n_miss} 项**，②格式定稿前必须逐项给出表达。",
          ""]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return n_miss
