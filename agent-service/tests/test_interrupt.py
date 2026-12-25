"""方案保存 interrupt 决策逻辑的单元测试（纯函数，不连大模型/数据库）

覆盖清单 B2 的考点：只有用户明确 approve 才保存；reject/未确认不保存；重复确认幂等。
"""

from app.agents.decisions import decide_plan_save


class TestDecidePlanSave:

    def test_approve_saves(self):
        """用户 approve → 保存成功"""
        result = decide_plan_save({"action": "approve"}, user_id=1, plan={"name": "方案"})
        assert result["saved"] is True
        assert result["user_id"] == 1
        assert result["plan"] == {"name": "方案"}

    def test_reject_not_saved(self):
        """用户 reject → 不保存，带原因"""
        result = decide_plan_save(
            {"action": "reject", "reject_reason": "预算超了"},
            user_id=1,
            plan={"name": "方案"},
        )
        assert result["saved"] is False
        assert "预算超了" in result["message"]

    def test_none_decision_not_saved(self):
        """无决策（中断未答复）→ 不保存"""
        result = decide_plan_save(None, user_id=1, plan={"name": "方案"})
        assert result["saved"] is False
        assert "未确认" in result["message"]

    def test_unknown_action_not_saved(self):
        """未知 action（非 approve）→ 不保存"""
        result = decide_plan_save({"action": "hack"}, user_id=1, plan={"name": "方案"})
        assert result["saved"] is False

    def test_idempotent_semantics(self):
        """只有明确 approve 才保存，其余路径统一不保存（幂等语义）"""
        plan = {"name": "方案"}
        # 多次 reject 结果一致，且都不会保存
        for _ in range(3):
            result = decide_plan_save({"action": "reject"}, user_id=1, plan=plan)
            assert result["saved"] is False
        # 最终 approve 才保存
        result = decide_plan_save({"action": "approve"}, user_id=1, plan=plan)
        assert result["saved"] is True
