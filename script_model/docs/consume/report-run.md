# ④ 消费运行报告（helper 扩展与 C7–C8 控制流）

- 闸门 check_meta：通过
- 全池重数（R1/D1）：rt_det=287847，unresolved_register=0，全部相符
- 输入不可变：全部通过
- 76 条状态分布：{'executed_structural': 74, 'handler_scope': 2}
- 本报告为无 live adapter 的结构模式；状态读取及副作用请求保留待执行调用
- live 适配与六张样例同版引擎对照另报：[engine/engine-run.md](engine/engine-run.md)；本结构命令不重复执行引擎场景
- 完整派生轨迹：[report-traces.jsonl](report-traces.jsonl)（实例、快照、闭包捕获、调用实参、副作用和未支持项）
- 引擎依赖 helper 副作用：{'AddCodeList': 16}（AddCodeList 未执行其 IsStatus 分支）
- 其他卡内 helper 待实现：{'AddSetNameMonsterList': 1, 'AddFusionProcCode3': 2, 'ContactFusionSendToDeck': 2, 'AddContactFusionProcedure': 2, 'AddXyzProcedure': 1, 'NonTuner': 1, 'AddSynchroProcedure': 1, 'RegisterMergedDelayedEvent_ToSingleCard': 1, 'EnablePendulumAttribute': 1, 'RegisterMergedDelayedEvent': 1}（不属于本轮 76 个创建点；见轨迹）
- 其他引擎待求值调用：{'card_method:GetOriginalType': 2, 'engine_call:Duel.AddCustomActivityCounter': 7, 'card_method:GetLink': 3, 'card_method:EnableReviveLimit': 18, 'card_method:SetSPSummonOnce': 1}

## 状态说明
- executed_structural：结构装配已执行（绑定/快照/注册有 trace）；不等于同版引擎行为已验证
- helper_pending：helper 尚未实现装配，显式待实现
- handler_scope：运行期函数未进入；L11/L12 的 helper 结构另有显式调用测试，不将其计作载入期执行
- execution_pending：函数受未知控制流或预算阻止，候选快照不冒充确定成功
- input_gap / record_missing / exec_error：输入缺口或执行中止，逐条留账不冲抵

## 逐条状态
| path | node_id | helper | status | detail |
| --- | --- | --- | --- | --- |
| script/c10928224.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c12061457.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c12157563.lua | e1 | aux.AddRitualProcEqual2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c14735698.lua | e1 | aux.AddRitualProcEqual2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c16310544.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c17947697.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c18890039.lua | e2 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c19316241.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c20448151.lua | e2 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c20665527.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c21036656.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c21056275.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c22420202.lua | e2 | aux.AddDrytronSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c23160024.lua | e5 | aux.AddRitualProcEqualCode | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c23732205.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c24269961.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c25726386.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c25801745.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c26913989.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c2772337.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c28715905.lua | e1 | aux.AddUrsarcticSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c29537493.lua | e1 | aux.AddUrsarcticSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c30312361.lua | e1@operation | aux.BecomeOriginalCode | handler_scope | 创建位于未执行函数 c30312361.operation（载入期不进入） |
| script/c33543890.lua | e2 | aux.AddDrytronSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c35871958.lua | e0 | aux.AddLinkProcedure | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c40551410.lua | e3 | aux.AddRitualProcEqual2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c40740224.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c4160316.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c43150717.lua | e1 | aux.AddEquipSpellEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c43219114.lua | e2 | aux.AddRitualProcEqual2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c43266605.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c43534808.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c46518210.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c48017189.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c49352945.lua | e3 | aux.EnableNeosReturn | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c49721684.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c5088741.lua | e2 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c51296484.lua | e2 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c5141117.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c5205146.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c53309998.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c54700519.lua | e1 | aux.AddUrsarcticSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c55936191.lua | e1 | aux.AddUrsarcticSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c57357130.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c58153103.lua | e1@regop | aux.EnableChangeCode | handler_scope | 创建位于未执行函数 c58153103.regop（载入期不进入） |
| script/c58288218.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c60037599.lua | e2 | aux.AddDrytronSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c60921537.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c63233638.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c63941169.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c66431519.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c66787942.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c72705654.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c73936388.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c77202120.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c7850740.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c78512663.lua | e3 | aux.EnableNeosReturn | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c78990927.lua | e2 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c81108658.lua | e1 | aux.AddUrsarcticSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c81321206.lua | e1 | aux.AddUrsarcticSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c82128978.lua | e2 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c84388461.lua | e3 | aux.AddRitualProcEqual2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c8571567.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c86758915.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c8736823.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c87778106.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c89176044.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c93454062.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c94142993.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c94693857.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c95612049.lua | e1 | aux.AddRitualProcGreater2Code2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c96026108.lua | e2 | aux.AddDrytronSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c97148796.lua | e2 | aux.AddDrytronSpSummonEffect | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c97211663.lua | e1 | aux.AddRitualProcEqual2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c99176254.lua | e0 | aux.AddThisCardInGraveAlreadyCheck | executed_structural | 结构装配已执行（快照/绑定见 trace） |
| script/c99628747.lua | e1 | aux.AddRitualProcGreater2 | executed_structural | 结构装配已执行（快照/绑定见 trace） |
