import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

_client: MongoClient | None = None
_indexes_ready = False
_message_indexes_ready = False
_conversation_indexes_ready = False
_reset_indexes_ready = False


def get_database():
    """Return the configured MongoDB database, reusing a single MongoClient."""
    global _client
    if _client is None:
        uri = os.getenv("MONGODB_URI", "").strip()
        if not uri:
            raise RuntimeError("MONGODB_URI is missing from environment.")
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)

    db_name = os.getenv("MONGODB_DB", "").strip()
    if not db_name:
        raise RuntimeError("MONGODB_DB is missing from environment.")

    return _client[db_name]


def ping_db() -> None:
    """Ping MongoDB to verify that the database connection works."""
    get_database().command("ping")


def get_users_collection():
    """Return the users collection, ensuring a unique index on email."""
    global _indexes_ready
    users = get_database()["users"]
    if not _indexes_ready:
        users.create_index("email", unique=True)
        _indexes_ready = True
    return users


def get_messages_collection():
    """Return the messages collection, ensuring indexes on (user_id, created_at) and (user_id, conversation_id, created_at)."""
    global _message_indexes_ready
    messages = get_database()["messages"]
    if not _message_indexes_ready:
        messages.create_index([("user_id", 1), ("created_at", 1)])
        messages.create_index([("user_id", 1), ("conversation_id", 1), ("created_at", 1)])
        _message_indexes_ready = True
    return messages


def get_conversations_collection():
    """Return the conversations collection, ensuring an index on (user_id, updated_at)."""
    global _conversation_indexes_ready
    conversations = get_database()["conversations"]
    if not _conversation_indexes_ready:
        conversations.create_index([("user_id", 1), ("updated_at", -1)])
        _conversation_indexes_ready = True
    return conversations


def get_password_resets_collection():
    """Return the password_resets collection, ensuring indexes on token_hash and user_id."""
    global _reset_indexes_ready
    resets = get_database()["password_resets"]
    if not _reset_indexes_ready:
        resets.create_index("token_hash", unique=True)
        resets.create_index("user_id")
        _reset_indexes_ready = True
    return resets
