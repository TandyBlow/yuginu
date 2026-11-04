"""Count records and shared source sites separately; neither is an execution count."""
import collections


def record_counts(atoms):
    sites = collections.defaultdict(list)
    without_site = 0
    for atom in atoms:
        if atom.get("site") is None:
            without_site += 1
        else:
            sites[(atom["path"], atom["site"])].append(atom["atom_type"])
    shared = [families for families in sites.values() if len(families) > 1]
    groups = collections.Counter("|".join(sorted(families)) for families in shared)
    return {"records": len(atoms), "unique_source_sites": len(sites),
            "records_without_site": without_site, "shared_source_sites": len(shared),
            "additional_records_at_shared_sites": sum(len(f) - 1 for f in shared),
            "shared_family_sets": dict(sorted(groups.items()))}
