#!/usr/bin/env python3
"""
fetch_md_packs_v2.py - Complete MD pack data extraction.

Strategy:
  1. Parse wikitext template (fast batch, ~50 cards/req)
  2. For cards without explicit pack data → use action=parse (rendered HTML)
  3. action=parse is slow (~1.5s/card) but only needed for cards missing wikitext data

Pack classification:
  - "Master Pack" → master
  - "Legacy Pack" → legacy  
  - Structure Decks (known list) → structure
  - Solo Mode rewards → solo
  - Bundles → bundle
  - Duelist Cup/Event rewards → event
  - Themed named packs (e.g., "Mysterious Labyrinth") → secret
"""

import json
import re
import sqlite3
import time
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

# ── Config ────────────────────────────────────────────────────
YUGIPEDIA_API = "https://yugipedia.com/api.php"
CDB_PATH = Path(__file__).parent / "cards.cdb"
BATCH_SIZE = 50
PARSE_WORKERS = 3  # Concurrent parse requests
PARSE_DELAY = 1.5  # Seconds between parse requests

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
    """Classify a pack name into type."""
    # Direct matches
    if name == "Master Pack":
        return "master"
    if name == "Legacy Pack":
        return "legacy"
    if name in STRUCTURE_DECKS:
        return "structure"
    # Pattern matches
    if "Solo Mode" in name:
        return "solo"
    if "Bundle" in name:
        return "bundle"
    if "Rewards" in name or "Duelist Cup" in name:
        return "event"
    if "Event" in name:
        return "event"
    if "Structure Deck" in name:
        return "structure"
    # Default: themed named pack → secret pack
    return "secret"


# ── Step A: Parse wikitext releases field ──────────────────────

def parse_template_releases(wikitext: str) -> list[dict]:
    """
    Parse releases from template wikitext.
    Format: | releases = PackName; YYYY-MM-DD
             | releases = Pack1; Pack2
    Returns list of {pack_name, pack_type, date_range}.
    """
    m = re.search(r'\|\s*releases\s*=\s*(.+?)(?=\n\||\n\})', wikitext, re.DOTALL)
    if not m:
        return []

    raw = m.group(1).strip()
    if not raw:
        return []

    packs = []
    # Split by semicolon, but treat "PackName; YYYY-MM-DD" as one entry
    parts = re.split(r';(?=\s*[A-Za-z])', raw)  # Split only before a new pack name
    for part in parts:
        part = part.strip()
        if not part:
            continue
        # Clean wikilinks
        part = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', part).strip()
        # Check if it's a date (no pack name given, just date)
        if re.match(r'^[\w\s]+ \d{1,2}, \d{4}$', part) or re.match(r'^\d{4}-\d{2}-\d{2}$', part):
            continue  # Skip standalone dates
        packs.append({
            "pack_name": part,
            "pack_type": classify_pack(part),
            "date_range": "",
        })
    return packs


# ── Step B: Parse rendered HTML releases table ─────────────────

def parse_html_releases(card_title: str) -> list[dict]:
    """
    Fetch rendered HTML for a single MD card and parse the releases table.
    Returns list of {pack_name, pack_type, date_range}.
    """
    params = {
        "action": "parse", "format": "json",
        "page": card_title, "prop": "text",
    }
    data = api_req(params, timeout=15)
    html = data.get("parse", {}).get("text", {}).get("*", "")
    if not html:
        return []

    # Find Releases section
    section_m = re.search(
        r'id="Releases"[^>]*>(.*?)</h2>\s*(.*?)(?=<h[23]\b)',
        html, re.DOTALL,
    )
    if not section_m:
        return []

    section = section_m.group(2)
    # Find the wikitable
    table_m = re.search(
        r'<table class="wikitable sortable"[^>]*>(.*?)</table>',
        section, re.DOTALL,
    )
    if not table_m:
        return []

    table = table_m.group(1)
    rows = re.findall(
        r'<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>',
        table, re.DOTALL,
    )

    packs = []
    for date_raw, pack_raw in rows:
        date_range = re.sub(r'<[^>]+>', '', date_raw).strip()
        date_range = re.sub(r'\s+', ' ', date_range)
        pack_name = re.sub(r'<[^>]+>', '', pack_raw).strip()
        pack_name = re.sub(r'\s+', ' ', pack_name)
        if pack_name:
            packs.append({
                "pack_name": pack_name,
                "pack_type": classify_pack(pack_name),
                "date_range": date_range,
            })
    return packs


# ── Main ───────────────────────────────────────────────────────

