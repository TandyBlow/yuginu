# 游戏王卡片量化评分框架

> **当前状态：Phase B 已完成（2026-08-01）**——框架正文与代码已对齐：枚举全量同步（sync_check 6/6）、引用完整性修复（verify 白名单收窄至章号）、多份权威拷贝唯一化裁决完成（以代码为事实源，见 framework/decisions.md）。P59~P92 已回填（设计条文入正文、实现修复入 CHANGELOG）。
>
> 本文档为**入口指针**。规范正文已拆分为多文件（Phase A 重构）：
>
> | 维度 | 文件 |
> |------|------|
> | 设计原则 + 总评分公式 + 导航 | [framework/README.md](framework/README.md) |
> | 效果文本解析系统 + 正则库 | [framework/parser.md](framework/parser.md) |
> | 单卡强度 ICP | [framework/icp.md](framework/icp.md) |
> | 可出性 ACC | [framework/acc.md](framework/acc.md) |
> | 本家协同 SYN | [framework/syn.md](framework/syn.md) |
> | 对局相性 MAT | [framework/mat.md](framework/mat.md) |
> | 性价比 EFF | [framework/eff.md](framework/eff.md) |
> | Combo 因果图 + 算法流程 | [framework/combo.md](framework/combo.md) |
> | 边界情况 | [framework/edge-cases.md](framework/edge-cases.md) |
> | 权威常量表 | [framework/constants.md](framework/constants.md) |
> | 数据库 schema | [framework/database.md](framework/database.md) |
> | 矛盾裁决记录 | [framework/decisions.md](framework/decisions.md) |
> | 变更日志 | [framework/CHANGELOG.md](framework/CHANGELOG.md) |

> 正文规范见各维度文件（上表）。设计原则、总评分公式与跨维度依赖见 [framework/README.md](framework/README.md)。
> 本文件为入口指针，历史版本正文见 git 历史（commit 47bc80f 前）。
