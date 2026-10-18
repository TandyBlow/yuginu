# ①-1 版本清单

> 生成命令：`python -m script_model.cli manifest --zip D:/software/MDPro3/Data/script.zip --cdb D:\others\yuginu\cards.cdb --strings D:\others\yuginu\strings.conf`

> 规则：依赖版本来源确认后使用，记录出处与文件哈希；函数签名核对仅作辅助。

## 脚本包
- 路径：D:/software/MDPro3/Data/script.zip
- SHA-256：daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef
- 条目数：13226
- lua数（含公共库2件）：13224
- 卡片脚本数（c*.lua，清点对象）：13222
- 内容日期范围：(2025, 1, 13, 12, 11, 34) ~ (2026, 2, 12, 11, 54, 14)

## 公共库
- 来源确认：zip 同包随附（script/utility.lua + script/procedure.lua）
- utility.lua SHA-256：923b4aab1add3b310bf680481026f9e04cc8ac68e35f4dc859b3971ca4e193c6
- procedure.lua SHA-256：099862c70884af9e913ab2cee25a518c4a612b1d45ec47f8a2bc0ca2e0c23314
- 辅助签名核对：库函数 359 + 库字段 16 + 脚本内 aux 扩展 13 覆盖全池引用 209 个；库外引用 1 个 ['TURE']
- 库外引用涉及脚本数：1（详见①-3）

- **常量表**：zip 内无 constant.lua；常量由引擎注入（YGOSharp 核心），⑤引擎对照核实

## 卡片数据库
- 路径：D:\others\yuginu\cards.cdb
- SHA-256：38084ff65a34891bd7f791c3b2ca9edc8f406d68b036bbb7f4ecf8a4af6364a3
- datas 行数：14810

## 卡名字符串
- 路径：D:\others\yuginu\strings.conf
- SHA-256：e04547dcf27d61a2c768c6bce68a83d1096ce5dc0e43ec453b6645a7be364a94
- !setname 行数：579

## 引擎
- MDPro3.exe ProductVersion：6000.0.24f1 (11fa355cd605)
- ocgcore.dll：存在；无版本资源（ProductName 均空）
- 参考源码仓库：github.com/SethPDA/MDPro3（仅对照用）

## 解析器
- luaparser：4.2.0
- Python：3.11.15
- 维护者声明：解析成功不等价同版 luac 校验（记录在案）

- **转换规则**：尚未建立（③阶段生成，届时带版本号）

- **辅助核对耗时秒**：0.68

## 库外 aux 引用（辅助核对差集，进①-3）

- `script/c63972571.lua`：TURE
