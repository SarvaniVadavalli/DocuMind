import logging
import time
import uuid

from pymongo.errors import OperationFailure
from pymongo.operations import SearchIndexModel

from .db import get_database

logger = logging.getLogger(__name__)
COLLECTION_NAME = "chunks"
INDEX_NAME = "chunks_vector_index"
POLL_INTERVAL_SECONDS = 5
INDEX_TIMEOUT_SECONDS = 120
RATE_LIMIT_RETRY_DELAYS = (10, 20, 35)

_indexes_ready = False


class NoDocumentsError(Exception):
    pass


def _ensure_vector_index(collection, timeout: int = INDEX_TIMEOUT_SECONDS) -> None:
    """Create the Atlas Vector Search index if missing and wait until queryable."""
    existing = list(collection.list_search_indexes(name=INDEX_NAME))
    if not existing:
        model = SearchIndexModel(
            definition={
                "fields": [
                    {
                        "type": "autoEmbed",
                        "modality": "text",
                        "path": "text",
                        "model": "voyage-4",
                    },
                    {"type": "filter", "path": "user_id"},
                    {"type": "filter", "path": "chat_id"},
                    {"type": "filter", "path": "upload_id"},
                ]
            },
            name=INDEX_NAME,
            type="vectorSearch",
        )
        collection.create_search_index(model=model)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        indexes = list(collection.list_search_indexes(name=INDEX_NAME))
        if indexes and indexes[0].get("queryable"):
            return
        time.sleep(POLL_INTERVAL_SECONDS)

    raise TimeoutError(f"Atlas search index '{INDEX_NAME}' was not ready within {timeout}s.")


def _get_chunks_collection():
    """Return the chunks collection and ensure indexes exist."""
    global _indexes_ready
    collection = get_database()[COLLECTION_NAME]
    if not _indexes_ready:
        collection.create_index([("user_id", 1), ("chat_id", 1), ("filename", 1)])
        _ensure_vector_index(collection)
        _indexes_ready = True
    return collection


def store_chunks(user_id: str, chat_id: str, filename: str, chunks: list[dict]) -> int:
    """Insert new chunks, wait until searchable via Atlas, then delete older uploads."""
    if not chunks:
        return 0

    collection = _get_chunks_collection()
    upload_id = uuid.uuid4().hex
    docs = [
        {
            "user_id": user_id,
            "chat_id": chat_id,
            "upload_id": upload_id,
            "filename": filename,
            "page": chunk["page"],
            "chunk_index": idx,
            "text": chunk["text"],
        }
        for idx, chunk in enumerate(chunks, start=1)
    ]

    collection.insert_many(docs)

    probe_pipeline = [
        {
            "$vectorSearch": {
                "index": INDEX_NAME,
                "path": "text",
                "query": {"text": chunks[0]["text"][:200]},
                "numCandidates": max(len(docs) * 10, 50),
                "limit": len(docs),
                "filter": {
                    "$and": [
                        {"user_id": {"$eq": user_id}},
                        {"chat_id": {"$eq": chat_id}},
                        {"upload_id": {"$eq": upload_id}},
                    ]
                },
            }
        },
        {"$count": "indexed"},
    ]

    deadline = time.monotonic() + INDEX_TIMEOUT_SECONDS
    indexed_ready = False
    try:
        while time.monotonic() < deadline:
            res = list(collection.aggregate(probe_pipeline))
            count = res[0]["indexed"] if res else 0
            if count >= len(docs):
                indexed_ready = True
                break
            time.sleep(POLL_INTERVAL_SECONDS)
    except Exception as exc:
        collection.delete_many({"user_id": user_id, "chat_id": chat_id, "upload_id": upload_id})
        raise RuntimeError("Failed while waiting for Atlas Vector Search indexing.") from exc

    if not indexed_ready:
        collection.delete_many({"user_id": user_id, "chat_id": chat_id, "upload_id": upload_id})
        raise TimeoutError(
            f"Uploaded chunks were not indexed within {INDEX_TIMEOUT_SECONDS}s; rolled back new upload."
        )

    collection.delete_many(
        {
            "user_id": user_id,
            "chat_id": chat_id,
            "filename": filename,
            "upload_id": {"$ne": upload_id},
        }
    )
    return len(chunks)


def search_chunks(
    user_id: str,
    chat_id: str,
    question: str,
    top_k: int = 4,
) -> list[dict]:
    """Return the top_k most similar chunks for a user's question in one chat."""
    collection = _get_chunks_collection()
    if collection.count_documents({"user_id": user_id, "chat_id": chat_id}, limit=1) == 0:
        raise NoDocumentsError("Upload a PDF first")

    pipeline = [
        {
            "$vectorSearch": {
                "index": INDEX_NAME,
                "path": "text",
                "query": {"text": question},
                "numCandidates": max(top_k * 10, 50),
                "limit": top_k,
                "filter": {
                    "$and": [
                        {"user_id": {"$eq": user_id}},
                        {"chat_id": {"$eq": chat_id}},
                    ]
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "text": 1,
                "filename": 1,
                "page": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]

    docs = []
    for attempt in range(len(RATE_LIMIT_RETRY_DELAYS) + 1):
        try:
            docs = list(collection.aggregate(pipeline))
            break
        except OperationFailure as exc:
            if "rate limit" not in str(exc).lower() or attempt == len(RATE_LIMIT_RETRY_DELAYS):
                raise
            delay = RATE_LIMIT_RETRY_DELAYS[attempt]
            logger.warning(
                "Atlas vector search rate-limited; retrying in %ss (attempt %s/%s)",
                delay,
                attempt + 1,
                len(RATE_LIMIT_RETRY_DELAYS),
            )
            time.sleep(delay)

    return [
        {
            "text": doc["text"],
            "filename": doc["filename"],
            "page": doc["page"],
            "distance": 2.0 * (1.0 - float(doc["score"])),
        }
        for doc in docs
    ]


def list_chat_files(user_id: str, chat_id: str) -> list[str]:
    """Return unique filenames stored for a user's chat."""
    collection = _get_chunks_collection()
    return collection.distinct("filename", {"user_id": user_id, "chat_id": chat_id})
