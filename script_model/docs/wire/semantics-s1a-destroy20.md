# S1a 冻结归类表：DESTROY 20 条 no_direct_reference（v6 产物实测）

基线：export_v6 atoms.jsonl 中 atom_type=DESTROY 且 effect_context_status=no_direct_reference 的全部 20 条记录（记录身份，非去重 site）。
引用定位=全 JSON 字符串级普查（含 Invoke/AttrAction/creation/register/OpInfo；先前普查漏 Invoke 形态已修正）。
消费 API/槽位、引用方 handler 身份逐行解析自真库。每行结论按 step-2 契约 v2（五处收紧后）判。

## 机制分布

| 机制 | 行数 | 行号 |
| --- | ---: | --- |
| A 点路径直调（operation handler 内 callee） | 3 | 4, 15, 17 |
| B SetOperation 注册于 target handler（Invoke 实参） | 3 | 6, 8, 11 |
| C ChangeChainOperation 注册（operation handler 内） | 7 | 3, 7, 9, 10, 12, 13, 14 |
| D aux 工厂实参（AddRitualProcGreater2×2 / EnableNeosReturn×1） | 3 | 1, 2, 16 |
| E 闭包工厂调用（s.activate 返回含 DESTROY 的闭包） | 1 | 5 |
| F 库定义（Auxiliary.*，lib 无 effects） | 3 | 18, 19, 20 |

## 冻结表（20 行）

