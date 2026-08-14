#!/usr/bin/env python3
"""
enrich_packs.py - Enrich pack data for MD cards with explicit releases.
Runs fast batch wikitext queries, stores incrementally, skips done cards.
Can be interrupted/resumed safely.
"""

import json, re, sqlite3, time, urllib.request, urllib.parse
from pathlib import Path

YUGIPEDIA_API = "https://yugipedia.com/api.php"
CDB_PATH = Path(__file__).parent / "cards.cdb"
BATCH = 50
SAVE_EVERY = 5  # Commit every N batches

STRUCTURE_DECKS = {
    "Power of the Dragon", "Magician of Pendulum", "Synchro of Unity",
    "Link Generation", "Immortal Glory", "Re-Contract Universe",
    "Rage of Cipher", "Vortex of Magic", "Spellbook of Knowledge",
    "Burning Spirits", "Dragonmaid-to-Order", "Cyberdark's Ascension",
    "Zombie Survival", "Salamangreat's Blazing Ring", "Spiral Soul",
    "The Cynet Workout", "The Way of Sky Strikers", "Born from the Earth",
    "Blue-Eyes Max", "Ninjutsu Secrets", "Gladiator's Ascension",
    "Mysteries of the Ice Barrier", "Crimson King's Wrath",
    "Spright's Genesis", "The Synchro Gala", "Galaxy-Eyes Photon Deck",
}

def classify(name):
    if name == "Master Pack": return "master"
    if name == "Legacy Pack": return "legacy"
    if name in STRUCTURE_DECKS: return "structure"
    if "Solo Mode" in name: return "solo"
    if "Bundle" in name: return "bundle"
    if "Rewards" in name or "Duelist Cup" in name: return "event"
    if "Structure Deck" in name: return "structure"
    return "secret"

def api_req(params, timeout=30):
    url = YUGIPEDIA_API + "?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"User-Agent": "YGONeko/1.0"})
    for a in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except:
            if a == 2: raise
            time.sleep(2**a)
    return {}

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

# ── Main ──
log("=" * 50)
log("Pack Data Enricher (resumable)")
log("=" * 50)

# Load name mapping
log("Loading name mapping...")
req = urllib.request.Request("https://db.ygoprodeck.com/api/v7/cardinfo.php",
    headers={"User-Agent": "YGONeko/1.0"})
with urllib.request.urlopen(req, timeout=60) as resp:
    cards_data = json.loads(resp.read().decode("utf-8"))
id_to_en = {c["id"]: c["name"] for c in cards_data["data"] if c.get("id") and c.get("name")}

# Get MD cards that only have Master Pack (need enrichment)
conn = sqlite3.connect(str(CDB_PATH))
candidates = [
    r[0] for r in conn.execute("""
        SELECT card_id FROM md_card_packs
        GROUP BY card_id
        HAVING COUNT(*) = 1 AND MAX(pack_type) = 'master'
        ORDER BY card_id
    """).fetchall()
]
conn.close()
log(f"Candidates for enrichment: {len(candidates)}")
log(f"Batches: {(len(candidates) + BATCH - 1) // BATCH}")
log("Processing... (Ctrl+C to stop anytime - progress is saved)")

total_batches = (len(candidates) + BATCH - 1) // BATCH
enriched = 0
batches_done = 0

conn = sqlite3.connect(str(CDB_PATH))

try:
    for i in range(0, len(candidates), BATCH):
        batch_ids = candidates[i:i + BATCH]
        batches_done += 1

        titles = []
        for cid in batch_ids:
            en = id_to_en.get(cid)
            if en:
                titles.append(f"{en} (Master Duel)")

        if not titles:
            continue

        params = {
            "action": "query", "format": "json",
            "prop": "revisions", "rvprop": "content",
            "titles": "|".join(titles),
        }
        try:
            data = api_req(params, timeout=30)
        except Exception as e:
            log(f"  Batch {batches_done}: ERROR {e}")
            time.sleep(2)
            continue

        pages = data.get("query", {}).get("pages", {})
        for pid, page in pages.items():
            title = page.get("title", "")
            en_name = re.sub(r"\s*\(Master Duel\)\s*$", "", title).strip()
            cid = next((c for c in batch_ids if id_to_en.get(c, "").lower() == en_name.lower()), None)
            if not cid:
                continue
            revs = page.get("revisions", [])
            if not revs:
                continue
            wt = revs[0].get("*", "")

            # Parse releases field
            m = re.search(r"\|\s*releases\s*=\s*(.+?)(?=\n\||\n\})", wt, re.DOTALL)
            if not m:
                continue
            raw = m.group(1).strip()
            if not raw or raw.lower() == "master pack":
                continue

            packs = []
            for part in raw.split(";"):
                part = part.strip()
                part = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", part).strip()
                if not part:
                    continue
                if re.match(r"^[\w]+\s+\d{1,2},\s*\d{4}$", part):
                    continue
                if re.match(r"^\d{4}-\d{2}-\d{2}$", part):
                    continue
                packs.append({"name": part, "type": classify(part)})

            if packs:
                # Replace Master Pack default with explicit data
                conn.execute("DELETE FROM md_card_packs WHERE card_id=?", (cid,))
                for p in packs:
                    conn.execute("""
                        INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                        VALUES (?, ?, ?, '')
                    """, (cid, p["name"], p["type"]))
                enriched += 1

        if batches_done % SAVE_EVERY == 0:
            conn.commit()
            pct = batches_done / total_batches * 100
            log(f"  Batch {batches_done}/{total_batches} ({pct:.0f}%), enriched: {enriched}")

        time.sleep(0.3)

    conn.commit()
except KeyboardInterrupt:
    log("Interrupted. Progress saved.")
    conn.commit()
finally:
    conn.close()

# Final stats
conn = sqlite3.connect(str(CDB_PATH))
log(f"\nDone! Enriched {enriched} cards this run.")

for pt in ("master", "legacy", "secret", "structure", "solo", "event", "bundle"):
    cnt = conn.execute(
        "SELECT COUNT(DISTINCT card_id) FROM md_card_packs WHERE pack_type=?", (pt,)
    ).fetchone()[0]
    if cnt > 0:
        log(f"  {pt}: {cnt} cards")

remaining = conn.execute("""
    SELECT COUNT(*) FROM (
        SELECT card_id FROM md_card_packs
        GROUP BY card_id HAVING COUNT(*)=1 AND MAX(pack_type)='master'
    )
""").fetchone()[0]
log(f"  Still only Master Pack: {remaining} / 13624")
conn.close()
