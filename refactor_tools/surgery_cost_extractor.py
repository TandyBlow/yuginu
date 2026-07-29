"""surgery_cost_extractor.py — cost_extractor.py 函数手术(阶段1)。

extract_costs 单函数 345 行超 200, 抽 3 个独立内聚块为顶层私有函数:
  _extract_threshold_costs(text)  ← 阈值解放块(原行258-327)
  _extract_material_costs(text)   ← 素材消耗块(原行329-417)
  _postprocess_costs(costs, text) ← 后处理块(原行419-435)
三块均不依赖 extract_costs 局部 has_* flags、不设外层读的变量 → 纯函数, 无 flags 传递。
块内代码原样复用(基础4空格缩进 = 新函数体4空格), 仅加 def 头 + costs=[]/return。
extract_costs 内原块替换为 costs.extend(...) / 直接调用。
倒序替换(行号大的先)避免 slice 索引偏移。等价性由 refactor_equiv.py check 兜底。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'cost_extractor.py')

# 块边界(1-indexed, inclusive) — 来自拆分前 cost_extractor.py Read
THRESH_START, THRESH_END = 258, 327   # 阈值解放块
MAT_START, MAT_END = 329, 417          # 素材消耗块
POST_START, POST_END = 419, 435        # 后处理块(scope/recompute/layers/ti_events)

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()  # lines[i] = 行(i+1)


def block(s, e):
    return ''.join(lines[s-1:e])


thresh_body = block(THRESH_START, THRESH_END)
mat_body = block(MAT_START, MAT_END)
post_body = block(POST_START, POST_END)

# 构造3个新顶层函数(块代码原样作为函数体, 4空格基础缩进不变)
new_thresh = ("def _extract_threshold_costs(text):\n"
              "    costs = []\n"
              + thresh_body
              + "\n    return costs\n\n\n")
new_mat = ("def _extract_material_costs(text):\n"
           "    costs = []\n"
           + mat_body
           + "\n    return costs\n\n\n")
new_post = ("def _postprocess_costs(costs, text):\n"
            + post_body)

# 倒序替换 extract_costs 内的3块为单行调用(slice 赋值; 倒序避免索引偏移)
lines[POST_START-1:POST_END] = ['    _postprocess_costs(costs, text)\n']
lines[MAT_START-1:MAT_END] = ['    costs.extend(_extract_material_costs(text))\n']
lines[THRESH_START-1:THRESH_END] = ['    costs.extend(_extract_threshold_costs(text))\n']

# 文件末尾追加3新函数
new_text = ''.join(lines).rstrip() + '\n\n\n' + new_thresh + new_mat + new_post

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

print(f"surgery done: {SRC}")
print(f"  new total lines: {new_text.count(chr(10))}")
print(f"  extract_costs now calls: _extract_threshold_costs / _extract_material_costs / _postprocess_costs")
