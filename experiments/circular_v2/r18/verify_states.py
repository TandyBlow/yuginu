"""P0-B: restore correctness, continuation checks, digest/dedup audits."""
import random
import time

from ..r16 import decks
from ..r16.duel import normalize_spec
from ..r16.lethal_order import order_choices as r16_order
from ..r16.policy import policy_decline
from ..r16.search_core import _deterministic, _do
from ..r16.state_hash import state_digest
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r17.real_search import GROUPS
from . import info as I
from . import ordering as O
from . import paths
from .engine import R18Context
from .verify_audit import _audit_sample


def _pick(runner, prompt, legal, obs, player, mode, rng):
    if prompt.get("player") != player:
        return _deterministic(runner, prompt, legal, policy_decline), False
    if mode == "v2":
        return _do(runner, O.order_choices(prompt, legal, obs, player, None)[0],
                   prompt)
    if mode == "r16":
        return _do(runner, r16_order(prompt, legal, obs, player, None)[0],
                   prompt)
    idx = 0 if mode == "first" else (len(legal) - 1 if mode == "last"
                                     else rng.randrange(len(legal)))
    return _do(runner, legal[idx], prompt)


def run_verify_states(min_states=1000, min_checks=10000, max_seconds=240):
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    seen = {}
    checked = set()
    prompt_cov, action_cov, group_cov = {}, {}, {}
    collisions = []
    native_seen = {}
    checks = 0
    legal_trials = 0
    restore_failures = []
    samples = []
    combos = []
    for gi, group in enumerate(GROUPS):
        for seed in (1, 7, 2, 3):
            for mode in ("v2", "first", "last", "random"):
                combos.append((group, seed, mode))
    rng = random.Random(18)
    for group, seed, mode in combos:
        if len(seen) >= min_states and checks >= min_checks:
            break
        if time.perf_counter() - t0 > max_seconds:
            break
        spec, _ = decks.build_initial_state(
            GROUPS[group][0], GROUPS[group][1], seed=seed, self_player=1)
        spec = normalize_spec(spec)
        from ..r16.turns import prefix_to_turn
        adv = prefix_to_turn(spec, player=1, corpus=corpus)
        ctx = R18Context(spec, 1, corpus=corpus, information_mode="public_info")
        r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                        prefix=adv["prefix"], stop_gc=True)
        try:
            start_t = r.state["turn_count"]
            start_p = r.state["turn_player"]
            for step in range(140):
                if r.win_info() or r.ev["kind"] != "prompt":
                    break
                if (r.state["turn_count"] != start_t or
                        r.state["turn_player"] != start_p):
                    break
                p = r.prompt()
                legal, meta = r.legal(p)
                if meta.get("blocked") or not legal:
                    break
                snap = r.snapshot2()
                obs = I.public_observation(snap, 1)
                full = state_digest(snap)
                ph = p.get("name", "")
                prompt_cov[ph] = prompt_cov.get(ph, 0) + 1
                group_cov[group] = group_cov.get(group, 0) + 1
                native = r.digest().hex()
                if native in native_seen and native_seen[native] != full:
                    if len(collisions) < 20:
                        collisions.append({"prompt": ph,
                                           "a": native_seen[native],
                                           "b": full})
                native_seen.setdefault(native, full)
                key = (group, seed, full, ph)
                if key not in seen:
                    seen[key] = {"prompt": ph, "group": group, "seed": seed,
                                 "state": full}
                if key not in checked and len(samples) < 5:
                    samples.append({"group": group, "seed": seed,
                                    "prompt": ph, "digest": full,
                                    "legal": [c["label"] for c in legal][:12]})
                if key not in checked:
                    checked.add(key)
                    cp = r.save()
                    base_digest = full
                    base_obs = I.public_digest(obs)
                    trial_choices = legal[:10]
                    for c in trial_choices:
                        entry, retry = _do(r, c, p)
                        if retry:
                            continue
                        after = state_digest(r.snapshot2())
                        after_obs = I.public_digest(
                            I.public_observation(r.snapshot2(), 1))
                        r.restore(cp)
                        back = state_digest(r.snapshot2())
                        back_obs = I.public_digest(
                            I.public_observation(r.snapshot2(), 1))
                        legal_trials += 1
                        checks += 2
                        if back != base_digest or back_obs != base_obs:
                            if len(restore_failures) < 20:
                                restore_failures.append({
                                    "prompt": ph, "label": c["label"],
                                    "expect": base_digest, "got": back})
                        action_cov[c["label"].split(":", 1)[0]] = \
                            action_cov.get(c["label"].split(":", 1)[0], 0) + 1
                    r.restore(cp)
                    r.pop(cp)
                entry, retry = _pick(r, p, legal, obs, 1, mode, rng)
                if retry or entry is None:
                    break
        except Exception as exc:
            restore_failures.append({"group": group, "seed": seed,
                                     "error": f"{type(exc).__name__}: {exc}"})
        finally:
            try:
                r.close()
            except Exception:
                pass
    out = {
        "ok": (len(seen) >= min_states and checks >= min_checks and
               not restore_failures),
        "distinct_states": len(seen),
        "continuation_checks": checks,
        "legal_choice_trials": legal_trials,
        "restore_failures": restore_failures,
        "prompt_coverage": dict(sorted(prompt_cov.items())),
        "action_coverage": dict(sorted(action_cov.items())),
        "group_states": dict(sorted(group_cov.items())),
        "native_digest_collisions": collisions,
        "sample_states": samples,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    _audit_sample(out)
    return out


def write_verification(out=None, path=None):
    out = out or run_verify_states()
    target = path or (paths.OUT / "verify_states.json")
    paths.write_json(target, out)
    return out, target


if __name__ == "__main__":
    o, p = write_verification()
    print({"ok": o["ok"], "states": o["distinct_states"],
           "checks": o["continuation_checks"], "path": paths.rel(p)})
