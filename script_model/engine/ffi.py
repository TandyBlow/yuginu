"""MDPro3 同包 ocgcore.dll C ABI；原型出处见 engine-acceptance.md。

回调、脚本缓冲与 duel 均由实例持有；一次进程只使用一个实例（core 全局回调）。
"""
import ctypes as C
import sqlite3


U32, I32, U8, PTR = C.c_uint32, C.c_int32, C.c_uint8, C.c_void_p
_CARD_CACHE = {}


class CardData(C.Structure):
    _fields_ = [("code", U32), ("alias", U32), ("setcode", C.c_uint16 * 16),
                ("type", U32), ("level", U32), ("attribute", U32), ("race", U32),
                ("attack", I32), ("defense", I32), ("lscale", U32),
                ("rscale", U32), ("link_marker", U32)]


SCRIPT = C.CFUNCTYPE(PTR, C.c_char_p, C.POINTER(I32))
CARD = C.CFUNCTYPE(U32, U32, C.POINTER(CardData))
MESSAGE = C.CFUNCTYPE(U32, PTR, U32)


class Core:
    def __init__(self, dll, cdb, loader):
        self.dll = C.CDLL(str(dll))
        self.loader, self.buffers, self.logs, self.errors = loader, [], [], []
        self.cdb = str(cdb)
        self.cards = sqlite3.connect(f"file:{cdb}?mode=ro", uri=True)
        self.duel = None
        self._logbuf = C.create_string_buffer(65536)
        self._bind()
        self.callbacks = (SCRIPT(self._script), CARD(self._card), MESSAGE(self._message))
        for name, cb in zip(("set_script_reader", "set_card_reader", "set_message_handler"), self.callbacks):
            getattr(self.dll, name)(cb)

    def _bind(self):
        signatures = {
            "set_script_reader": (None, [SCRIPT]), "set_card_reader": (None, [CARD]),
            "set_message_handler": (None, [MESSAGE]), "create_duel": (PTR, [U32]),
            "end_duel": (None, [PTR]), "preload_script": (I32, [PTR, C.c_char_p, I32]),
            "start_duel": (None, [PTR, I32]), "process": (U32, [PTR]),
            "get_log_message": (None, [PTR, PTR]), "get_message": (I32, [PTR, PTR]),
            "set_responsei": (None, [PTR, I32]), "set_responseb": (None, [PTR, PTR]),
            "set_player_info": (None, [PTR, I32, I32, I32, I32]),
        }
        for name, (ret, args) in signatures.items():
            fn = getattr(self.dll, name)
            fn.restype, fn.argtypes = ret, args

    def _script(self, name, length):
        try:
            data = self.loader(name.decode("utf-8"))
            if data is None:
                raise FileNotFoundError(name.decode("utf-8"))
            buf = C.create_string_buffer(data)
            self.buffers.append(buf)
            length[0] = len(data)
            return C.addressof(buf)
        except Exception as exc:
            self.errors.append(f"script: {exc}")
            length[0] = 0
            return None

    def _card(self, code, pointer):
        try:
            key = (str(self.cdb), code)
            row = _CARD_CACHE.get(key, False)
            if row is False:
                row = self.cards.execute(
                    "select alias,setcode,type,atk,def,level,race,attribute from datas where id=?",
                    (code,)).fetchone()
                _CARD_CACHE[key] = row
            if row is None:
                raise ValueError(f"missing card {code}")
            alias, setcode, typ, atk, defense, level, race, attribute = row
            data = pointer.contents
            C.memset(pointer, 0, C.sizeof(CardData))
            data.code, data.alias, data.type = code, alias, typ
            data.attack, data.defense = atk, 0 if typ & 0x4000000 else defense
            data.level, data.race, data.attribute = level & 255, race, attribute
            data.lscale, data.rscale = (level >> 24) & 255, (level >> 16) & 255
            data.link_marker = defense if typ & 0x4000000 else 0
            for i in range(4):
                data.setcode[i] = (setcode >> (16 * i)) & 65535
            return 0
        except Exception as exc:
            self.errors.append(f"card: {exc}")
            return 0

    def _message(self, duel, kind):
        buf = self._logbuf
        self.dll.get_log_message(duel, buf)
        self.logs.append({"type": kind, "message": buf.value.decode("utf-8", "replace")})
        return 0

    def create(self, seed=7):
        self.duel = self.dll.create_duel(seed)
        if not self.duel:
            raise RuntimeError("create_duel returned null")
        for player in (0, 1):
            self.dll.set_player_info(self.duel, player, 8000, 0, 0)
        return self

    def load(self, path):
        result = self.dll.preload_script(self.duel, path.encode(), 0)
        if result != 1 or self.errors:
            raise RuntimeError(f"preload {path}: {result}, {self.errors}, {self.logs[-3:]}")

    def close(self):
        if self.duel:
            self.dll.end_duel(self.duel)
            self.duel = None
        self.cards.close()
