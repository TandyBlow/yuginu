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
- unexplained 前缀分类（ledger 口径）：`reg@行号`＝register/顶层、
  `reg@行号@末段`＝register/处理函数（按末段名分槽）、裸 `e<编号>`＝
  effect_var、其余＝other；
- 消费边界：静态不可见处不臆测——lib helper 装配的槽位（lib_created_
  effect）、运行时注入值（rt_det）、跨脚本 readers（shared_slots L2）。
