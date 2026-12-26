"""Cards restricted to one Special Summon per turn (SetSPSummonOnce)."""
import re
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C

_PAT = re.compile(r"1回合只能有1次特殊召唤|1回合只能特殊召唤1次|"
                  r"一回合只能有1次特殊召唤|只能有1次特殊召唤")


@lru_cache(maxsize=20000)
def is_sp_once(cid):
    desc = C.meta(int(cid)).get("desc") or ""
    return bool(_PAT.search(desc))


def blocked(st, cid):
    return bool(is_sp_once(cid)) and int(st.get("sp_used", {}).get(int(cid), 0)) > 0


def mark(ns, cid):
    if is_sp_once(cid):
        ns.setdefault("sp_used", {})
        ns["sp_used"][int(cid)] = int(ns["sp_used"].get(int(cid), 0)) + 1
