# -*- coding: utf-8 -*-
"""source_cache — 一次提取运行内的源码/定义索引缓存（固定输入快照）。

为什么需要：`helper_returns_effect` 每遇一个辅助构造函数就把当前脚本重新解析一遍，
`slice_factory.resolve` 每查一次就把 utility.lua / procedure.lua 重新解析一遍；全池
量级下是重复工作（实测一次全池枚举 1800 秒超时仍未完成）。

边界（**按下面的字面含义理解，代码不提供超出这些的保证**）：
1. **一次运行 = 一个固定输入快照**：`SourceIndex` 构造后，同一路径的文本只向
   loader 取一次并固定下来；它**不会**察觉 loader 后续返回值的变化。
2. 要在同一进程里换输入，必须新建 `SourceIndex`，或调用 `invalidate(path)` ——
   `invalidate` 会丢掉该路径的缓存文本，下次访问重新向 loader 取，并按新文本的
   sha256 建立新的定义表键；旧键不会被新文本复用。
3. 作用域限于单次运行：模块级没有全局缓存；两个索引对象互不可见。
4. 不改变语义规则：只复用「解析结果」与「定义表」，判定逻辑仍在原处。

本模块只依赖标准库与包内模块，不引用生产代码。
"""
import hashlib

from . import lua_parse_stmt, slice_factory


class SourceIndex:
    """单次运行内的源码文本 + 顶层定义表缓存（固定输入快照）。"""

    def __init__(self, loader):
        self._loader = loader
        self._text = {}
        self._defs = {}
        self.counters = {'text': 0, 'parse': 0, 'hit': 0}
        self.parsed_paths = {}

    def text(self, path):
        """源码文本；同一路径在本索引生命周期内只向 loader 取一次。"""
        if path not in self._text:
            self._text[path] = self._loader(path)
            self.counters['text'] += 1
        return self._text[path]

    def definitions(self, path):
        """该脚本的顶层定义表（function_def/local_function/赋值函数）。"""
        text = self.text(path)
        key = (path, hashlib.sha256(text.encode('utf-8')).hexdigest())
        if key in self._defs:
            self.counters['hit'] += 1
            return self._defs[key]
        body = lua_parse_stmt.parse(text)
        self.counters['parse'] += 1
        self.parsed_paths[path] = self.parsed_paths.get(path, 0) + 1
        self._defs[key] = slice_factory._definitions(body)
        return self._defs[key]

    def resolve(self, path, ref):
        """函数引用 → 定义（同脚本优先，其次公共库）。"""
        return slice_factory.resolve(path, ref, self.text,
                                     self.definitions(path), index=self)

    def invalidate(self, path=None):
        """作废缓存：丢弃该路径的文本与定义表，下次访问重新向 loader 取。"""
        if path is None:
            self._text.clear()
            self._defs.clear()
            return
        self._text.pop(path, None)
        for key in [k for k in self._defs if k[0] == path]:
            del self._defs[key]
