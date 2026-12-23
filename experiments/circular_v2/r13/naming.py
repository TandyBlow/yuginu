"""Card display-name helper."""
from .common import card_name


def _name(cid):
    if cid is None:
        return "?"
    if isinstance(cid, str):
        return cid
    try:
        return "%s(%s)" % (card_name(int(cid)), cid)
    except Exception:
        return str(cid)


