"""R17 P0 engine-init decomposition and low-risk optimization ablations."""
import argparse
import json
import statistics
import time
from pathlib import Path

from script_model.engine.corpus import Corpus, sha
from script_model.engine import corpus as corp_mod
from script_model.engine.ffi import Core
from ..native_duel import DuelSession
from ..scenarios import make_scenario
from ..r16.battle_cases import make_spec, card
from ..r16.battle_scenarios import BE, turn2
from ..r16 import decks
from ..r16.duel import make_runner
from ..r16.battle_runner import policy_basic
from .arena import (ArenaSession, ArenaRunner, ArenaHandle, default_arena_dll,
                    bind_arena, DEFAULT_RESERVE)

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "experiments/circular_v2/r17_results"


def ms(x):
    return round(x * 1000.0, 3)


def timed(fn, n=3):
    vals = []
    out = None
    for _ in range(n):
        t = time.perf_counter()
        out = fn()
        vals.append(time.perf_counter() - t)
    return out, {"median_ms": ms(statistics.median(vals)),
                 "min_ms": ms(min(vals)), "all_ms": [ms(v) for v in vals]}


def corpus_breakdown():
    engine, root = corp_mod.ENGINE, corp_mod.ROOT
    zip_path = engine / "Data/script.zip"
    dll = engine / "MDPro3_Data/Plugins/x86_64/ocgcore.dll"
    cdb = root / "cards.cdb"
    out = {}
    for key, path in (("sha_dll", dll), ("sha_cdb", cdb),
                      ("sha_zip", zip_path)):
        t = time.perf_counter(); sha(path); out[key + "_ms"] = ms(time.perf_counter() - t)
    t = time.perf_counter()
    import zipfile
    z = zipfile.ZipFile(zip_path)
    out["zip_open_ms"] = ms(time.perf_counter() - t)
    import sqlite3
    t = time.perf_counter()
    db = sqlite3.connect(f"file:{root / 'script_model/_out/v2.sqlite3'}?mode=ro",
                         uri=True)
    out["sqlite_connect_ms"] = ms(time.perf_counter() - t)
    baseline = json.loads((root / "script_model/docs/consume/baseline.json")
                          .read_text(encoding="utf-8"))
    libs = {}
    t_all = time.perf_counter()
    for path in baseline["libs_sha256"]:
        t = time.perf_counter()
        row = db.execute("select json from v2_script where path=?",
                         (path,)).fetchone()
        d = json.loads(row[0])
        raw = z.read(path)
        import hashlib
        actual = hashlib.sha256(raw).hexdigest()
        assert d["source"]["sha256"] == actual
        libs[path] = ms(time.perf_counter() - t)
    out["baseline_libs_ms"] = ms(time.perf_counter() - t_all)
    out["baseline_libs_each_ms"] = libs
    db.close(); z.close()
    _, fresh = timed(lambda: Corpus(), 2)
    out["corpus_construct"] = fresh
    return out


class TimedSession(DuelSession):
    def _make_core(self, loader):
        t = time.perf_counter()
        core = Core(self.corpus.dll, self.corpus.cdb, loader)
        self.t_core = time.perf_counter() - t
        return core

    def _start_duel(self):
        t = time.perf_counter()
        self.core.create(self.spec["seed"])
        self.t_create = time.perf_counter() - t
        t = time.perf_counter()
        self.core.load("sm_setup.lua")
        self.t_load = time.perf_counter() - t
        t = time.perf_counter()
        self.core.dll.start_duel(self.core.duel, 5 << 16)
        self.t_start = time.perf_counter() - t


class TimedArenaSession(ArenaSession):
    def _make_core(self, loader):
        t = time.perf_counter()
        core = Core(self.arena_dll, self.corpus.cdb, loader)
        bind_arena(core.dll)
        self.t_core = time.perf_counter() - t
        return core

    def _start_duel(self):
        d = self.core.dll
        t = time.perf_counter()
        if self.arena is None:
            self.arena = ArenaHandle(d, self.reserve_bytes)
        self.t_arena = time.perf_counter() - t
        t = time.perf_counter()
        duel = d.create_duel_arena(int(self.spec["seed"]), self.arena.id)
        if not duel:
            raise RuntimeError("create_duel_arena returned null")
        self.core.duel = duel
        self.t_create = time.perf_counter() - t
        t = time.perf_counter()
        for p in (0, 1):
            d.set_player_info(duel, p, 8000, 0, 0)
        self.core.load("sm_setup.lua")
        self.t_load = time.perf_counter() - t
        t = time.perf_counter()
        if self.stop_gc:
            d.duel_lua_gc(duel, 0)
        self.t_gc = time.perf_counter() - t
        t = time.perf_counter()
        d.start_duel(duel, 5 << 16)
        self.t_start = time.perf_counter() - t


