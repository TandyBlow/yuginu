#!/usr/bin/env python3
"""
fetch_md_data.py - Fetch all Master Duel rarity & pack data from Yugipedia.

Strategy:
  1. YGOPRODeck API → card ID → English name mapping (1 request)
  2. Yugipedia categorymembers → all MD page titles (~28 requests)
  3. Batch query wikitext → extract rarity + pack releases (~275 requests)
  4. Store incrementally into cards.cdb (md_rarity, md_card_packs tables)

Total ~300 API requests, ~12 minutes runtime. Resumable on re-run.
"""

import json
import os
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
BATCH_SIZE = 50  # Pages per wikitext request

RARITY_MAP = {
    "Common": "N", "common": "N",
    "Rare": "R", "rare": "R",
    "Super Rare": "SR", "super rare": "SR",
    "Ultra Rare": "UR", "ultra rare": "UR",
    "UR": "UR", "SR": "SR", "R": "R", "N": "N",
}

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


def normalize_card_name(title: str) -> str:
    return re.sub(r'\s*\(Master Duel(?:\s+\w+)?\)\s*$', '', title).strip()


def classify_pack(name: str) -> str:
    if name in STRUCTURE_DECKS:
        return "structure"
    for rule_fn, ptype in PACK_TYPE_RULES:
        if rule_fn(name):
            return ptype
    return "secret"


# ── Step 1: ID → English name mapping ─────────────────────────

