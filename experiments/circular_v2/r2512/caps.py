"""R25.12 capability predicates extending R25.11.2 factual predicates."""
from experiments.circular_v2.r25112 import capabilities as C12
from experiments.circular_v2.r2512 import constants as K


def evaluate(pool, st, opts=None):
    caps = set(C12.evaluate(pool, st, opts))
    steps = st.get("steps") or []
    for s in steps:
        if str(s.get("op") or "").startswith("contact_fusion") and \
                int(s.get("target") or 0) == K.NECROQUIP:
            caps.add("contact_fusion_used")
            caps.add("necroquip_line_used")
    if int(st.get("field", {}).get(K.NECROQUIP, 0)) > 0:
        caps.add("necroquip_field")
    mats = ((st.get("flags") or {}).get("xyz_mats") or {}).get(
        str(K.CAESAR)) or []
    if K.NECROQUIP in [int(x) for x in mats]:
        caps.add("necroquip_caesar")
    if "caesar_2mat" in caps and "necroquip_caesar" in caps:
        caps.add("effective_terminal_necroquip_caesar")
    return sorted(caps)
