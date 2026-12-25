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


def store_chunks(user_id: str, filename: str, chunks: list[dict]) -> int:
    """Replace existing chunks for (user_id, filename) and store the new ones."""
    _collection.delete(
        where={"$and": [{"user_id": user_id}, {"filename": filename}]}
    )
    upload_id = uuid.uuid4().hex
    ids = [f"{user_id}:{upload_id}:{chunk['chunk_id']}" for chunk in chunks]
    documents = [chunk["text"] for chunk in chunks]
    metadatas = [
        {
            "user_id": user_id,
            "filename": filename,
            "page": chunk["page"],
            "chunk_index": idx,
        }
        for idx, chunk in enumerate(chunks, start=1)
    ]

    _collection.add(ids=ids, documents=documents, metadatas=metadatas)
    return len(chunks)


def search_chunks(user_id: str, question: str, top_k: int = 4) -> list[dict]:
    """Return the top_k most similar chunks for a user's question."""
    existing = _collection.get(where={"user_id": user_id}, include=[])
    stored_count = len(existing["ids"])
    if stored_count == 0:
        raise NoDocumentsError("No documents stored yet. Please upload a PDF first.")

    results = _collection.query(
        query_texts=[question],
        n_results=min(top_k, stored_count),
        where={"user_id": user_id},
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
