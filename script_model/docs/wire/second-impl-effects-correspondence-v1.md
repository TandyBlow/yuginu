# 全池 `/effects/N` 账本行对应核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第十段。补齐此前未覆盖的
`EffectRecord` 行：每条 `/effects/N` 必须能指回源码里的一次直接创建/克隆。

## 1 范围

| 项 | 值 |
| --- | --- |
| `/effects/N` 账本行（`EffectRecord`） | **38,453** |
| `origin=create` | 35,548 |
| `origin=clone` | 2,905 |
| 每条行的 `source_candidates` | 全部恰 1 个 |

`/source`（`SourceRef`，13,224 条脚本级行）不在本片，仍属 `O-FIDELITY` 记录形态待裁定。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| E1 候选基数 | `source_candidates` 恰 1 个 | `C18_candidate_count` |
| E2 创建形态 | `origin=create` ⇒ 该指针是 `Effect.CreateEffect(...)`；`origin=clone` ⇒ 该指针是 `x:Clone()`；非直接创建（公共库返回效果等）如实未判 | `C18_origin`（origin 值不在两值内）；`creation_not_direct`／`candidate_not_call`（未判） |
| E3 克隆来源 | `clone_of.id` == 源码 `Clone` 调用的接收者名 | `C18_clone_of` |
| E4 行号 | 行 `span` == 该创建调用所在语句起始行 | `C18_span` |

**反向只作观测**（不是判据）：源码里未被任何效果行引用的创建/克隆调用，按
「是否被 `RegisterEffect` 使用」与出现位置（闭包 / 公共库 / 卡片）分类。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 行数 | 38,453 |
| `effects_proven` | **38,375** |
| `effects_unjudged` | **78**（`creation_not_direct`：公共库返回效果的创建点） |
| `C18_*` 冲突 | 全 0（候选基数/创建形态/克隆来源/行号） |
| 反向：已注册但无效果行 | 闭包内 5、公共库 56、**卡片脚本 0** |
| 反向：未注册的创建 | 闭包 4、公共库 9、卡片 247（死配置/helper 返回） |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8` |
| 双跑一致 | `summary.json` SHA-256 `dedb06f528ad98f790c05718cef5952bd9dfc3cc6faa118d33cf29396b25fb9f` |
| 运行时长 | 冷启动约 2 分 21 秒（缓存后有 38 秒记录） |

**78 条未判**与既有材料「78 条创建点证不出是效果对象（76 条 `aux.AddXxx` 在
`utility.lua` 创建后 `return`）」逐数重合；它们是否算效果对象属 Q-§7 裁定，本片不判。

**反向结论**：卡片脚本里没有「已注册却没有效果行」的创建（`registered_other = 0`）；
已注册却无行的 61 条全部落在闭包体或公共库脚本里，不在 `/effects/N` 的卡片效果范围。

## 4 本批不表示什么

- **不表示 78 条公共库返回效果正确或错误**：语义待裁定（Q-§7）。
- **不表示 `/source` 13,224 条脚本级行已覆盖**：属 `O-FIDELITY` 记录形态裁定。
- **不表示反向观测到的 260 条未注册创建是缺陷**：死配置/helper 返回是源码事实。
- **不表示运行时效果生命周期**：只核静态创建点与行号。
- **不表示其它义务正确**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_effects \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、冲突样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（83 项，含本片 6 项）。

**本文件不构成条款、不构成实施授权，也不构成对 Q-§7 的代选。**
