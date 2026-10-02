# semantic_coverage — 还原式语义相似度测量

## 标准（用户原话）

> 提出的原子必须和卡面原文语义一致，必须能从一张卡的所有原子还原出它的效果文本，还原的效果文本与原效果文本无任何语义差别。

## 方法

1. **渲染**：每张卡解析后，效果组内原子按 `effect_id+seq` 排序渲染成中文
   （type→模板见 `vocab.R`；COSTS payload→`（代价：…）`；scope 值→中文；
   元数据→`（1回合1次）/（涉及：「X」）/（发动条件：…）`注记）。
   **没有模板的类型原样输出类型名（裸奔）**——裸奔即渲染器缺口清单。
2. **切分**：原文按①②③切段，①之前为前导（频率声明/素材行）。
   **无编号的老格式卡全文单段**（老卡占全池大半，历史上曾被空段守卫整类丢弃）。
3. **对齐**：组×段相似度矩阵上跑单调 DP（组可配段/配前导/跳过，
   未配惩罚 0.5 防短注记组抢配前导）。
4. **卡分** = 配到正文的实体组里最差一对的余弦相似度
   （bge-small-zh；纯注记薄组、配前导的组不进分，单独计数）。

## 用法

```bash
# 阶段一：解析渲染（不碰模型，40 进程 ~76s 全池）
python -m tools.semantic_coverage.runner parse            # → _sim_parse.tsv
# 阶段二：编码对齐（单进程 40 线程，~1 分钟）
python -m tools.semantic_coverage.runner score            # → _sim_scores.tsv
```

环境变量：`SIM_WORKERS`（parse 进程数）、`SIM_THREADS`（score 线程数）、
`SIM_MODEL`（默认 BAAI/bge-small-zh-v1.5）、`YUGINU_ROOT`（默认仓库根；
HPC pool_run 布局下 cwd 含 cards.cdb 即自动识别）。
依赖：scorer（本地包）+ sentence-transformers + torch(cpu)。
HPC 上模型已装于 ~/miniconda3，下载走 `HF_ENDPOINT=https://hf-mirror.com`。

## 输出列

`idx, cid, score, n_unmatched_groups, n_unmatched_segments, n_thin_groups, n_pre_matched, worst_group, worst_segment`

- **score**：卡分（最差实体组相似度）
- **n_unmatched_segments**：段无组——原文段没有任何原子承载，"无法还原"直接清单
- **n_unmatched_groups**：组未配上段——声明/素材组被解析成独立效果组（分组问题）
  ⚠️ 注意口径：无编号老卡全文单段、多组只能配 1 组，其余会计入此列（注水）
- **n_thin_groups**：纯触发词组（触发识别了、动作原子没提出）
- **n_pre_matched**：组配到前导（声明层善意匹配）

## 解释结果前必读：三个已踩过的工具盲区

"某类卡缺信号"时，**先排除工具看不见它们的可能**，再下"解析缺口"结论：

1. **DP 配对劫持**（无未配惩罚时代，365 张假"段无组"）：组和真段都在，
   短注记组抢配了高相似前导。已修（未配惩罚）。
2. **声明行盲区**（66 张假"段无组"）：卡名替代句（TREATED_AS_NAME 等）在
   ceffects[0] 声明行，渲染必须包含 ROW_DECLARATION。已修。
3. **老格式卡丢弃 + 换行锯行**（~3300 张假"渲染空"+ 1/3 卡段截断）：
   无①编号卡曾被空段守卫丢弃；cdesc 内嵌换行曾把 TSV 行锯断污染评分。
   已修（segment 全文单段回退 + sanitize）。

另：parse worker 的异常**必须写日志不能静默**——静默吞掉后渲染崩溃的卡
会从输出里凭空消失，伪装成"渲染空卡"。

## 基线数字（2026-10-02，真全量版）

- 全池 14810（唯一 14275）：渲染非空 13294（**89.8% 覆盖**）
- 评分 13294 张：中位 **0.869**，P10 0.802，无 0.6 以下
- 渲染空 981 张 ≈ 凡骨/token/flavor 描述卡（无效果可提，不参与评分是正确的）
- 段无组仅 4 张（零散长尾）；组未配上段 2960 含老卡单段口径注水，用前先拆

## 前身

`_tmp_reconstruct_sim.py`（仓库根）为迭代过程的草稿，已被本包取代；
其中 breakglass 的调试逻辑不再维护，勿再引用。
