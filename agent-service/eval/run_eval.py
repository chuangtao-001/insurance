"""RAG 检索评测脚本

只测召回链路（不调大模型），离线可复现。
读取 eval/questions.csv，逐条调用 retriever.retrieve，统计：
- Recall@K：expected_section 是否命中召回父块的 section_path
- MRR：正确块排名的倒数均值
- 平均耗时、父块去重率

用法：
    cd agent-service
    python -m eval.run_eval --k 5 --csv eval/questions.csv

依赖：Milvus + PostgreSQL 已就绪（知识库已 ingest）。
"""

import argparse
import asyncio
import csv
import time
from pathlib import Path

from app.rag import retriever


def hit(expected_section: str, section_path: list[str] | None) -> bool:
    """判断召回父块是否命中期望章节（做包含匹配，忽略大小写/空白）"""
    if not section_path:
        return False
    joined = "".join(section_path).replace(" ", "")
    expected = expected_section.replace(" ", "")
    return expected in joined


async def run(csv_path: str, k: int) -> dict:
    """跑评测，返回指标汇总"""

    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = [r for r in reader if r.get("question")]

    total = len(rows)
    hits = 0
    reciprocal_ranks = []
    total_time = 0.0
    total_recalled = 0
    total_deduped = 0
    miss_detail = []

    for row in rows:
        question = row["question"]
        product_id = int(row["product_id"])
        expected_section = row["expected_section"]

        start = time.perf_counter()
        chunks = await retriever.retrieve(question, k, product_id)
        elapsed = time.perf_counter() - start
        total_time += elapsed

        # 统计召回数与去重
        section_paths = [c.section_path for c in chunks if c]
        total_recalled += len(section_paths)
        total_deduped += len({tuple(p) for p in section_paths}) if section_paths else 0

        # Recall@K：是否命中期望章节
        matched = False
        rank = 0
        for idx, path in enumerate(section_paths, start=1):
            if hit(expected_section, path):
                matched = True
                rank = idx
                break

        if matched:
            hits += 1
            reciprocal_ranks.append(1.0 / rank)
        else:
            reciprocal_ranks.append(0.0)
            miss_detail.append((question, product_id, expected_section))

    recall_at_k = hits / total if total else 0.0
    mrr = sum(reciprocal_ranks) / total if total else 0.0

    return {
        "total": total,
        "hits": hits,
        "recall_at_k": recall_at_k,
        "mrr": mrr,
        "avg_time_ms": (total_time / total * 1000) if total else 0.0,
        "avg_recalled_per_query": total_recalled / total if total else 0.0,
        "dedup_rate": (1 - total_deduped / total_recalled) if total_recalled else 0.0,
        "miss_detail": miss_detail,
    }


def main():
    parser = argparse.ArgumentParser(description="RAG 检索评测")
    parser.add_argument("--k", type=int, default=5, help="召回父块数量 K")
    parser.add_argument("--csv", type=str, default="eval/questions.csv", help="评测集路径")
    args = parser.parse_args()

    result = asyncio.run(run(args.csv, args.k))

    print("=" * 60)
    print("RAG 检索评测结果（仅召回链路，不调大模型）")
    print("=" * 60)
    print(f"评测条数        : {result['total']}")
    print(f"命中条数        : {result['hits']}")
    print(f"Recall@{args.k}  : {result['recall_at_k']:.2%}")
    print(f"MRR             : {result['mrr']:.4f}")
    print(f"平均耗时        : {result['avg_time_ms']:.1f} ms")
    print(f"平均召回父块数  : {result['avg_recalled_per_query']:.2f}")
    print(f"父块去重率      : {result['dedup_rate']:.2%}")
    print("-" * 60)
    if result["miss_detail"]:
        print(f"未命中 {len(result['miss_detail'])} 条：")
        for q, pid, sec in result["miss_detail"]:
            print(f"  [{pid}] {q}  -> 期望章节「{sec}」")
    else:
        print("全部命中 ✅")
    print("=" * 60)


if __name__ == "__main__":
    main()
