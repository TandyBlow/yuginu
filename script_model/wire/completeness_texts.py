# -*- coding: utf-8 -*-
"""completeness_texts — 缺口账目展示文本与派生映射（数据表）。"""

TITLES = {
    "G-action": "未立项动作族（调用语义为游戏动作，无原子表达）",
    "G-structure": "语义结构表示缺失（翻译未存在；V2 指针已由本行保留）",
    "G-decl": "效果声明属性无语义表示", "G-trigger": "效果码语义未定性",
    "G-condition": "条件语义未翻译", "G-cost": "代价语义未翻译",
    "G-target": "对象语义未翻译", "G-oper": "处理语义未翻译",
    "G-limit": "次数限制（SetCountLimit 系）无语义表示",
    "G-duration": "持续时间（SetReset 系）无语义表示",
    "G-reg": "效果生命周期关系无下游语义表示",
    "G-dep": "查询/选择/过滤器依赖未闭合",
    "G-helper": "helper 目标依赖未闭合",
    "G-dynamic": "动态/链式调用目标未证明",
    "G-identity": "接收者对象身份未证明", "G-review": "调用语义未定性（留审）",
}
PROPOSALS = {
    "G-action": "按调用点族聚类立项新原子族（另立送审）",
    "G-structure": "随所属语义义务的翻译一并补结构表示",
    "G-decl": "效果声明面字段化（触发/限制/持续时间等逐轴立项）",
    "G-dep": "依赖闭包表示：返回值/过滤器使用方入语义账",
    "G-helper": "helper 目标函数语义内联或建跨文件依赖边",
    "G-dynamic": "链式/动态调用目标解析（保守留白亦可）",
    "G-identity": "接收者身份证明（创建点绑定/指针链）",
    "G-review": "人工定性后归入相应类目",
}
EXTRA_OBLIGATION = {
    "G-dep": "O-DEP", "G-helper": "O-DEP", "G-dynamic": "O-DEP",
    "G-identity": "O-IDENT", "G-review": "O-UNCLASSIFIED-GAP",
    "G-trigger": "O-TRIGGER", "G-condition": "O-CONDITION",
    "G-cost": "O-COST", "G-target": "O-TARGET", "G-oper": "O-OPERATION",
    "G-limit": "O-LIMIT", "G-duration": "O-DURATION",
}
KINDS_BY_GAP = {"G-dep": "dependency", "G-helper": "helper", "G-dynamic":
                "dynamic", "G-identity": "identity_unproven", "G-review":
                "needs_review", "G-trigger": "declaration", "G-condition":
                "declaration", "G-cost": "declaration", "G-target":
                "declaration", "G-oper": "declaration", "G-limit":
                "declaration", "G-duration": "declaration",
                "G-action": "action_family", "G-structure": "field",
                "G-decl": "declaration", "G-reg": "field"}
