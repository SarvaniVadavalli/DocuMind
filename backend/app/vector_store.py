import uuid

import chromadb

CHROMA_PATH = "./chroma_data"
COLLECTION_NAME = "documents"


class NoDocumentsError(Exception):
    pass


_client = chromadb.PersistentClient(path=CHROMA_PATH)
_collection = _client.get_or_create_collection(
    name=COLLECTION_NAME,
    configuration={"hnsw": {"space": "cosine"}},
)


def store_chunks(user_id: str, chat_id: str, filename: str, chunks: list[dict]) -> int:
    """Replace existing chunks for (user_id, chat_id, filename) and store the new ones."""
    _collection.delete(
        where={
            "$and": [
                {"user_id": user_id},
                {"chat_id": chat_id},
                {"filename": filename},
            ]
        }
    )
    upload_id = uuid.uuid4().hex
    ids = [f"{user_id}:{chat_id}:{upload_id}:{chunk['chunk_id']}" for chunk in chunks]
    documents = [chunk["text"] for chunk in chunks]
    metadatas = [
        {
            "user_id": user_id,
            "chat_id": chat_id,
            "filename": filename,
            "page": chunk["page"],
            "chunk_index": idx,
        }
        for idx, chunk in enumerate(chunks, start=1)
    ]

    _collection.add(ids=ids, documents=documents, metadatas=metadatas)
    return len(chunks)


def search_chunks(
    user_id: str,
    chat_id: str,
    question: str,
    top_k: int = 4,
) -> list[dict]:
    """Return the top_k most similar chunks for a user's question in one chat."""
    chat_filter = {"$and": [{"user_id": user_id}, {"chat_id": chat_id}]}
    existing = _collection.get(where=chat_filter, include=[])
    stored_count = len(existing["ids"])
    if stored_count == 0:
        raise NoDocumentsError("Upload a PDF first")

    results = _collection.query(
        query_texts=[question],
        n_results=min(top_k, stored_count),
        where=chat_filter,
        include=["documents", "metadatas", "distances"],
    )

    docs = results["documents"][0]
    metas = results["metadatas"][0]
    distances = results["distances"][0]

    return [
        {
            "text": doc,
            "filename": meta["filename"],
            "page": meta["page"],
            "distance": dist,
        }
        for doc, meta, dist in zip(docs, metas, distances)
    ]


def list_chat_files(user_id: str, chat_id: str) -> list[str]:
    """Return unique filenames stored for a user's chat."""
    chat_filter = {"$and": [{"user_id": user_id}, {"chat_id": chat_id}]}
    existing = _collection.get(where=chat_filter, include=["metadatas"])
    filenames = [
        meta["filename"]
        for meta in (existing.get("metadatas") or [])
        if meta and meta.get("filename")
    ]
    return list(dict.fromkeys(filenames))