def main():
    log("=" * 60)
    log("MD Pack Data Fetcher v2")
    log("=" * 60)

    # Load ID → English name mapping
    log("Loading card name mapping...")
    req = urllib.request.Request(
        "https://db.ygoprodeck.com/api/v7/cardinfo.php",
        headers={"User-Agent": "YGONeko/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        cards_data = json.loads(resp.read().decode("utf-8"))
    id_to_en = {c["id"]: c["name"] for c in cards_data["data"] if c.get("id") and c.get("name")}
    log(f"  {len(id_to_en)} name mappings")

    # Get MD card IDs from DB
    conn = sqlite3.connect(str(CDB_PATH))
    md_ids = [
        r[0] for r in conn.execute(
            "SELECT card_id FROM md_rarity WHERE rarity != ''"
        ).fetchall()
    ]
    conn.close()
    log(f"  {len(md_ids)} MD cards total")

    # ── Phase 1: Fast wikitext batch (all cards) ──
    log("Phase 1: Wikitext batch extraction...")
    wikitext_packs: dict[int, list[dict]] = {}
    total_batches = (len(md_ids) + BATCH_SIZE - 1) // BATCH_SIZE

    for i in range(0, len(md_ids), BATCH_SIZE):
        batch_ids = md_ids[i:i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1

        titles = []
        for cid in batch_ids:
            en_name = id_to_en.get(cid)
            if en_name:
                titles.append(f"{en_name} (Master Duel)")

        if not titles:
            continue

        params = {
            "action": "query", "format": "json",
            "prop": "revisions", "rvprop": "content",
            "titles": "|".join(titles),
        }
        try:
            data = api_req(params, timeout=30)
        except Exception:
            time.sleep(2)
            continue

        pages = data.get("query", {}).get("pages", {})
        for pid, page in pages.items():
            title = page.get("title", "")
            # Match title to card_id
            en_name = re.sub(r'\s*\(Master Duel\)\s*$', '', title).strip()
            cid = next((cid for cid in batch_ids if id_to_en.get(cid, "").lower() == en_name.lower()), None)
            if not cid:
                continue
            revs = page.get("revisions", [])
            if not revs:
                continue
            wt = revs[0].get("*", "")
            packs = parse_template_releases(wt)
            if packs:
                wikitext_packs[cid] = packs

        if batch_num % 20 == 0:
            pct = batch_num / total_batches * 100
            log(f"  Batch {batch_num}/{total_batches} ({pct:.0f}%), found: {len(wikitext_packs)}")

        time.sleep(0.3)

    log(f"  Wikitext found pack data for: {len(wikitext_packs)} cards")

    # ── Phase 2: HTML parse for cards without wikitext data (UR/SR only for speed) ──
    need_parse = [cid for cid in md_ids if cid not in wikitext_packs]
    # Prioritize UR and SR
    conn = sqlite3.connect(str(CDB_PATH))
    need_parse_priority = [
        r[0] for r in conn.execute(
            "SELECT card_id FROM md_rarity WHERE rarity IN ('UR','SR') AND card_id IN ({})".format(
                ','.join('?' * len(need_parse))
            ), need_parse
        ).fetchall()
    ] if need_parse else []
    conn.close()

    log(f"Phase 2: HTML parse for {len(need_parse_priority)} UR/SR cards without wikitext data...")
    log(f"  (N/R cards default to Master Pack)")

    html_packs: dict[int, list[dict]] = {}
    if need_parse_priority:
        # Use thread pool for concurrent parse requests
        def fetch_one(cid: int) -> tuple[int, list[dict]]:
            en_name = id_to_en.get(cid, "")
            if not en_name:
                return (cid, [])
            title = f"{en_name} (Master Duel)"
            time.sleep(PARSE_DELAY)  # Rate limit per thread
            try:
                packs = parse_html_releases(title)
            except Exception:
                packs = []
            return (cid, packs)

        # Process in batches to show progress
        processed = 0
        for i in range(0, len(need_parse_priority), 20):
            batch = need_parse_priority[i:i+20]
            for cid in batch:
                cid_result, packs = fetch_one(cid)
                if packs:
                    html_packs[cid_result] = packs
                processed += 1
            log(f"  HTML parse: {processed}/{len(need_parse_priority)}, found: {len(html_packs)}")

    # ── Phase 3: Store to DB ──
    log("Phase 3: Storing to database...")
    conn = sqlite3.connect(str(CDB_PATH))
    conn.execute("DELETE FROM md_card_packs")
    conn.execute("DELETE FROM sqlite_sequence")

    stored_cards = 0
    total_entries = 0

    for cid in md_ids:
        if cid in wikitext_packs:
            packs = wikitext_packs[cid]
        elif cid in html_packs:
            packs = html_packs[cid]
        else:
            # Default: Master Pack
            packs = [{"pack_name": "Master Pack", "pack_type": "master", "date_range": ""}]

        for p in packs:
            conn.execute("""
                INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                VALUES (?, ?, ?, ?)
            """, (cid, p["pack_name"], p["pack_type"], p["date_range"]))
            total_entries += 1
        stored_cards += 1

    conn.commit()

    # Summary
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)
    print(f"Total MD cards: {len(md_ids)}")
    print(f"Cards with pack data: {stored_cards}")
    print(f"Total pack entries: {total_entries}")
    print(f"  - From wikitext: {len(wikitext_packs)} cards")
    print(f"  - From HTML parse: {len(html_packs)} cards")
    print(f"  - Default (Master Pack): {stored_cards - len(wikitext_packs) - len(html_packs)} cards")

    print("\nPack type distribution:")
    for pt in ("secret", "structure", "legacy", "master", "solo", "bundle", "selection", "event", "reward"):
        cnt = conn.execute(
            "SELECT COUNT(DISTINCT card_id) FROM md_card_packs WHERE pack_type=?", (pt,)
        ).fetchone()[0]
        if cnt > 0:
            print(f"  {pt}: {cnt} cards")

    # Sample
    print("\nSample entries:")
    for row in conn.execute("""
        SELECT t.name, p.pack_name, p.pack_type, p.date_range
        FROM md_card_packs p JOIN texts t ON p.card_id=t.id
        WHERE p.pack_type = 'secret' LIMIT 5
    """):
        print(f"  [{row[2]}] {row[0][:25]:25s} | {row[1][:40]:40s} | {row[3][:25] if row[3] else ''}")

    print("\nCards NOT in any pack (craftable only):")
    # Cards with ONLY Master Pack and no other packs are considered "Master Pack only"
    master_only = conn.execute("""
        SELECT COUNT(DISTINCT card_id) FROM md_card_packs
        WHERE card_id IN (
            SELECT card_id FROM md_card_packs GROUP BY card_id
            HAVING COUNT(*) = 1 AND MAX(pack_type) = 'master'
        )
    """).fetchone()[0]
    print(f"  Master Pack only (generic): {master_only}")

    conn.close()
    log("Done!")


if __name__ == "__main__":
    main()
