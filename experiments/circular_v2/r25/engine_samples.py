"""Run R6 controlled-engine probes into R25 results (no R6 overwrite)."""
import time

from experiments.circular_v2.r6.card_overlay import make_overlay_corpus
from experiments.circular_v2.r6.core import root_path
from experiments.circular_v2.r6.fulfillment_elf_base import run_elf_base_fulfillment
from experiments.circular_v2.r6.fulfillment_elf_lower import run_elf_lower_fulfillment
from experiments.circular_v2.r6.fulfillment_math import run_math_fulfillment

from . import paths


def _flat_checks(rec):
    if isinstance(rec, list):
        return [{"id": x.get("id"), "checks": x.get("checks"),
                 "activations": x.get("activations"),
                 "core_errors": x.get("core_errors")} for x in rec]
    if not isinstance(rec, dict):
        return []
    out = [{"id": rec.get("id"), "checks": rec.get("checks"),
            "activations": rec.get("activations"),
            "core_errors": rec.get("core_errors")}]
    for key in ("first", "second", "summon_chain", "granted_negate",
                "second_use_same_turn"):
        if isinstance(rec.get(key), dict):
            out.append({"id": rec.get("id") + ":" + key,
                        "checks": rec.get(key).get("checks"),
                        "chain_negated": rec.get(key).get("chain_negated"),
                        "chain_disabled": rec.get(key).get("chain_disabled"),
                        "chain_offers": rec.get(key).get("chain_offers")})
    return out


def run():
    t0 = time.perf_counter()
    root = root_path()
    corpus = make_overlay_corpus(root=root)
    try:
        math = run_math_fulfillment(root, corpus)
        elf_base = run_elf_base_fulfillment(root, corpus)
        elf_lower = run_elf_lower_fulfillment(root, corpus)
    finally:
        corpus.close()
    z = {
        "schema": "r25_engine_samples_zhanji_v1",
        "source": "R6 controlled reconstructed engine probes (ocgcore)",
        "math": {k: _flat_checks(v) for k, v in math.items()},
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    y = {
        "schema": "r25_engine_samples_yaosheng_v1",
        "source": "R6 controlled reconstructed engine probes (ocgcore)",
        "elf_base": {k: _flat_checks(v) for k, v in elf_base.items()},
        "elf_lower": {k: _flat_checks(v) for k, v in elf_lower.items()},
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    paths.write_json(paths.OUT / "engine_samples_zhanji.json", z)
    paths.write_json(paths.OUT / "engine_samples_yaosheng.json", y)
    return {"zhanji": z, "yaosheng": y}


if __name__ == "__main__":
    d = run()
    print("zhanji keys", list(d["zhanji"]["math"].keys()))
    print("yaosheng keys", list(d["yaosheng"]["elf_base"].keys()),
          list(d["yaosheng"]["elf_lower"].keys()))
    print("elapsed", d["zhanji"]["elapsed_s"])