def build_id_en_mapping() -> tuple[dict[int, str], dict[str, int]]:
    log("Step 1: Fetching card ID -> English name from YGOPRODeck...")
    req = urllib.request.Request(YGOPRODECK_API, headers={"User-Agent": "YGONeko/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    id_to_en: dict[int, str] = {}
    en_to_id: dict[str, int] = {}
    for c in data.get("data", []):
        cid = c.get("id", 0)
        name = c.get("name", "")
        if cid and name:
            id_to_en[cid] = name
            en_to_id[name.lower()] = cid
            clean = re.sub(r'["\']', '', name).lower().strip()
            if clean != name.lower() and clean not in en_to_id:
                en_to_id[clean] = cid
    log(f"  Got {len(id_to_en)} mappings")
    return id_to_en, en_to_id


# ── Step 2: All MD page titles ─────────────────────────────────

def fetch_md_titles() -> list[str]:
    log("Step 2: Fetching all MD page titles...")
    titles: list[str] = []
    params = {
        "action": "query", "format": "json",
        "list": "categorymembers",
        "cmtitle": "Category:Yu-Gi-Oh!_Master_Duel_cards",
        "cmlimit": "500",
    }
    page = 0
    while True:
        page += 1
        data = api_req(params)
        members = data.get("query", {}).get("categorymembers", [])
        titles.extend([m["title"] for m in members])
        if page % 5 == 0:
            log(f"  Page {page}: {len(members)} titles, total: {len(titles)}")
        if "continue" in data:
            params["cmcontinue"] = data["continue"]["cmcontinue"]
            time.sleep(0.2)
        else:
            break

    card_titles = [t for t in titles if "(Master Duel)" in t and not t.startswith("Category:")]
    log(f"  Total MD pages: {len(titles)}, card pages: {len(card_titles)}")
    return card_titles


# ── Step 3: Extract data from wikitext ─────────────────────────

def extract_infobox_value(wikitext: str, field: str) -> str:
    m = re.search(rf'\|\s*{re.escape(field)}\s*=\s*([^\n|]+)', wikitext, re.IGNORECASE)
    return m.group(1).strip() if m else ""


def extract_releases(wikitext: str) -> list[dict]:
    releases = []
    section_m = re.search(
        r'==\s*Releases\s*==\s*\n(.*?)(?=\n==|\Z)',
        wikitext, re.DOTALL | re.IGNORECASE,
    )
    if not section_m:
        return releases
    section = section_m.group(1)
    table_m = re.search(
        r'\{\|\s*class="wikitable sortable".*?\n\|\}\s*',
        section, re.DOTALL,
    )
    if not table_m:
        return releases
    table = table_m.group(0)
    row_pattern = re.compile(
        r'\|\-\s*\n\|\s*(.*?)\s*\|\|\s*(.*?)\s*(?:\n|$)',
        re.DOTALL,
    )
    for m in row_pattern.finditer(table):
        date_range = m.group(1).strip()
        set_name = m.group(2).strip()
        set_name = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', set_name).strip()
        date_range = re.sub(r'\s+', ' ', date_range)
        if date_range and set_name:
            releases.append({
                "pack_name": set_name,
                "pack_type": classify_pack(set_name),
                "date_range": date_range,
            })
    return releases


def store_card(cid: int, info: dict, conn: sqlite3.Connection, now: str):
    conn.execute("""
        INSERT INTO md_rarity (card_id, rarity, status, craftable, release_date, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(card_id) DO UPDATE SET
            rarity=excluded.rarity, status=excluded.status,
            craftable=excluded.craftable, release_date=excluded.release_date,
            updated_at=excluded.updated_at
    """, (cid, info["rarity"], info["status"], info["craftable"],
          info["release_date"], now))
    conn.execute("DELETE FROM md_card_packs WHERE card_id=?", (cid,))
    for p in info["packs"]:
        conn.execute("""
            INSERT INTO md_card_packs (card_id, pack_name, pack_type, date_range)
            VALUES (?, ?, ?, ?)
        """, (cid, p["pack_name"], p["pack_type"], p["date_range"]))


# ── Step 3: Batch fetch + store ────────────────────────────────

def batch_fetch_and_store(md_titles: list[str], en_to_id: dict[str, int]) -> int:
    log(f"Step 3: Batch-fetching MD data for {len(md_titles)} pages...")
    total_batches = (len(md_titles) + BATCH_SIZE - 1) // BATCH_SIZE

    conn = sqlite3.connect(str(CDB_PATH))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stored_count = 0

    try:
        for i in range(0, len(md_titles), BATCH_SIZE):
            batch = md_titles[i:i + BATCH_SIZE]
            batch_num = i // BATCH_SIZE + 1

            params = {
                "action": "query", "format": "json",
                "prop": "revisions", "rvprop": "content",
                "titles": "|".join(batch),
            }
            try:
                data = api_req(params, timeout=30)
            except Exception as e:
                log(f"  Batch {batch_num}/{total_batches}: ERROR {e}")
                time.sleep(2)
                continue

            pages = data.get("query", {}).get("pages", {})
            batch_matched = 0

            for pid, page in pages.items():
                title = page.get("title", "")
                en_name = normalize_card_name(title)
                if not en_name:
                    continue
                cid = en_to_id.get(en_name.lower())
                if not cid:
                    continue
                revs = page.get("revisions", [])
                if not revs:
                    continue
                wikitext = revs[0].get("*", "")
                if not wikitext:
                    continue

                rarity_raw = extract_infobox_value(wikitext, "rarity")
                rarity = RARITY_MAP.get(rarity_raw, "")
                if not rarity:
                    continue

                info = {
                    "rarity": rarity,
                    "status": extract_infobox_value(wikitext, "status") or "Unlimited",
                    "craftable": 0 if extract_infobox_value(wikitext, "craftable").lower() in ("no", "false", "0") else 1,
                    "release_date": extract_infobox_value(wikitext, "release_date"),
                    "packs": extract_releases(wikitext),
                }
                store_card(cid, info, conn, now)
                stored_count += 1
                batch_matched += 1

            if batch_num % 10 == 0 or batch_num == total_batches:
                conn.commit()
                pct = batch_num / total_batches * 100
                log(f"  Batch {batch_num}/{total_batches} ({pct:.0f}%), stored: {stored_count}")
            elif batch_num == 1:
                conn.commit()
                log(f"  Batch 1/{total_batches}: {batch_matched} matched, stored: {stored_count}")

            time.sleep(0.3)

        conn.commit()
    finally:
        conn.close()

    log(f"  Total stored: {stored_count} cards")
    return stored_count


# ── Summary ────────────────────────────────────────────────────

def print_summary():
    conn = sqlite3.connect(str(CDB_PATH))
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)

    total = conn.execute("SELECT COUNT(*) FROM md_rarity").fetchone()[0]
    print(f"Cards with MD rarity: {total}")
    print("Rarity distribution:")
    for r in ("UR", "SR", "R", "N"):
        cnt = conn.execute("SELECT COUNT(*) FROM md_rarity WHERE rarity=?", (r,)).fetchone()[0]
        print(f"  {r}: {cnt}")

    cards_packs = conn.execute("SELECT COUNT(DISTINCT card_id) FROM md_card_packs").fetchone()[0]
    total_packs = conn.execute("SELECT COUNT(*) FROM md_card_packs").fetchone()[0]
    print(f"\nCards with pack data: {cards_packs}")
    print(f"Total pack entries: {total_packs}")

    print("Pack type distribution:")
    for pt in ("secret", "structure", "legacy", "master", "solo", "bundle", "reward", "event"):
        cnt = conn.execute("SELECT COUNT(*) FROM md_card_packs WHERE pack_type=?", (pt,)).fetchone()[0]
        if cnt > 0:
            print(f"  {pt}: {cnt}")

    print("\nSample cards:")
    for row in conn.execute("""
        SELECT r.card_id, r.rarity, t.name,
               (SELECT GROUP_CONCAT(p.pack_name, ' | ') FROM md_card_packs p
                WHERE p.card_id=r.card_id LIMIT 3) as packs
        FROM md_rarity r JOIN texts t ON r.card_id=t.id
        WHERE r.rarity != '' LIMIT 10
    """):
        packs_str = row[3][:120] if row[3] else "(none)"
        print(f"  [{row[1]}] {row[0]} {row[2][:30]:30s} | {packs_str}")

    no_md = conn.execute("""
        SELECT COUNT(*) FROM datas d
        WHERE d.id NOT IN (SELECT card_id FROM md_rarity WHERE rarity != '')
    """).fetchone()[0]
    print(f"\nCards NOT in MD: {no_md}")
    conn.close()
    log("Done!")


# ── Main ───────────────────────────────────────────────────────

def main():
    log("=" * 60)
    log("Master Duel Card Data Fetcher")
    log(f"CDB: {CDB_PATH}")
    log("=" * 60)

    _, en_to_id = build_id_en_mapping()
    md_titles = fetch_md_titles()
    batch_fetch_and_store(md_titles, en_to_id)
    print_summary()


if __name__ == "__main__":
    main()
