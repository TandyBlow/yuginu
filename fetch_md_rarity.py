#!/usr/bin/env python3
"""
fetch_md_rarity.py - Fast batch fetch of all Master Duel rarities.

Phase 1: Build card ID → English name mapping (YGOPRODeck API, ~1 request)
Phase 2: Batch-query all MD rarities (Yugipedia SMW, ~25 requests)
Phase 3: Cross-reference & store into cards.cdb

Run time: ~2 minutes for all ~10K+ MD cards.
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
YGOPRODECK_API = "https://db.ygoprodeck.com/api/v7/cardinfo.php"
CDB_PATH = Path(__file__).parent / "cards.cdb"

RARITY_MAP = {
    "Common": "N",
    "Rare": "R",
    "Super Rare": "SR",
    "Ultra Rare": "UR",
}


def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def api_get(url: str, timeout: int = 30) -> dict:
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


def normalize(name: str) -> str:
    """Strip (Master Duel) suffix and other MD variants."""
    name = re.sub(r'\s*\(Master Duel(?:\s+\w+)?\)\s*$', '', name).strip()
    return name


# ────────────────────────────────────────────────────────────────
# Phase 1: ID → English name
# ────────────────────────────────────────────────────────────────
def build_id_en_mapping() -> tuple[dict[int, str], dict[str, int]]:
    log("Phase 1: Fetching card ID→English name from YGOPRODeck...")
    data = api_get(YGOPRODECK_API, timeout=60)
    cards = data.get("data", [])

    id_to_en: dict[int, str] = {}
    en_to_id: dict[str, int] = {}

    for c in cards:
        cid = c.get("id", 0)
        name = c.get("name", "")
        if cid and name:
            id_to_en[cid] = name
            en_to_id[name.lower()] = cid
            # Also store without quotes for fuzzy matching
            clean = re.sub(r'["\']', '', name).lower().strip()
            if clean != name.lower():
                if clean not in en_to_id:
                    en_to_id[clean] = cid

    log(f"  Got {len(id_to_en)} ID→name mappings")
    return id_to_en, en_to_id


# ────────────────────────────────────────────────────────────────
# Phase 2: Batch MD rarities via SMW
# ────────────────────────────────────────────────────────────────
def fetch_all_md_rarities(en_to_id: dict[str, int]) -> dict[int, str]:
    """
    Returns {card_id: rarity_code} for all MD cards found in CDB.
    """
    log("Phase 2: Batch-querying MD rarities via SMW...")
    result: dict[int, str] = {}
    offset = 0
    page = 0

    while True:
        page += 1
        query = (
            f"[[Category:Yu-Gi-Oh!_Master_Duel_cards]]"
            f"[[Rarity::+]]|?Rarity|limit=500|offset={offset}"
        )
        url = YUGIPEDIA_API + "?" + urllib.parse.urlencode({
            "action": "ask", "format": "json", "query": query,
        })

        try:
            data = api_get(url, timeout=30)
        except Exception as e:
            log(f"  Error on page {page}: {e}")
            break

        results = data.get("query", {}).get("results", {})
        if not results:
            break

        for title, info in results.items():
            en_name = normalize(title)
            if not en_name:
                continue
            rarity_list = info.get("printouts", {}).get("Rarity", [])
            if not rarity_list:
                continue
            rarity_full = rarity_list[0].get("fulltext", "")
            rarity_code = RARITY_MAP.get(rarity_full, "")
            if not rarity_code:
                continue

            # Match to CDB card ID
            cid = en_to_id.get(en_name.lower())
            if cid and cid not in result:
                result[cid] = rarity_code

        log(f"  Page {page}: {len(results)} entries → {len(result)} matched so far")

        if "query-continue-offset" in data:
            offset = data["query-continue-offset"]
            time.sleep(0.3)
        else:
            break

    log(f"  Total MD cards matched to CDB: {len(result)}")
    return result


# ────────────────────────────────────────────────────────────────
# Phase 3: Store to database
# ────────────────────────────────────────────────────────────────
def store_rarities(md_data: dict[int, str]):
    log("Phase 3: Storing rarities to cards.cdb...")
    conn = sqlite3.connect(str(CDB_PATH))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    inserted = 0
    for cid, rarity in md_data.items():
        conn.execute("""
            INSERT INTO md_rarity (card_id, rarity, status, craftable, release_date, updated_at)
            VALUES (?, ?, 'Unlimited', 1, '', ?)
            ON CONFLICT(card_id) DO UPDATE SET
                rarity=excluded.rarity,
                updated_at=excluded.updated_at
        """, (cid, rarity, now))
        inserted += 1

    conn.commit()

    # Print distribution
    print("\n" + "=" * 50)
    print("RARITY DISTRIBUTION")
    print("=" * 50)
    for r in ("UR", "SR", "R", "N"):
        cnt = conn.execute("SELECT COUNT(*) FROM md_rarity WHERE rarity=?", (r,)).fetchone()[0]
        print(f"  {r}: {cnt}")

    total = conn.execute("SELECT COUNT(*) FROM md_rarity").fetchone()[0]
    print(f"  ─────────────────")
    print(f"  Total: {total}")

    # Show samples
    print("\nSample cards:")
    for row in conn.execute("""
        SELECT r.card_id, r.rarity, t.name
        FROM md_rarity r JOIN texts t ON r.card_id=t.id
        WHERE r.rarity != '' LIMIT 10
    """):
        print(f"  [{row[1]}] {row[0]} {row[2][:30]}")

    conn.close()
    log(f"  Stored {inserted} rarities.")


# ────────────────────────────────────────────────────────────────
def main():
    log("=" * 50)
    log("MD Rarity Fetcher")
    log(f"CDB: {CDB_PATH}")
    log("=" * 50)

    _, en_to_id = build_id_en_mapping()
    md_data = fetch_all_md_rarities(en_to_id)
    store_rarities(md_data)
    log("Done!")


if __name__ == "__main__":
    main()
