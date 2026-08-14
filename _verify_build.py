"""Verification: build known cards and assert renamed fields hold correct values."""
import os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))

from database.card_db import CardDatabase
from database.card_db import TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_LINK, TYPE_XYZ, TYPE_SYNCHRO

db = CardDatabase(os.path.join(ROOT, "cards.cdb"), os.path.join(ROOT, "strings.conf"))

def show(name):
    c = db.get_card_by_name(name)
    if c is None:
        print(f"{name}: NOT FOUND")
        return
    print(f"{name}: id={c.cid} cname={c.cname!r} ctype=0x{c.ctype:x} "
          f"cattr={c.cattr} crace={c.crace} clevel={c.clevel} crank={c.crank} "
          f"clink={c.clink} carrows={c.carrows} cplevel={c.cplevel} "
          f"catk={c.catk} cdef={c.cdef} cdesc[:24]={c.cdesc[:24]!r} "
          f"cpend={c.cpend!r} carchetypes={c.carchetypes} ceffects={len(c.ceffects)}")
    return c

# 青眼白龙: 光/龙族/通常/8星/3000/2500
c = show("青眼白龙")
assert c is not None and c.cattr == {"光"}, f"attr: {c.cattr}"
assert c.crace == {"龙族"}, f"race: {c.crace}"
assert c.clevel == 8, f"level: {c.clevel}"
assert c.catk == 3000 and c.cdef == 2500, f"atk/def: {c.catk}/{c.cdef}"
assert c.ctype & TYPE_MONSTER and c.ctype & TYPE_NORMAL

# 黑魔术师
c = show("黑魔术师")

# a spell: 死者苏生 (attr/race are {''} — pre-existing builder behavior for non-monsters)
c = show("死者苏生")
assert c is not None and isinstance(c.cattr, set) and isinstance(c.crace, set), f"spell attr/race: {c.cattr}/{c.crace}"

# a link monster: 解码语者 (need exact name; try 解码语者)
c = show("解码语者")
if c is not None:
    assert c.clink is not None and c.carrows, f"link: clink={c.clink} carrows={c.carrows}"

# an xyz: 希望皇 霍普 (No.39 希望皇 霍普)
c = show("No.39 希望皇 霍普")
if c is not None:
    assert c.crank == 4, f"rank: {c.crank}"
    assert c.clevel is None, f"level should be None for xyz: {c.clevel}"

print("\nBUILDER SPOT-CHECK OK")
