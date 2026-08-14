#!/usr/bin/env python3
"""
enrich_packs_v3.py - MD pack data enrichment via HTML parsing.

For every MD card, fetch the rendered page (action=parse) and extract
the Releases table. Classify packs as secret/selection/structure/solo/
legacy/bundle/event. Replaces ALL existing pack data.

Parallel HTML parse with resume support.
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
PARSE_WORKERS = 5
PARSE_DELAY_BASE = 1.0        # Seconds delay per worker per request
SAVE_EVERY = 50               # Commit and save state every N cards

# Structure Deck full names as they appear on Yugipedia Releases table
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

STATE_FILE = Path(__file__).parent / "enrich_state.json"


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
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    return {}


# ── Classification ────────────────────────────────────────────

def classify_pack(name: str, date_range: str) -> str:
    """Classify a pack based on name and date range."""
    if name == "Master Pack":
        return "master"
    if name == "Legacy Pack":
        return "legacy"
    if name in STRUCTURE_DECKS:
        return "structure"
    if "Solo Mode" in name:
        return "solo"
    if "Bundle" in name:
        return "bundle"
    if "Event" in name or "Duelist Cup" in name or "Anniversary" in name:
        return "event"
    if "Rewards" in name and "Pack" not in name:
        return "event"
    if "Structure Deck" in name:
        return "structure"
    # Date range with " – " or " - " separator → Selection Pack
    if date_range and re.search(r'\s[–\-]\s', date_range):
        return "selection"
    # Named pack with single date → Secret Pack
    return "secret"


def clean_html(raw: str) -> str:
    """Strip all HTML tags and clean up whitespace."""
    text = re.sub(r'<[^>]+>', '', raw)
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


# ── HTML Parse ─────────────────────────────────────────────────

def parse_releases_html(card_title: str) -> list[dict]:
    """
    Fetch rendered HTML for a single MD card and parse the Releases table.
    Returns list of {pack_name, pack_type, date_range} (non-Master).
    """
    params = {
        "action": "parse", "format": "json",
        "page": card_title, "prop": "text",
    }
    try:
        data = api_req(params, timeout=20)
    except Exception:
        return []

    html = data.get("parse", {}).get("text", {}).get("*", "")
    if not html:
        return []

    # Find Releases section
    section_m = re.search(
        r'id="Releases"[^>]*>.*?</h2>\s*(.*?)(?=<h[23]\b)',
        html, re.DOTALL,
    )
    if not section_m:
        return []

    section = section_m.group(1)
    # Find the wikitable
    table_m = re.search(
        r'<table class="wikitable sortable"[^>]*>(.*?)</table>',
        section, re.DOTALL,
    )
    if not table_m:
        return []

    table = table_m.group(1)
    # Parse rows: each row has <td>date</td><td>pack_name</td>
    rows = re.findall(
        r'<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>',
        table, re.DOTALL,
    )

    packs = []
    for date_raw, pack_raw in rows:
        date_range = clean_html(date_raw)
        pack_name = clean_html(pack_raw)
        # Remove italic markers
        pack_name = pack_name.replace("''", "").strip()
        if pack_name.lower() == "master pack":
            continue  # Skip Master Pack, we add it by default
        if not pack_name:
            continue
        packs.append({
            "pack_name": pack_name,
            "pack_type": classify_pack(pack_name, date_range),
            "date_range": date_range,
        })
    return packs


# ── Main ───────────────────────────────────────────────────────

def main():
    log("=" * 60)
    log("MD Pack Data Enricher v3 (Full Rebuild)")
    log("=" * 60)

    # ── Load ID → English name mapping ──
    log("Loading card name mapping from YGOPRODeck...")
    req = urllib.request.Request(
        "https://db.ygoprodeck.com/api/v7/cardinfo.php",
        headers={"User-Agent": "YGONeko/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        cards_data = json.loads(resp.read().decode("utf-8"))
    id_to_en = {c["id"]: c["name"] for c in cards_data["data"] if c.get("id") and c.get("name")}
    log(f"  {len(id_to_en)} name mappings")

    # ── Get all MD card IDs ──
    conn = sqlite3.connect(str(CDB_PATH))
    all_md_ids = [
        r[0] for r in conn.execute(
            "SELECT card_id FROM md_rarity WHERE rarity != '' ORDER BY card_id"
        ).fetchall()
    ]
    conn.close()
    log(f"  {len(all_md_ids)} total MD cards")

    # ── Load resume state ──
    processed_set = set()
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r") as f:
                state = json.load(f)
            processed_set = set(state.get("processed", []))
            log(f"  Resuming: {len(processed_set)} already processed")
        except Exception:
            pass

    remaining = [cid for cid in all_md_ids if cid not in processed_set]
    log(f"  Remaining to process: {len(remaining)}")

    if not remaining:
        log("All cards already processed! Finalizing...")
        # If already fully processed, just show summary
    else:
        # ── Phase: HTML parse with thread pool ──
        log(f"\nPhase: HTML parse with {PARSE_WORKERS} workers...")
        estimated_min = len(remaining) * PARSE_DELAY_BASE / PARSE_WORKERS / 60
        log(f"  Estimated time: {estimated_min:.0f} min")

        conn = sqlite3.connect(str(CDB_PATH))
        enriched_count = [0]      # Cards with non-master packs
        error_count = [0]
        master_only_count = [0]   # Cards with only Master Pack (no extra releases)
        total = len(remaining)
        start_time = time.time()

        # On first batch for a card, delete old data
        # We track which cards we've already cleaned
        cleaned_set = set()

        def process_one(cid: int, worker_id: int) -> tuple[int, list[dict] | None]:
            """Process a single card. Returns (cid, packs) or (cid, None) on error."""
            en_name = id_to_en.get(cid, "")
            if not en_name:
                return (cid, None)
            title = f"{en_name} (Master Duel)"
            time.sleep(PARSE_DELAY_BASE)
            try:
                packs = parse_releases_html(title)
                return (cid, packs)
            except Exception:
                return (cid, None)

        def save_state():
            """Save progress and commit DB."""
            with open(STATE_FILE, "w") as f:
                json.dump({"processed": sorted(list(processed_set))}, f)
            conn.commit()

        # Process with thread pool
        with ThreadPoolExecutor(max_workers=PARSE_WORKERS) as executor:
            futures = {
                executor.submit(process_one, cid, i % PARSE_WORKERS): cid
                for i, cid in enumerate(remaining)
            }

            for future in as_completed(futures):
                cid, packs = future.result()
                processed_set.add(cid)

                # Clean old data (once per card)
                if cid not in cleaned_set:
                    conn.execute("DELETE FROM md_card_packs WHERE card_id=?", (cid,))
                    cleaned_set.add(cid)

                if packs is None:
                    error_count[0] += 1
                    # Keep a Master Pack entry for error cards
                    conn.execute("""
                        INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                        VALUES (?, 'Master Pack', 'master', '')
                    """, (cid,))
                elif packs:
                    # Store all non-master packs
                    for p in packs:
                        conn.execute("""
                            INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                            VALUES (?, ?, ?, ?)
                        """, (cid, p["pack_name"], p["pack_type"], p["date_range"]))
                    # Add Master Pack baseline
                    conn.execute("""
                        INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                        VALUES (?, 'Master Pack', 'master', '')
                    """, (cid,))
                    enriched_count[0] += 1
                else:
                    # No extra packs → Master Pack only
                    conn.execute("""
                        INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                        VALUES (?, 'Master Pack', 'master', '')
                    """, (cid,))
                    master_only_count[0] += 1

                done = len(processed_set)
                if done % SAVE_EVERY == 0:
                    save_state()
                    elapsed = time.time() - start_time
                    rate = done / elapsed * 60 if elapsed > 0 else 0
                    eta = (total - done) / rate if rate > 0 else 0
                    pct = done / total * 100
                    log(f"  Progress: {done}/{total} ({pct:.0f}%) | "
                        f"enriched: {enriched_count[0]} | master_only: {master_only_count[0]} | "
                        f"err: {error_count[0]} | {rate:.0f}/min | ETA: {eta:.0f}min")

        # Final save
        save_state()
        conn.close()

        elapsed = time.time() - start_time
        print(f"\n  Enriched: {enriched_count[0]}")
        print(f"  Master Pack only: {master_only_count[0]}")
        print(f"  Errors: {error_count[0]}")
        print(f"  Time: {elapsed/60:.1f} min")

    # ── Summary ──
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)

    conn = sqlite3.connect(str(CDB_PATH))
    total_cards = conn.execute(
        "SELECT COUNT(DISTINCT card_id) FROM md_card_packs"
    ).fetchone()[0]
    total_entries = conn.execute("SELECT COUNT(*) FROM md_card_packs").fetchone()[0]
    print(f"Total cards with pack data: {total_cards}")
    print(f"Total pack entries: {total_entries}")

    print("\nPack type distribution:")
    for pt in ("secret", "selection", "structure", "legacy", "master", "solo", "bundle", "event"):
        cnt = conn.execute(
            "SELECT COUNT(DISTINCT card_id) FROM md_card_packs WHERE pack_type=?", (pt,)
        ).fetchone()[0]
        if cnt > 0:
            print(f"  {pt}: {cnt} cards")

    master_only = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT card_id FROM md_card_packs
            GROUP BY card_id
            HAVING COUNT(*) = 1 AND MAX(pack_type) = 'master'
        )
    """).fetchone()[0]
    print(f"\nMaster Pack only (no other sources): {master_only} / {total_cards}")

    # Sample enriched cards
    print("\nSample cards with multiple pack sources:")
    for row in conn.execute("""
        SELECT p.card_id, t.name, GROUP_CONCAT(p.pack_name || ' [' || p.pack_type || ']', ' | ')
        FROM md_card_packs p
        JOIN texts t ON p.card_id = t.id
        WHERE p.pack_type != 'master'
        GROUP BY p.card_id
        ORDER BY RANDOM()
        LIMIT 10
    """):
        print(f"  {row[0]} {row[1][:30] if row[1] else '???'}")
        print(f"    {row[2][:200]}")

    conn.close()
    log("Done!")


if __name__ == "__main__":
    main()
