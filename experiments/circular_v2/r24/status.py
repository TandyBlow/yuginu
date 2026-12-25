"""Multi-dimensional result status taxonomy (R24 P0-C).

A case can carry several independent dimensions at once.  Search
completeness is never merged into a proof of absence.
"""
STATUSES = (
    "verified_positive", "abstract_positive", "verified_negative",
    "bounded_negative", "unknown", "budget_exhausted",
    "semantic_unsupported", "engine_error", "disputed",
)

ENGINE_LEVELS = ("V0", "V1", "V2", "V3", "V4", "V5")


def classify(abstract=None, engine_level=None, engine_negative=False,
             search="bounded", semantic="ok", disputed=False, error=None):
    """Return independent dimensions and the derived status list."""
    dims = {
        "abstract": abstract or "unknown",
        "engine_level": engine_level or "none",
        "engine_negative": bool(engine_negative),
        "search": search,
        "semantic": semantic,
        "disputed": bool(disputed),
        "engine_error": bool(error),
    }
    out = []
    if error:
        out.append("engine_error")
    if semantic in ("unsupported", "missing"):
        out.append("semantic_unsupported")
    if search in ("budget_exhausted", "depth_exhausted"):
        out.append("budget_exhausted")
    if abstract == "positive":
        if engine_level in ("V4", "V5"):
            out.append("verified_positive")
        else:
            out.append("abstract_positive")
    elif abstract == "negative":
        if engine_negative:
            out.append("verified_negative")
        elif search == "complete":
            out.append("bounded_negative")
        else:
            out.append("unknown")
    else:
        out.append("unknown")
    if disputed:
        out.append("disputed")
    dims["verified_positive"] = "verified_positive" in out
    dims["proof_negative"] = "verified_negative" in out or \
        "bounded_negative" in out
    return {"dimensions": dims, "statuses": out}


def from_search(res, abstract_positive=None, semantic="ok"):
    """Classify a solver result dict."""
    if abstract_positive is None:
        abstract_positive = bool(res.get("effective"))
    truncated = res.get("truncated") or {}
    if truncated.get("budget"):
        search = "budget_exhausted"
    elif truncated.get("depth"):
        search = "depth_exhausted"
    else:
        search = "complete"
    return classify(abstract="positive" if abstract_positive else "negative",
                    search=search, semantic=semantic)


def unknown_reason(dims):
    """Human-readable reason for the unknown component."""
    reasons = []
    if dims.get("search") in ("budget_exhausted", "depth_exhausted"):
        reasons.append("search_" + dims["search"])
    if dims.get("semantic") == "unsupported":
        reasons.append("semantic_unsupported")
    if dims.get("engine_error"):
        reasons.append("engine_error")
    return reasons
