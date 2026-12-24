from datetime import datetime, timezone

from app.db import get_conversations_collection, get_messages_collection


def migrate() -> None:
    """Group each user's legacy messages into an 'Earlier chat' conversation."""
    messages = get_messages_collection()
    conversations = get_conversations_collection()

    missing_filter = {"$or": [{"conversation_id": {"$exists": False}}, {"conversation_id": None}]}
    user_ids = messages.distinct("user_id", missing_filter)

    for user_id in user_ids:
        user_missing = {"user_id": user_id, **missing_filter}
        existing = conversations.find_one({"user_id": user_id, "title": "Earlier chat"})

        if existing is not None:
            conversation_id = str(existing["_id"])
        else:
            first = messages.find_one(user_missing, sort=[("created_at", 1)])
            last = messages.find_one(user_missing, sort=[("created_at", -1)])
            now = datetime.now(timezone.utc)
            created_at = first["created_at"] if first and "created_at" in first else now
            updated_at = last["created_at"] if last and "created_at" in last else now
            result = conversations.insert_one(
                {
                    "user_id": user_id,
                    "title": "Earlier chat",
                    "created_at": created_at,
                    "updated_at": updated_at,
                }
            )
            conversation_id = str(result.inserted_id)

        res = messages.update_many(
            user_missing,
            {"$set": {"conversation_id": conversation_id}},
        )
        print(f"User {user_id}: linked {res.modified_count} messages to {conversation_id}")


if __name__ == "__main__":
    migrate()
