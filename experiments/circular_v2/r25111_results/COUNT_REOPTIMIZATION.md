# 投入数量重新优化（R25.11.1 P9）

- 重要限制: 未用新终场模型/新路线库重跑 16384 向量（阶段 A–G 全量未完成）。以下是对旧 R25.11 数值数组的后处理归类，仍受旧 expand/旧 185 条件局限，不能作为新推荐。
- 向量数: 16384；条件数: {'A_old_185': 185, 'B_no_expand': 184, 'C_capability_only': 145, 'C2_capability_no_resource': 85}。

## A_old_185
- 向量数 16384，主导/被支配确定性=0
  - top vec=[3, 3, 3, 3, 3, 3, 3] slots=21 n_pos=143 sum_U=107.4884 max_U=1.0
  - top vec=[3, 3, 3, 3, 3, 3, 2] slots=20 n_pos=143 sum_U=106.0573 max_U=1.0
  - top vec=[3, 3, 3, 3, 3, 2, 3] slots=20 n_pos=143 sum_U=105.834 max_U=1.0
## B_no_expand
- 向量数 16384，主导/被支配确定性=0
  - top vec=[3, 3, 3, 3, 3, 3, 3] slots=21 n_pos=142 sum_U=106.5285 max_U=1.0
  - top vec=[3, 3, 3, 3, 3, 3, 2] slots=20 n_pos=142 sum_U=105.0973 max_U=1.0
  - top vec=[3, 3, 3, 3, 3, 2, 3] slots=20 n_pos=142 sum_U=104.8851 max_U=1.0
## C_capability_only
- 向量数 16384，主导/被支配确定性=0
  - top vec=[3, 3, 3, 3, 3, 3, 3] slots=21 n_pos=114 sum_U=86.4151 max_U=0.96
  - top vec=[3, 3, 3, 3, 3, 3, 2] slots=20 n_pos=114 sum_U=84.9846 max_U=0.96
  - top vec=[3, 3, 3, 3, 3, 2, 3] slots=20 n_pos=114 sum_U=84.9299 max_U=0.9489
## C2_capability_no_resource
- 向量数 16384，主导/被支配确定性=0
  - top vec=[3, 3, 3, 3, 3, 3, 3] slots=21 n_pos=70 sum_U=49.3931 max_U=0.96
  - top vec=[3, 3, 3, 3, 3, 2, 3] slots=20 n_pos=70 sum_U=48.3258 max_U=0.9489
  - top vec=[3, 2, 3, 3, 3, 3, 3] slots=20 n_pos=70 sum_U=48.1577 max_U=0.9489

## 单组件 0/3 份对比（C2 能力子集，条件均值 0 与 3 份）

- A_duanzao: 0份最佳=0.9193, 3份最佳=0.96
- B_yongsheng: 0份最佳=0.8506, 3份最佳=0.96
- C_lurrie: 0份最佳=0.8859, 3份最佳=0.96
- D_wei: 0份最佳=0.9193, 3份最佳=0.96
- E_luolei: 0份最佳=0.9193, 3份最佳=0.96
- F_buyou: 0份最佳=0.9193, 3份最佳=0.96
- G_tianguo: 0份最佳=0.96, 3份最佳=0.96

- 结论: 旧数组上 C2 仍偏好全 3 份、0 份组件最大值较低；但该结论没有使用新终场/额外/宿主模型，不能回答“修正后是否仍零锻冶师”。

