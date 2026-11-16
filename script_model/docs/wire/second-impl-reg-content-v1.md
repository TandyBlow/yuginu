# 独立第二实现 · 切片 v17：注册/触发码/动作

这一片覆盖三类「关系型」记录：

- **O-REG（注册）**：某个效果由哪些装配记录组成、创建点在哪；
- **O-TRIGGER（触发码）**：某条语句把效果码设成什么、属于什么效果类型；
- **O-ACTION（动作原语）**：某条语句调用了哪个动作原语、实参是什么。

## 1. 判据

| 义务 | 记录字段 | 核对什么 |
| --- | --- | --- |
| `O-REG` | `assembly`（记录 id 列表）、`creation.call_ptr` | 每个 id 都在本源文件里真实存在且是 `O-DECL-ATTR`；它们的 `effect_binding` 指向**同一个**创建点；`creation.call_ptr` 在该源码里确实是 `Effect.CreateEffect`/`Clone` 调用 |
| `O-TRIGGER` | `code`、`effect_type` | 该语句是 `SetCode(<码>)` 且码文本与记录一致；`effect_type` 在同一条语句的 `SetType(...)` 实参里——若 `SetType` 在别的语句上，记 `effect_type_unchecked`，不猜 |
| `O-ACTION` | `primitive_id`、`args[]` | 终点名映射自合同登记表并与源码一致；实参文本逐个比较（数字按值比） |

## 2. 实测（校准集 319 脚本，2,071 条记录）

| 义务 | 记录 | 一致 | 未给结论 |
| --- | --- | --- | --- |
| O-REG | 2,050 | **2,050** | 0 |
| O-ACTION | 10 | **10** | 0 |
| O-TRIGGER | 11 | 0 | 11（`effect_type_unchecked`：`SetType` 在别的语句上，本片不跨语句推断） |

O-REG 的 2,050 条全部通过「装配清单每项存在、同属一个效果、创建点确为效果创建」三项。

## 3. 负控制（319 脚本）

| 控制 | 注入 | 期望 | 实际 |
| --- | --- | --- | --- |
| `inject_assembly_entry` | 往装配清单塞一个不存在的记录 id | `assembly_record_missing` | 319/319 检出 |
| `swap_code` | 把触发码换成不存在的码名 | `code_differs` | 9 检出；310 个脚本无触发记录，如实 `no_fixture` |
| `wrong_action_arg` | 把动作实参改掉 | `args_differ` | 10 检出；309 个脚本无动作记录，如实 `no_fixture` |

## 4. 开发中自暴露并修掉的缺陷

1. **「删掉一条装配」注入不出错误**：删一项后剩下的仍然都存在，检查照常通过——这是控制
   设计错了，不是检查错了。改成「塞一个不存在的 id」，才真正测到 `assembly_record_missing`。
2. **触发码控制一直 `no_fixture`**：11 条触发记录的 `effect_type` 都未判，而控制原来只接受
   「完全一致」的样本；改为「码已核对即可作为注入素材」，控制才真正跑起来。

## 5. 未覆盖 / 未获接受

- `O-TRIGGER` 的 `effect_type` 全部未判（11 条）：需要在同一效果变量上跨语句收集
  `SetType`，本片不做；
- `O-REG` 只验装配清单的内部一致性，不验「这个效果该不该被注册」；
- `O-ACTION` 只有 10 条记录，`effect_note`/`reason` 字段未核；
- 校准集之外的脚本未测量，总账缺口不因本片减少。
