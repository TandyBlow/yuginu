# -*- coding: utf-8 -*-
"""consume.helpers — 公共库注册表：helper 定义解析、哈希闸门、lib 全局环境。

- 三库（constant/procedure/utility）按 path 载入；sha256 与基线不符即拒绝
  解析（L14），不用旧库顶替；
- HelperEntry 保存定义位置与 supported 标记：找到定义不等于已支持，
  未支持 helper 在调用点显式留待实现诊断（L14），不报告成功；
- lib 全局环境绑定 aux/Auxiliary 别名（本版 utility.lua 的 aux=Auxiliary），
  不执行库初始化语句（engine_env.libs 是出处清单，排序非加载序）。
"""
from .evalexpr import Env
from .values import AuxTable

LIB_PATHS = ("script/constant.lua", "script/procedure.lua",
             "script/utility.lua")
# 装配入口与其传递调用；命名 handler 只保留引用，不提前执行。
SUPPORTED = {
    "AddThisCardInGraveAlreadyCheck", "AddRitualProcEqual2",
    "AddRitualProcGreater2", "AddRitualProcEqualCode",
    "AddRitualProcGreater2Code2", "AddRitualProcEqual",
    "AddRitualProcUltimate", "RitualUltimateTarget", "RitualUltimateOperation",
    "AddUrsarcticSpSummonEffect", "AddDrytronSpSummonEffect",
    "DrytronSpSummonOperation", "EnableNeosReturn",
    "NeosReturnTargetForced", "NeosReturnTargetOptional", "AddLinkProcedure",
    "LinkCondition", "LinkTarget", "LinkOperation", "AddEquipSpellEffect",
    "EquipSpellTarget", "EquipSpellOperation", "BecomeOriginalCode",
    "EnableChangeCode", "FilterBoolFunction", "TargetBoolFunction", "Stringid",
}
# 依赖引擎的副作用作为完整调用留账，不猜 IsStatus 或执行初始化语句；
# live 模式整调用原生执行，返回值回填卡侧绑定（c72705654 收口）。
DEFERRED = {"AddCodeList", "RegisterMergedDelayedEvent_ToSingleCard"}


class HelperEntry:
    """AuxTable 字段读的产物：定义+支持状态；调用点据此分派。"""

    def __init__(self, name, definition, path, key, supported, sha,
                 definition_line=None):
        self.name, self.definition = name, definition
        self.path, self.key, self.supported = path, key, supported
        self.sha, self.definition_line = sha, definition_line


class LibRegistry:
    """按需载入三库；哈希校验失败置 poisoned，此后一切解析拒绝。"""

    def __init__(self, loader, expected_sha=None):
        # loader: path -> script dict 或 None（缺库）
        self._loader, self.expected_sha = loader, expected_sha or {}
        self._cache, self.poisoned = {}, None
        self._lib_globals = None
        self._constants = None

    def script(self, path):
        if self.poisoned:
            raise LibRefused(self.poisoned)
        if path not in self._cache:
            self._cache[path] = self._loader(path)
        d = self._cache[path]
        if d is None:
            raise LibRefused(f"缺少库脚本 {path}")
        got = (d.get("source") or {}).get("sha256", "")
        want = self.expected_sha.get(path)
        if want and got != want:
            self.poisoned = (f"库哈希不符 {path}: 期望 {want[:12]}… 实际 "
                             f"{got[:12]}…（L14 拒绝解析）")
            raise LibRefused(self.poisoned)
        return d

    def entry(self, name):
        """aux.<name> 解析：先 utility 后 procedure；未定位=未支持。"""
        for path in ("script/utility.lua", "script/procedure.lua"):
            d = self._script_opt(path)
            if d is None:
                continue
            for prefix in ("Auxiliary", "aux"):
                key = f"{prefix}.{name}"
                if key in (d.get("functions") or {}):
                    fndef = d["functions"][key]
                    return HelperEntry(
                        name, fndef, path, key, name in SUPPORTED,
                        (d.get("source") or {}).get("sha256", ""),
                        fndef.get("span"))
        return HelperEntry(name, None, None, None, False, None)

    def _script_opt(self, path):
        if self.poisoned:
            raise LibRefused(self.poisoned)
        # 缺库可以未定位；哈希错配必须传播，不能降为 helper_pending。
        if path not in self._cache:
            self._cache[path] = self._loader(path)
        return self.script(path) if self._cache[path] is not None else None

    def constant(self, name):
        from .constants import load_constants
        if self._constants is None:
            d = self._script_opt("script/constant.lua")
            self._constants = load_constants(d) if d else {}
        return self._constants.get(name)

    def aux_table(self):
        return AuxTable(self)

    def lib_globals(self):
        """lib 函数体的定义环境：aux/Auxiliary 同一注册表（别名裁决）。"""
        if self._lib_globals is None:
            g = Env()
            aux = self.aux_table()
            g.declare("aux", aux)
            g.declare("Auxiliary", aux)
            self._lib_globals = g
        return self._lib_globals

    def function_def(self, path, key):
        d = self.script(path)
        return (d.get("functions") or {}).get(key)


class LibRefused(Exception):
    """库哈希不符或缺库：闸门拒绝，消费中止（L14）。"""
