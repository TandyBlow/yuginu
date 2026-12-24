"""CLI: compare card behavior across contexts or identity overlays."""
import argparse
import json

from . import analyze_card as ACRD
from . import analyze_deck as ADK
from . import contexts as CTX
from . import counterfactual as CF
from . import decks as DK
from . import identity as ID
from . import paths
from . import role_contexts as RC
from . import roles as RL


def compare_contexts(cid, deck_name, deck, contexts, partner=None, depth=5,
                     budget=350, choice_cap=4):
    out = {"card": int(cid), "name": ID.name(cid),
           "deck": deck_name, "contexts": {}}
    for name in contexts:
        partner_c = ACRD.resolve_card(partner) if partner else None
        res = RC.run(name, cid, deck, depth=depth, budget=budget,
                     choice_cap=choice_cap, partner=partner_c)
        summ = RC.summarize(res, cid)
        out["contexts"][name] = {
            "effective": summ.get("effective"),
            "effective_using_card": summ.get("effective_using_card"),
            "nodes": summ.get("nodes"),
            "budget_exhausted": summ.get("budget_exhausted"),
            "depth_exhausted": summ.get("depth_exhausted"),
            "metrics": summ.get("metrics"),
            "resource_vector": RC.vec_resource(res),
            "trace": summ.get("trace"),
            "evidence": summ.get("evidence"),
        }
    out["diff"] = {k: v["effective"] for k, v in out["contexts"].items()}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="compare_context")
    ap.add_argument("card")
    ap.add_argument("--deck")
    ap.add_argument("--ydk")
    ap.add_argument("--contexts", nargs="*",
                    default=["S0_lone", "S1_filler", "S2_field_body",
                             "S4_grave_self", "S5_trap_set"])
    ap.add_argument("--partner")
    ap.add_argument("--overlay", help="JSON identity overlay，如 {\"attr_id\":32}")
    ap.add_argument("--depth", type=int, default=5)
    ap.add_argument("--budget", type=int, default=350)
    ap.add_argument("--choice-cap", type=int, default=4)
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    deck_name, deck = ADK.load_any(args.deck, args.ydk)
    cid = ACRD.resolve_card(args.card)
    if args.overlay:
        ov = json.loads(args.overlay)
        out = CF.run_change(cid, deck_name, ov, deck=deck, depth=args.depth,
                            budget=args.budget, choice_cap=args.choice_cap)
    else:
        out = compare_contexts(cid, deck_name, deck, args.contexts,
                               partner=args.partner, depth=args.depth,
                               budget=args.budget, choice_cap=args.choice_cap)
    if args.json_out:
        paths.write_json(args.json_out, out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return out


if __name__ == "__main__":
    main()
