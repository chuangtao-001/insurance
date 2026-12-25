from langchain_milvus import Milvus

from app.common.retrieval import dedupe_and_reorder
from app.infra.database import AsyncSessionFactory
from .repository import ParentChunkRepository


class ParentChunkRetriever:

    def __init__(self, vector_store: Milvus):
        self._vector_store = vector_store

    async def retrieve(self, query: str, k: int, product_id: int):
        # 1.混合检索，召回子块 list[Document]
        # 说明：原实现使用 Milvus 内置的阿里云 cross-encoder rerank（gte-rerank-v2）做精排，
        # 该 rerank 依赖 Milvus 服务端配置阿里云 API key，本地化部署时不可用（401），
        # 因此去掉 rerank，仅使用 BM25 + dense 混合召回（builtin_function 已含 BM25）。
        child_chunks = await self._vector_store.asimilarity_search(
            query,
            k=k,  # 返回得分最高的K条
            fetch_k=10,  # 初筛时返回的文档的数量
            expr=f"product_id == {product_id}",
        )

        # 2.从子块中拿到parent_id，并且去重
        parent_ids = list(
            dict.fromkeys(
                child.metadata.get("parent_id") for child in child_chunks
            )
        )
        if not parent_ids:
            return []

        # 3.查询父块
        async with AsyncSessionFactory() as session:
            repo = ParentChunkRepository(session)
            parents = await repo.query_by_ids(parent_ids)

        # 4.把parents按照检索回来的顺序排序
        # 4.1.把parents变成一个字典，key是parent_id，值是parent
        parent_id_dict = {
            str(parent.id): parent
            for parent in parents
        }

        # 4.2.按召回顺序去重、重建父块列表（抽成纯函数，便于单测）
        return dedupe_and_reorder(parent_ids, parent_id_dict)


