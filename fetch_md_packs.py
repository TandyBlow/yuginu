#!/usr/bin/env python3
"""
fetch_md_packs.py - Extract pack/release data from MD card template wikitext.

Parses the {{Master Duel card}} template from wikitext revision content.
Stores into cards.cdb md_card_packs table.
Incremental - skips cards already with pack data.
"""

import json
import re
import sqlite3
import time
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

# ── Config ────────────────────────────────────────────────────
YUGIPEDIA_API = "https://yugipedia.com/api.php"
CDB_PATH = Path(__file__).parent / "cards.cdb"
BATCH_SIZE = 50

PACK_TYPE_RULES = [
    (lambda n: "Master Pack" in n, "master"),
    (lambda n: "Legacy Pack" in n, "legacy"),
    (lambda n: "Solo Mode" in n, "solo"),
    (lambda n: "Bundle" in n, "bundle"),
    (lambda n: "Rewards" in n and "Pack" not in n, "reward"),
    (lambda n: "Duelist Cup" in n, "event"),
    (lambda n: "Event" in n, "event"),
]

STRUCTURE_DECKS = {
    "Power of the Dragon", "Magician of Pendulum", "Synchro of Unity",
    "Link Generation", "Immortal Glory", "Re-Contract Universe",
    "Rage of Cipher", "Vortex of Magic", "Spellbook of Knowledge",
    "Burning Spirits", "Dragonmaid-to-Order", "Cyberdark's Ascension",
    "Zombie Survival", "Salamangreat's Blazing Ring", "Spiral Soul",
    "The Cynet Workout", "The Way of Sky Strikers", "Born from the Earth",
    "Royal Rebel's Guard", "The Aesir's Advent", "Maiden's Protection",
    "A Song of Zephyr and Petals", "Ruler's Mask", "Heart to Heart",
    "Blazing Fortitude", "Sword Master's Path", "Dragon Kings from the Abyss",
    "Blue-Eyes Max", "Ninjutsu Secrets", "Gladiator's Ascension",
    "Mysteries of the Ice Barrier", "Crimson King's Wrath",
    "Spright's Genesis", "The Synchro Gala", "Galaxy-Eyes Photon Deck",
}


def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def api_req(params: dict, timeout: int = 30) -> dict:
    url = YUGIPEDIA_API + "?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"User-Agent": "YGONeko/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    return {}


def classify_pack(name: str) -> str:
    if name in STRUCTURE_DECKS:
        return "structure"
    for rule_fn, ptype in PACK_TYPE_RULES:
        if rule_fn(name):
            return ptype
    return "secret"


# ── Template parsing ───────────────────────────────────────────

def parse_template_fields(wikitext: str) -> dict[str, str]:
    """
    Parse {{Master Duel card}} template fields.
    Handles multiline values.
    Returns {field_name: value} dict.
    """
    # Extract template content between {{Master Duel card ... }}
    m = re.search(r'\{\{Master Duel card\s*\n(.*?)\}\}', wikitext, re.DOTALL)
    if not m:
        return {}

    content = m.group(1)
    fields = {}
    current_field = None
    current_value = []

    for line in content.split('\n'):
        # Check for new field: | fieldname  = value
        field_match = re.match(r'\|\s*(\w+)\s*=\s*(.*)', line)
        if field_match:
            # Save previous field
            if current_field:
                fields[current_field] = '\n'.join(current_value).strip()
            current_field = field_match.group(1)
            val = field_match.group(2).strip()
            current_value = [val] if val else []
        elif current_field:
            # Continuation of previous multiline value
            stripped = line.strip()
            if stripped and not stripped.startswith('|'):
                current_value.append(stripped)
            elif stripped.startswith('|'):
                # Actually a new field without proper regex match
                # End previous field and start new
                if current_field and current_value:
                    fields[current_field] = '\n'.join(current_value).strip()
                current_field = None
                current_value = []

    # Save last field
    if current_field and current_value:
        fields[current_field] = '\n'.join(current_value).strip()

    return fields


def extract_packs_from_template(wikitext: str) -> list[dict]:
    """
    Extract pack releases from template fields.
    Returns list of {pack_name, pack_type, date_range}.
    """
    fields = parse_template_fields(wikitext)
    if not fields:
        return []

    packs = []

    # 1. Parse 'releases' field: semicolon or newline separated pack names
    releases = fields.get("releases", "")
    if releases:
        # Split by ; or newline
        for part in re.split(r'[;\n]', releases):
            name = part.strip()
            # Clean up wikilinks: [[Page|Display]] → Display, [[Page]] → Page
            name = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', name).strip()
            if name and name not in ("N/A", ""):
                packs.append({
                    "pack_name": name,
                    "pack_type": classify_pack(name),
                    "date_range": "",
                })

    # 2. Parse 'artworks' field: format: "count; date_range * date_range; Bundle Name: rarity"
    artworks = fields.get("artworks", "")
    if artworks:
        # Split by semicolon
        parts = artworks.split(';')
        for part in parts:
            part = part.strip()
            if not part:
                continue
            # Check if it's a bundle description (contains ":")
            if ':' in part and not re.match(r'\d+$', part.strip()):
                # Bundle entry: "2nd Anniversary Bundle: UR"
                bundle_match = re.match(r'(.+?):\s*(\w+)$', part.strip())
                if bundle_match:
                    bundle_name = bundle_match.group(1).strip()
                    # Skip the rarity suffix
                    packs.append({
                        "pack_name": bundle_name,
                        "pack_type": "bundle",
                        "date_range": "",
                    })
            elif re.match(r'\d+$', part.strip()):
                # Count of artworks (e.g. "2"), skip
                continue
            else:
                # Date ranges separated by *
                for dr in part.split('*'):
                    dr = dr.strip()
                    if dr and re.search(r'\d{4}', dr) and not re.match(r'^[\d\-\s]+$', dr):
                        # Contains text + date, could be pack name with date
                        packs.append({
                            "pack_name": "Selection Pack",
                            "pack_type": "selection",
                            "date_range": dr,
                        })

    # 3. Deduplicate by pack_name
    seen = set()
    unique = []
    for p in packs:
        key = (p["pack_name"], p["date_range"])
        if key not in seen:
            seen.add(key)
            unique.append(p)

    return unique


