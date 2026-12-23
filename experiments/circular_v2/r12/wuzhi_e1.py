"""Index-level E1 enumeration: every effect whose provision emits target events."""
import json
import sqlite3
from collections import defaultdict

from . import common


def event_names_from_analysis(target_events):
    out = set()
    for te in target_events:
        g = te.get("goal") or {}
        if g.get("kind") == "event" and g.get("event"):
            out.add(g["event"])
        elif g.get("kind") == "event_any":
            out.update(e for e in g.get("events") or () if isinstance(e, str))
    return sorted(out)


def full_index_e1(event_names):
    con = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    rows = con.execute(
        "select card_id,effect_id,name,json from provision "
        "where kind='event'").fetchall()
    con.close()
    want = set(event_names)
    grouped = defaultdict(lambda: {"events": set(), "actors": set(),
                                   "spans": []})
    for cid, eid, name, blob in rows:
        if name not in want:
            continue
        try:
            atom = json.loads(blob)
        except Exception:
            continue
        if atom.get("event") != name:
            continue
        rec = grouped[(int(cid), eid)]
        rec["events"].add(name)
        rec["actors"].add(atom.get("actor"))
        if atom.get("span") is not None and len(rec["spans"]) < 6:
            rec["spans"].append(atom.get("span"))
    items = []
    for (cid, eid), rec in sorted(grouped.items()):
        items.append({
            "card_id": cid, "card_name": common.card_name(cid),
            "effect_id": eid, "events": sorted(rec["events"]),
            "actors": sorted(x for x in rec["actors"] if x),
            "spans": rec["spans"]})
    return {
        "target_event_names": event_names,
        "distinct_cards": len({x["card_id"] for x in items}),
        "distinct_effects": len(items),
        "items": items,
    }
