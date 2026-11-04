# 全卡池完整性缺口总账交付记录（已验收）

当前状态：`8a817e8` 独立验收通过，缺口总账及实现附约正式收口。
R1–R4 四组整改均闭合，见[关闭记录](completeness-closeout.md)与
[整改说明](completeness-fix-f40264b.md)。全卡翻译完成须另行验收。

下文保留首次候选的交付数据与自验记录供回查，最终验收以关闭记录为准。
日期：2026-10-27。继承 v8 关闭基线 `be68ff1`。

接手时，扫描、CLI 和部分汇总已有未提交草稿，但收尾引用未定义函数，
不能完成正常导出；独立核验器与全池交付材料尚未落地。本轮补齐主账、
缺口折叠、输入及产物清单、独立核验、突变负例、双跑与 fresh 重建。

## 结果与边界

| 核验对象 | 结果 |
|---|---:|
| 脚本 | 13,224（卡 13,221；库 3） |
| Call / Invoke | 680,863 |
| 12 类非调用结构节点 | 480,035 |
| EffectRecord | 38,453（create 35,548；clone 2,905） |
| 逐脚本 SourceRef / O-FIDELITY | 13,224 |
| 主账行数 | 1,212,575 |
| accounting complete | 13,224 |
| translation closed / gap_listed / audit_failed | 0 / 13,224 / 0 |
| backlog 缺口桶 / 开放义务实例 | 17 / 2,647,430 |

开放义务实例并非等量独立语义缺陷；同一源节点可以有多项义务。
Lua→V2 保真证据尚未闭合，逐卡保留 O-FIDELITY。动作原子存在仅关闭
对应 O-ACTION，结构、查询/选择依赖、helper、身份、声明和生命周期
义务各自列账。评分消费、调分、GA 均未进入本阶段。

冻结分类数据和规则副本在 [completeness_contract](completeness_contract/)，
实施新增字段与版本证据口径在[实现附约](completeness-implementation-contract.md)。
原 schema 未明确 SourceRef 行、完整视图数组和源版本清单等分支，附约将
这些做法显式列为交付复核项；原批准件逐字保留。

## 验收证据

- 独立核验器不导入生产代码，独立遍历、逐节点重判、回放完整引用，再
  折叠 per_card、matrix、backlog 与 run；全部 1,212,575 行通过。
- 386 项全回归通过；随后两模块 10 项专项测试通过（其中 5 项输入与
  故障测试为新增）。17 个重新签署 SHA 的语义错件均拒收，保证失败不
  仅来自哈希不同：包括前缀误分、GetChainInfo 语境、e1 身份、Name 调用、
  return 漏行、helper 漏账、伪造 closed、完整函数引用、双视图缺失及重复、
  生命周期单位互差、陈旧源版本和精确 bool/int 类型。
- 原始 Lua 完整重建至 `completeness_fresh.sqlite3`：13,224 件全部成功，
  与现库的 path 全集、原始 V2 JSON、Lua SHA、kind、status 逐件相同。
  使用现库及 fresh 库各经真实 CLI 导出；五件核心产物和产物清单自身
  逐字节相同，run 稳定字段一致。
- 28 个相关 Python 文件编译通过，各文件 ≤200 行。38 件既有冻结件
  SHA 不变；另核对 v8 自身五件冻结 SHA。
- 30 个源码键覆盖十二族、所有实际非空分类、三库与 partial 卡；Lua
  摘句、源 JSON 和分类/义务保存供复核。另穷举 9 个跨口径差额源位置。

程序核验与独立审阅分别归档。30 键附件的独立逐键审阅见
`review_outputs/completeness-independent-f40264b/source-review30.json`；
本轮独立验收确认源记录与主账字节未变，沿用该审阅结论。

## 两类已解释的差额

原始非 wired Duel 扫描为 127,444，v8 unsupported_call 为 127,439。
5 个差额为 4 个 GetMatchingGroup 和 1 个 SetSelectedCard，全部位于
LocalFuncDef / FuncLit 内；v8 扫描在该边界停止，本层进入词法函数体。
运行时可达性仍标 unproven，不将词法出现视为执行证明。

原始 wired 调用 20,165；v8 有 23,162 个视图记录，对应 20,161 个位置。
4 个源位置没有 v8 表示，均为同类局部函数体内的 Remove，继续保留动作
缺口。SendtoHand 的 3,001 个双视图位置及 182 个单视图位置按实际冻结件
引用，不凭方法名补造 SEARCH。

声明对账保留每个同 span occurrence 的独立源指针，且双向计数。新增将
attrs 中已有的 SetLabel / SetLabelObject 与同名源调用对账，源调用仍不
等于已证明 Effect 身份。生命周期四类统计单位及创建候选的去向分开列出。

## 产物与复现

本地最终产物：`script_model/_out/completeness_final/`；fresh 对照产物：
`script_model/_out/completeness_final_repeat/`；小型证据与日志：
`review_outputs/completeness-delivery/`。大体积可再生输出不入库。

主账 SHA256：
`83c2502983c9cbfeed6bc1ef07a8b2eef7743c903b071089c589de23b53d8ae8`。
审计时 run.git_head 为 `be68ff1`；当时未提交生产代码的精确 SHA 在
source_manifest.producer_files 中绑定，避免把 HEAD 当成完整代码版本。

```powershell
.venv-scriptmodel/Scripts/python.exe -m script_model.cli wire-completeness --out script_model/_out/completeness_final --lua-zip D:/software/MDPro3/Data/script.zip
.venv-scriptmodel/Scripts/python.exe -m script_model.cli convert --db script_model/_out/completeness_fresh.sqlite3 --zip D:/software/MDPro3/Data/script.zip --workers 4
.venv-scriptmodel/Scripts/python.exe -m script_model.cli wire-completeness --db script_model/_out/completeness_fresh.sqlite3 --out script_model/_out/completeness_final_repeat --lua-zip D:/software/MDPro3/Data/script.zip
.venv-scriptmodel/Scripts/python.exe script_model/docs/wire/verify_completeness.py --out script_model/_out/completeness_final --db script_model/_out/v2.sqlite3 --lua-zip D:/software/MDPro3/Data/script.zip --repeat script_model/_out/completeness_final_repeat
.venv-scriptmodel/Scripts/python.exe -m unittest discover -s script_model/wire/tests -t . -q
```

fresh 克隆需先按既有 v8 流程恢复五件冻结产物；其 SHA 锚已纳入本次
冻结契约。SHA 输入约束使用 .gitattributes 保留原件字节，避免 Windows
自动换行转换破坏证据。

本总账及实现附约已通过独立验收。后续按 backlog 逐族另立补齐计划并送审；
不得以 residue=0、exit=0 或本次验收通过宣称全卡 Lua→原子已翻译完整。
