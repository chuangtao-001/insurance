"""方案确认决策的纯函数（不依赖 Milvus / 数据库 / 大模型，便于单元测试）"""


def decide_plan_save(decision: dict | None, user_id: int, plan: dict) -> dict:
    """根据用户对方案确认的决策，返回保存结果（纯函数，便于单元测试）

    说明：interrupt 中断后，用户返回 decision。这里封装决策分支：
    - approve → 返回保存成功
    - reject / 未确认 → 返回取消保存
    保证「只有用户明确 approve 才保存」的语义，重复确认时幂等（以最后一次决策为准）。

    Args:
        decision: 用户对 interrupt 的答复，如 {"action": "approve"} 或 {"action": "reject", "reject_reason": "..."}
        user_id: 当前用户id
        plan: 待保存的方案
    Returns:
        保存结果 dict
    """
    # 只有明确 approve 才保存
    if not decision or decision.get("action") != "approve":
        reason = decision.get("reject_reason") if decision else None
        return {
            "saved": False,
            "message": f"用户取消保存保险方案，原因：{reason or '未确认'}",
        }

    return {
        "saved": True,
        "user_id": user_id,
        "plan": plan,
        "message": "保险方案保存成功",
    }
