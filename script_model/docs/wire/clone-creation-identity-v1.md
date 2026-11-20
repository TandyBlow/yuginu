# 克隆创建的接收者身份（两侧独立证明）

2026-11-16 审计（`direction-audit-20261116-2043.json`）抓到一个**相关假阳性**：把
`Clone` 这个方法名当成了「新建效果对象」的证据。生产侧与独立侧都这么做，所以两边会
一起错、一起判 `agrees`——这正是「双方相等不证明正确」的实例。

## 1. 反例（都是真源码形态）

```lua
-- 1) Group 的克隆，不是效果
local g=Group.CreateGroup()
local h=g:Clone()
h:GetCount()

-- 2) 命名空间不同的工厂
local e=Unrelated.CreateEffect()

-- 3) Effect 被局部遮蔽
local Effect=Unrelated
local e=Effect.CreateEffect()
```

修前：`_is_effect_rhs`（独立侧）对任何 `:Clone()` 直接返回 True，`is_creation`
（生产侧）只认方法名。于是 `h` 被当成效果对象，`recv_kind=Effect` 的记录被判
`agrees`；`Unrelated.CreateEffect()` 被当成生效创建，`O-REG`/`O-IDENT` 都会据此认领。

## 2. 机制：形态 ≠ 身份

`Clone` 只是方法名，`CreateEffect` 只是字段名。要认领「这是一个效果对象」，必须
**沿源码绑定**证明接收者：

| 写法 | 证明条件 | 证明不出时 |
| --- | --- | --- |
| `Effect.CreateEffect(...)` | 接收者是 `Effect` 命名空间，且该函数里 `Effect` **没有**被参数或局部变量遮蔽 | 不认领 |
| `Effect.Clone(x)` | 同上，且 `x` 的最近绑定本身已证明是效果对象 | 不认领 |
| `x:Clone()` | `x` 在同一函数、使用点之前的最近 `local` 绑定已证明是效果对象 | 不认领 |
| `Group.CreateGroup():Clone()` | 绑定右值是 `Group.*` → 明确**不是**效果对象 | 不认领 |
| `g:Clone()`（`g` 是参数） | 参数类型不在源码里 | 不认领 |

证明链最多 4 层（`e1=CreateEffect` → `e2=e1:Clone()` → `e3=e2:Clone()`）。
实现分两侧独立完成：

- 生产侧 `script_model/wire/closure_scope.py::proven_creation`（读 V2 AST）；
- 独立侧 `slice_stage/records_attr.py::_is_effect_rhs`（读自己解析的 Lua AST，
  用自己的 `records_scope` 作用域表）。两侧不共享代码，也不共享名字表。

## 2b. 流与作用域闸门（审计 20261116-2320）

第二份审计给出两条**仍然成立**的反例（`direction-audit-20261116-2320.json`）：

```lua
-- A) 条件分支里换过对象：flag=false 时 e 仍是 Group
local e=Group.CreateGroup()
if flag then e=Effect.CreateEffect() end
local h=e:Clone()

-- B) local 在 if 块里，块外根本看不见
if flag then local e=Effect.CreateEffect() end
local h=e:Clone()
```

修前两侧都返回「能证明是效果对象」。原因是我上一版只按**行号最近**取绑定：
A 里最近的 `e` 赋值在 if 体内（可能没执行），B 里最近的 `local e` 在兄弟块里（不可见）。

### 判据（两侧各自实现，不共享代码）

| 侧 | 实现 | 规则 |
| --- | --- | --- |
| 独立侧 | `records_scope._path` / `_block_defs` / `binding` | 绑定必须与使用点**同一条块链**；选定「最近绑定」后，若它与使用点之间在任何**块链外**的块里还有同名定义 → 值不确定 → 返回 `None`（未判） |
| 生产侧 | `closure_scope._nested_writes` + `_resolve` | 最近赋值之后、**使用语句之前**，若某个子块里出现对同名变量的赋值 → 放弃认领（记录不产生） |

`_nested_writes` 的上界是「使用语句之前」而不是「含使用语句」：`if g:GetCount()>0 then g=g:Select(...) end`
里条件求值时分支体还没执行，把它算成「可能已改」会白丢一条可证记录（实测会丢 35 条里的 33 条）。

### 同一条弱点在生产侧的另一处：属性行借用创建点

`closure_declarations._binding_spans` 原来只按行号取最近 `var ← Effect.CreateEffect(...)`。
`script/c29265962.lua` 实录形态：

```lua
if cond then
    while ec do
        local e1=Effect.CreateEffect(...)   -- 45（循环体内）
        e1:SetType(EFFECT_TYPE_SINGLE)      -- 46
        ...
    end
    local e1=Effect.CreateEffect(...)       -- 56
    e1:SetType(EFFECT_TYPE_SINGLE)          -- 57
    e1:SetCode(EFFECT_CANNOT_ATTACK)        -- 58
end
if cond2 then
    local e1=Effect.CreateEffect(...)       -- 71（另一个分支）
    e1:SetType(EFFECT_EQUIP_LIMIT)          -- 72
end
```

