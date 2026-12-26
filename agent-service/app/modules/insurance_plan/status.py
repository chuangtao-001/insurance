from typing import Iterable


def compute_plan_status(item_statuses: Iterable[str]) -> str:
    """根据方案项状态推导方案整体投保状态（纯函数）。

    - 没有任何已投保项 → uninsured
    - 全部已投保 → insured
    - 部分已投保 → applying
    """
    statuses = list(item_statuses)
    if not statuses:
        return "uninsured"
    insured_count = sum(1 for status in statuses if status == "insured")
    if insured_count == 0:
        return "uninsured"
    if insured_count == len(statuses):
        return "insured"
    return "applying"
