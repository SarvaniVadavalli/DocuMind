import sys

from app.db import get_users_collection
from app.main import _get_max_distance, _get_retrieval_top_k
from app.query_expansion import expand_query
from app.vector_store import NoDocumentsError, search_chunks


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print("Error: conversation_id is required.")
        print("Usage: python debug_retrieval.py <conversation_id>")
        sys.exit(1)

    conversation_id = sys.argv[1].strip()
    email = input("Email: ").strip().lower()
    question = input("Question: ").strip()

    if not email or not question:
        print("Email and question are required.")
        return

    user = get_users_collection().find_one({"email": email}, {"_id": 1})
    if user is None:
        print(f"No user found for email: {email}")
        return

    user_id = str(user["_id"])
    expanded = expand_query(question)
    top_k = _get_retrieval_top_k()
    max_distance = _get_max_distance()

    print(f"\nConversation ID: {conversation_id}")
    print(f"Expanded query: {expanded}")
    print(f"RETRIEVAL_TOP_K: {top_k}")
    print(f"RETRIEVAL_MAX_DISTANCE: {max_distance if max_distance is not None else 'unset'}\n")

    try:
        chunks = search_chunks(
            user_id=user_id,
            chat_id=conversation_id,
            question=expanded,
            top_k=top_k,
        )
    except NoDocumentsError as exc:
        print(str(exc))
        return

    for idx, chunk in enumerate(chunks, start=1):
        distance = chunk["distance"]
        passes = True if max_distance is None else distance <= max_distance
        status = "PASS" if passes else "FAIL"
        preview = chunk["text"][:200].replace("\n", " ")
        print(
            f"[{idx}] {status} | distance={distance:.4f} | "
            f"file={chunk['filename']} | page={chunk['page']}"
        )
        print(f"    {preview}\n")


if __name__ == "__main__":
    main()
