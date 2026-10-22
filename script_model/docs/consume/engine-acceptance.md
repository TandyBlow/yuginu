# ④ 同版引擎执行与运行时适配

状态：已建立真实 ocgcore 后端与 Python 消费器的 live 适配。六张固定样例的 11 个受控场景
执行原 Lua/V2 差分；结果与完整证据见 [engine/engine-run.md](engine/engine-run.md) 和
[engine/engine-results.json](engine/engine-results.json)。结论限于列明场景，不推广为全池语义等价。

## 执行与来源

命令（仓库根目录，Windows x64）：

```powershell
.\.venv-scriptmodel\Scripts\python.exe -m script_model.engine
```

原 Lua 分支由 script.zip 提供脚本；V2 分支仅从同版 SQLite 的 functions/top_body 编译 Lua，
交给同一个原生 ocgcore 执行。三件公共库和场景中加载的依赖卡同样从 V2 编译；
V2 缺记录、不支持节点或声明缺 span 均拒绝，不回读原 Lua 补漏。effects/attrs/handlers/view
等索引不作为第二套操作重放。顶层命名函数声明由其 span 与 top_body 步骤交错恢复，
保留顶层局部变量、分支、goto、闭包、vararg、括号与末位多值规则。

入口核对 build_complete、zip 哈希、全池重数及 V2 来源；固定输入为：

| 输入 | SHA-256 |
| --- | --- |
| ocgcore.dll | `8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29` |
| cards.cdb | `38084ff65a34891bd7f791c3b2ca9edc8f406d68b036bbb7f4ecf8a4af6364a3` |
| script.zip | `daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef` |

