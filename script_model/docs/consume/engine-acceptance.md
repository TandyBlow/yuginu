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

原 76 条清单执行中列明的需求共 47 次：

| 请求 | 次数 |
| --- | ---: |
| AddCodeList | 16 |
| Duel.AddCustomActivityCounter | 7 |
| Card.GetOriginalType | 2 |
| Card.GetLink | 3 |
| Card.EnableReviveLimit | 18 |
| Card.SetSPSummonOnce | 1 |

这些调用直接读取/修改真实 duel；AddCodeList 执行同版 V2 编译的函数并读取实际 IsStatus。
测试回读 card_code_list 三个条目，未按 helper 名预填成功；同一 GetLP 节点在修改真实 LP 后
分别取得 7100/7200，验证不复用上下文旧值。缺原生身份或待求值实参仍保留待实现。

清单外尚有 `c72705654` 中的 SetCode 依赖未实现的 `RegisterMergedDelayedEvent_ToSingleCard`；
该原生动作及其注册单独标记 pending，不给引擎提交默认 Code 效果。其他未支持 helper 原样留账。
live 清单仍为 74 个载入期结构创建点与 2 个 handler_scope；不是“76 张卡所有操作均可由 Python 执行”。
Python 后端当前只放行列明的非协程调用；需要玩家输入/挂起的 handler 行为由上述 V2 原生编译后端验证。

本轮还修正 GetID：读取同包 utility.lua 函数体，保留第三返回值 offset（本例为 1）；
因此 c49721684 的第二个 CountLimit 参数可解析为 49721685，而不会因丢掉 o 留待求值。
