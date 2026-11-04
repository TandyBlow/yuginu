# -*- coding: utf-8 -*-
"""script_model — MDPro3 Lua 脚本 → AtomEffect V2 语义模型管线（离线阶段）。

阶段①（本包当前交付）：全量结构清点，验收固定四项：
  1. 版本清单（脚本包/公共库/常量/卡DB/引擎/解析器/转换规则，出处+文件哈希）
  2. 结构统计（命名空间调用面、Set* 三类、槽位、chk 分支、控制流形态、SetOperationInfo）
  3. 解析失败与依赖未确认清单（不静默）
  4. V2 表达缺口表（清点出现而草案无对应表达的写法）
产物在 docs/inventory/ 下，每份头部附生成命令与统计口径。

子包：lua/（解析器包装）、inventory/（清点与产物）、store.py（SQLite 缓存）。
用法：python -m script_model.cli --help（需 .venv-scriptmodel 环境，luaparser==4.2.0）。
"""