修前：行 58 的 `SetCode` 认领的是**行 72** 那个 `e1` 的 `SetType`（跨分支借对象）。
中途我试过「把不可见的创建从候选里删掉」，结果更糟——最近值塌陷到 56，行 58 与行 72
被判成同一次绑定。正确做法是**在每个使用点各自**算「最近且词法可见」的创建点，再比较
是不是同一条：

- `closure_scope.block_prefix(ptr)`：由指针取出它所在的**块**前缀（V2 指针的层级就是
  Lua 的词法块嵌套）；`visible_at(creation, use)`：创建点的块前缀必须是使用点指针的前缀。
- `closure_declarations._binding_at(spans, use_ptr, span)`：各自取最近且可见的创建点；
  `_same_binding(row, other, spans)`：两个使用点的创建点指针相同才算同一次绑定。

`closure_attr_src.effect_type_of`（触发效果类型）走同一判据，两处不再各写一套。

## 3. 全池实测（独立侧判定 × 交付记录）

分母取自冻结总账里 `callee.method == "Clone"` 的 3,173 行（2,451 个脚本），
身份判定取自独立 AST，交付记录看该行指针上有没有 `O-REG`/`O-IDENT`：

| 身份 | 位点 | 交付声称 Effect | 说明 |
| --- | --- | --- | --- |
| 能证明是效果对象 | **2,911** | **2,910** | 唯一缺口见 §4 |
| 能证明**不是**效果对象 | **228** | **0** | 主要是 `sg1:Clone()` 等 Group 克隆 |
| 证明不出 | **34** | **0** | 参数接收者（`g:Clone()`）等 |
| 该行在源码里找不到对应判定 | 2 | 0 | 总账行 span 与源码行对不上 |

修前这一格是「228 + 34 全部按效果认领」——因为它们只匹配了名字。修后
**非证明位点上的效果认领为 0**。

## 4. 剩余缺口（1 个，如实留账）

`script/c18631392.lua`：`local e2=e1:Clone()` 写在「函数里的函数」里
（`/functions/c18631392.retop/body/body/0/values/0/...`）。该路径下冻结总账没有
`/effects/N` 行，克隆语句本身只有 `O-REPR-STRUCT`，所以没有 `O-REG`/`O-IDENT`。
这是**真实缺口**，不是口径问题；要补需要动总账（冻结基线），因此留账不改。

## 5. 这次修复带来的记录变化（全池 13,224 卡）

| 版本 | 记录总数 | 相对上一版 |
| --- | --- | --- |
| `pool_delivery_full2`（克隆全丢） | 2,229,318 | — |
| 名字门（**已作废，仅留档**） | 2,236,910 | +7,592，其中 262 个克隆位点是假认领 |
| 当前（身份门） | **2,236,469** | +3,095 `O-REG`、+4,056 `O-IDENT` |

名字门那一版**没有**被当作成果发布：它正是审计要求撤销的「相关假阳性」。

## 5b. 闸门带来的记录变化（相对 `full4`）

| 交付 | 变化 | 判定 |
| --- | --- | --- |
| `full5`（只加生产侧流闸门，循环体内的属性还没接可见性） | −35 `O-IDENT` | 其中 33 条是「最近赋值在嵌套块里、可能没执行」的假身份；剩 2 条见下 |
| `full6`（中途版，未发布） | — | 被 `full7` 取代 |
| `full7`（＋属性可见性第一版：过滤候选） | −3/＋2/改 2 条 `effect_code_contextual` | 这一版**判据错了**（最近值塌陷），只作过程记录 |
| `full8`（＋按使用点各自取最近可见创建点） | 见 §6 实测 | 发布版 |

剩下 2 条（`c69164989`、`c98022050`）是真正的「嵌套块里可能改过同名变量」，记录不再
产生 → 该位点变成未记录缺口，由 `coverage-attribution` 的 O-IDENT 未记录数体现。

## 6. 验证

- 新增 `test_second_impl_creation_identity.py`（8 项）：Group 克隆 → `recv_kind_differs`；
  `Unrelated.CreateEffect` → 同；`Effect` 被遮蔽 → `recv_kind_unchecked`
  （`creation_receiver_unproven`）；真克隆（`x:Clone()` 与 `Effect.Clone(x)`）→ `agrees`；
  生产侧 `proven_creation` 对 Group 克隆与非 `Effect` 命名空间返回 False。
- 既有克隆测试 `test_closure_clone_registration.py`（5 项）继续通过：
  `script/c10000.lua` 的 `e2=e1:Clone()` 有 `O-REG`，创建点指向克隆行，装配列表是
  `SetCode` 行，注册语句是 `c:RegisterEffect(e2)`。
- 试点三件 SHA 保持 `8e94ac7b / 2098f73f / c3fbf759`。
- 全池内容核验（校准 319 脚本）：78,007 条记录，**74,803 agrees / 3,204 unjudged / 0 differs**。

## 7. 边界

- 本次只证明「克隆出来的对象是效果对象」。`x` 的运行时种类（Card/Effect）仍不在源码里，
  因此 `receiver_grounded_only` 一类的未判不变（见 `ruling-abi-typing-v1.md`）。
- 参数接收者、跨函数返回值、表中存放的效果对象都按「证明不出」处理：不认领，也不判差异。
- 未改冻结合同、未改冻结总账、未改码册。
