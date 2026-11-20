# 独立第二实现 · 切片 v16：角色绑定（条件/代价/目标/处理/限制/持续）

这六类记录说的都是「这个效果把哪个东西挂在哪个角色上」。本片逐条核对：语句上挂的是不是
那个方法、挂的函数/常量是不是记录写的那一个、那个函数在它声称的文件里是否存在、参数表是否
一致、文件的 sha256 是否一致。

## 1. 判据

| 义务 | 记录字段 | 源码里必须看到 |
| --- | --- | --- |
| `O-CONDITION` | `definition.{function,path,script_sha256}` + `params` | `eN:SetCondition(<函数>)` |
| `O-COST` | 同上 | `eN:SetCost(<函数>)` |
| `O-TARGET` | 同上 | `eN:SetTarget(<函数>)` |
| `O-OPERATION` | 同上，**或** `const_ref`/`name` 值声明 | `eN:SetOperation(<函数>)` / `eN:SetValue(<值>)` |
| `O-LIMIT` | `count` | `eN:SetCountLimit(<count>, …)` |
| `O-DURATION` | `mask_members` | `eN:SetReset(RESET_…)` |

四步核对，全部来自源码独立解析 + 记录字段：

1. 指针所在节点确实是该角色允许的装配调用。`SetValue` 与 `SetOperation` 同为「处理」角色
   （免疫/替代类效果的处理器就是用 `SetValue` 挂的，源码可见）；出现允许集合外的方法记
   `role_method_unexpected`，不当作通过。
2. 实参文本等于记录的函数名；若实参是本函数里的局部别名（`local condition=…` 或
   `condition=…`），沿该绑定取右值再比。`aux.` 与 `Auxiliary.` 视为同一函数。
3. 记录声称的文件里确有该函数，且参数表与记录一致（含 `...`）。
4. 记录的 `script_sha256` 等于那份源码的实际 sha256。

## 2. 实测（校准集 319 脚本，2,762 条记录）

| 义务 | 记录 | 一致 |
| --- | --- | --- |
| O-OPERATION | 838 | 838 |
| O-TARGET | 638 | 638 |
| O-LIMIT | 521 | 521 |
| O-CONDITION | 392 | 392 |
| O-DURATION | 228 | 228 |
| O-COST | 145 | 145 |
| 合计 | **2,762** | **2,762（100%）** |

## 3. 负控制（319 脚本 × 4 类 = 1,276 例）

| 控制 | 注入 | 期望 | 实际 |
| --- | --- | --- | --- |
| `invent_role_function` | 把声称的绑定函数换成同文件里另一个函数 | `role_argument_differs` | 319/319 检出 |
| `wrong_params` | 改掉声明的第一个参数名 | `params_differ` | 319/319 检出 |
| `wrong_script_sha` | 改掉记录里的源码 sha256 | `script_sha256_differs` | 319/319 检出 |
| `wrong_value` | 改掉值声明形态的常量 | `role_argument_differs` | 57 检出；262 个脚本无此形态记录，如实记 `no_fixture` |

## 4. 开发中自暴露并修掉的缺陷

1. **`params` 记在 payload 顶层而不是 `definition` 里**：起初读错位置，2,762 条记录全部
   跳过参数比较却仍报「一致」——这是会掩盖差异的假通过。改正后参数与 vararg 都参与比较。
2. **`SetValue` 被当成 `SetOperation`**：157 条「处理」记录找不到方法而误报缺失；源码里
   免疫/替代类效果确实用 `SetValue` 挂处理器，改为角色允许集合。
3. **局部别名**：`e1:SetCondition(condition)` 里 `condition` 是先赋值的别名
   （`condition=Auxiliary.BanishRedirectCondition`），只比实参文本会误报；改为沿函数内
   单赋值别名取右值。
4. **同一源码重复解析**：每条记录都重新解析定义文件，跑完 2,762 条要 30 秒；按源码路径缓存
   后 2.8 秒，结果不变。
5. **函数的 `...` 标记没读**：解析树把 vararg 放在 `vararg` 字段，不在 `params` 列表里；
   起初一律当无 vararg，带 `...` 的定义会被判成参数不符。改为读该字段，并把「记录漏写
   `...`」单独报 `vararg_marker_missing`。

## 5. 未覆盖 / 未获接受

- 只验「记录 → 源码」的绑定一致性，不验该绑定在运行时是否正确（例如条件函数是否真按
  触发时机调用）、不验效果对象身份（由 v14 的 `IR-LOCAL-CREATE` 只判创建点）；
- `body_domain_id` 字段未核（库函数域映射不在本片判据内）；
- 校准集之外 12,905 个脚本的这六类记录未在本片测量；总账缺口不因本片减少。
