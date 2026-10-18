# ①-4 V2 表达缺口表（卡片脚本+公共库合并口径）

> 生成命令：`python -m script_model.cli report --zip <zip> --db script_model/_out/inventory.sqlite3`

状态：OK=草案有表达；**MISS=草案缺表达，②必须补**；TBD=待②裁决。

| 结构/写法 | 全池次数 | 状态 | 草案对应 |
|---|---:|---|---|
| repeat…until 循环 | 13 | 有表达 | 循环节点已纳入 |
| while / for（含泛型 for-in） | 1467 | 有表达 | 循环节点已纳入 |
| goto（Lua 跳转） | 82 | **缺表达** | 草案未提 goto——②须定义或证伪 |
| Lua 跳转标签 Label（goto 落点，与 Effect:SetLabel 无关） | 58 | **缺表达** | 同上 |
| break 提前退出 | 49 | 有表达 | 已纳入 |
| 多返回值 | 67 | 有表达 | 已纳入 |
| 多重赋值 | 3343 | 有表达 | 已纳入 |
| 可变参数 …（定义位/使用位） | 119 | 有表达 | 已纳入 |
| 匿名函数（内联处理函数） | 125 | 有表达 | 处理函数优先模型可表达 |
| pcall 错误保护 | 0 | **缺表达** | 草案未提错误处理语义——②须定义 |
| 动态分派（<complex> 调用） | 268 | 待②裁决 | 接收者/函数动态构造，静态不可见——②须定边界 |
| Effect.GlobalEffect（全局效果授予） | 4 | 有表达 | 效果授予槽位；计数取调用位置（与 lifecycle 单口径，不重复相加） |
| 效果复制：:Clone 方法 + Effect.Clone | 3175 | 有表达 | 效果复制槽位；**:Clone 后的别名变量入效果变量集**（v2 已修） |
| GetChainInfo（链上参数读） | 2342 | 有表达 | 链上参数模型 |
| SetTargetPlayer/Param（链上参数写） | 1904 | 有表达 | 链上参数模型 |
| SetLabel/GetLabel（Effect 数值标签，后写覆盖） | 5402 | 有表达 | Effect 标签模型 |
| SetLabelObject/GetLabelObject（标签对象引用） | 4610 | 待②裁决 | 标签对象为引用节点——②须明确 |
| GetFirstTarget（连锁目标卡多返回值） | 5128 | 有表达 | 引用模型：指向/关联有效性/清除事件分开记录 |
| IsRelateToEffect（关联有效性检查） | 10156 | 有表达 | 引用模型 |
| SetOperationInfo（脚本原生操作信息） | 16666 | 有表达 | 脚本原生语义保留 |
| SetValue 实参形态分桶（②更正：按实测桶聚合） | 9671 | 有表达 | V2 按表达式记录（函数引用/ConstRef/表达式均见样例）；各桶分布见①-2（动态） |
| GetID（②更正：utility.lua 库函数，非引擎注入） | 1965 | 有表达 | utility.lua:8 定义（哈希见①-1）；V2 经普通 Call+顶层绑定（top_body）表达 |
| 引擎注入全局（self_code/self_table） | — | 有表达（②已裁决） | 引擎向每脚本注入，①清点未计引用数；V2 以 engine_env.injected_globals 逐脚本记录（样例 c49721684） |
| aux 跨脚本依赖 | 0 | 待②裁决 | 引用模型须支持脚本间加载依赖——②须定义未解析时的降级表达 |

结论：MISS 且全池出现的条目 **2 项**，②格式定稿前必须逐项给出表达。

> ②更正（2026-10-18，格式定稿随附）：①「SetValue 三参数形态 0」系查了不存在的
> 聚合键（function/boolean 非实测桶）——按实测桶合并为 9671
> （=①-2 卡片分列 9655 + 公共库 16，按 HPC 正式库聚合；**本机
> `script_model/_out/inventory.sqlite3` 系旧版库，其聚合为 9613，重跑 report
> 前勿与正式库混用**；②初版误抄 9613 即源于此）；「引擎注入全局」行
> 拆分——GetID 为 utility.lua 库函数（1965 次调用），引擎注入仅 self_code/
> self_table。gaps.py 已同步，下次重跑 report 自洽。②的表达方式见
> `docs/format/spec.md` §8。

