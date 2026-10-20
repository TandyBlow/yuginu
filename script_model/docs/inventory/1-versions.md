# ①-1 版本清单

> 生成命令：`python -m script_model.cli manifest --zip D:/software/MDPro3/Data/script.zip --cdb D:\others\yuginu\cards.cdb --strings D:\others\yuginu\strings.conf`

> 规则：依赖版本来源确认后使用，记录出处与文件哈希；签名核对仅作辅助。

## 构建一致性
- 数据库 build_zip_hash：daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef
- 核对结果：一致（manifest/report 前强制核对）

## 脚本包
- 路径：D:/software/MDPro3/Data/script.zip
- SHA-256：daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef
- 条目数：13226
- lua数（含公共库3件）：13224
- 卡片脚本数（c<数字>.lua）：13221
- 内容日期范围：(2025, 1, 13, 12, 11, 34) ~ (2026, 2, 12, 11, 54, 14)

## 公共库
- 来源确认：zip 同包随附（script/constant.lua + script/utility.lua + script/procedure.lua）
- constant.lua SHA-256：3e6f6c90ccfe40b2d1033aa17ad52a247f92c45e6eea7b926601639ead95a6cf
- utility.lua SHA-256：923b4aab1add3b310bf680481026f9e04cc8ac68e35f4dc859b3971ca4e193c6
- procedure.lua SHA-256：099862c70884af9e913ab2cee25a518c4a612b1d45ec47f8a2bc0ca2e0c23314
- AST 清点：三件均入池（kind=lib），控制流/函数/依赖进结构统计

## aux 依赖判定
- 库可调用名：360
- 库字段名：375
- 卡片脚本内自定义 aux 的文件数：143
- 全池调用：18596
- 全池引用：3838
- 已覆盖：22417
- 未解析：17
- 口径：调用要求可调用定义；引用要求有声明；=nil 不算函数定义；跨脚本定义记未解析（加载顺序静态不可知）

- **常量表**：script/constant.lua 定义常量（SHA 见公共库）；引擎注入值待⑤对照

## 卡片数据库
- 路径：D:\others\yuginu\cards.cdb
- SHA-256：38084ff65a34891bd7f791c3b2ca9edc8f406d68b036bbb7f4ecf8a4af6364a3
- datas 行数：14810

## 卡名字符串
- 路径：D:\others\yuginu\strings.conf
- SHA-256：e04547dcf27d61a2c768c6bce68a83d1096ce5dc0e43ec453b6645a7be364a94
- !setname 行数：579

## 引擎
- MDPro3.exe SHA-256：73f8a589192da5833a637f87da1fde95b63591e0e3109c482f1be9df84a3001a
- MDPro3.exe 大小：672256
- MDPro3.exe ProductVersion：6000.0.24f1 (11fa355cd605)
- ocgcore.dll SHA-256：8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29
- ocgcore.dll 大小：2448384
- ocgcore.dll ProductVersion：无版本资源
- 参考源码仓库：github.com/SethPDA/MDPro3（仅对照用）

## 解析器
- luaparser：4.2.0
- 维护者声明：解析成功不等价同版 luac 校验（记录在案）

- **转换规则**：尚未建立（③阶段生成，届时带版本号）

## aux 未解析明细（17 条，进①-3）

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
