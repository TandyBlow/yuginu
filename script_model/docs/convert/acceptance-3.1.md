# ③.1 重转验收（2026-10-21）

范围：补齐 LocalAssign/Assign 的效果创建与 source-sensitive Clone；
`_route` 未改，④ 未开工。原始池 zip SHA-256：
`daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef`。

本次在本机 `.venv-scriptmodel` 环境以 8 workers 重转，98.75 秒；
结果库为 `script_model/_out/v2.sqlite3`，旧 HPC 库备份为
`script_model/_out/v2.pre-3.1.sqlite3`。`v2.hpc.sqlite3` 和 hpc/ 历史报告保留旧版本，
本次报告与台账使用新本机库。

| 指标 | ③ 原底册 | ③.1 实测 |
| --- | ---: | ---: |
| 脚本数（card + lib） | 13,224 | 13,224 |
| fail | 0 | 0 |
| complete（card） | 10,913 | 13,145 |
| partial（card） | 2,308 | 76 |
| unexplained | 2,986 | 76 |
| unresolved_register | 2,910 | 0 |
| lib_created_effect | 76（旧分类拆成 74 + 2） | 76 |
| rt_det（JSON 节点计数） | 287,752 | 287,847 |

## 全量差异验收

- 仅原含 reg@ 的 2,247 张卡 JSON 改变；2,232 张转 complete，15 张保留
  lib_created_effect。公共库及其余脚本均未改变。
- 新增 2,905 条 clone、5 条 create；旧 2,910 条未解析注册逐条按完整 RegEntry
  匹配，均唯一归入新 clone/create，没有丢失注册目标或 via。
- 改变卡中的 7,486 条原有效果记录内容保留；其中 19 条因前面补入同名 clone，
  node_id 的 #n 消歧序号顺延。按创建 span 与所属函数匹配，除 node_id 外逐字段一致。
- 每张卡的 functions、top_body、engine_env、source 等字段全量相同；差异仅在
  effects、status、unexplained_ids。Group:Clone 未被误建为效果。
- `rt_det` 净增 95 来自新效果记录：creation 5、attrs 73、op_info 12、labels 5。
  register 内另有 4 个运行时节点从旧合成记录迁入，净增 0。原 functions 中的
  标记完全未变；这是效果记录补齐后既有计数口径下的新增节点，不是运行时分类规则变化。

## 检查与④输入

- 转换测试 59 个、格式测试 29 个通过；六张黄金样例 L1 全部对齐。
- 入库全量 card_id、赋值目标、libs、zip 哈希检查通过；jsonschema 抽样 200 张无失败。
- 新 [build.md](build.md)、[ledger.md](ledger.md) 和 `ledger.tsv.gz` 已生成；
  TSV 新增 code 列，与 unexplained_ids 逐项对应；按 JSON code 汇总。
- `e1@operation`、`e1@regop` 均归 lib_created_effect；位置以 @handler 后缀结合
  functions 表确认，无后缀为 initial_effect 体。
- ④ 后续以 lib_created_effect 76、rt_det 287,847、clone_of 加增量 attrs、
  残余动态注册 0（闸门）为输入。clone 继承语义见 [spec.md](spec.md) §5。
- ④ 的 clone 继承须按克隆发生时的源绑定和属性状态取快照，再应用自身增量；
  源变量后续重绑定、源效果后续 Set* 不反向影响已有 clone，链式 clone 逐次取快照。
  本条仅明确后续消费语义，本轮未实现④。
