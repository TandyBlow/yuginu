# R6 新卡补充数据

本目录只用于 R6 独立实验，不修改用户原始 MDPro3 安装目录，也不覆盖 `cards.cdb` 或 `script.zip`。

- `scripts/`：三张缺脚本卡的 Lua 原始脚本（未改写、未简化）：
  - `c13203964.lua` Perfectron Hydradrive Dragon / 完美电子多元驱动蛇·神龙
  - `c64865.lua` Cyberse Code Magician / 电子界代码魔术师
  - `c5559570.lua` Elfnote June Pride / 高傲自豪之耀圣诗-耀圣之诗（SC：荣耀圣洁之诗－妖精颂歌）
- `cards_overlay.cdb`：只包含上述三张卡的 `datas` / `texts` 行。行内容来自仓库 `cards.cdb`；`ProjectIgnis/BabelCDB` 独立核对 ID、数值和文本。
- `manifest.json`：来源仓库、提交号、文件哈希、许可证、依赖检查与兼容性说明。

## 来源与许可证

脚本取自 `Fluorohydride/ygopro-scripts`（GPL-2.0），提交 `032545d1b1911be036e1017202eba4fdca112fe7`（2026-11-29）。该镜像使用本地 MDPro3 `script/procedure.lua` 已提供的旧版辅助 API（`aux.AddLinkProcedure` / `aux.AddSynchroProcedure` / `aux.NonTuner`）。

`ProjectIgnis/CardScripts` 官方脚本（AGPL-3.0）也已核对，但当前版本使用 `Link.AddProcedure` / `Synchro.AddProcedure` / `EFFECT_EXTRA_MATERIAL` 等本地 `script.zip` 未提供的接口；哈希与文件提交号记在 `manifest.json`，未选用。

## 加载机制

实验代码通过 `experiments.circular_v2.r6.card_overlay.OverlayCorpus` 读取本目录：

1. 在 `_out/r6_data/cards_r6.cdb` 生成临时合并库：复制基础 `cards.cdb`，再插入 `cards_overlay.cdb` 行（若基础库缺卡则补齐，若已有则保持覆盖值）。
2. 引擎请求 `script/c<id>.lua` 时优先返回 `scripts/` 中的原始脚本，其余仍走原始 `script.zip`。
3. 引擎、原始 CDB 和原始 `script.zip` 哈希校验保持不变；MDPro3 目录全程只读。

## 依赖检查

- `64865`：引用 `aux.AddCodeList(c,34767865)`；本地 `script.zip` 包含 `script/c34767865.lua`（电脑网仪式）。
- `13203964`：Link 召唤使用 `aux.AddLinkProcedure(c, aux.FilterBoolFunction(Card.IsLinkType, TYPE_LINK), 1)`。
- `5559570`：同调召唤使用 `aux.AddSynchroProcedure`；`aux.NonTuner`、`aux.NecroValleyFilter`、`EFFECT_EXTRA_LINK_MATERIAL`、`EFFECT_FLAG_ACTIVATE_CONDITION` 等均在本机 `procedure.lua` / `utility.lua` / `constant.lua` 中存在。
- 三张卡的实际加载在 `r6_results/card_data.json` 记录（`errors=[]`，并出现真实发动/出场轨迹）。
