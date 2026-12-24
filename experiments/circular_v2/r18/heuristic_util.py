"""Card/target/material utility helpers built from V2 features."""
from . import v2_features as VF


def choice_utility(code, ctx=None):
    """Generic card preference from V2 features and stats (no card scores)."""
    if not code:
        return 0.0
    m, f = VF.meta(code), VF.features(code)
    u = 0.0
    if m["kind"] == "monster":
        u += 0.6 * m["atk_eff"]
        u += 600.0 if f["self_ss"] else 0.0
        u += 450.0 if f["revive"] else 0.0
        u += 250.0 if f["be_material"] else 0.0
    if f["search"]:
        u += 200.0
    if f["draw"]:
        u += 180.0
    if f["place_field"]:
        u += 40.0
    if f["negate"]:
        u += 60.0
    if f["attack_restrict"]:
        u -= 150.0
    if f["ss_restrict"]:
        u -= 80.0
    if m["extra"]:
        u -= 40.0
    return u


def target_utility(code, ctx=None):
    """Deck target value: body + combo-trigger potential."""
    if not code:
        return 0.0
    m, f = VF.meta(code), VF.features(code)
    u = 0.8 * m["atk_eff"]
    if f["revive"]:
        u += 450.0
    if f["be_material"]:
        u += 150.0
    return u


def grave_utility(code, ctx=None):
    """Hand/GY target value: prefer the bigger immediate body."""
    if not code:
        return 0.0
    m = VF.meta(code)
    if m.get("xyz") or m.get("synchro") or m.get("fusion") or m.get("ritual"):
        return 0.1 * m["atk_eff"]
    return 0.9 * m["atk_eff"]


def material_utility(code, ctx=None):
    """Synchro/extra material: prefer V2 material triggers, then low ATK."""
    if not code:
        return 0.0
    m, f = VF.meta(code), VF.features(code)
    u = 0.1 * m["atk_eff"]
    if f["be_material"]:
        u += 1000.0
    return u
