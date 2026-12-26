from experiments.circular_v2.r258 import env_table as ET


def test_card_support_generic_resources():
    assert ET.card_support(14558127, {14558127: 3, 89631139: 37}) is True
    assert ET.card_support(38339996, {38339996: 3, 89631139: 37}) is False
    assert ET.card_support(38339996, {38339996: 3, 37617348: 1,
                                      89631139: 36}) is True


def test_deck_metrics_exact_p_have_and_sampled_rates():
    table = {"envs": {"e": {"cards": {
        "14558127": {"cid": 14558127, "P_legal_route": 0.5,
                     "resolve_rate": 0.8, "impact_rate": 0.25}},
        "versions": {}}}}
    dm = ET.deck_metrics({14558127: 3, 89631139: 37}, table, "e")
    p = dm["P_have_any_handtrap"]
    assert p["denominator"] == 658008
    row = dm["handtrap_cards"]["14558127"]
    assert row["P_have"]["numerator"] == p["numerator"]
    assert abs(row["P_legal_sampled"] - p["probability"] * 0.5) < 1e-12
    assert abs(row["P_resolve_sampled"] -
               p["probability"] * 0.5 * 0.8) < 1e-12
    assert abs(row["P_impact_sampled"] -
               p["probability"] * 0.5 * 0.25) < 1e-12
    assert abs(dm["P_legal_any_measured"]["probability"] -
               p["probability"] * 0.5) < 1e-12
    assert abs(dm["P_impact_any_measured"]["probability"] -
               p["probability"] * 0.5 * 0.25) < 1e-12
    assert dm["legal_cards"] == [14558127]
    assert dm["impact_cards"] == [14558127]
