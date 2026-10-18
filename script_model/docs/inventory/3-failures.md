# ①-3 解析失败与依赖未确认清单

> 生成命令：`python -m script_model.cli report --zip <zip> --db /home/student/t330034047/semcov/script_model/_out/inventory.sqlite3`

## 语法解析失败：0 件

- （无）

## 解码失败：0 件

- （无）

## aux 依赖未解析

- 全池 aux 调用 18596 / 引用 3838 / 已覆盖 22417
- **未解析 17 条**（口径：调用要求可调用定义；引用要求有声明；=nil 不算函数定义；跨脚本定义静态不可知加载顺序）

- `script/c12381100.lua`：call `aux.FCheckAdditional` → lib_nil_field
- `script/c12381100.lua`：call `aux.FGoalCheckAdditional` → lib_nil_field
- `script/c22398665.lua`：call `aux.RCheckAdditional` → lib_nil_field
- `script/c22398665.lua`：call `aux.RGCheckAdditional` → lib_nil_field
- `script/c24166324.lua`：call `aux.RCheckAdditional` → lib_nil_field
- `script/c24166324.lua`：call `aux.RGCheckAdditional` → lib_nil_field
- `script/c32467459.lua`：call `aux.FCheckAdditional` → lib_nil_field
- `script/c32467459.lua`：call `aux.FGoalCheckAdditional` → lib_nil_field
- `script/c50907446.lua`：call `aux.FCheckAdditional` → lib_nil_field
- `script/c50907446.lua`：call `aux.FGoalCheckAdditional` → lib_nil_field
- `script/c63972571.lua`：ref `aux.TURE` → no_def
- `script/c93053159.lua`：call `aux.FCheckAdditional` → lib_nil_field
- `script/c93053159.lua`：call `aux.FGoalCheckAdditional` → lib_nil_field
- `script/procedure.lua`：call `aux.FCheckAdditional` → lib_nil_field
- `script/procedure.lua`：call `aux.FGoalCheckAdditional` → lib_nil_field
- `script/procedure.lua`：call `aux.RCheckAdditional` → lib_nil_field
- `script/procedure.lua`：call `aux.RGCheckAdditional` → lib_nil_field
