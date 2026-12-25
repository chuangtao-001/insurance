"""检索父块去重重排序的单元测试（纯函数，不连 Milvus/数据库）"""

from app.common.retrieval import dedupe_and_reorder


class TestDedupeAndReorder:

    def test_dedupe_preserves_order(self):
        """P3,P1,P3,P2 → P3,P1,P2（dict.fromkeys 保序去重）"""
        parent_ids = ["P3", "P1", "P3", "P2"]
        parent_id_dict = {
            "P1": "chunk-1",
            "P2": "chunk-2",
            "P3": "chunk-3",
        }
        result = dedupe_and_reorder(parent_ids, parent_id_dict)
        assert result == ["chunk-3", "chunk-1", "chunk-2"]

    def test_reorder_by_recall_order(self):
        """即使字典顺序不同，也按召回顺序重建（SQL IN 不保序）"""
        parent_ids = ["P2", "P1"]
        # 字典故意用不同顺序插入，模拟 SQL IN 返回乱序
        parent_id_dict = {"P1": "chunk-1", "P2": "chunk-2"}
        result = dedupe_and_reorder(parent_ids, parent_id_dict)
        assert result == ["chunk-2", "chunk-1"]

    def test_orphan_id_skipped(self):
        """查不到的 parent_id（脏数据）被跳过，不产生 None"""
        parent_ids = ["P1", "P-orphan", "P2"]
        parent_id_dict = {"P1": "chunk-1", "P2": "chunk-2"}
        result = dedupe_and_reorder(parent_ids, parent_id_dict)
        assert result == ["chunk-1", "chunk-2"]

    def test_empty_returns_empty(self):
        """空列表返回空列表"""
        assert dedupe_and_reorder([], {}) == []

    def test_no_duplicates_keeps_order(self):
        """无重复时保持原顺序"""
        parent_ids = ["P1", "P2", "P3"]
        parent_id_dict = {"P1": 1, "P2": 2, "P3": 3}
        assert dedupe_and_reorder(parent_ids, parent_id_dict) == [1, 2, 3]
