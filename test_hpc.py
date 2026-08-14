"""Minimal test - just test Pool creation + 1 generation"""
import sys, os, pickle, time, random, io
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from model.card import Card

_worker_cards = {}
def _init_worker(pkl):
    global _worker_cards
    with open(pkl, 'rb') as f:
        _worker_cards = pickle.load(f)

def _score_one(card_ids):
    global _worker_cards
    from scoring.aggregator import score_deck
    deck = [_worker_cards[cid] for cid in card_ids if cid in _worker_cards]
    result = score_deck(deck)
    return result['deck_total']

base = os.path.dirname(os.path.abspath(__file__))
cards_pkl = os.path.join(base, 'precomputed_cards_cards.pkl')

print("Loading cards...")
t0 = time.time()
with open(cards_pkl, 'rb') as f:
    all_cards = pickle.load(f)
print(f"  {len(all_cards)} cards ({time.time()-t0:.1f}s)")

# Load pool
pool_pkl = os.path.join(base, 'digital_bug_pool_py36.pkl')
if os.path.exists(pool_pkl):
    with open(pool_pkl, 'rb') as f:
        pool_data = pickle.load(f)
else:
    pool_pkl = os.path.join(base, 'digital_bug_pool.pkl')
    with open(pool_pkl, 'rb') as f:
        pool_data = pickle.load(f)

main_pool = pool_data['main_pool']
extra_pool = pool_data['extra_pool']
print(f"Pool: {len(main_pool)} main, {len(extra_pool)} extra")

# Fixed cards
fixed_main = [32465539, 32465539, 68950538, 94344242, 83048208,
              19301729, 19301729, 19301729, 47185546, 86643777, 10971759]
fixed_extra = [85004150, 58600555, 12615446]

fixed_main_cards = [all_cards[cid] for cid in fixed_main if cid in all_cards]
fixed_extra_cards = [all_cards[cid] for cid in fixed_extra if cid in all_cards]

# Build 5 random test decks
print("\nBuilding 5 test decks...")
test_decks = []
for _ in range(5):
    main = list(fixed_main_cards)
    extra = list(fixed_extra_cards)
    while len(main) < 40:
        c = random.choice(main_pool)
        if sum(1 for x in main if x.id == c.id) < 3:
            main.append(c)
    while len(extra) < 15:
        c = random.choice(extra_pool)
        if sum(1 for x in extra if x.id == c.id) < 3:
            extra.append(c)
    test_decks.append([c.id for c in main + extra])

print(f"\n=== Test 1: Create Pool with 2 workers ===")
t0 = time.time()
pool = Pool(processes=2, initializer=_init_worker, initargs=(cards_pkl,))
print(f"  Pool created in {time.time()-t0:.1f}s")

print(f"\n=== Test 2: Score 1 deck ===")
t0 = time.time()
result = pool.map(_score_one, [test_decks[0]])
print(f"  Score: {result[0]:.1f} in {time.time()-t0:.1f}s")

print(f"\n=== Test 3: Score 5 decks ===")
t0 = time.time()
results = pool.map(_score_one, test_decks)
print(f"  Scores: {[f'{r:.1f}' for r in results]} in {time.time()-t0:.1f}s")

pool.close()
pool.join()
print("\nDone!")
