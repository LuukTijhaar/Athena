import weaviate
from starlette.concurrency import run_in_threadpool
from weaviate.classes.query import MetadataQuery

from config import settings
from logger import logger
from models.documents import DocumentChunk


def _get_client() -> weaviate.WeaviateClient:
    return weaviate.connect_to_weaviate_cloud(
        cluster_url=settings.weaviate_url,
        auth_credentials=weaviate.auth.AuthApiKey(settings.weaviate_api_key),
    )


def _search_sync(query: str, collection: str, limit: int) -> list[DocumentChunk]:
    with _get_client() as client:
        col = client.collections.get(collection)
        result = col.query.near_text(
            query=query,
            limit=limit,
            return_metadata=MetadataQuery(score=True),
        )

    chunks = [
        DocumentChunk(
            content=obj.properties.get("content", ""),
            source=obj.properties.get("source", ""),
            score=obj.metadata.score or 0.0,
        )
        for obj in result.objects
    ]
    return chunks


async def search(query: str, collection: str, limit: int = 5) -> list[DocumentChunk]:
    chunks = await run_in_threadpool(_search_sync, query, collection, limit)
    logger.info("rag_search", query=query, collection=collection, results=len(chunks))
    return chunks


def _ingest_chunks_sync(chunks: list[dict], collection: str) -> int:
    with _get_client() as client:
        col = client.collections.get(collection)
        with col.batch.dynamic() as batch:
            for chunk in chunks:
                batch.add_object(chunk)
    return len(chunks)


async def ingest_chunks(chunks: list[dict], collection: str) -> int:
    indexed = await run_in_threadpool(_ingest_chunks_sync, chunks, collection)
    logger.info("rag_ingest", collection=collection, chunks=len(chunks))
    return indexed
