"""R11 tests: stored real endboard prefix replay and full state restore."""
import json

from experiments.circular_v2.r8.goalcheck import snapshot_summary
from experiments.circular_v2.r11 import common, interference as IF, semantics_r11
from experiments.circular_v2.r11 import snapshot_r11 as S11


def _records():
    p = common.OUT / "endboards" / "endboards_E.jsonl"
    return [json.loads(x) for x in
            p.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_real_endboard_prefix_replay_restores_opponent_main():
    semantics_r11.apply()
    rec = _records()[0]
    assert rec["kind"] == "real_opening_endboard"
    assert rec["action_count"] >= 1 and rec["plan_steps"]
    assert rec["initial_full_deck_order"]
    rp = IF.replay(rec)
    try:
        assert rp["ok"], rp.get("reason")
        p = rp["ev"]["prompt"]
        assert p["name"] == "SELECT_IDLECMD"
        assert p.get("player") == 1
        snap = rp["snap"]
        assert snap["turn_player"] == 1
        state = S11.full_state(snap)
        assert state["zones"]["0"]["mzone"]
        assert len(state["zones"]["1"]["hand"]) == len(rec["initial_opp_hand"])
        assert "deck_order" in state and "unsupported" in state
        summ = snapshot_summary(snap, 0)
        assert summ["field_codes"] == rec["features"]["field_codes"]
        assert summ["faceup_szone"] == rec["features"]["faceup_szone_codes"]
    finally:
        session = rp.get("session")
        if session is not None:
            session.close()
        if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
            rp["corpus"].close()


def test_targeted_endboard_records_are_real():
    p = common.OUT / "endboards" / "endboards_T.json"
    if not p.exists():
        return
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["count"] >= 1
    recs = [json.loads(x) for x in
            (common.OUT / "endboards" / "endboards_T.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    assert all(r["kind"] == "real_opening_endboard" for r in recs)
    assert all(r["restore"]["method"] == "prefix_replay" for r in recs)
