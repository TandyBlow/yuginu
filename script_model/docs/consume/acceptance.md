# ④ 验收样例草案

状态：helper 与控制流扩展已建立并运行（45 例单元验收 + 全量 76 条逐条报告）。
C1–C8、R2–R4、D2–D3、L1–L10 的适用结构层通过；C7 主轨迹保留 pending，
候选路径携带条件与独立快照；C8 按实际循环创建独立实例。L11/L12 显式调用真库
创建表达式的结构测试通过，载入报告仍保留 2 条 handler_scope。未知循环边界/迭代器、
路径超限和 goto 保持显式诊断；AddCodeList 等引擎副作用另账。
另已完成 47 次列明运行时请求及六张样例 11 个同版引擎场景差分，结果见
[engine/engine-run.md](engine/engine-run.md)，范围见 [engine-acceptance.md](engine-acceptance.md)。
结构通过与有限场景通过均不宣称全池语义等价。契约见 [contract.md](contract.md)。
下面用 Lua 简写展示动作顺序；夹具以对应 V2 functions/steps/effects 表达，
被测消费者实际读取 V2 执行。只对照 Lua 或直接返回预填期望值不能计为通过。
符号 A/B/C 代表不同 SetCode 参数，涉及数值运算或引擎比较时使用同包 constant 定义。

## 1. clone：独立状态与绑定

| 编号 | 动作顺序 | 必须观察到的结果 |
| --- | --- | --- |
| C1 | e1=Create; e1:SetCode(A); e2=e1:Clone(); e1:SetCode(B); e2:SetRange(X) | e1.Code=B；e2.Code=A、Range=X；e1 不获得 X |
| C2 | e1:SetCode(A); e2=e1:Clone(); e2:SetCode(B); e3=Effect.Clone(e2); e2:SetCode(C) | e1=A、e2=C、e3=B；e3 的源实例是 e2，不是 e1 |
| C3 | e1=Create(A); e2=e1:Clone(); e1=Create(B); e3=e1:Clone() | e2 来源是旧 e1、Code=A；e3 来源是新 e1、Code=B；按创建实例区分，不按字符串 e1 合并 |
| C4 | 外层 e=Create(A); do local e=Create(B); inner=e:Clone() end; outer=e:Clone() | inner=B、outer=A；内层绑定退出后不可见 |
| C5 | local source=Create(A); local saved=source; local out; do out=Effect.Clone(saved) end; source=Create(B); c:RegisterEffect(out) | out=A；保存的别名仍指向旧源；块外注册关联 out，而非新 source |
| C6 | e1:SetOperation(s.op1); e1:SetLabelObject(group1); e2=e1:Clone(); e1:SetOperation(s.op2); e1:SetLabelObject(group2) | e2 继承 op1 和对 group1 的引用；不变成 op2/group2；不要求 group1 自身不可变 |
| C7 | 根据未提供的 runtime 条件，分别给 source 绑定 A/B，再 clone | 保留路径条件与待解析快照；不得声称得到确定的 A 或 B |
| C8 | e=Create; 每轮循环 clone 并 SetLabel(i) | 每次调用产生独立实例；同一创建点 span 不等于实例身份 |

所有 C 样例共同检查：原输入 JSON 不变；动作只执行一次；源/clone/兄弟 clone 之间无属性串写；
派生 handlers/view 与继承后有效槽位一致。合成夹具还要覆盖源未绑定/Group:Clone：
它们不得因出现 Clone 名称而变成已解析效果；输入无记录时留输入诊断。

## 2. 库 helper：每个入口有样例

下列案例均从新库取指定 `(path,node_id)`，核对原 creation 参数与
[逐条清单](lib-created-effects.tsv)，再读取同版库 V2 函数体；不是手写一个类似 helper。
这组是结构/参数传递判据，运行时效果的等价性仍需实际引擎适配与对照。

