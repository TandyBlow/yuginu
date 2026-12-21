"""Per-card V2 generation status and observed effect coverage."""
import hashlib

from .card_data import NINE, NINE_NAMES

LABELS = {
    (36521307, 36521307, 0): "圆武① 送墓斩机手牌特召",
    (36521307, 36521307, 1): "圆武② 检索斩机魔陷",
    (27182739, 0, 0): "西格马① 手牌/墓地自身特召",
    (17946349, 17946349, 0): "径武① 召唤时特召墓地电子界4星",
    (85692042, 85692042, 0): "达朗贝尔① 取除2素材检索斩机卡",
    (85692042, 85692042, 3): "达朗贝尔② 解放自身特召4星斩机",
    (87804365, 0, 0): "超阶乘① 陷阱发动（超量模式）",
    (59859086, 59859086, 0): "飞溅① 墓地电子界特召",
    (61245672, 61245672, 0): "炽魂② 支付1000抽1",
    (24842059, 24842059, 0): "连环栗仔球① 解放自身无效陷阱",
    (88021907, 88021907, 4): "拉普拉斯① 超量召唤成功取除素材送墓",
    (88021907, 17946349, 1): "径武②赋予拉普拉斯的效果无效",
}

UNCOVERED = {
    36521307: [
        "①的「本回合自己只能用1只怪兽攻击」誓约未进入战斗阶段验证",
        "②检索范围仅触发超阶乘，未覆盖其他斩机魔陷",
    ],
    27182739: [
        "②作为同调素材当作调整以外怪兽未覆盖（额外无同调怪兽）",
        "①离场除外的自身效果仅观察到变素材取除去墓地；未覆盖正常离场除外路径",
        "①电子界族额外召唤限制未用非电子界额外怪兽反证",
    ],
    17946349: [
        "②赋予效果仅覆盖无效并结算，未覆盖「特殊召唤的回合1次」跨回合失效边界",
        "①只覆盖墓地4星电子界对象，未覆盖无对象/非4星/效果无效目标",
    ],
    87804365: [
        "同调展开模式未覆盖（额外无斩机同调怪兽）",
        "少于3只对象、无效效果细节、同名卡1回合1张限制未单独施压",
    ],
    85692042: [
        "①只覆盖取除2素材检索斩机卡；取除3/4素材的检索分支未覆盖",
        "②只覆盖从手牌特召径武；从墓地特召未覆盖",
        "未覆盖3素材以上超量素材数量边界",
    ],
    59859086: [
        "①复活的怪兽效果无效化仅观察状态，未尝试发动其效果确认被禁",
        "电子界族额外召唤限制未用非电子界额外怪兽反证",
    ],
    61245672: [
        "②基本分2000以下的追加效果未覆盖（实验中LP保持6000以上）",
        "①攻击力上升与连接区数量未进入战斗/伤害计算验证",
        "连接素材仅覆盖不同属性电子界组合",
    ],
    24842059: [
        "①对方陷阱发动时解放自身无效并除外未覆盖（对手场景只发动魔法/怪兽效果）",
        "②墓地自身特召需要@火灵天星额外怪兽，本额外卡组不存在该对象",
        "主要作为Link-1把径武送墓并留场，未覆盖其主动效果",
    ],
    88021907: [
        "②效果破坏代替取除素材未覆盖（无破坏效果场景）",
        "①只覆盖取除3素材并选择全部三类送墓；少取除/部分类别未覆盖",
        "对方空场时①不提供发动窗口（主路线未见发动）",
    ],
}


def _source_summary(corpus, cid):
    path = f"script/c{cid}.lua"
    doc = corpus.document(path)
    lua = corpus.load(path, "v2")
    return {
        "path": path, "format_version": doc.get("format_version"),
        "encoder_status": doc.get("status"),
        "unexplained_ids": doc.get("unexplained_ids", []),
        "function_count": len(doc.get("functions", {})),
        "source_sha256": doc["source"]["sha256"],
        "generated_sha256": hashlib.sha256(lua).hexdigest(),
        "generated_bytes": len(lua),
        "loader": "v2_sqlite_compiled",
    }


def build_support(corpus, routes):
    out = []
    for cid in NINE:
        observed = {}
        for rec in routes:
            trace = rec.get("trace") or rec
            if not trace:
                continue
            for e in trace.get("activated", []):
                if e["code"] != cid and e["desc_code"] != cid:
                    continue
                key = (e["code"], e["desc_code"], e["desc_index"])
                item = observed.setdefault(key, {
                    "code": key[0], "desc_code": key[1], "desc_index": key[2],
                    "label": LABELS.get(key, "其他/赋予效果"), "routes": []})
                if rec["name"] not in item["routes"]:
                    item["routes"].append(rec["name"])
        info = _source_summary(corpus, cid)
        info.update(
            id=cid, name=NINE_NAMES[cid],
            observed=sorted(observed.values(), key=lambda x: (x["code"], x["desc_code"], x["desc_index"])),
            uncovered=list(UNCOVERED[cid]),
            v2_complete=(info["encoder_status"] == "complete"
                         and not info["unexplained_ids"]),
        )
        out.append(info)
    return out