| # | 卡/库 | 函数 | DESTROY site（v6 atom） | 引用点（规范指针） | 机制与槽位 | 可证明结论 | 未知理由 |
|---|---|---|---|---|---|---|---|
| 1 | c16310544 | c16310544.extraop | /functions/c16310544.extraop/body/body/3/branches/0/body/body/4/values/0 | /functions/c16310544.initial_effect/body/body/0/values/0/args/6（≡ /effects/0/creation/args/6，同一源调用的双表示） | value_arg@aux.AddRitualProcGreater2(arg6)；接收效果=effects[0]（creation 即该调用） | 引用边+接收效果记录可证；attribution=effect 0 via_value(creation_arg) | phase=unknown（slot→role 映射未声明，S1b 建 aux API 槽位表） |
| 2 | c23459650 | c23459650.extraop | /functions/c23459650.extraop/body/body/2/branches/0/body/body/3/expr | /functions/c23459650.initial_effect/body/body/1/expr/args/6 | value_arg@aux.AddRitualProcGreater2(arg6)；卡 effects 无 creation 对应 | 引用边可证 | attribution=unknown（aux 创建效果未入卡 effects）；phase=unknown |
| 3 | c25072579 | s.repop | /functions/s.repop/body/body/2/branches/0/body/body/1/expr | /functions/s.chop/body/body/2/expr/args/1 | value_arg@Duel.ChangeChainOperation(arg1=操作替换, arg0=ev)；注册方 s.chop=effect 0/operation | 注册关联可证（registered_by=s.chop@effect0/op, slot=chain_operation） | attribution=unknown(runtime_replacement_target)；phase=unknown |
| 4 | c40456412 | c40456412.spop | /functions/c40456412.spop/body/body/3/branches/0/cond/lhs/lhs | /functions/c40456412.operation/body/body/1/branches/0/body/body/0/expr/callee | 点路径直调；调用方 c40456412.operation=effect 0/operation | attribution=effect 0 via call；phase=operation（调用边继承入口语境） | — |
| 5 | c30339825 | s.activate | /functions/s.activate/body/body/0/values/0/body/body/5/branches/0/body/body/1/branches/0/cond/lhs/lhs | /functions/s.initial_effect/body/body/8/expr/args/0/callee 与 /functions/s.initial_effect/body/body/20/expr/args/0/callee（点调用，表达式级）；/effects/0/attrs/7/args/0/callee 与 /effects/1/attrs/9/args/0/callee（其调用结果为 Set* 实参） | 工厂调用+返回闭包被注册入 effects 0/1 attrs | 词法位置保留；工厂调用点与闭包注册点可证（记为 context） | attribution/phase=unknown(closure_returned——执行工厂≠执行返回函数，S1 不展开闭包) |
| 6 | c48386462 | s.destroy | /functions/s.destroy/body/body/1/branches/0/cond/rhs/lhs | /functions/s.target/body/body/5/branches/0/body/body/1/expr/args/0 | Invoke e:SetOperation(s.destroy)；注册方 s.target=effect 0/target；接收者 e=target handler 的效果形参 | 注册边+槽位 SetOperation→operation+接收效果=effect 0（handler 唯一归属）可证；attribution=effect 0 via_value(slot=SetOperation) | phase=operation 由槽位语义+接收者证明推出（不得继承 target——契约#1）；无剩余未知 |
| 7 | c53589300 | s.repop | /functions/s.repop/body/body/1/expr | /functions/s.chop/body/body/2/expr/args/1 | 同 #3（CCO）；注册方 s.chop=effect 3/operation | 同 #3 | 同 #3 |
| 8 | c50669347 | c50669347.desop | /functions/c50669347.desop/body/body/4/branches/0/cond/rhs/lhs | /functions/c50669347.target/body/body/5/branches/1/body/body/1/expr/args/0 | 同 #6；注册方 target=effect 0/target | 同 #6（effect 0 via_value, phase=operation） | 同 #6 |
| 9 | c62318994 | s.repop | /functions/s.repop/body/body/2/branches/0/body/body/1/expr | /functions/s.chop/body/body/2/expr/args/1 | 同 #3；注册方 s.chop=effect 1/operation | 同 #3 | 同 #3 |
| 10 | c69840739 | c69840739.repop | /functions/c69840739.repop/body/body/2/branches/0/body/body/1/expr | /functions/c69840739.chop/body/body/2/expr/args/1 | 同 #3；注册方 c69840739.chop=effect 0/operation | 同 #3 | 同 #3 |
| 11 | c69217334 | c69217334.desop | /functions/c69217334.desop/body/body/1/branches/0/body/body/0/expr | /functions/c69217334.target/body/body/7/orelse/body/1/expr/args/0 | 同 #6；注册方 target=effect 2/target | 同 #6（effect 2 via_value, phase=operation） | 同 #6 |
| 12 | c77297908 | c77297908.repop | /functions/c77297908.repop/body/body/3/branches/0/body/body/1/expr | /functions/c77297908.chop/body/body/2/values/0/args/1 | 同 #3；注册方 chop=effect 2/operation | 同 #3 | 同 #3 |
| 13 | c80453041 | s.repop | /functions/s.repop/body/body/2/branches/0/body/body/0/expr | /functions/s.chop/body/body/2/expr/args/1 | 同 #3；注册方 s.chop=effect 4/operation | 同 #3 | 同 #3 |
| 14 | c84442536 | c84442536.repop | /functions/c84442536.repop/body/body/2/branches/0/body/body/0/expr | /functions/c84442536.activate/body/body/1/branches/0/body/body/0/expr/args/1 | 同 #3；注册方 activate=effect 0/operation | 同 #3 | 同 #3 |
| 15 | c82768499 | c82768499.desop | /functions/c82768499.desop/body/body/1/branches/0/body/body/0/expr | /functions/c82768499.operation/body/body/1/branches/0/body/body/0/expr/callee | 点路径直调；调用方 operation=effect 0/operation | 同 #4（effect 0 via call, phase=operation） | — |
| 16 | c90050480 | c90050480.retop | /functions/c90050480.retop/body/body/3/branches/0/body/body/1/expr | /functions/c90050480.initial_effect/body/body/9/expr/args/1 | value_arg@aux.EnableNeosReturn(arg1)；卡 effects 无 creation 对应 | 引用边可证 | attribution=unknown（aux 创建效果未入卡 effects）；phase=unknown |
| 17 | c96352712 | s.destroy | /functions/s.destroy/body/body/2/branches/0/body/body/0/expr | /functions/s.operation/body/body/1/branches/2/body/body/0/expr/callee | 点路径直调；调用方 s.operation=effect 0/operation | 同 #4 | — |
| 18 | utility.lua | Auxiliary.LabrynthDestroyOp | /functions/Auxiliary.LabrynthDestroyOp/body/body/5/branches/0/body/body/5/expr | （库内无引用） | 库定义 | 词法位置=库文件 | attribution/phase=unknown(lib_definition——lib 无 effects，结构性不可归属) |
| 19 | utility.lua | Auxiliary.RemoveOperation | /functions/Auxiliary.RemoveOperation/body/body/1/branches/0/body/body/0/orelse/body/0/expr | /functions/Auxiliary.EnableBESRemove/body/body/8/expr/args/0 | 库定义+库内引用（value_arg@EnableBESRemove） | 词法位置=库文件；库内引用边可证（记 context） | 同 #18（调用语境另记，不改归属） |
| 20 | utility.lua | Auxiliary.EPDestroyOperation | /functions/Auxiliary.EPDestroyOperation/body/body/1/branches/0/body/body/0/expr | （库内无引用） | 库定义 | 词法位置=库文件 | 同 #18 |

注：#7–#14 与 #3、#8/#11 与 #6、#15/#17 与 #4 机制同型，指向上各自的注册方/效果号不同；表中"同"行不重复展开判据。

## 归结

- 可完整归属（A+B）：6 条——A 类 3 条 call 继承语境；B 类 3 条槽位语义+接收者证明（effect 0/0/2，phase=operation，绝不继承 target）。
- 注册关联可证、归属开放（C+D）：10 条——CCO 7 条 runtime_replacement_target；aux 工厂 3 条中仅 c16310544 有 creation 双表示（effect 0 via_value 候选），另 2 条 aux 创建效果未入卡 effects。
- 词法保留、语义未知（E）：1 条（闭包返回，S1 不展开）。
- 结构性不可归属（F）：3 条（lib 无 effects）。

## 规范证据根（由 #1 双表示案例确立）

同一源调用可同时存在于函数体与 effects[].creation/attrs/handlers。S1b 规则：**边一律以函数体/top_body 源语句为根**（site 即语句指针）；effects 侧结构（creation/attrs/handlers）经 span/位置匹配挂接到对应边作归属锚，不独立成边；仅当源语句已被提升出函数体（OpInfo 类）时以效果侧为根并标 root=effect_view。禁止双计。