DLL 直接取自版本清单中的本机 MDPro3 安装。C ABI 参考维护者的
[ocgapi.h](https://github.com/SethPDA/MDPro3/blob/main/Tools/YGO%20Classes/ocgcore/ocgapi.h)、
[card_data.h](https://github.com/SethPDA/MDPro3/blob/main/Tools/YGO%20Classes/ocgcore/card_data.h)
及 [preload_script 实现](https://github.com/SethPDA/MDPro3/blob/main/Tools/YGO%20Classes/ocgcore/ocgapi.cpp)。
这些源码仅用于接口说明；执行版本以 DLL 哈希和实际 ABI/卡数据探针为准，不假定 main 与二进制同提交。

## 差分判据

每个原生分支在独立子进程创建 duel，使用同一场面、种子与完整玩家响应序列。比较：

- 原生接口调用轨迹（回调按函数类型记录，卡/组/效果引用按创建序编号）。观察包装器原样转发调用。
- 前后 LP、卡号、位置、序号、姿态及种族；DNA 样例还验证经标签引用读取的值与场上种族变化。
- 引擎生成的完整消息字节、响应消耗数和加载的脚本清单。
- Lua 错误、缺输入、MSG_RETRY、未结束、未处理响应或超时均视为失败。

原生 Debug.Message 有长度上限，观察记录使用带序号的十六进制分帧；缺帧、重复帧或截断拒绝解析。
对照附带变异负例：只将 V2 的第一条 Recover 参数 300 改为 301，实际终态 LP 从 7300 变为 7301，
验证差分会检出行为漂移。

| 卡 | 本次场景覆盖 |
| --- | --- |
| c2139640 | cost/target 检查、双方各回复 300 LP |
| c41546 | 灵摆库装配、额外卡组回收；真实活动链破坏灵摆目标、特殊召唤、给新卡注册两个禁用效果与玩家伤害效果 |
| c3280747 | 两次号码选择、表/循环/动态索引；固定种子分别命中抽牌和送墓分支，使用引擎真实骰子 |
| c11398951 | 无素材失败路径；取消材料后 goto 重选、共享筛选闭包、返还墓地素材、BreakEffect、仪式召唤与 CompleteProcedure |
| c74701381 | AnnounceRace 玩家响应、Effect→Effect LabelObject、跨 handler 取 Label、原生种族改变 |
| c49721684 | GetID 三返回值、库创建效果、AddCodeList、空释放组与 NecroValleyFilter 立即调用；真实活动链中目标关联成立/失效两路径 |

引擎协程之外不能安全调用需要活动链的接口。相关检查使用真实活动链场景；c49721684 的链场景
额外注册测试用点火效果以调用原 V2 tdop，范围为该 handler 的关联/结算行为，**未覆盖 EVENT_RELEASE
触发链的完整生成过程**。其他标明的全局 EVENT_ADJUST 场景是 handler 单独执行，不冒充完整发动链。
本次不穷举所有合法卡局、玩家选择、连锁、复制状态或引擎错误路径。

## Python 消费器的 live 适配

`Interp(..., adapter=Adapter(Session(...)))` 在独立原生 duel 中装配实际效果。原生卡载入时保留
从 V2 编译的函数定义并抑制自动 initial_effect，再由 Python 的 V2 步骤执行器唯一负责装配，
避免双重创建/注册。创建、Clone、Set* 和注册映射为真实引擎对象；函数参数与捕获环境从 V2 生成。

原 76 条清单执行中列明的需求共 48 次：

| 请求 | 次数 |
| --- | ---: |
| AddCodeList | 16 |
| RegisterMergedDelayedEvent_ToSingleCard | 1 |
| Duel.AddCustomActivityCounter | 7 |
| Card.GetOriginalType | 2 |
| Card.GetLink | 3 |
| Card.EnableReviveLimit | 18 |
| Card.SetSPSummonOnce | 1 |

这些调用直接读取/修改真实 duel；AddCodeList 执行同版 V2 编译的函数并读取实际 IsStatus。
测试回读 card_code_list 三个条目，未按 helper 名预填成功；同一 GetLP 节点在修改真实 LP 后
分别取得 7100/7200，验证不复用上下文旧值。缺原生身份或待求值实参仍保留待实现。

~~清单外尚有 `c72705654` 中的 SetCode 依赖未实现的 `RegisterMergedDelayedEvent_ToSingleCard`~~
（已收口，见下节）。其他未支持 helper 原样留账。
live 清单仍为 74 个载入期结构创建点与 2 个 handler_scope；不是“76 张卡所有操作均可由 Python 执行”。
Python 后端当前只放行列明的非协程调用；需要玩家输入/挂起的 handler 行为由上述 V2 原生编译后端验证。

本轮还修正 GetID：读取同包 utility.lua 函数体，保留第三返回值 offset（本例为 1）；
因此 c49721684 的第二个 CountLimit 参数可解析为 49721685，而不会因丢掉 o 留待求值。

## 加固轮（评审三缺口修复，负例入回归）

1. **注册拦截统一**：`Card.RegisterEffect` 与 `Duel.RegisterEffect` 走同一路径
   `_register_native`——效果带 native_pending 或注册落地失败（Unavailable）都不得
   提交原生，改留 `native_register_pending` 并在 adapter.failures 记录位置；
   失败效果标记沿克隆传播。负例：合成装配中 SetLabel 待求值后两种注册形态均拦截
   （test_adapter）。
2. **表元素语义**：`TableValue.set` 逐位追加进序列部、末位 nil 截短、稀疏位入哈希；
   `table.unpack`/`ipairs` 与 live 转码（序列部+`[k]=v` 哈希部，nil 键值剔除，
   待求值键拒绝）一致返回真实元素。负例：`t[1]=11; t[2]=22` 后 unpack 得
   `[11,22]`，转码得 `{11,22}`（test_tables）。
3. **验收闸门自证完成**：`wellformed` 要求分支结果含起止标记、states≥2、loaded、
   responses_used 且 errors 为空——双方各自成立才进入差分，双空比较不得判通过；
   runtime 闸门把允许保留的 pending（13 条卡内 helper + c72705654 SetCode/注册两条）
   与原生失败（SetCode@33）按 (kind, path, span, method) 位置声明为清单
   （runtime_report.ALLOWED_PENDING/ALLOWED_FAILURES），任何增量、缺失或位移即失败。
   负例：worker 只回 `{"errors":[]}`、缺 done 标记、缺字段均拒收；pending 增量/
   位移/缺失均拒收（test_gates）。
4. **双后端对照回归**：共同支持的功能（装载装配段）以 Python live 发出的原生调用
   序列为 V2 原生编译后端装载窗口的前缀断言（同序同参，harness 自身装配尾随
   允许）（test_backends）。

上述负例为后续回归项；本节不改变上文场景范围申明。

## c72705654 收口（merged delayed event helper 落地）

`Auxiliary.RegisterMergedDelayedEvent_ToSingleCard` 进入 DEFERRED 清单：
live 模式整调用原生执行（同 AddCodeList 路径），**返回值回填卡侧绑定**——
`custom_code = aux.RegisterMergedDelayedEvent_ToSingleCard(c, id, EVENT_SPSUMMON_SUCCESS)`
取得引擎真实分配的合并事件码（本次 270231158，跨 fresh 会话确定性相等），
随后 `e3:SetCode(custom_code)`（span 33）与 `c:RegisterEffect(e3)`（span 41）
实际落地原生，不再拦截留账。结构模式（无 adapter）该调用仍为
side_effect_pending 完整留账，不猜返回码。

闸门清单相应收窄：允许保留的 pending 由 15 条降至 12 条（c99176254 的
`RegisterMergedDelayedEvent` 仍在），原生失败允许清单清空（任何原生失败即
闸门失败）；列明请求 47→48 次。gated 验收：三条 pending 与一条 failure
全部消失、SetCode 实参等于引擎返回码、卡侧注册保持落地（按接收卡+实例身份
精确断言一次）、跨会话码相等
（test_adapter.test_c72705654_merged_delayed_event_lands）。

**失败路径语义**（复核补）：DEFERRED helper 未执行（结构模式）或执行不可用
（live 注入 Unavailable）时返回**待求值**而非确定的 nil——下游
`SetCode(custom_code)` 与注册继续被拦截（native_action_pending /
native_register_pending，效果标 native_pending），不向引擎提交
`SetCode(nil)`（复核曾实测该路径落了 Code=0）。负例两条：结构模式槽位保持
PendingValue（test_l）；live 失败注入后 e3 无任何 SetCode/注册落地原生
（test_adapter）。收口测试同步锁定 e3 注册事件按接收卡+native_id 恰一次。

### 加固轮复核补丁（2026-10-21 第二轮）

- **三个 live 入口补齐降级**：`create`/`clone`/`helper` 与注册同法捕获
  `Unavailable`——失败标 `native_pending`、failures 记位置、返回 False 走
  既有 pending 路径，不再穿透 `runtime_report` 的证据生成（stub 负例
  test_adapter_guards 五入口逐一断言）。
- **RegisterEffect 实参整体透传**：卡侧与 Duel 侧均传全量实参，
  `c:RegisterEffect(e,true)` 的 forced 位到达原生（observer 编码
  `[接收者, 实参...]` 有断言）；待求值实参自然走 Unavailable → 拦截留账。
- **表语义收尾**：稀疏写后同位补齐清哈希键（get 与转码不再自相矛盾）；
  序列中位 nil 转码改逐位 `[i]=v` 不左移；序列范围内的哈希键转码时以
  序列部为准（负例覆盖稀疏补齐/未补齐/中位 nil 三态）。
- **闸门差集可读**：runtime 闸门输出 `pending_unexpected/pending_missing/
  failures_unexpected/failures_missing` 与独立的 `failures_matches_allowlist`
  （多重集差，逐条可读）；`wellformed` 增序校验（begin 在 done 之前、done
  收尾、场景名匹配）。收口 c72705654 时按差集字段改清单，不再手工对表。
- **第二轮复核补丁**：`wellformed` 的名称匹配扩到 done 实参（`["wrong"]`/
  `[]` 拒收），事件列表含非 dict（如尾部 None）整体拒收，不再被过滤绕过
  收尾校验；`table.unpack` 缺省终点改 Lua 边界——len(array) 之后补齐的
  稀疏位计入（`t[3]=99;t[1]=1;t[2]=2` → `[1,2,99]`，与真引擎及转码一致），
  首个缺位即停。负例四条入回归（test_gates/test_tables）。
