# 逐脚本查看件样例（card view samples）

这些文件由 `wire-card-view` 从冻结输入生成（原文＝`script.zip`、结构＝
`v2.sqlite3`、义务＝冻结总账），用于示范「每张卡/每个公共库都能在一处看清」
这一交付要求，也是人工抽审的入口。

| 文件 | 覆盖的形状 |
|---|---|
| `script__c11125718.lua.md` | 试点卡：单效果、静态属性装配 |
| `script__c10019086.lua.md` | 顶层 `local s,id,o=GetID()` + 多效果 |
| `script__c10000020.lua.md` | `while` 循环、嵌套 `if` |
| `script__c10426067.lua.md` | G-dynamic 卡（`aux.NecroValleyFilter(...)` 高阶调用） |
| `script__c11508758.lua.md` | G-review 卡（`Duel.RDComplete()` / `CalculateDamage`） |
| `script__utility.lua.md` | 公共库（整库视图，含全部函数） |

逐脚本查看件包含七节：①冻结原文（逐行号）②结构翻译（可读 Lua 形，行尾
`-- L<n>` 为源码行号）③效果与属性装配 ④义务账（逐义务/状态/缺口族，附试点
认领数）⑤O-DEP 依赖位点 ⑥冻结保真结论 ⑦剩余开放实例。

重新生成（全池或指定脚本）：

```
python -m script_model.cli wire-card-view --out <目录>            # 全池 13,224 件
python -m script_model.cli wire-card-view --out <目录> --paths script/c11125718.lua,script/utility.lua
```

边界：查看件只做呈现，不产生任何闭合判定；其中「试点认领」仅覆盖试点范围
（8 张卡 + 4 个库函数域），范围外的 0 不代表未翻译。
