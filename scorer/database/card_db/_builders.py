from model.card import Card
from ._constants import ATTRIBUTE_MAP, LINK_ARROW_MAP, RACE_MAP, TYPE_LINK, TYPE_PENDULUM, TYPE_XYZ

def _impl__build_card(self, cid: int, cname: str, ctype: int,
                    catk: int, cdef: int, clevel: int,
                    crace: int, cattr: int,
                    cdesc: str, cpend: str, csetcode: int):
    """从原始数据构建Card对象"""

    # 等级/阶级/灵摆刻度/LINK
    crank = None
    clink = None
    cplevel = None

    if ctype & TYPE_PENDULUM:
        cplevel = (clevel >> 24) & 0xFF

    temp = clevel & 0xFF
    if ctype & TYPE_LINK:
        clink = temp
        clevel = None
    elif ctype & TYPE_XYZ:
        crank = temp
        clevel = None
    else:
        clevel = temp if temp > 0 else None

    # 链接箭头
    carrows = set()
    if ctype & TYPE_LINK:
        for mask, arrow in LINK_ARROW_MAP.items():
            if cdef & mask:
                carrows.add(arrow)

    # 属性
    temp = ATTRIBUTE_MAP.get(cattr, "")
    cattr = {temp}

    # 种族
    temp = RACE_MAP.get(crace, "")
    crace = {temp}

    # 字段（setcode是64位整数，每16位一组，最多4个字段）
    carchetypes = set()
    for i in range(4):
        sc = (csetcode >> (16 * i)) & 0xFFFF
        if sc == 0:
            continue
        name = self.string_table.setnames.get(sc, "")
        if name:
            carchetypes.add(name)

 
    ceffects = [[], [], []] # 原子效果（二维：行0声明/行1主要/行2灵摆）

    card = Card(
        cid=cid,
        cname=cname,
        ctype=ctype,
        cattr=cattr,
        crace=crace,
        clevel=clevel,
        crank=crank,
        clink=clink,
        carrows=carrows,
        cplevel=cplevel,
        catk=catk,
        cdef=cdef,
        cdesc=cdesc,
        cpend=cpend,
        carchetypes=carchetypes,
        ceffects=ceffects,
    )
    return card
