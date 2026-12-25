# RAG 检索评测

本目录用于评测知识库检索链路的召回质量，**只测召回，不调大模型**，离线可复现、成本低、可对比。

## 评测口径

| 指标 | 说明 |
|---|---|
| `Recall@K` | 期望章节（`expected_section`）是否命中召回的前 K 个父块的 `section_path` |
| `MRR` | 正确块排名倒数的均值（排名越靠前越高） |
| 平均耗时 | 单条检索的平均耗时 |
| 父块去重率 | 召回子块映射到父块后的去重比例（衡量父块冗余） |

## 评测集

`questions.csv` 字段：

| 字段 | 说明 |
|---|---|
| `question` | 用户问法 |
| `product_id` | 目标产品 id |
| `expected_section` | 期望命中的章节名（用于 Recall 判定） |
| `answer_point` | 该问题应能支撑的答案要点（人工标注，供引用正确率参考） |
| `category` | 场景分类：口语问法 / 条款编号 / 条件例外 / 多产品对比 / 无答案 |

## 复现方式

```bash
# 前提：Milvus + PostgreSQL 已启动，知识库已 ingest（scripts/ingest_rag.py）
cd agent-service
python -m eval.run_eval --k 5 --csv eval/questions.csv
```

## 现状说明（重要）

当前 `retriever.py` 已去掉 Milvus 内置的阿里云 cross-encoder rerank（`gte-rerank-v2`），
原因是该 rerank 依赖 Milvus 服务端配置阿里云 API key，本地化部署时返回 401。
因此现状是 **BM25 + dense 混合召回，无 rerank 精排**。

本评测的目的之一，正是**量化「本地无 rerank」时的召回短板**：
哪类问题（如口语问法、条件例外）在无精排时召回更差，为什么。
这不是缺陷，而是可解释的工程取舍，面试时可以如实说明。
