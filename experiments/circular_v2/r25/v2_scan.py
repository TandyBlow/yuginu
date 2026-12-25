"""Full-pool V2/raw-Lua scan and aggregate statistics."""
import time

from . import impedance as IM
from . import model as M
from . import v2_db as DB
from . import v2_extract as EX

_MISSING = object()


class RawStore:
    def __init__(self):
        self.overlay = {}
        if DB.OVERLAY_DIR.exists():
            for p in DB.OVERLAY_DIR.glob("c*.lua"):
                stem = p.stem
                if stem[1:].isdigit():
                    self.overlay[int(stem[1:])] = p.read_text(
                        encoding="utf-8", errors="ignore")
        self.zip = None
        self.names = {}
        if DB.SCRIPT_ZIP.exists():
            import zipfile
            self.zip = zipfile.ZipFile(DB.SCRIPT_ZIP)
            for n in self.zip.namelist():
                base = n.rsplit("/", 1)[-1]
                if base.startswith("c") and base.endswith(".lua") \
                        and base[1:-4].isdigit():
                    self.names[int(base[1:-4])] = n
        self.cache = {}

    def get(self, cid):
        if cid in self.overlay:
            return self.overlay[cid]
        if cid in self.cache:
            return self.cache[cid]
        name = self.names.get(cid)
        text = self.zip.read(name).decode("utf-8", "ignore") if name \
            and self.zip else None
        if text is not None:
            self.cache[cid] = text
        return text

    def close(self):
        if self.zip:
            self.zip.close()


def scan_cards(limit=None):
    meta = DB.load_meta()
    raw = RawStore()
    seen = set()
    cards = []
    t0 = time.perf_counter()
    try:
        for row in DB.iter_v2():
            cid = row["card_id"]
            m = meta.get(cid) or {"id": cid, "name": str(cid)}
            caps = EX.extract_card(cid, row["doc"], m, None, row["status"])
            seen.add(cid)
            cards.append({"card_id": cid, "name": m.get("name", ""),
                          "status": row["status"], "source": "v2",
                          "caps": [c.to_dict() for c in caps]})
        for cid, m in meta.items():
            if cid in seen:
                continue
            lua = raw.get(cid)
            if lua is None:
                continue
            caps = EX.extract_card(cid, None, m, lua, "missing")
            cards.append({"card_id": cid, "name": m.get("name", ""),
                          "status": "raw", "source": "raw",
                          "caps": [c.to_dict() for c in caps]})
    finally:
        raw.close()
    return {"cards": cards, "elapsed_s": round(time.perf_counter() - t0, 3),
            "meta_total": len(meta)}


def summarize(scan):
    cards = scan.get("cards") or []
    totals = {k: 0 for k in (
        "cards_with_caps", "cards_with_impedance", "cards_with_negate",
        "cards_with_removal", "cards_with_erase", "cards_with_grave_banish",
        "cards_with_discard", "cards_with_lock", "cards_with_protection",
        "cards_with_recovery", "cards_with_direct_win", "cards_with_burn")}
    sub = {"removal": {}, "negate_mode": {}, "negate_scope": {},
           "hardness": {}, "lock": {}, "protection": {}, "recovery": {}}
    raw_cards = 0
    raw_caps = 0
    branch_cards = 0
    helper_cards = 0
    unrecognized = 0
    examples = {"impedance": [], "negate": [], "removal": [],
                "erase": [], "discard": [], "direct_win": []}
    for c in cards:
        capdicts = c.get("caps") or []
        caps = [_dict_to_cap(d) for d in capdicts]
        if c.get("source") == "raw":
            raw_cards += 1
            raw_caps += len(caps)
        kinds = {x.kind for x in caps}
        if caps:
            totals["cards_with_caps"] += 1
        else:
            if c.get("status") in ("complete", "partial"):
                unrecognized += 1
        if any(x.kind in ("removal", "grave_banish", "erase", "negate")
               for x in caps):
            totals["cards_with_impedance"] += 1
            _sample(examples["impedance"], c)
        for kind, key in (("negate", "cards_with_negate"),
                          ("removal", "cards_with_removal"),
                          ("erase", "cards_with_erase"),
                          ("grave_banish", "cards_with_grave_banish"),
                          ("discard", "cards_with_discard"),
                          ("lock", "cards_with_lock"),
                          ("protection", "cards_with_protection"),
                          ("recovery", "cards_with_recovery"),
                          ("direct_win", "cards_with_direct_win"),
                          ("burn", "cards_with_burn")):
            if kind in kinds:
                totals[key] += 1
                if kind in examples:
                    _sample(examples[kind], c)
        for x in caps:
            if x.kind == "removal":
                _inc(sub["removal"], x.removal_subtype or "unknown")
            elif x.kind == "negate":
                _inc(sub["negate_mode"], x.negate_mode or "unknown")
                _inc(sub["negate_scope"], x.negate_scope or "unknown")
                _inc(sub["hardness"], x.hardness or "unknown")
            elif x.kind == "lock":
                for s in x.subtypes or ("unknown",):
                    _inc(sub["lock"], s)
            elif x.kind == "protection":
                for s in x.subtypes or ("unknown",):
                    _inc(sub["protection"], s)
            elif x.kind == "recovery":
                for s in x.subtypes or ("unknown",):
                    _inc(sub["recovery"], s)
            if x.branchy:
                branch_cards += 1
                break
        if any(x.helper_traced for x in caps):
            helper_cards += 1
    total_with = totals["cards_with_caps"] or 1
    return {
        "schema": "r25_v2_scan_summary_v1",
        "elapsed_s": scan.get("elapsed_s"),
        "meta_total": scan.get("meta_total"),
        "cards_scanned": len(cards),
        "raw_fallback_cards": raw_cards, "raw_fallback_caps": raw_caps,
        "totals": totals, "subclasses": sub,
        "unrecognized_v2_cards": unrecognized,
        "helper_traced_cards": helper_cards,
        "helper_traced_ratio": round(helper_cards / total_with, 4),
        "branch_ambiguity_cards": branch_cards,
        "branch_ambiguity_ratio": round(branch_cards / total_with, 4),
        "examples": examples,
    }


def _dict_to_cap(d):
    from . import model as M
    fields = {f for f in M.Capability.__dataclass_fields__}
    kw = {k: v for k, v in d.items() if k in fields}
    for k in ("subtypes", "conditions", "response_events", "costs",
              "resolution", "resource_costs", "dependencies", "followups",
              "state_changes", "unmodeled", "attached_processing", "tags"):
        if isinstance(kw.get(k), list):
            kw[k] = tuple(kw[k]) if k in ("subtypes",) else kw[k]
    return M.Capability(**kw)


def _inc(d, k):
    d[k] = d.get(k, 0) + 1


def _sample(lst, c):
    if len(lst) < 40:
        lst.append({"card_id": c["card_id"], "name": c.get("name", "")})
