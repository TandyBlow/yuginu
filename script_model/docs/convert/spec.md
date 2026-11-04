# ③ 转换规格与裁决记录（convert-spec）

定位：③转换器的口径裁决台账。当次全池数字见 `build.md`/`ledger.md`（动态
生成），格式规格见 `docs/format/spec.md`；本文记录"为什么这么转"。

## 1. 管线与分层

- `.lua` → luaparser 4.2 AST → 读侧作用域打标（scopes）→ 表达式/步骤/效果
  映射 → `CardScript` JSON → runtime 派生（GetID）→ 入库（v2_script，一行
  一脚本，`build.py`）；
- 黄金对齐 L1 结构层 / L2 标注层（`regold.py`；裁决一：转换器为 L1 基准，
  配对歧义宁可丢标注不挂错节点）；`align` 自带 card_id/zip_sha/libs。

## 2. 表达式与作用域口径（裁决二，c10000040）

- 常量：读侧全大写蛇形 → `ConstRef`，取值由引擎注入、依赖确认后解析
  （format/spec §8.4）；赋值目标恒 `Name`/`Field`/`DynIndex`（绑定非读取）；
- **本地绑定不是引擎常量**：读侧按 Lua 静态作用域解析，命中 local/参数
  绑定即 `Name`（AST 转换前打标，`scopes.py`，文件级+函数级统一）：
  - 声明前读仍是常量——local 自下一语句起可见，`local X=X` 右值读外层；
  - 内层块遮蔽；参数/循环变量遮蔽；Repeat 体 local 对 until 可见（Lua 5.x）；
  - FuncLit 体捕获外层局部；文件级 local 对其后函数体可见（闭包捕获）；
  - 方法定义（`function T:foo`）体同在覆盖内：显式参数+隐式 `self` 入作用域
    （2026-10-21 评审补漏——Method 曾整体不遍历，当前池 0 命中故 17 卡验收
    未暴露；全池方法定义普查 0 张后确认库内 JSON 无需重转）；
- 缘起：17 张卡 `local WIN_REASON_*`（win 原因），声明侧 Name、读侧
  ConstRef，同函数自相矛盾；留消费层等于每个消费者重做作用域解析。
  全池普查 17 张全部为此形态、无全大写参数、无文件级声明前读——重转
  预期仅动这 17 张，HPC 全量差异为验收门槛。

## 3. engine_env.libs 语义（裁决三、四）

- **align._LIBS 补入 constant**：build 每卡注入 3 库而 align 仅 2，同一卡
  在正式库与样例转换的 `engine_env.libs` 不一致；L1 剥离 libs 故六张零差
  异不受影响。align 与 build 同集同序（constant/procedure/utility），样例
  L2 libs 已补成 3 库；
- **lib 行 libs 自引用保留**：`engine_env.libs` 定为"运行时加载的公共库
  出处清单"（含本行自身），**非依赖图**——三库无命名空间互引（utility/
  procedure 定义 `Auxiliary.*`，constant 是数据表、0 个函数），按依赖语
  义则全空，字段失去意义；lib 行 no_libs 闸门因此维持不放宽。

## 4. 入库与消费边界

- 放行门槛：`build_complete=1` 且 `build_zip_hash` 与当前 zip 一致（中断
  即拒绝）；入库校验先于写盘：card_id/赋值目标/libs 全量 + jsonschema 抽样
  （`report.py`）；完成率台账同门槛（`ledger.py`）；
- unexplained 按效果 JSON 的 `unexplained.code` 分类，不从 node_id 前缀猜测
  缺口类型；`e1@operation`/`e1@regop` 同样属于 `lib_created_effect`。
  `ledger.tsv.gz` 的 `code` 列与 `unexplained_ids` 按位置一一对应（分号分隔）；
  定位用 `@handler` 后缀结合 `functions` 表，无后缀的 `reg@行号` 位于
  `initial_effect` 体，不能称为顶层 chunk；缺 code 显式记 `missing_code`；
- 消费边界：静态不可见处不臆测——lib helper 装配的槽位（lib_created_
  effect）、运行时注入值（rt_det）、跨脚本 readers（shared_slots L2）。

## 5. ③.1 创建识别补漏（2026-10-21 裁决）

- 原 2,910 条 `unresolved_register` 按 via 为 c:RegisterEffect 2,144、
  tc:RegisterEffect 345、Duel.RegisterEffect 275、other 146；不是统一的
  “Duel.RegisterEffect 未解析”。源码回溯为 2,905 条 clone（:Clone 2,903、
  Effect.Clone 2）和 5 条非 local 的 CreateEffect，真正动态实参 0。
- creator 在 `LocalAssign`/`Assign` 中识别 `Effect.CreateEffect`、
  `Effect.GlobalEffect`、`Effect.Clone(source)` 和 `source:Clone()`。
  Assign 写回最近的已有 local 绑定；未声明名写入本次装配根环境，块外仍可注册。
  普通 Assign 同样更新别名/非效果绑定，避免沿用已经被覆盖的效果。
- Clone 采用 inventory/effects.py 的 source-sensitive 规则：创建前先按当前
  作用域查源，只有命中效果记录才建 clone；Group:Clone、未绑定或被遮蔽的源
  回落普通绑定。全池 3,138 处 `local x=y:Clone()` 中源未绑定的 42 处均为
  Group:Clone，不能仅按方法名推断效果创建。
- clone 保存 `origin=clone`、`clone_of=源表达式` 和原始 `creation` 调用；
  `attrs` 仅含 clone 后增量 Set*，handlers/labels/view 等也只由增量派生。
  **④ 消费者须按克隆发生时的源绑定及属性状态，沿 clone_of 解析继承快照，
  再应用 clone 自身增量；转换器不复制源属性。** 源变量后续重绑定不改变该次
  克隆的来源，源效果后续 Set* 不反向影响已有 clone；链式 clone 同样逐次取快照。
  例如源先 SetCode(A)、随后 clone、再对源 SetCode(B)，clone 继承的仍是 A。
  clone_of 保持源表达式形态，不能把它误读为已展开的源属性副本。
- `_route` 维持只认已绑定效果记录的规则；真正动态注册继续生成
  `unresolved_register` 不透明节点，不能由消费层补上本应由 creator 建立的作用域。
- ④ 暂不开工；③.1 重转并重出台账后，以 `lib_created_effect`、`rt_det`、
  clone 结构保真、残余动态注册闸门四类为输入，旧 2,986 条底册作废。
- 本轮重转与全量差异验收见 [acceptance-3.1.md](acceptance-3.1.md)：
  unresolved_register 归零，剩余 76 条均为 lib_created_effect；rt_det 因新增
  效果记录中的表达式净增 95 至 287,847，原函数表及其运行时标记未变。
