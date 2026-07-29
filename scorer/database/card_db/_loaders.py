"""_loaders — 由 card_db.py 拆出"""


def _impl_resolve_alias(self, card_id: int):
    cur = self.conn.execute("SELECT alias FROM datas WHERE id=?", (card_id,))
    row = cur.fetchone()
    if row and row[0] != 0:
        return row[0]
    return card_id


def _impl_get_card_raw(self, card_id: int):
    """根据卡号获取卡片原始数据"""
    cur = self.conn.execute(
        "SELECT d.id, d.ot, d.alias, d.setcode, d.type, d.atk, d.def, "
        "d.level, d.race, d.attribute, d.category, "
        "t.name, t.desc, t.str1 "
        "FROM datas d LEFT JOIN texts t ON d.id=t.id "
        "WHERE d.id=?", (card_id,)
    )
    row = cur.fetchone()
    if not row:
        return None
    return RawCardData(
        id=row[0], ot=row[1], alias=row[2], setcode=row[3],
        type_val=row[4], atk_raw=row[5], def_raw=row[6],
        level_raw=row[7], race=row[8], attribute=row[9],
        category=row[10], name=row[11] or "", desc=row[12] or "",
        pendulum_effect=row[13] or ""
    )


def _impl_get_archetypes(self, setcode: int):
    """从 setcode 查询字段名集合"""
    archetypes = set()
    codes = self.string_table.get_setnames()
    for sc, name in codes.items():
        if setcode & sc:
            archetypes.add(name)
    return archetypes


def _impl_get_card(self, card_id: int):
    """获取卡片（含别名解析+缓存）"""
    card_id = self.resolve_alias(card_id)
    if card_id in self._cache:
        return self._cache[card_id]
    
    card = self._load_card(card_id)
    if card:
        self._cache[card_id] = card
    return card


def _impl__load_card(self, card_id: int):
    cur = self.conn.execute(
        "SELECT d.id, d.ot, d.alias, d.setcode, d.type, d.atk, d.def, "
        "d.level, d.race, d.attribute, d.category, "
        "t.name, t.desc, t.str1 "
        "FROM datas d LEFT JOIN texts t ON d.id=t.id "
        "WHERE d.id=?",
        (card_id,)
    )
    row = cur.fetchone()
    if not row:
        return None
    
    type_val = row[4]
    atk_raw = row[5]
    def_raw = row[6]
    level_raw = row[7]
    race_code = row[8]
    attr_code = row[9]
    name = row[11] or ""
    desc = row[12] or ""
    pend_effect = row[13] or ""
    
    return self._build_card(
        card_id, name, type_val, atk_raw, def_raw, level_raw,
        race_code, attr_code, desc, pend_effect, row[3]  # setcode
    )


def _impl_get_card_by_name(self, name: str):
    """根据卡名查找卡片"""
    cur = self.conn.execute(
        "SELECT d.id FROM datas d JOIN texts t ON d.id=t.id WHERE t.name=?",
        (name,)
    )
    row = cur.fetchone()
    if row:
        return self.get_card(row[0])
    return None


def _impl_load_deck(self, deck_path: str):
    """
    加载卡组文件（YDK格式或每行一个卡号）
    返回 Card 对象列表
    """
    cards = []
    with open(deck_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("!"):
                continue
            try:
                card_id = int(line)
                card = self.get_card(card_id)
                if card:
                    cards.append(card)
            except ValueError:
                # 可能是卡名，跳过
                pass
    return cards


def _impl_load_deck_by_names(self, names: list[str]):
    """根据卡名列表加载卡组"""
    cards = []
    for name in names:
        card = self.get_card_by_name(name)
        if card:
            cards.append(card)
    return cards


def _impl_get_all_cards(self):
    """获取数据库中全部卡片（慎用，约 14000+ 张）。

    适合需要全量遍历的场景。返回 Card 对象列表。
    """
    cur = self.conn.execute("SELECT id FROM datas ORDER BY id")
    cards = []
    for row in cur:
        card = self.get_card(row[0])
        if card:
            cards.append(card)
    return cards
