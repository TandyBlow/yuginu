"""Build normalized R23 effect specs from R12 index + raw V2 metadata."""
import json
import re
import sqlite3
import threading
from functools import lru_cache

from . import paths, identity as ID, materials as MAT
from . import effect_util as U, effect_req as REQ, effect_supply as SUP
from . import v2_extra as V2X

_LOCK = threading.Lock()
_CONN = {}
_MEM = {}

TRIGGER_KINDS = {"trigger_optional", "trigger_forced", "trigger"}
ACTIVE_KINDS = {"activate", "ignition", "quick"}
PASSIVE_KINDS = {"field", "continuous", "single"}
_EVENT_CHAIN = {"CHAINING", "CHAIN_SOLVING", "CHAIN_SOLVED",
                "CHAIN_NEGATED", "CHAIN_DISABLED", "CHAIN_UNCHAINED"}
_RXN_WORDS = ("对方把", "对方的", "对方发动", "对方怪兽", "受到攻击",
              "被战斗", "战斗破坏", "伤害计算", "连锁")


def _idx_conn():
    if "idx" not in _CONN:
        _CONN["idx"] = sqlite3.connect(
            f"file:{paths.V2_INDEX_DB}?mode=ro", uri=True)
    return _CONN["idx"]


def _index_card(cid):
    row = _idx_conn().execute(
        "select json from card where card_id=?", (int(cid),)).fetchone()
    return json.loads(row[0]) if row else None


def _clean_events(vals):
    out = []
    for x in vals or ():
        if not isinstance(x, str):
            continue
        nm = x.replace("EVENT_", "")
        if nm and nm not in out:
            out.append(nm)
    return out


def _subject_self(desc, events):
    d = desc or ""
    if re.search(r"(这张卡|此卡)\s*(?:召唤[·、/]?特殊召唤|召唤|特殊召唤|"
                 r"反转召唤)\s*(?:成功|的场合|时)", d):
        return True
    if re.search(r"(这张卡|此卡)(?:被)?(?:送去墓地|被破坏|离开|除外|回到|"
                 r"加入手卡|作为|成为)", d):
        return True
    if re.search(r"(这张卡|此卡)(?:召唤|特殊召唤)[^。，,]{0,6}时", d):
        return True
    if any(e in ("TO_GRAVE", "DESTROYED", "LEAVE_FIELD", "REMOVE",
                 "TO_HAND") for e in events) and \
            re.search(r"(这张卡|此卡)[^。]{0,16}(送去墓地|被破坏|离开|除外|"
                      r"回到|加入)", d):
        return True
    return False


def _mentions_other(desc):
    d = desc or ""
    return bool(re.search(r"对方(把|发动|怪兽|的|场上|墓地|效果)", d) or
                "对方回合" in d or "连锁" in d)


def _text_trigger_filter(desc, ident):
    """Fallback trigger filter when V2 has no condition fn."""
    d = desc or ""
    m = re.search(r"自己场上有([^，。]{1,30}?)怪兽(?:召唤|特殊召唤)", d)
    if not m:
        return None
    seg = m.group(1)
    f = {"type_groups": [{"mask": ID.TYPE_MONSTER,
                          "names": ["TYPE_MONSTER"], "all": False}],
         "race_groups": [], "attr_groups": [], "setcards": [], "codes": [],
         "not_codes": [], "negated": []}
    for q in re.findall(r"「([^」]+)」", seg):
        sc = MAT._arch_to_sc(q)
        if sc is not None:
            f["setcards"].append(sc)
    for k, en in MAT._ATTR_WORDS.items():
        if k + "属性" in seg:
            f["attr_groups"].append({"names": ["ATTRIBUTE_" + en],
                                     "bits": MAT._ATTR_NAME_TO_ID[en]})
    for k, en in MAT._RACE_WORDS.items():
        if k + "族" in seg:
            f["race_groups"].append({"names": ["RACE_" + en],
                                     "bits": MAT._RACE_NAME_TO_ID[en]})
    if not (f["setcards"] or f["attr_groups"] or f["race_groups"]):
        if "怪兽" in seg:
            return {"filter": f, "exclude_self": True}
        return None
    return {"filter": f, "exclude_self": True}


def _hopt(eff, ident):
    lim = eff.get("count_limit")
    if lim is None:
        return None, None
    grp = eff.get("count_limit_group")
    if grp is not None:
        return int(lim), "g:%s" % grp
    desc = ident.get("desc") or ""
    flags = ident.get("flags") or {}
    if "这个卡名的卡" in desc or flags.get("spell") or flags.get("trap"):
        return int(lim), "g:%s" % ident["code"]
    return int(lim), "c:%s:%s" % (ident["code"], eff.get("effect_id"))


def _lock_parent(cid, le, all_effects):
    if "@" not in le and "#" not in le:
        return le
    suffix = le.split("@")[-1] if "@" in le else le.split("#")[-1]
    for eff in all_effects:
        for h in (eff.get("handlers") or {}).values():
            if isinstance(h, str) and h.split(".")[-1] == suffix:
                return eff.get("effect_id")
    base = le.split("@")[0].split("#")[0]
    return base


def _attached_locks(cid, eff, ident, all_effects):
    out = []
    eid = eff.get("effect_id") or ""
    for lk in V2X.locks(cid):
        le = lk.get("effect") or ""
        parent = _lock_parent(cid, le, all_effects)
        is_child = "@" in le or "#" in le
        static = (not is_child) and not lk.get("turn")
        if static:
            if le != eid:
                continue
            resolved = False
        else:
            if parent != eid:
                continue
            resolved = True
        out.append({
            "card": int(cid), "effect": le, "kind": lk.get("kind"),
            "code": lk.get("code"), "fn_name": lk.get("fn_name"),
            "fn": lk.get("fn"),
            "turn": bool(lk.get("turn")), "serial": bool(lk.get("serial")),
            "span": lk.get("span"), "owner_effect": eid,
            "resolved_on_action": resolved,
        })
    return out


def _static_condition_demands(eff, meta, demands):
    # static field effects may require e.g. another archetype monster on field
    if eff.get("kind") not in PASSIVE_KINDS:
        return
    return
