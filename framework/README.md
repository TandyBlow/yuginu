# README.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [〇、设计原则](#〇设计原则)
- [一、总评分公式](#一总评分公式)
- [补充 4：跨维度迭代收敛方案 (AMBIG)](#补充-4跨维度迭代收敛方案-ambig)
  - [4.1 依赖关系图](#41-依赖关系图)
  - [4.2 定点迭代方案](#42-定点迭代方案)

## 〇、设计原则

1. **一切变量均可从效果文本机械提取**：不依赖主观判断，不依赖"环境常识"，不依赖 combo 先验知识。
2. **一切判定边界必须穷举**：任何概念的边界（如"离场"包含哪些具体情况）必须在本文档中以穷举方式列出。
3. **一切公式必须可计算**：变量名、运算规则、归一化方式必须明确，可直接转为程序代码。
4. **覆盖所有卡片类型**：主卡组怪兽、额外卡组怪兽（融合/同调/超量/链接）、魔法卡（通常/速攻/永续/装备/场地/仪式）、陷阱卡（通常/永续/反击）、灵摆怪兽（含灵摆效果文本）。
5. **不依赖 combo 先验知识**：Combo 必须通过因果图搜索自行发现（见第八节），而非预设"某卡组的典型展开路线"。
6. **（P54-ARCH-4修订）上下文感知解析**：一切变量均可从效果文本提取，但元效果/跨卡属性的价值通过D中受影响卡的可解析属性重新计算。此修订保留"机械提取"的核心理念（不依赖主观判断），但承认部分卡的价值无法仅从自身文本评估——如通天塔的价值来自被它升级了spell_speed的那些自奏怪兽的DB增量。单卡的基础价值（base ICP）=仅从自身文本提取；单卡的总价值（final ICP）=基础价值 + D中其他卡赋予的元效果价值 + 赋予D中其他卡的元效果价值。元效果子系统（§2.3.2）提供了这一计算框架。
7. **（P56-ARCH-4新增）数据来源三层透明度标记**：框架中的所有变量按数据来源分为三层，每一层显式标注以确保评分透明度：(a) L0_TEXT_EXTRACTABLE——直接从C的效果文本机械提取（如原子类型、scope条件、cost类型、频率限制等），标记为`TEXT_SOURCE`，置信度最高；(b) L1_D_COMPUTABLE——通过扫描D中卡片属性重新计算（如元效果价值、指名卡密度、字段密度、TI匹配概率、P(linked)等），标记为`DE_COMPUTABLE`，置信度中等（依赖于D的准确性）；(c) L2_ENV_ESTIMATED——基于环境元知识的估算（如对方怪兽期望ATK、对手卡组类型分布、环境泛用卡出场率等），标记为`ENV_ESTIMATED`，置信度最低（需根据当前环境调整）。每个参与ICP/EFF/SYN计算的变量必须显式标注其L层级（如ATK_BECOME作用于对方怪兽时的opponent_atk_estimation_source=ENV_METAKNOWLEDGE标记为L2）。此修订不是削弱设计原则1，而是使其适用范围更精确、更可审计——L2值均提供默认参数和环境调节接口，用户可根据当前环境覆盖默认值。此分层同时澄清了马格努姆分析中"框架可评估给定条件下的价值但无法替代deckbuilding选择"这一根本张力——deckbuilding选择属于L2层（玩家行为估算），框架在L1层输出条件价值曲线供玩家参考，但不做L2层的deckbuilding决策。

---

## 一、总评分公式

```
S = w₁ × D₁ + w₂ × D₂ + w₃ × D₃ + w₄ × D₄ + w₅ × D₅
```

| 维度 | 符号 | 名称 | 权重 w | 说明 |
|------|------|------|--------|------|
| D₁ | ICP | 单卡强度 | 20% | 假设效果必定成功结算时的自身价值 |
| D₂ | ACC | 可出性 | 25% | 该卡在己方卡组中被成功打出/召唤/发动的容易程度 |
| D₃ | SYN | 本家协同 | 30% | 该卡与己方卡组中其他卡的正向与负向相互作用 |
| D₄ | MAT | 对局相性 | 15% | 该卡对已知对手卡组的克制与被克制程度 |
| D₅ | EFF | 性价比 | 10% | 该卡收益与成本的比值，衡量"值不值得带" |

每个 Dᵢ 先单独算出 0~10 的原始分，加权求和后 ×10 映射到 0~100。

若对手卡组未知，则 w₄ = 0，其余权重等比例缩放。

> **📎 补充附录导航**：本文档末尾「补充附录：编码实现细节与系统性修复补丁」提供了25项编码实现所需的完整代码与常量表，含：
> - [补充1](#补充-1cardscdb-数据库-schema-与加载-gap)：cards.cdb 数据库Schema与位掩码解码
> - [补充4](#补充-4跨维度迭代收敛方案-ambig)：跨维度定点迭代收敛方案
> - [补充15](#补充-15完整算法流程修正版含迭代收敛-impl)：完整算法流程（含所有补充项整合）
> - 其他补充分别对应各维度实现细节（见对应§引用）

---


## 补充 4：跨维度迭代收敛方案 (AMBIG)

### 4.1 依赖关系图

```
ICP ← (Card自身，无跨卡依赖)
ACC ← ICP(自身) + D中其他卡的ISD/TI/TO路径
SYN ← D中所有卡的ICP + TI/TO匹配
MAT ← 对手卡组O + C的VUL + C的DB
EFF ← ICP + cost复用效率
```

实际依赖链：
1. **ICP** 无跨卡依赖 → 始终可先算
2. **ACC** 依赖D中卡的存在性（ISD中的替代出场路径、SEARCH_ACC中谁会检索C）
3. **SYN** 依赖D中所有其他卡的ICP值 + ACC值
4. **MAT** 独立（仅依赖对手卡组O）
5. **EFF** 依赖ICP_raw

循环依赖：SYN计算C的TI时，需要X.ICP（X是触发C效果的卡），而X.ICP的计算又可能依赖SYN。这是一个需要迭代求解的问题。
> **【2026-08-02 真留白标注】**此处声明的 ICP↔SYN **双向迭代从未实现**：§4.2 伪代码与代码 `aggregator/iterative.py` 均只在第 0 轮计算一次 icp_scores，迭代循环只重算 syn_scores（ICP 冻结）。当前实现为**单向 SYN 迭代**，双向迭代是设计意向。ICP 存在跨卡依赖（`icp/_core.py` _use_restriction_penalty/_meta_effect_grant_bonus 等）但未参与迭代。

### 4.2 定点迭代方案

> **【2026-10-02 删除标注】**`aggregator/iterative.py`（`score_all_cards_iteratively`）
> 全仓库无调用者（main.py 与 GA 均走单遍 `score_deck`），已删除。本节伪代码保留为
> 设计存档；`score_card` 的 docstring 已同步改为"SYN单遍计算"。若未来重启迭代方案，
> 以 git 历史中的 iterative.py 为起点。

```python
def score_all_cards_iteratively(
    deck_D: list[Card], 
    opponent_deck_O: list[Card] | None = None,
    card_db: CardDatabase | None = None,
    max_iterations: int = 5,
    convergence_threshold: float = 0.01
) -> dict[str, dict]:
    """
    使用定点迭代求解所有卡的总评分。
    第1轮：所有卡ICP独立计算，SYN用ICP(0)=中性值初始化
    第2轮：用第1轮的ICP更新SYN
    ...
    直到收敛或max_iterations。
    """
    # 第0轮：计算所有卡的ICP（独立）
    icp_scores = {}
    acc_scores = {}
    for C in deck_D:
        icp_scores[C.name] = calculate_icp(C)
        acc_scores[C.name] = calculate_acc(C, deck_D, icp_scores)
    
    # 初始化syn为中性值
    syn_scores = {C.name: 5.0 for C in deck_D}
    
    for iteration in range(max_iterations):
        max_change = 0.0
        new_syn_scores = {}
        
        for C in deck_D:
            # 用当前已知的所有卡的ICP和SYN计算C的TI/TO
            # 关键：C的TI依赖X.ICP（X触发C），C的TO依赖Y.ICP（C触发Y）
            new_syn = calculate_syn(C, deck_D, icp_scores, syn_scores)
            new_syn_scores[C.name] = new_syn
            
            change = abs(new_syn - syn_scores[C.name])
            max_change = max(max_change, change)
        
        syn_scores = new_syn_scores
        
        if max_change < convergence_threshold:
            break  # 收敛
    
    # 最终聚合
    final_scores = {}
    for C in deck_D:
        icp = icp_scores[C.name]
        acc = acc_scores[C.name]
        syn = syn_scores[C.name]
        mat = calculate_mat(C, opponent_deck_O) if opponent_deck_O else 5.0
        eff = calculate_efficiency(C, icp_raw(C))
        
        if opponent_deck_O:
            weights = [0.20, 0.25, 0.30, 0.15, 0.10]
        else:
            weights = [0.235, 0.294, 0.353, 0, 0.118]
        
        total = sum(w * v for w, v in zip(weights, [icp, acc, syn, mat, eff])) * 10
        
        final_scores[C.name] = {
            "total": round(total, 1),
            "D1_ICP": round(icp, 1),
            "D2_ACC": round(acc, 1),
            "D3_SYN": round(syn, 1),
            "D4_MAT": round(mat, 1),
            "D5_EFF": round(eff, 1),
        }
    
    return final_scores
```

---