| 编号 | 卡 / node_id | 必须保留的差异或行为 |
| --- | --- | --- |
| L1 | c10928224 / e0 | AddThisCardInGraveAlreadyCheck：Type、EVENT_TO_GRAVE、Condition 与注册；挂到函数引用，不能因 Condition 最终返回 false 就当空效果 |
| L2 | c12157563 / e1 | Equal2：Card.GetLevel、Equal、LOCATION_GRAVE、pause=false、s.extraop；闭包捕获实参 |
| L3 | c60921537 / e1 | Greater2：Greater、HAND+GRAVE、grfilter、pause=true、extraop；helper 内不注册，保留卡侧实际注册 |
| L4 | c23160024 / e5 | EqualCode：code=98287529，Card.GetOriginalLevel；与 Equal2 的 GetLevel 区分 |
| L5 | c95612049 / e1 | Greater2Code2：两个 code、HAND+DECK 和 mfilter 传入包装链，不丢其中一个 code |
| L6 | c28715905 / e1 | Ursarctic：四个 handler 引用及 HAND Range；未调用 handler 前不执行其 cost/operation |
| L7 | c22420202 / e2 | Drytron：Operation 捕获 c22420202.extraop；记录 AddCustomActivityCounter 副作用 |
| L8 | c49352945 / e3 | Neos：helper 注册 e1 与克隆 e2；返回值位置保留；e2 自身 Type/Condition/Target 改动不污染 e1 |
| L9 | c35871958 / e0 | Link：min=max=1；不执行 max==nil 的 GetLink 分支；三个捕获参数的闭包保留 |
| L10 | c43150717 / e1 | Equip：返回 e1，另有 e2 的 EQUIP_LIMIT 和注册；省略 pause/skip_target 按 helper 源码默认值处理 |
| L11 | c30312361 / e1@operation | BecomeOriginalCode：所属函数确为 c30312361.operation；tc:GetOriginalCodeRule 留 runtime，Reset 默认表达式保留 |
| L12 | c58153103 / e1@regop | EnableChangeCode：函数 c58153103.regop，code=59464593、Range=MZONE、condition 引用；源码前置 GetOriginalType 读取仍保留 |

L13：全部76行 `(path,node_id)` 恰好各报告一次状态；12个入口计数与 baseline.json 一致。
L14：库哈希被替换时拒绝解析，未支持的 helper 明示待实现；不能因已定位定义就报告成功。
L15：闭包捕获分别来自两次 helper 调用，调用时不得串用最后一次的 filter/extraop。

## 3. 运行时与不透明节点

| 编号 | 输入/场景 | 判据 |
| --- | --- | --- |
| R1 | 全池原 V2 JSON | 原标记节点总数仍为287,847；消费后不改输入，不按唯一 span 或调用数重算 |
| R2 | 同一 runtime 读取位于步骤、attrs 及提升视图 | 计数按各 JSON 位置保留，实际动作只按执行流触发；提升视图不重复求值 |
| R3 | 相同 handler 在两个不同 runtime 上下文中调用 | 分别请求适配值；缺值时 pending，不复用第一次缓存，不填0/false/nil |
| R4 | clone 继承或 helper 展开产生新表达式 | 单独记录派生节点，不增加 R1 基线 |
| D1 | 当前全池输入 | unresolved_register=0；出现非0即基线验收失败并报告逐节点定位 |
| D2 | 合成 c:RegisterEffect(get_effect()) | 输出不透明注册，保留 unresolved_register、via、调用实参及位置，不归给最近效果 |
| D3 | 合成 tc:RegisterEffect(unknown)、Duel.RegisterEffect(unknown,tp) | 分别保留 tc 与 tp 目标表达式；不因 D1=0 而删掉这种输入的处理能力 |

## 4. 首个消费实现的放行顺序

1. C1–C6 的直线绑定/快照与 R2–R4、D2–D3；验证真实 V2 步骤顺序和单次执行。
2. L1 的同版库结构解析，L13 全量接收、L14 降级与哈希拒绝；其他 L 案例先显式待实现。
3. 对 C7–C8 及尚不支持的控制流明确 pending/unsupported，不伪造成功。
4. 审核结构通过与待实现清单后，扩展至其余 helper，再进入同版引擎行为对照。

当前执行到第 4 步的结构扩展：12 类入口与闭包工厂均读取同版 V2 函数体。
验收命令 `python -m unittest discover -s script_model/consume/tests -t .`；
全池命令 `python -m script_model.cli consume`，生成 76 行状态与完整派生轨迹。
运行时适配和同版引擎对照以独立命令 `python -m script_model.engine` 执行；
列明的请求和场景已通过，结构模式本身仍保留 [报告](report-run.md) 中的引擎需求。
76 个创建点以外的未支持 helper 与 1 次原生 SetCode 动作继续留账，不以结构或场景通过推导整卡语义已验证。

以上是待执行的验收计划，不改变③.1已经完成的59+29测试与六张黄金对齐结论。
