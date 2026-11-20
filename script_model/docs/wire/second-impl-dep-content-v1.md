# 独立第二实现 · 切片 v15：依赖终点（O-DEP 记录内容）

O-DEP 是未认领缺口的最大一类（总账 234,664 条）。这一层验的是：**记录声称的依赖终点，
在源码那条语句里是不是真的被调用了，实参是不是同一个常量/名字**。

## 1. 判据

记录（`O-DEP`）给出 `target`（`primitive_id` 或 `domain_id`）与 `args[]`（槽位 + 字面量）。
对账做三件事，全部只用**合同登记表 + 源码独立解析**：

1. 把 `primitive_id` / `domain_id` 映射成被调名。映射来源是合同文件
   `primitive_contract.json` 的四张表：`engine_endpoints`、`lib_domain_functions`、
   `lua_std_primitives`、`lib_refs_non_domain`。**不用生产的答案反推期望值**。
2. 按记录指针在独立解析树上定位节点（支持函数体路径、嵌套函数字面量、顶层路径），
   收集该节点子树里的全部调用（终点名 + 实参文本）。
3. 终点名比对（去掉 `Card./Duel./Effect./Auxiliary./aux./Group.` 前缀后比），再按槽位
   比实参文本。定位失败记 `path_not_comparable` / `statement_missing_in_independent`，
   找不到期望终点记 `endpoint_differs`，实参不同记 `args_differ`；同一子树里有多处
   同名调用且无法确定是哪一处时记 `ambiguous_call`，不猜。

## 2. 实测（校准集 319 脚本，10,915 条 O-DEP 记录）

| 结果 | 数量 |
| --- | --- |
| 终点与实参全部一致 | **10,915（100%）** |
| 其中比较过实参的记录 | 5,365（共比较 7,147 个实参槽） |
| 终点不同 / 实参不同 / 无法定位 | 0 |

终点分布（前几）：`GetHandler` 1,161、`SetType` 1,024、`RegisterEffect` 989、
`SetCode` 925、`SetOperation` 700、`SetTarget` 658、`Duel.SetOperationInfo` 633。

**这个 100% 的含义要限定**：它说明「记录写的终点与实参，与源码那条语句里的调用对得上」，
不说明「该依赖的语义角色、生命周期、跨语句数据流都对」。后者不在本切片判据内。

## 3. 负控制（24 例全检出）

| 控制 | 注入 | 期望 | 实际 |
| --- | --- | --- | --- |
| `invent_endpoint` | 把终点 id 换成另一个合同条目（名字不同） | `endpoint_differs` | 8/8 检出 |
| `wrong_arg` | 把声称的实参常量/名字改掉 | `args_differ` | 8/8 检出 |
| `corrupt_ptr` | 指针末端改成不存在下标 | 定位失败 | 8/8 检出 |

## 4. 开发中自暴露并修掉的缺陷

1. **嵌套函数里的调用收不到**：起初按「(函数名, 语句序号)」建索引，只索引最外层函数体；
   指针落在 `values/0/body/body/N`（匿名函数）时收不到调用，54 条误报 `endpoint_differs`
   （`source_endpoints` 为空）。改为按指针定位、在节点子树内收集调用。
2. **合同表只读了两张**：起初只映射 `engine_endpoints` 与 `lib_domain_functions`，
   `PC-IPAIRS`、`PC-GETMETATABLE`、`aux.Stringid` 这类语言/库引用被记成
   `no_expected_endpoint`（42 条）。改为四张表全部纳入。
3. **定位失败返回 `None` 状态**：路径不可比时 `status` 被置成 `None`，负控制观察到
   `null` 却仍算「未检出」。改为明确 `path_not_comparable`，并让控制把它计入检出。

## 5. 未覆盖 / 未获接受

- 只验「记录 → 源码同一条语句」的终点与实参一致性；不验依赖的**语义角色**
  （读/写、生命周期、跨语句数据流）、不验终点是否属于合同白名单；
- `args` 里 `value_kind` 为表达式（`expr`）的槽位不参与比较（只比常量/名字），
  所以「动态值保留完整表达式」这一条在依赖记录上仍未被独立验证；
- 校准集 319 脚本之外的 12,905 个脚本的 O-DEP 记录未在本切片测量；总账 234,664 条
  未认领的 O-DEP 义务**不因本切片减少**。