# ── Main ───────────────────────────────────────────────────────

def main():
    log("=" * 60)
    log("MD Pack Data Fetcher")
    log(f"CDB: {CDB_PATH}")
    log("=" * 60)

    # Get YGOPRODeck mapping (ID → English name)
    log("Loading card name mapping...")
    req = urllib.request.Request(
        "https://db.ygoprodeck.com/api/v7/cardinfo.php",
        headers={"User-Agent": "YGONeko/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    id_to_en = {}
    for c in data.get("data", []):
        if c.get("id") and c.get("name"):
            id_to_en[c["id"]] = c["name"]
    log(f"  Got {len(id_to_en)} name mappings")

    # Get MD card IDs without pack data yet
    conn = sqlite3.connect(str(CDB_PATH))
    md_ids = [
        r[0] for r in conn.execute("""
            SELECT r.card_id FROM md_rarity r
            WHERE r.rarity != ''
            AND r.card_id NOT IN (SELECT DISTINCT card_id FROM md_card_packs)
        """).fetchall()
    ]
    conn.close()
    log(f"Cards needing pack data: {len(md_ids)}")

    if not md_ids:
        log("All cards already have pack data!")
        return

    # Batch process
    total_batches = (len(md_ids) + BATCH_SIZE - 1) // BATCH_SIZE
    log(f"Processing in {total_batches} batches...")

    conn = sqlite3.connect(str(CDB_PATH))
    stored = 0

    try:
        for i in range(0, len(md_ids), BATCH_SIZE):
            batch_ids = md_ids[i:i + BATCH_SIZE]
            batch_num = i // BATCH_SIZE + 1

            # Build titles list
            titles = []
            id_map = {}  # title → card_id
            for cid in batch_ids:
                en_name = id_to_en.get(cid)
                if en_name:
                    title = f"{en_name} (Master Duel)"
                    titles.append(title)
                    id_map[title] = cid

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
                log(f"  Batch {batch_num}/{total_batches}: ERROR {e}")
                time.sleep(2)
                continue

            pages = data.get("query", {}).get("pages", {})
            batch_added = 0

            for pid, page in pages.items():
                title = page.get("title", "")
                cid = id_map.get(title)
                if not cid:
                    continue
                revs = page.get("revisions", [])
                if not revs:
                    continue
                wikitext = revs[0].get("*", "")
                if not wikitext:
                    continue

                packs = extract_packs_from_template(wikitext)
                if packs:
                    conn.execute("DELETE FROM md_card_packs WHERE card_id=?", (cid,))
                    for p in packs:
                        conn.execute("""
                            INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                            VALUES (?, ?, ?, ?)
                        """, (cid, p["pack_name"], p["pack_type"], p["date_range"]))
                    batch_added += len(packs)
                    stored += 1
                else:
                    # No explicit pack data → default to Master Pack
                    conn.execute("DELETE FROM md_card_packs WHERE card_id=?", (cid,))
                    conn.execute("""
                        INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                        VALUES (?, 'Master Pack', 'master', '')
                    """, (cid,))
                    batch_added += 1
                    stored += 1

            if batch_num % 10 == 0 or batch_num == total_batches:
                conn.commit()
                pct = batch_num / total_batches * 100
                log(f"  Batch {batch_num}/{total_batches} ({pct:.0f}%), cards with packs: {stored}")

            time.sleep(0.3)

        conn.commit()
    finally:
        conn.close()

    # Summary
    conn = sqlite3.connect(str(CDB_PATH))
    cards_with = conn.execute("SELECT COUNT(DISTINCT card_id) FROM md_card_packs").fetchone()[0]
    total_entries = conn.execute("SELECT COUNT(*) FROM md_card_packs").fetchone()[0]
    print("\n" + "=" * 60)
    print("PACK DATA SUMMARY")
    print("=" * 60)
    print(f"Cards with pack data: {cards_with}")
    print(f"Total pack entries: {total_entries}")
    print("\nPack type distribution:")
    for pt in ("secret", "structure", "legacy", "master", "solo", "bundle", "selection", "reward", "event"):
        cnt = conn.execute("SELECT COUNT(*) FROM md_card_packs WHERE pack_type=?", (pt,)).fetchone()[0]
        if cnt > 0:
            print(f"  {pt}: {cnt}")

    print("\nSample entries:")
    for row in conn.execute("""
        SELECT t.name, p.pack_name, p.pack_type, p.date_range
        FROM md_card_packs p JOIN texts t ON p.card_id=t.id
        LIMIT 15
    """):
        print(f"  [{row[2]:10s}] {row[0][:30]:30s} | {row[1][:40]:40s} | {row[3][:30] if row[3] else ''}")

    conn.close()
    log("Done!")


if __name__ == "__main__":
    main()
