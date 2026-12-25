"""Negative-control engine probes (forbidden legal actions)."""
NEGATIVE_CONTROLS = [
    {"label": "heavy_no_valid_target", "card": 92895501,
     "setup": {"hand": [92895501], "mzone": [47960073]},
     "must_not_contain": "activate:c92895501",
     "basis": "e1 requires a non-Machine VS monster on field; 47960073 is "
              "a K9 Machine, not VS"},
    {"label": "bonfire_no_pyro_target", "card": 85106525,
     "setup": {"hand": [85106525], "deck": [40044918]},
     "must_not_contain": "activate:c85106525",
     "basis": "no Pyro <=4 target in deck (40044918 is Warrior)"},
    {"label": "coffin_in_hand", "card": 2463794,
     "setup": {"hand": [2463794]},
     "must_not_contain": "activate:c2463794",
     "basis": "Link-1 extra deck monster cannot activate e1 from hand"},
]
