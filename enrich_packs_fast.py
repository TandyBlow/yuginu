#!/usr/bin/env python3
"""
enrich_packs_fast.py - Fast MD pack data enrichment (resumable, concurrent).

Only processes cards that currently only have "Master Pack".
Uses rvexpandtemplates=1 for batch expanded wikitext.
Concurrent batch requests for speed.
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

YUGIPEDIA_API = "https://yugipedia.com/api.php"
CDB_PATH = Path(__file__).parent / "cards.cdb"
STATE_FILE = Path(__file__).parent / "enrich_state.json"
BATCH_SIZE = 50
CONCURRENT_BATCHES = 4
BATCH_DELAY = 0.3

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


def api_req(params: dict, timeout: int = 60) -> dict:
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


def classify_pack(name: str, date_range: str) -> str:
    if name == "Master Pack": return "master"
    if name == "Legacy Pack": return "legacy"
    if name in STRUCTURE_DECKS: return "structure"
    if "Solo Mode" in name: return "solo"
    if "Bundle" in name: return "bundle"
    if "Event" in name or "Duelist Cup" in name or "Anniversary" in name: return "event"
    if "Rewards" in name and "Pack" not in name: return "event"
    if "Structure Deck" in name: return "structure"
    if date_range and re.search(r'\s[–\-]\s', date_range): return "selection"
    return "secret"


def extract_pack_name(raw: str) -> str:
    text = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', raw)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    text = text.replace("''", "").strip()
    return text


def parse_releases(wt: str) -> list[dict]:
    table_m = re.search(
        r'<h2>Releases</h2>\s*<table class="wikitable sortable"[^>]*>(.*?)</table>',
        wt, re.DOTALL,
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
        pack_name = extract_pack_name(pack_raw)
        if not pack_name or pack_name.lower() == "master pack":
            continue
        packs.append({
            "pack_name": pack_name,
            "pack_type": classify_pack(pack_name, date_range),
            "date_range": date_range,
        })
    return packs


def fetch_batch(batch_ids: list[int], id_to_en: dict, en_to_id: dict) -> dict[int, list[dict]]:
    titles = []
    for cid in batch_ids:
        en = id_to_en.get(cid)
        if en:
            titles.append(f"{en} (Master Duel)")
    if not titles:
        return {}

    params = {
        "action": "query", "format": "json",
        "prop": "revisions", "rvprop": "content",
        "rvexpandtemplates": "1",
        "titles": "|".join(titles),
    }
    try:
        data = api_req(params, timeout=60)
    except Exception:
        return {}

    result = {}
    pages = data.get("query", {}).get("pages", {})
    for pid, page in pages.items():
        title = page.get("title", "")
        en_name = re.sub(r'\s*\(Master Duel\)\s*$', '', title).strip()
        cid = en_to_id.get(en_name.lower())
        if not cid:
            continue
        revs = page.get("revisions", [])
        if not revs:
            continue
        wt = revs[0].get("*", "")
        packs = parse_releases(wt)
        result[cid] = packs
    return result


# ── Main ───────────────────────────────────────────────────────

def main():
    log("=" * 60)
    log("MD Pack Data Enricher (Fast, Concurrent, Resumable)")
    log("=" * 60)

    # ── Load name mapping ──
    log("Loading card name mapping...")
    req = urllib.request.Request(
        "https://db.ygoprodeck.com/api/v7/cardinfo.php",
        headers={"User-Agent": "YGONeko/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        cards_data = json.loads(resp.read().decode("utf-8"))
    id_to_en = {c["id"]: c["name"] for c in cards_data["data"] if c.get("id") and c.get("name")}
    en_to_id = {en.lower(): cid for cid, en in id_to_en.items()}
    log(f"  {len(id_to_en)} name mappings")

    # ── Find cards that need enrichment (only Master Pack) ──
    conn = sqlite3.connect(str(CDB_PATH))
    need_enrich = [
        r[0] for r in conn.execute("""
            SELECT card_id FROM md_card_packs
            GROUP BY card_id
            HAVING COUNT(*) = 1 AND MAX(pack_type) = 'master'
            ORDER BY card_id
        """).fetchall()
    ]
    conn.close()
    log(f"  {len(need_enrich)} cards need enrichment (Master Pack only)")

    if not need_enrich:
        log("Nothing to do!")
        return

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

    remaining = [cid for cid in need_enrich if cid not in processed_set]
    log(f"  Remaining: {len(remaining)}")

    if not remaining:
        log("All cards already processed!")
        return

    # ── Create batches ──
    batches = []
    for i in range(0, len(remaining), BATCH_SIZE):
        batches.append(remaining[i:i + BATCH_SIZE])

    total_batches = len(batches)
    log(f"  {total_batches} batches")
    est = total_batches / CONCURRENT_BATCHES * 8 / 60
    log(f"  Estimated: {est:.0f} min with {CONCURRENT_BATCHES}x concurrency")

    # ── Process batches concurrently ──
    conn = sqlite3.connect(str(CDB_PATH))
    start_time = time.time()
    enriched_count = [0]
    master_only_count = [0]
    done_batches = [0]

    def process_batch(idx: int, batch_ids: list[int]) -> tuple[int, dict[int, list[dict]]]:
        time.sleep((idx % CONCURRENT_BATCHES) * BATCH_DELAY)
        result = fetch_batch(batch_ids, id_to_en, en_to_id)
        return (idx, result)

    with ThreadPoolExecutor(max_workers=CONCURRENT_BATCHES) as executor:
        futures = {
            executor.submit(process_batch, i, batch): i
            for i, batch in enumerate(batches)
        }

        for future in as_completed(futures):
            idx, batch_result = future.result()

            # Store results immediately
            for cid, packs in batch_result.items():
                # Delete old master-only entry
                conn.execute("DELETE FROM md_card_packs WHERE card_id=?", (cid,))
                if packs:
                    for p in packs:
                        conn.execute("""
                            INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                            VALUES (?, ?, ?, ?)
                        """, (cid, p["pack_name"], p["pack_type"], p["date_range"]))
                    enriched_count[0] += 1
                else:
                    master_only_count[0] += 1
                # Add Master Pack baseline
                conn.execute("""
                    INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
                    VALUES (?, 'Master Pack', 'master', '')
                """, (cid,))
                processed_set.add(cid)

            done_batches[0] += 1

            if done_batches[0] % 5 == 0 or done_batches[0] == total_batches:
                conn.commit()
                # Save state
                with open(STATE_FILE, "w") as f:
                    json.dump({"processed": sorted(list(processed_set))}, f)

                elapsed = time.time() - start_time
                rate = done_batches[0] / elapsed * 60 if elapsed > 0 else 0
                eta = (total_batches - done_batches[0]) / rate if rate > 0 else 0
                log(f"  Batches: {done_batches[0]}/{total_batches} "
                    f"({done_batches[0]/total_batches*100:.0f}%) | "
                    f"enriched: {enriched_count[0]} | master_only: {master_only_count[0]} | "
                    f"{rate:.0f}/min | ETA: {eta:.0f}min")

    conn.commit()
    conn.close()
    elapsed = time.time() - start_time

    # ── Summary ──
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)
    print(f"Processed: {len(processed_set)} cards in {elapsed/60:.1f} min")
    print(f"Enriched (non-Master packs): {enriched_count[0]}")
    print(f"Master Pack only: {master_only_count[0]}")

    conn = sqlite3.connect(str(CDB_PATH))
    print("\nPack type distribution:")
    for pt in ("secret", "selection", "structure", "legacy", "master", "solo", "bundle", "event"):
        cnt = conn.execute(
            "SELECT COUNT(DISTINCT card_id) FROM md_card_packs WHERE pack_type=?", (pt,)
        ).fetchone()[0]
        if cnt > 0:
            print(f"  {pt}: {cnt} cards")

    still_master = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT card_id FROM md_card_packs
            GROUP BY card_id
            HAVING COUNT(*) = 1 AND MAX(pack_type) = 'master'
        )
    """).fetchone()[0]
    total_md = conn.execute("SELECT COUNT(DISTINCT card_id) FROM md_card_packs").fetchone()[0]
    print(f"\nRemaining Master Pack only: {still_master} / {total_md}")

    conn.close()

    # Clean up state file
    if STATE_FILE.exists() and len(processed_set) >= len(need_enrich):
        STATE_FILE.unlink()
    
    log("Done!")


if __name__ == "__main__":
    main()
