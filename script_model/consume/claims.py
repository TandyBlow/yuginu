"""创建点认领：变量、函数归属、span 均相符；循环一记录对应多实例。"""
from .values import EffectInstance


class ClaimMixin:
    def _claim_var(self, var, value, site):
        if not isinstance(value, EffectInstance) or site.path != self.path:
            return
        short = site.fn.rsplit(".", 1)[-1] if site.fn else ""
        for candidate in (var, f"{var}@{short}"):
            rec = self.records.get(candidate)
            if not rec or (rec.get("span") is not None and rec["span"] != site.span):
                continue
            owner = candidate.rsplit("@", 1)[1] if "@" in candidate else "initial_effect"
            if short and short != owner:
                continue
            if candidate not in self.claimed:
                self.claimed[candidate] = {"effect": value.id, "effects": [],
                                            "site": site.to_json()}
            if value.id not in self.claimed[candidate]["effects"]:
                self.claimed[candidate]["effects"].append(value.id)

    def claim_for(self, node_id):
        return self.claimed.get(node_id)