def session_phases(corpus, label, spec, cls, arena_dll=None):
    kwargs = dict(corpus=corpus, extended=True)
    if arena_dll is not None:
        kwargs["arena_dll"] = arena_dll
    t_all = time.perf_counter()
    s = cls(spec, **kwargs)
    total = time.perf_counter() - t_all
    t = time.perf_counter()
    ev = s.advance()
    adv = time.perf_counter() - t
    out = {
        "total_ms": ms(total), "core_ms": ms(s.t_core),
        "create_ms": ms(s.t_create), "load_sm_setup_ms": ms(s.t_load),
        "start_duel_ms": ms(s.t_start), "first_advance_ms": ms(adv),
        "scripts_loaded": len(s.loaded_scripts),
        "script_sources": _sources(s),
    }
    if hasattr(s, "t_gc"):
        out["gc_stop_ms"] = ms(s.t_gc)
        out["arena_create_ms"] = ms(s.t_arena)
    t = time.perf_counter()
    s.close()
    out["close_ms"] = ms(time.perf_counter() - t)
    return out


def _sources(session):
    counts = {}
    for rec in session.script_records:
        counts[rec["source"]] = counts.get(rec["source"], 0) + 1
    return counts


def runner_init_ablation(corpus, specs):
    out = {}
    for name, spec in specs.items():
        for label, fn in (
            ("runner_fresh_corpus", lambda: make_runner(spec, extended=True)),
            ("runner_shared_corpus", lambda: make_runner(spec, corpus=corpus, extended=True)),
            ("arena_fresh_corpus", lambda: ArenaRunner(spec, extended=True)),
            ("arena_shared_corpus", lambda: ArenaRunner(spec, corpus=corpus, extended=True)),
            ("arena_shared_gc_on", lambda: ArenaRunner(spec, corpus=corpus, extended=True, stop_gc=False)),
        ):
            ts = []
            for _ in range(3):
                t = time.perf_counter()
                r = fn()
                ts.append(time.perf_counter() - t)
                r.close()
            out[f"{name}.{label}"] = {"median_ms": ms(statistics.median(ts)),
                                      "all_ms": [ms(x) for x in ts]}
    # cold V2 emission vs hot shared cache on one fresh corpus
    fresh = Corpus()
    spec40 = specs["real_40_zhanji"]
    t = time.perf_counter(); r = make_runner(spec40, corpus=fresh, extended=True); cold = time.perf_counter() - t; r.close()
    t = time.perf_counter(); r = make_runner(spec40, corpus=fresh, extended=True); hot = time.perf_counter() - t; r.close()
    out["v2_emit_cache_ablation"] = {"first_40_card_ms": ms(cold),
                                     "second_40_card_ms": ms(hot)}
    fresh.close()
    return out


def step_ablation(corpus, spec, prefix):
    out = {}
    for label, kw in (
        ("arena_history", dict(store_history=True, stop_gc=True)),
        ("arena_no_history", dict(store_history=False, stop_gc=True)),
        ("arena_gc_on", dict(store_history=True, stop_gc=False)),
    ):
        r = ArenaRunner(spec, corpus=corpus, extended=True, prefix=prefix, **kw)
        n = 0
        t = time.perf_counter()
        for _ in range(60):
            if r.win_info() or not r.at_prompt():
                break
            p = r.prompt(); legal, _ = r.legal(p)
            if not legal:
                break
            c = policy_basic(r, p, legal, attack=True) or legal[0]
            r.respond(c); n += 1
        out[label] = {"steps": n, "ms_per_step": round(ms(time.perf_counter() - t) / max(1, n), 3)}
        r.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DIR / "audit_engine.json"))
    args = ap.parse_args()
    t0 = time.perf_counter()
    corpus = Corpus()
    out = {"schema": "r17_engine_audit_v1", "corpus_breakdown": corpus_breakdown(),
           "dlls": {"original": str(corpus.dll), "arena": str(default_arena_dll())}}
    spec3 = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    pre3 = turn2(spec3)
    spec_empty = make_spec(hand=[], deck=[], extra=[], opp_hand=[],
                           opp_deck=[], opp_extra=[], draw_count=0,
                           opp_draw_count=0, start_count=0)
    spec9 = make_scenario("base")
    spec40, _ = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/原神.ydk",
        "experiments/circular_v2/r5_decks/耀圣.ydk", seed=7, self_player=1)
    specs = {
        "empty": spec_empty, "nine_card": spec9, "three_be": spec3,
        "real_40_zhanji": spec40,
    }
    phases = {}
    for name, spec in specs.items():
        phases[name] = {
            "original_v2": session_phases(corpus, name, spec, TimedSession),
            "arena_v2": session_phases(corpus, name, spec, TimedArenaSession,
                                       default_arena_dll()),
            "original_lua": session_phases(corpus, name, spec,
                                           type("L", (TimedSession,), {"__init__": lambda self, sp, **kw: TimedSession.__init__(self, sp, **{**kw, "mode": "lua"})})),
        }
    out["session_phases"] = phases
    out["runner_init_ablations"] = runner_init_ablation(corpus, specs)
    out["step_ablations"] = step_ablation(corpus, spec3, pre3)
    out["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
