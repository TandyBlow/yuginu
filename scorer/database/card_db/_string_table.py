"""_string_table — 由 card_db.py 拆出"""


import re

class StringTable:
    """解析 strings.conf"""
    
    def __init__(self, path: str):
        self.setnames: dict[int, str] = {}
        self._parse(path)
    
    def _parse(self, path: str):
        """解析 !setname 行"""
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("!setname"):
                    # 格式: !setname 0xXXX 字段名
                    m = re.match(r'!setname\s+(0x[0-9a-fA-F]+)\s+(.+)', line)
                    if m:
                        code = int(m.group(1), 16)
                        name_part = m.group(2)
                        # 取第一个名字（|分隔多个）
                        name = name_part.split("|")[0].split("\t")[0].strip()
                        self.setnames[code] = name
    
    def get_setname(self, setcode: int) -> str:
        return self.setnames.get(setcode, "")
    
    def get_setnames(self) -> dict[int, str]:
        return self.setnames.copy()
