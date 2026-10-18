# ①-4 V2 表达缺口表

> 生成命令：`python -m script_model.cli report --db D:\others\yuginu\script_model\_out\inventory.sqlite3`

状态：OK=草案有表达；**MISS=草案缺表达，②必须补**；TBD=待②裁决。

| 结构/写法 | 全池次数 | 状态 | 草案对应 |
|---|---:|---|---|
| repeat…until 循环 | 13 | 有表达 | 循环节点已纳入 |
| while / for 循环 | 1025 | 有表达 | 循环节点已纳入 |
| goto | 74 | **缺表达** | 草案未提 goto——②须定义或证伪 |
| 数值标签 Label | 55 | **缺表达** | 同上（goto 的落点） |
| break 提前退出 | 41 | 有表达 | 已纳入 |
| 多返回值 | 61 | 有表达 | 已纳入 |
| 多重赋值 | 3325 | 有表达 | 已纳入 |
| 可变参数 … | 9 | 有表达 | 已纳入 |
| 匿名函数（内联处理函数） | 57 | 有表达 | 处理函数优先模型可表达 |
| pcall 错误保护 | 0 | **缺表达** | 草案未提错误处理语义——②须定义 |
| 动态分派（<complex> 调用） | 264 | 待②裁决 | 接收者/函数动态构造，静态不可见——②须定边界 |
| Effect.GlobalEffect（全局效果授予） | 0 | 有表达 | 效果授予槽位 |
| Effect.Clone / :Clone（效果复制） | 3154 | 有表达 | 效果复制槽位 |
| GetChainInfo（链上参数读） | 2342 | 有表达 | 链上参数模型 |
| SetTargetPlayer/Param（链上参数写） | 1904 | 有表达 | 链上参数模型 |
| SetLabel/GetLabel（标签数据，后写覆盖） | 5384 | 有表达 | Effect 标签模型 |
| SetLabelObject/GetLabelObject（标签对象引用） | 4575 | 待②裁决 | 标签对象为引用节点——②须明确 |
| GetFirstTarget（连锁目标卡多返回值） | 5126 | 有表达 | 引用模型：指向/关联有效性/清除事件分开记录 |
| IsRelateToEffect（关联有效性检查） | 10142 | 有表达 | 引用模型 |
| SetOperationInfo（脚本原生操作信息） | 16648 | 有表达 | 脚本原生语义保留 |
| 引擎注入全局（GetID/self_code 等） | 1965 | 待②裁决 | 依赖清单已记录；转换需引擎环境假设——②须列全 |

结论：MISS 且全池出现的条目 **2 项**，②格式定稿前必须逐项给出表达。

