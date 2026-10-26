# REASON 性质账交付复核

实现提交：`8e8452f`，基线：`95e164d`。状态：实现及自验完成，提交复核，尚未关闭。
按[实施计划](reasons-ledger-plan.md)交付源码参数证据层；v8 装配另审。

## 实现与证明边界

- 新增 `wire/reasons.py`、`reasons_run.py`、`reasons_tally.py` 和 `wire-reasons` CLI。
  输入仅为 V2 DB，经既有 `_records` 同链取记录；所有十二族先调用已关闭的
  `actions.identity`，传入 atom_type，随后按九族声明槽位分类。
- reason 固定三态；syntax 仅在 ConstRef 叶与 `+`/`|` 整树可完整拆出时给词项和运算节点。
  叶按左→右顺序、运算按根→左→右前序；重复项、原名、原始符号与各节点指针全部保留。
  首个阻断给 opaque/why/opaque_at，清空临时词项与运算；支持规则实际读取的损坏节点拒收。
- 不算位值，不做绑定、默认值或 helper 传播，不生成 is_cost/is_effect。
  三特召族无本批 reason 维；SEARCH/SEND_TO_HAND 同 site 仍为两个记录键。
- 每脚本完整构建后一次提交；坏脚本卡内后续失败时成功行、词项、运算及统计零残留。
  退出码沿用 0/1/2；池级拒收零新产物。coverage 无时间字段，环境路径清洗。
- 独立 verifier 自行声明九槽，以迭代栈重放符号树，另行重算全部账目；仅复用已关闭的独立
  identity/RFC6901 工具。小夹具核心不含全池常数；schema、数值类型、元数据、请求键域、
  原始 v7 行数/唯一性、对照字段存在性均单独检查。旧核验器及共享语义规则未修改。

## 全池事实与复验

| 项目 | 结果 |
|---|---:|
| 全行唯一键 | 23,162，与 v7 全等 |
| 适用 / 不适用 | 16,472 / 6,690 |
| 根 const / non_literal / missing | 15,531 / 941 / 0 |
| syntax const / composition / opaque / missing | 15,531 / 939 / 2 / 0 |
| 词项出现数 / 运算节点数 | 17,642 / 1,172 |
| 去重 reason 指针 / 去重词项指针 | 13,471 / 14,641 |
| v7 旧参数字段对照记录数 | 13,251 |
| 独立 AST 槽位核对的 DESTROY/LP_RECOVER | 3,221 |
| errors | [] |

939 个组合均为 `+`；池内 `|`、missing 和重复词项为空层，由独立夹具及突变承重。
17,642 = 15,531 + 939 + 1,172；记录数、调用位点数及物理指针数分别计账。
九族 rows/root_states/syntax_forms/root_nodes/root_const_names/term_occurrences/
operator_occurrences 与批准计划 probe.json 逐键一致。

交付目录为 [semantics-reasons/](semantics-reasons/) 与
[semantics-reasons_repeat/](semantics-reasons_repeat/)。两件产物双跑及独立重建逐字节一致：

| 文件 | SHA-256 |
|---|---|
| semantics-reasons.jsonl | `4eab1931302630a2334daabf526d97463859c619e7a296011356fe205697d2a5` |
| semantics-reasons-coverage.json | `08a9841b0565234b6ea389ad60090a5d8b71825c5b32f6ecc77aeb877fb82b5c` |

## 回归、突变与源码抽审

- 335 项 wire 测试全绿，保留原 311 项，新增 24 项；真实新旧 CLI 执行及 hash
  透传正反例通过。禁止读取整个 docs/wire 后，经真实 CLI 执行全族小夹具仍成功。
- 14 个新增/改动 Python 文件全编译且最大 151 行。G00 对实际 CLI 文件注入语法错误，
  编译闸拒收；逐字节恢复后重验。行数与源码 SHA 逐项保存在 final-audit.json。
- 33 项源码突变逐项有实际目标测试的干净预跑，全部由语义断言失败承重；
  29 项双份同步产物/基准篡改越过双跑闸后，全部由对应契约断言拒收。
  合计 63 项负例（G00 + 33 + 29），另有 P00 干净正例；每项源码快照恢复并核对 SHA。
- 源码突变包含九槽错位、名称猜测、符号改写、重复项去重、顺序变化、部分 opaque、
  opaque 指针偏移、missing/opaque 丢行、三无维族身份绕过、提前提交、统计污染、
  独立镜像/coverage/元数据漏验与 CLI 参数断线。无关异常不计语义承重。
- 已阅读 30 个去重记录键的 SHA 核验原 Lua 与对应 AST，逐条保存结论；共 29 个调用 site。
  覆盖十二族、四个 composition 族、两个库形参、四个非 REASON 名记录（三 site）、
  嵌套三词项和 SEARCH 基础双记录。`POS_FACEUP`、`SEQ_DECKSHUFFLE` 均照录；
  库函数前行默认赋值不传播；target 阶段内的 `REASON_COST` 也保留源码事实。
- 阶段交叉表仅作报告，联表全部 23,162 键并记录 DB、v7、新产物 SHA；适用域交叉分布
  与计划 probe 一致，unknown 原因保持，不据名称和阶段判冲突。

## 冻结兼容与复核入口

34 个冻结文件与开工前逐字节一致，v6/v7、S1/S2/S3、step-3 的关键 SHA
另与前次关闭附件交叉核对。旧核验器复跑：

- step-3：23,162 行 / 8,629 适用 / 14,534 维实例。
- v7：23,162 原子 / 38,887 守卫。
- v6：41,431 参数指针；475/79、273/254、13,742/628/0、释放 4,549 等账目保持。

完整附件：[review_outputs/reasons-8e8452f/](../../../review_outputs/reasons-8e8452f/)。
生成产物和运行附件遵循既有工作区交付方式；源码、计划与本报告进入 Git。

- [冻结哈希清单](../../../review_outputs/reasons-8e8452f/frozen-before.json)
- [全池双跑与重建对账](../../../review_outputs/reasons-8e8452f/build-comparison.json)
- [独立全量核验](../../../review_outputs/reasons-8e8452f/verification.json)
- [提交后真实重建](../../../review_outputs/reasons-8e8452f/postcommit-check.json)
- [源码突变逐项结果](../../../review_outputs/reasons-8e8452f/mutation-results.json)
- [双份同步篡改逐项结果](../../../review_outputs/reasons-8e8452f/artifact-mutations.json)
- [30 条源码审阅](../../../review_outputs/reasons-8e8452f/source-review.json)
- [阶段交叉报告](../../../review_outputs/reasons-8e8452f/reason-phase-cross.json)
- [最终回归、编译及行限](../../../review_outputs/reasons-8e8452f/final-audit.json)

在仓库根目录复跑（Python 可使用 `.venv-scriptmodel/Scripts/python.exe`）：

```text
python -B -W ignore::ResourceWarning -m unittest discover -s script_model/wire/tests -t . -q
python -B -m script_model.cli wire-reasons --out review_outputs/reasons-8e8452f/rebuild
python -B script_model/docs/wire/verify_semantics_reasons.py --art review_outputs/reasons-8e8452f/rebuild --report review_outputs/reasons-8e8452f/rebuild-verification.json
python -B review_outputs/reasons-8e8452f/mutation_sweep.py
python -B review_outputs/reasons-8e8452f/artifact_mutations.py
```

本批等候独立复核，复核通过后再关闭；v8 集成契约另行送审。
