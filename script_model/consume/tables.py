"""可确定的 Lua 表与 ipairs 适配；保留 nil 的多值长度。"""
from .values import Value


class TableValue(Value):
    KIND = "table_lit"

    def __init__(self, array, hash_):
        self.array, self.hash_ = array, hash_

    def get(self, key):
        if type(key) is int and 1 <= key <= len(self.array):
            return self.array[key - 1]
        return self.hash_.get(key)

    def set(self, key, value):
        if type(key) is int and 1 <= key <= len(self.array):
            if value is None and key == len(self.array):
                self.array.pop()  # 末位赋 nil 截短序列（Lua 语义）
            else:
                self.array[key - 1] = value
        elif (type(key) is int and key == len(self.array) + 1
                and value is not None):
            self.hash_.pop(key, None)  # 稀疏期遗留的同位键以序列部为准
            self.array.append(value)  # 逐位追加扩展序列，进 array 部
        else:
            self.hash_[key] = value


class ArrayIterator(Value):
    KIND = "ipairs"

    def __init__(self, table):
        self.table = table

    def rows(self):
        i = 1
        while self.table.get(i) is not None:
            yield [i, self.table.get(i)]
            i += 1
