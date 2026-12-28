import os
from pathlib import Path
import time

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.operations import SearchIndexModel

INDEX_NAME = "chunks_test_vector_index"
COLLECTION_NAME = "chunks_test"
INDEX_TIMEOUT_SECONDS = 120


def wait_for_index(collection, index_name: str, timeout: int = INDEX_TIMEOUT_SECONDS) -> None:
    """Poll Atlas until the search index is queryable or raise TimeoutError."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        indexes = list(collection.list_search_indexes(name=index_name))
        if indexes and indexes[0].get("queryable"):
            return
        time.sleep(2)
    raise TimeoutError(f"Search index '{index_name}' was not ready within {timeout}s.")


def main() -> None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    uri = os.getenv("MONGODB_URI", "").strip()
    db_name = os.getenv("MONGODB_DB", "").strip()
    if not uri or not db_name:
        raise RuntimeError("MONGODB_URI and MONGODB_DB must be set in backend/.env.")

    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        collection = client[db_name][COLLECTION_NAME]

        # Reset test documents so running the script twice never duplicates data
        collection.delete_many({})
        collection.insert_many(
            [
                {
                    "text": "A thread is a basic unit of CPU utilization with its own stack and registers.",
                    "user_id": "user_a",
                    "chat_id": "chat_a1",
                    "filename": "Unit 3.pdf",
                    "page": 3,
                },
                {
                    "text": "User-level threads are managed in user space without kernel involvement.",
                    "user_id": "user_a",
                    "chat_id": "chat_a1",
                    "filename": "Unit 3.pdf",
                    "page": 12,
                },
                {
                    "text": "Threads share process memory while keeping separate execution contexts.",
                    "user_id": "user_b",
                    "chat_id": "chat_b1",
                    "filename": "OS Notes.pdf",
                    "page": 7,
                },
            ]
        )
        print("Inserted 3 test chunks into chunks_test.")

        # Create the vector search index only if it does not exist yet
        existing = list(collection.list_search_indexes(name=INDEX_NAME))
        if not existing:
            search_index_model = SearchIndexModel(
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
                    ]
                },
                name=INDEX_NAME,
                type="vectorSearch",
            )
            collection.create_search_index(model=search_index_model)
            print(f"Created search index '{INDEX_NAME}'. Waiting for it to become ready...")
        else:
            print(f"Search index '{INDEX_NAME}' already exists. Checking readiness...")

        wait_for_index(collection, INDEX_NAME)
        print("Index is ready. Running $vectorSearch...")

        pipeline = [
            {
                "$vectorSearch": {
                    "index": INDEX_NAME,
                    "path": "text",
                    "query": {"text": "How are user-level threads managed?"},
                    "numCandidates": 10,
                    "limit": 3,
                    "filter": {
                        "$and": [
                            {"user_id": {"$eq": "user_a"}},
                            {"chat_id": {"$eq": "chat_a1"}},
                        ]
                    },
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "text": 1,
                    "page": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]

        results = list(collection.aggregate(pipeline))
        if not results:
            print("No results returned yet (Atlas autoEmbed may still be indexing the new documents).")
        for doc in results:
            print(f"page={doc.get('page')} | score={doc.get('score'):.4f} | text={doc.get('text')}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
