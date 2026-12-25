"""检索相关的纯函数（不依赖 Milvus / 数据库，便于单元测试）"""


def dedupe_and_reorder(
    parent_ids: list[str],
    parent_id_dict: dict[str, object],
) -> list[object]:
    """按召回顺序去重并重建父块列表（纯函数，便于单元测试）

    说明：SQL 的 IN 查询不保证返回顺序，因此需要先按召回顺序（parent_ids）
    去重（dict.fromkeys 保序），再据此从字典中取回父块，恢复原始排名顺序。
    查不到的 parent_id 会被跳过（返回 None 属于脏数据，不应影响其他块）。

    Args:
        parent_ids: 召回的父块 id 列表（可能重复，例如 [P3, P1, P3, P2]）
        parent_id_dict: parent_id -> 父块 的映射
    Returns:
        去重且按召回顺序排列的父块列表，例如 [P3, P1, P2]
    """
    deduped = list(dict.fromkeys(parent_ids))
    return [
        parent_id_dict[pid]
        for pid in deduped
        if pid in parent_id_dict
    ]
