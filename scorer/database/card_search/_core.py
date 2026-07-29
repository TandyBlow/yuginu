"""_core — 由 card_search.py 拆出"""


from __future__ import annotations
import sqlite3
from ._criteria import CardSearchCriteria
from ._filters_a import _apply_name_type_filters, _apply_attribute_level_filters, _apply_atk_effect_filters
from ._filters_b import _apply_rarity_pack_filters, _apply_flag_setcode_filters

def search_cards(conn: sqlite3.Connection, criteria: CardSearchCriteria) -> list[int]:
    """使用 SQL 高效筛选卡片 ID 列表。

    Args:
        conn: SQLite 连接
        criteria: 搜索条件

    Returns:
        匹配的 card_id 列表（已去重，按条件排序）
    """
    wheres: list[str] = []
    params: list = []
    from_clause = "FROM datas d LEFT JOIN texts t ON d.id=t.id"
    joins: list[str] = []
    select_cols: list[str] = ["DISTINCT d.id"]

    _apply_name_type_filters(wheres, params, joins, criteria)

    _apply_attribute_level_filters(wheres, params, joins, criteria)

    _apply_atk_effect_filters(wheres, params, joins, criteria)



    _apply_rarity_pack_filters(wheres, params, joins, criteria)

    _apply_flag_setcode_filters(wheres, params, joins, criteria)

    # ── 构建 SQL ──
    from_sql = from_clause
    for j in joins:
        from_sql += " " + j

    where_sql = ""
    if wheres:
        where_sql = "WHERE " + " AND ".join(wheres)

    # 排序
    order_sql = ""
    if criteria.order_by:
        col = criteria.order_by
        col_map = {
            "name": "t.name",
            "atk": "d.atk",
            "level": "(d.level & 0xFF)",
            "id": "d.id",
        }
        order_col = col_map.get(col, "d.id")
        direction = "DESC" if criteria.order_desc else "ASC"
        order_sql = f" ORDER BY {order_col} {direction}"

    limit_sql = ""
    if criteria.limit > 0:
        limit_sql = f" LIMIT {criteria.limit}"
        if criteria.offset > 0:
            limit_sql += f" OFFSET {criteria.offset}"
    elif criteria.limit == 0:
        # limit=0 表示无限制，返回全部匹配结果
        pass
    else:
        # 默认 limit
        limit_sql = f" LIMIT {criteria.limit if criteria.limit > 0 else 100}"

    sql = f"SELECT {', '.join(select_cols)} {from_sql} {where_sql}{order_sql}{limit_sql}"

    try:
        cur = conn.execute(sql, params)
        return [row[0] for row in cur.fetchall()]
    except sqlite3.OperationalError as e:
        # 如果 SQL 失败，打印调试信息并返回空
        import sys
        print(f"[card_search] SQL error: {e}", file=sys.stderr)
        print(f"[card_search] SQL: {sql}", file=sys.stderr)
        print(f"[card_search] Params: {params}", file=sys.stderr)
        return []
